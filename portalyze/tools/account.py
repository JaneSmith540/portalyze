"""读取完整持仓快照，用实际买卖金额重建现金与日末总资产。"""

from __future__ import annotations

import csv
import math
from collections.abc import Iterator, Sequence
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
from .._errors.parameters import _require_initial_cash, _resolve_snapshot_timezone
from .._errors.research import _require_numeric_column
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
    initial_cash = _require_initial_cash(data.initial_cash)
    local_timezone = _resolve_snapshot_timezone(data.timezone)
    table = _read_universe(data, columns=(*_REQUIRED_COLUMNS, "fees"))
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


def _read_universe(
    data: _AnalysisData,
    *,
    columns: Sequence[str] | None = None,
    assets: Sequence[str] | None = None,
    raw: bool = False,
    limit: int | None = None,
) -> pa.Table:
    """先把需要的字段换成原列名，读取后再供分析使用。"""
    if raw:
        return _read_source(data, None, limit)
    if data.wide is not None:
        universe_errors._require_wide_fields(data.wide, columns)
        table = _read_wide(data, assets)
        return _wide_rows(table, data.wide)
    mapping = data.column_map
    sources = None
    if columns is not None:
        mapping = {k: v for k, v in mapping.items() if k in columns}
        sources = list(dict.fromkeys(mapping.get(name, name) for name in columns))
    table = _read_source(data, sources)
    if not mapping:
        return table
    universe_errors._require_mapped_columns(table.column_names, mapping)
    # 先从原表同时取列，再给分析用的列命名，避免交换列名时互相覆盖。
    names = list(dict.fromkeys([*table.column_names, *mapping]))
    if columns is not None:
        names = [name for name in names if name in columns]
    return table.select([mapping.get(name, name) for name in names]).rename_columns(
        names
    )


def _read_wide(data: _AnalysisData, assets: Sequence[str] | None) -> pa.Table:
    """首列为原表时间，后续各列按指定标的顺序排列。"""
    timestamp = data.column_map.get("timestamp", "timestamp")
    sources = None if assets is None else list(dict.fromkeys([timestamp, *assets]))
    table = _read_source(data, sources)
    if assets is None:
        assets = [
            name for name in table.column_names if name not in {timestamp, "timestamp"}
        ]
    universe_errors._require_wide_columns(table, timestamp, assets)
    for name in assets:
        _require_numeric_column(table, name, "标的")
    return table.select([timestamp, *assets])


def _wide_rows(table: pa.Table, field: str) -> pa.Table:
    """仅为逐标的分析展开选中的列，保留空值及原始时间精度。"""
    parts = []
    decimal = any(pa.types.is_decimal(t) for t in table.schema.types)
    for name in table.column_names[1:]:
        values = table[name]
        if decimal and pa.types.is_integer(values.type):
            # 整数与小数混用时，为 64 位整数预留足够的十进制位数。
            values = values.cast(pa.decimal128(20, 0))
        parts.append(
            pa.Table.from_arrays(
                [table.column(0), pa.repeat(name, table.num_rows), values],
                names=["timestamp", "asset", field],
            )
        )
    return pa.concat_tables(parts, promote_options="permissive")


def _read_source(
    data: _AnalysisData, sources: list[str] | None, limit: int | None = None
) -> pa.Table:
    """按原表列名读取，预览和分析共用。"""
    universe = data.universe
    if isinstance(universe, pa.Table):
        table = universe
        if sources is not None:
            table = table.select(_available_columns(table.column_names, sources))
        if limit is not None:
            table = table.slice(0, min(limit, table.num_rows))
    else:
        path = universe_errors._require_universe_path(universe)
        if Path(path).suffix.casefold() == ".csv":
            table = _read_csv_universe(str(path), data, sources, limit)
        else:
            with pq.ParquetFile(path) as file:
                schema = file.schema_arrow
                if limit is not None:
                    batches = file.iter_batches(batch_size=max(1, min(limit, 65536)))
                    return _first_rows(batches, schema, limit)
                if sources is not None:
                    sources = _available_columns(schema.names, sources)
                table = file.read(columns=sources)
    return table


def _available_columns(names: list[str], sources: list[str]) -> list[str]:
    """可选的 fees 可能不存在，必需列缺失交给各功能原有的检查。"""
    universe_errors._require_unique_columns(names)
    return [name for name in sources if name in names]


def _first_rows(
    batches: Iterator[pa.RecordBatch], schema: pa.Schema, limit: int
) -> pa.Table:
    rows = []
    if limit:
        for batch in batches:
            rows.append(batch.slice(0, min(limit, batch.num_rows)))
            limit -= batch.num_rows
            if limit <= 0:
                break
    return pa.Table.from_batches(rows, schema=schema)


def _read_csv_universe(
    path: str, data: _AnalysisData, sources: list[str] | None, limit: int | None
) -> pa.Table:
    """按字段约定读 CSV，保留标的代码、空值及时间精度。"""
    mapping = data.column_map
    column_types: dict[str, pa.DataType] = {}
    if data.wide is None:
        column_types[mapping.get("asset", "asset")] = pa.string()
        if "asset" in mapping and "asset" not in mapping.values():
            # 预览时原 asset 列的前导零也要保留。
            column_types["asset"] = pa.string()
        for name in ("quantity", "price", "buy_amount", "sell_amount", "fees"):
            column_types[mapping.get(name, name)] = pa.float64()
    if sources is not None:
        with open(path, encoding="utf-8-sig", newline="") as stream:
            names = next((row for row in csv.reader(stream) if row), [])
        sources = _available_columns(names, sources)
        if not sources:  # Arrow 把空列表解释为读取全部列。
            return pa.table({})
    options = pcsv.ConvertOptions(
        column_types=column_types,
        include_columns=sources,
        null_values=[""],
        strings_can_be_null=True,
    )
    with universe_errors._csv_read_hint():
        if limit is None:
            table = pcsv.read_csv(path, convert_options=options)
        else:
            with pcsv.open_csv(path, convert_options=options) as reader:
                table = _first_rows(
                    cast(Iterator[pa.RecordBatch], reader), reader.schema, limit
                )

    universe_errors._require_unique_columns(table.column_names)
    timestamp = mapping.get("timestamp", "timestamp")
    if timestamp not in table.column_names:
        return table
    timestamp_type = table.schema.field(timestamp).type
    if pa.types.is_date(timestamp_type) or pa.types.is_null(timestamp_type):
        # 日期列采用午夜时刻；全空时间列交给后续逐行校验。
        return table.set_column(
            table.schema.get_field_index(timestamp),
            timestamp,
            table[timestamp].cast(pa.timestamp("us")),
        )
    universe_errors._require_csv_timestamp(
        pa.types.is_timestamp(timestamp_type), timestamp
    )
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
