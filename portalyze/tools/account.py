"""读取完整持仓快照，用实际买卖金额重建现金与日末总资产。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import cached_property
from itertools import groupby
from operator import attrgetter
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.csv as pcsv
import pyarrow.parquet as pq

from .._errors import account as account_errors
from .._errors import universe as universe_errors
from .._errors.account import _require_nonnegative_number
from .._errors.parameters import _resolve_snapshot_timezone
from .data import _AnalysisData

_REQUIRED_COLUMNS = (
    "timestamp",
    "asset",
    "quantity",
    "price",
    "buy_amount",
    "sell_amount",
)
_NANOSECONDS_PER_SECOND = 1_000_000_000
_UTC_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class _DailyEquity:
    """一个当地日期最后一份完整快照对应的账户金额。"""

    date: date
    cash: float
    positions_value: float
    equity: float


@dataclass(frozen=True)
class _AccountHistory:
    """计算和绘图首次使用时才读取文件，共用同一份每日账户。"""

    data: _AnalysisData

    @cached_property
    def daily(self) -> tuple[_DailyEquity, ...]:
        return _build_daily_equity(self.data)

    @cached_property
    def dates(self) -> tuple[date, ...]:
        """计算和绘图共用账户时区下的有序观测日。"""
        return tuple(day.date for day in self.daily)

    @cached_property
    def equity(self) -> tuple[float, ...]:
        return tuple(day.equity for day in self.daily)


@dataclass(frozen=True)
class _SnapshotRow:
    """校验后的单个标的快照；时间键保留纳秒精度。"""

    timestamp: int
    day: date
    asset: str
    quantity: float
    price: float | None
    buy_amount: float
    sell_amount: float
    fees: float


def _build_daily_equity(data: _AnalysisData) -> tuple[_DailyEquity, ...]:
    """累计所有时点的现金流，按当地日末完整快照计算总资产。

    不根据持仓数量变化猜测成交金额，也不替缺失日期补行情。
    同一天有多份快照时，前面发生的买卖与费用仍然计入现金。
    """
    with account_errors._initial_cash_hint():
        initial_cash = _require_nonnegative_number(data.initial_cash, "initial_cash")
    account_errors._require_positive_initial_cash(initial_cash)
    local_timezone = _resolve_snapshot_timezone(data.timezone)
    table = _read_universe(data.universe)
    rows = _snapshot_rows(table, local_timezone)

    cash_parts = [initial_cash]
    previous_holdings: set[str] = set()
    daily: dict[date, _DailyEquity] = {}
    for _, snapshot_rows in groupby(rows, key=attrgetter("timestamp")):
        snapshot = tuple(snapshot_rows)
        current_assets = {row.asset for row in snapshot}
        account_errors._require_complete_snapshot(previous_holdings - current_assets)

        largest_amount = initial_cash
        positions: list[float] = []
        for row in snapshot:
            account_errors._require_recorded_purchase(
                row.asset,
                previous_holdings,
                quantity=row.quantity,
                buy_amount=row.buy_amount,
                sell_amount=row.sell_amount,
            )
            for amount in (row.sell_amount, -row.buy_amount, -row.fees):
                largest_amount = max(largest_amount, abs(amount))
                _add_cash_amount(cash_parts, amount)
            position_value = row.quantity * row.price if row.price is not None else 0.0
            account_errors._require_finite_position_value(position_value, row.asset)
            positions.append(position_value)

        cash = _finite_sum(cash_parts)
        # 只容忍输入浮点表示产生的几个 ULP；保留原值，不把负现金截成零补钱。
        tolerance = 4 * math.ulp(largest_amount)
        account_errors._require_sufficient_cash(cash, tolerance)
        positions_value = _finite_sum(positions)
        equity = _finite_sum([cash, positions_value])
        day = snapshot[0].day
        daily[day] = _DailyEquity(day, cash, positions_value, equity)
        previous_holdings = {row.asset for row in snapshot if row.quantity > 0}

    return tuple(daily[day] for day in sorted(daily))


def _read_universe(universe: str | Path | pa.Table) -> pa.Table:
    """读取 Arrow 内存表、Parquet 路径或 CSV 路径。"""
    if isinstance(universe, pa.Table):
        return universe
    path = universe_errors._require_universe_path(universe)
    if Path(path).suffix.casefold() == ".csv":
        return _read_csv_universe(str(path))
    return pq.read_table(str(path))


def _observation_dates(data: _AnalysisData) -> tuple[date, ...]:
    """只按时间列取观测日，沿用账户时区规则，无需持仓或成交。"""
    table = _read_universe(data.universe)
    universe_errors._require_timestamp_column(table.column_names)
    timestamps = table["timestamp"]
    universe_errors._require_arrow_timestamp(pa.types.is_timestamp(timestamps.type))
    kind = cast(pa.TimestampType, timestamps.type)
    zone = _resolve_snapshot_timezone(data.timezone)
    # 同一时点可能有几千只标的，只需要转换一次。
    seen: set[int] = set()
    days: set[date] = set()
    for row, value in enumerate(timestamps.cast(pa.int64()).to_pylist(), start=1):
        if value in seen:
            continue
        raw = universe_errors._require_row_timestamp(value, row)
        seen.add(raw)
        _, day = _timestamp_key(raw, kind.unit, bool(kind.tz), zone, row)
        days.add(day)
    return tuple(sorted(days))


def _read_csv_universe(path: str) -> pa.Table:
    """按字段约定读 CSV，保留标的代码、空值及时间精度。"""
    column_types: dict[str, pa.DataType] = {"asset": pa.string()}
    for name in ("quantity", "price", "buy_amount", "sell_amount", "fees"):
        column_types[name] = pa.float64()
    with universe_errors._csv_read_hint():
        table = pcsv.read_csv(
            path,
            convert_options=pcsv.ConvertOptions(
                column_types=column_types,
                null_values=[""],
                strings_can_be_null=True,
            ),
        )

    universe_errors._require_unique_csv_columns(table.column_names)
    if "timestamp" not in table.column_names:
        return table
    timestamp_type = table.schema.field("timestamp").type
    if pa.types.is_date(timestamp_type) or pa.types.is_null(timestamp_type):
        # 日期列采用午夜时刻；全空时间列交给后续逐行校验。
        return table.set_column(
            table.schema.get_field_index("timestamp"),
            "timestamp",
            table["timestamp"].cast(pa.timestamp("us")),
        )
    universe_errors._require_csv_timestamp(pa.types.is_timestamp(timestamp_type))
    return table


def _snapshot_rows(table: pa.Table, local_timezone: ZoneInfo) -> list[_SnapshotRow]:
    """校验各列，保留真实时间精度并按时点、标的排序。"""
    universe_errors._require_snapshot_table(
        table.column_names, _REQUIRED_COLUMNS, table.num_rows
    )
    timestamp_type = table.schema.field("timestamp").type
    universe_errors._require_arrow_timestamp(pa.types.is_timestamp(timestamp_type))
    timestamp_type = cast(pa.TimestampType, timestamp_type)
    timestamps = table["timestamp"].cast(pa.int64()).to_pylist()
    columns = [name for name in _REQUIRED_COLUMNS if name != "timestamp"]
    if "fees" in table.column_names:
        columns.append("fees")
    records = table.select(columns).to_pylist()
    seen: set[tuple[int, str]] = set()
    result: list[_SnapshotRow] = []

    for row_number, (raw_timestamp, record) in enumerate(
        zip(timestamps, records, strict=True), start=1
    ):
        timestamp, day = _timestamp_key(
            universe_errors._require_row_timestamp(raw_timestamp, row_number),
            timestamp_type.unit,
            bool(timestamp_type.tz),
            local_timezone,
            row_number,
        )
        asset = universe_errors._require_row_asset(record["asset"], row_number)
        key = (timestamp, asset)
        universe_errors._require_unique_snapshot(key, seen, row_number)
        seen.add(key)
        quantity = _require_nonnegative_number(
            record["quantity"], f"quantity 第 {row_number} 行"
        )
        price = (
            None
            if quantity == 0 and record["price"] is None
            else _require_nonnegative_number(
                record["price"], f"price 第 {row_number} 行"
            )
        )
        result.append(
            _SnapshotRow(
                timestamp=timestamp,
                day=day,
                asset=asset,
                quantity=quantity,
                price=price,
                buy_amount=_require_nonnegative_number(
                    record["buy_amount"], f"buy_amount 第 {row_number} 行"
                ),
                sell_amount=_require_nonnegative_number(
                    record["sell_amount"], f"sell_amount 第 {row_number} 行"
                ),
                fees=_require_nonnegative_number(
                    record.get("fees", 0.0), f"fees 第 {row_number} 行"
                ),
            )
        )
    result.sort(key=attrgetter("timestamp", "asset"))
    return result


def _timestamp_key(
    value: int,
    unit: str,
    has_timezone: bool,
    local_timezone: ZoneInfo,
    row_number: int,
) -> tuple[int, date]:
    """保留纳秒排序键；无时区时间按指定时区解释，有时区时间转换。"""
    multiplier = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}[unit]
    nanoseconds = value * multiplier
    seconds, remainder = divmod(nanoseconds, _NANOSECONDS_PER_SECOND)
    with universe_errors._timestamp_range_hint(row_number):
        instant = _UTC_EPOCH + timedelta(
            seconds=seconds, microseconds=remainder // 1_000
        )
        if has_timezone:
            return nanoseconds, instant.astimezone(local_timezone).date()
        local_time = instant.replace(tzinfo=local_timezone)
        universe_errors._require_unambiguous_timestamp(local_time, row_number)
        utc_delta = local_time.astimezone(timezone.utc) - _UTC_EPOCH
        key = (
            (utc_delta.days * 86_400 + utc_delta.seconds) * _NANOSECONDS_PER_SECOND
            + utc_delta.microseconds * 1_000
            + remainder % 1_000
        )
        return key, local_time.date()


def _add_cash_amount(partials: list[float], amount: float) -> None:
    """保留求和残差，使累计现金不用反复舍入，也无需每次遍历全部历史。"""
    if amount == 0:
        return
    kept: list[float] = []
    for partial in partials:
        if abs(amount) < abs(partial):
            amount, partial = partial, amount
        high = amount + partial
        account_errors._require_finite_account_amount(high)
        low = partial - (high - amount)
        if low:
            kept.append(low)
        amount = high
    partials[:] = [*kept, amount]


def _finite_sum(values: list[float]) -> float:
    """对金额稳定求和，拒绝溢出为无穷大的账户结果。"""
    with account_errors._account_amount_overflow_hint():
        result = math.fsum(values)
    account_errors._require_finite_account_amount(result)
    return result
