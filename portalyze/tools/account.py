"""读取完整持仓快照，用实际买卖金额重建现金与日末总资产。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from itertools import groupby
from operator import attrgetter
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pyarrow as pa
import pyarrow.csv as pcsv
import pyarrow.parquet as pq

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


def _build_daily_equity(
    data: _AnalysisData, table: pa.Table | None = None
) -> tuple[_DailyEquity, ...]:
    """累计所有时点的现金流，按当地日末完整快照计算总资产。

    不根据持仓数量变化猜测成交金额，也不替缺失日期补行情。
    同一天有多份快照时，前面发生的买卖与费用仍然计入现金。
    """
    try:
        initial_cash = _number(data.initial_cash, "initial_cash")
    except ValueError as exc:
        raise ValueError("initial_cash 必须为有限正数。") from exc
    if initial_cash <= 0:
        raise ValueError("initial_cash 必须为有限正数。")
    local_timezone = _local_timezone(data.timezone)
    if table is None:
        table = _read_universe(data.universe)
    rows = _snapshot_rows(table, local_timezone)

    cash_parts = [initial_cash]
    previous_holdings: set[str] = set()
    daily: dict[date, _DailyEquity] = {}
    for _, snapshot_rows in groupby(rows, key=attrgetter("timestamp")):
        snapshot = tuple(snapshot_rows)
        current_assets = {row.asset for row in snapshot}
        missing = previous_holdings - current_assets
        if missing:
            missing_names = "、".join(sorted(missing))
            raise ValueError(
                f"快照缺少此前仍持有的标的：{missing_names}。"
                "每个时点需提供完整持仓；清仓时需保留 quantity=0 的记录。"
            )

        largest_amount = initial_cash
        positions: list[float] = []
        for row in snapshot:
            if (
                row.asset not in previous_holdings
                and row.buy_amount == 0
                and (row.quantity > 0 or row.sell_amount > 0)
            ):
                raise ValueError(
                    f"标的 {row.asset} 此前没有持仓，本时点却有持仓或卖出金额。"
                    "请提供完整买入金额 buy_amount；账户从全现金开始，暂不支持初始持仓。"
                )
            for amount in (row.sell_amount, -row.buy_amount, -row.fees):
                largest_amount = max(largest_amount, abs(amount))
                _add_cash_amount(cash_parts, amount)
            position_value = row.quantity * row.price if row.price is not None else 0.0
            if not math.isfinite(position_value):
                raise ValueError(f"标的 {row.asset} 的持仓价值超出有限数值范围。")
            positions.append(position_value)

        cash = _finite_sum(cash_parts)
        # 只容忍输入浮点表示产生的几个 ULP；保留原值，不把负现金截成零补钱。
        tolerance = 4 * math.ulp(largest_amount)
        if cash < -tolerance:
            raise ValueError(
                f"账户现金为负数（{cash:g}）；当前仅支持现金多头账户，不支持借款。"
                "请检查 initial_cash、买卖金额和费用是否正确。"
            )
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
    if isinstance(universe, (str, Path)):
        if Path(universe).suffix.casefold() == ".csv":
            return _read_csv_universe(str(universe))
        return pq.read_table(str(universe))
    raise TypeError("universe 接受 Parquet/CSV 文件路径或 pyarrow.Table。")


def _read_csv_universe(path: str) -> pa.Table:
    """按字段约定读 CSV，保留标的代码、空值及时间精度。"""
    column_types: dict[str, pa.DataType] = {"asset": pa.string()}
    for name in ("quantity", "price", "buy_amount", "sell_amount", "fees"):
        column_types[name] = pa.float64()
    try:
        table = pcsv.read_csv(
            path,
            convert_options=pcsv.ConvertOptions(
                column_types=column_types,
                null_values=[""],
                strings_can_be_null=True,
            ),
        )
    except pa.ArrowInvalid as exc:
        raise ValueError(f"CSV 读取失败，请核对字段类型和每行格式：{exc}") from exc

    if len(table.column_names) != len(set(table.column_names)):
        raise ValueError("CSV 字段名必须唯一，请核对重名列。")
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
    if not pa.types.is_timestamp(timestamp_type):
        raise ValueError(
            "CSV 的 timestamp 须填写格式一致的 ISO 8601 时间，例如 "
            "2026-12-01T15:00:00+08:00；整列统一带时区或统一省略时区。"
        )
    return table


def _local_timezone(name: str) -> ZoneInfo:
    """使用明确的 IANA 时区，拒绝拼写错误或缺失的时区。"""
    if not isinstance(name, str) or not name:
        raise ValueError("timezone 必须是有效的时区名称，例如 Asia/Shanghai。")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            f"无法识别时区 {name!r}，请使用 Asia/Shanghai 等 IANA 名称。"
        ) from exc


def _snapshot_rows(table: pa.Table, local_timezone: ZoneInfo) -> list[_SnapshotRow]:
    """校验各列，保留真实时间精度并按时点、标的排序。"""
    if len(table.column_names) != len(set(table.column_names)):
        raise ValueError("宇宙表不能包含重名列。")
    missing = [name for name in _REQUIRED_COLUMNS if name not in table.column_names]
    if missing:
        raise ValueError(f"宇宙表缺少必需列：{'、'.join(missing)}。")
    if table.num_rows == 0:
        raise ValueError("宇宙表不能为空；纯现金日期也需提供零持仓的快照记录。")
    timestamp_type = table.schema.field("timestamp").type
    if not pa.types.is_timestamp(timestamp_type):
        raise ValueError("timestamp 必须为 Arrow timestamp 类型，不能使用日期字符串。")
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
        if not isinstance(raw_timestamp, int):
            raise ValueError(f"timestamp 第 {row_number} 行不能为空。")
        timestamp, day = _timestamp_key(
            raw_timestamp,
            timestamp_type.unit,
            bool(timestamp_type.tz),
            local_timezone,
            row_number,
        )
        asset = record["asset"]
        if not isinstance(asset, str) or not asset.strip():
            raise ValueError(f"asset 第 {row_number} 行必须是非空字符串。")
        key = (timestamp, asset)
        if key in seen:
            raise ValueError(
                f"存在重复的 timestamp、asset 组合：第 {row_number} 行 {asset}。"
            )
        seen.add(key)
        quantity = _number(record["quantity"], f"quantity 第 {row_number} 行")
        price = (
            None
            if quantity == 0 and record["price"] is None
            else _number(record["price"], f"price 第 {row_number} 行")
        )
        result.append(
            _SnapshotRow(
                timestamp=timestamp,
                day=day,
                asset=asset,
                quantity=quantity,
                price=price,
                buy_amount=_number(
                    record["buy_amount"], f"buy_amount 第 {row_number} 行"
                ),
                sell_amount=_number(
                    record["sell_amount"], f"sell_amount 第 {row_number} 行"
                ),
                fees=_number(record.get("fees", 0.0), f"fees 第 {row_number} 行"),
            )
        )
    result.sort(key=attrgetter("timestamp", "asset"))
    return result


def _number(value: object, name: str) -> float:
    """仅接受有限非负数，不把字符串、布尔值或空值当成金额。"""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{name} 必须为有限非负数字。")
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} 必须为有限非负数字。") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} 必须为有限非负数字。")
    return number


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
    try:
        instant = _UTC_EPOCH + timedelta(
            seconds=seconds, microseconds=remainder // 1_000
        )
        if has_timezone:
            return nanoseconds, instant.astimezone(local_timezone).date()
        wall_time = instant.replace(tzinfo=None)
        first = wall_time.replace(tzinfo=local_timezone, fold=0)
        second = wall_time.replace(tzinfo=local_timezone, fold=1)
        if first.utcoffset() != second.utcoffset():
            raise ValueError(
                f"timestamp 第 {row_number} 行处于夏令时切换区间，"
                "请提供已明确时区的时间，避免歧义。"
            )
        utc_delta = first.astimezone(timezone.utc) - _UTC_EPOCH
        key = (
            (utc_delta.days * 86_400 + utc_delta.seconds) * _NANOSECONDS_PER_SECOND
            + utc_delta.microseconds * 1_000
            + remainder % 1_000
        )
        return key, first.date()
    except OverflowError as exc:
        raise ValueError(f"timestamp 第 {row_number} 行超出支持的时间范围。") from exc


def _add_cash_amount(partials: list[float], amount: float) -> None:
    """保留求和残差，使累计现金不用反复舍入，也无需每次遍历全部历史。"""
    if amount == 0:
        return
    kept: list[float] = []
    for partial in partials:
        if abs(amount) < abs(partial):
            amount, partial = partial, amount
        high = amount + partial
        if not math.isfinite(high):
            raise ValueError("账户金额超出有限数值范围。")
        low = partial - (high - amount)
        if low:
            kept.append(low)
        amount = high
    partials[:] = [*kept, amount]


def _finite_sum(values: list[float]) -> float:
    """对金额稳定求和，拒绝溢出为无穷大的账户结果。"""
    try:
        result = math.fsum(values)
    except OverflowError as exc:
        raise ValueError("账户金额超出有限数值范围。") from exc
    if not math.isfinite(result):
        raise ValueError("账户金额超出有限数值范围。")
    return result
