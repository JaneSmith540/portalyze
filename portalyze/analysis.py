"""读取宇宙表中的完整多头买卖记录，汇总已实现盈亏。"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from math import fsum, isfinite
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

_REQUIRED_COLUMNS = (
    "period_start",
    "period_end",
    "asset",
    "buy_price",
    "sell_price",
    "quantity",
)


@dataclass(frozen=True)
class TradeResult:
    """一条已匹配买卖记录及其未扣费用的已实现盈亏。"""

    period_start: datetime
    period_end: datetime
    asset: str
    buy_price: float
    sell_price: float
    quantity: float
    pnl: float


@dataclass(frozen=True)
class AnalysisResult:
    """同币种、无外部资金变化假设下的已平仓记录汇总。"""

    initial_capital: float
    trade_count: int
    total_pnl: float
    ending_capital: float
    total_return: float
    trades: tuple[TradeResult, ...]


def analyze_parquet(path: str | Path, *, initial_capital: float) -> AnalysisResult:
    """直接读取本地 Parquet 文件并分析已匹配、已平仓的多头买卖。

    每行必须提供 period_start、period_end、asset、buy_price、sell_price、
    quantity。时间须带时区且先买后卖，价格和数量须为有限正数。

    所有价格及初始资金应使用同一币种。total_return 是 total_pnl 除以
    initial_capital 的简单累计收益率，不是年化收益。这里不重演成交、
    资金或保证金约束，也不计算费用、外部资金变化、日度净值或回撤。

    文件不存在时抛出 FileNotFoundError；数据不符合上述约定时抛出
    ValueError。额外列不参与计算，记录顺序保留，不会自动去重。
    """
    capital = _positive_number(initial_capital, "initial_capital")
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"Parquet 文件不存在：{source}")
    if not source.is_file():
        raise ValueError(f"path 必须指向一个 Parquet 文件：{source}")

    try:
        table = pq.read_table(source)
    except pa.ArrowInvalid as error:
        raise ValueError(f"无法读取有效的 Parquet 文件：{source}") from error
    _validate_schema(table)

    records: list[dict[str, object]] = table.select(list(_REQUIRED_COLUMNS)).to_pylist()
    trades = tuple(
        _analyze_record(record, row_number)
        for row_number, record in enumerate(records, start=1)
    )
    try:
        total_pnl = fsum(trade.pnl for trade in trades)
    except OverflowError as error:
        raise ValueError("total_pnl 超出可表示的有限数值范围") from error

    total_pnl = _finite_result(total_pnl, "total_pnl")
    ending_capital = _finite_result(capital + total_pnl, "ending_capital")
    total_return = _finite_result(total_pnl / capital, "total_return")
    return AnalysisResult(
        initial_capital=capital,
        trade_count=len(trades),
        total_pnl=total_pnl,
        ending_capital=ending_capital,
        total_return=total_return,
        trades=trades,
    )


def _validate_schema(table: pa.Table) -> None:
    missing = [name for name in _REQUIRED_COLUMNS if name not in table.column_names]
    if missing:
        raise ValueError(f"宇宙表缺少必需列：{', '.join(missing)}")
    repeated = [
        name for name in _REQUIRED_COLUMNS if table.column_names.count(name) > 1
    ]
    if repeated:
        raise ValueError(f"宇宙表包含重名的必需列：{', '.join(repeated)}")

    for name in ("period_start", "period_end"):
        data_type = table.schema.field(name).type
        if not isinstance(data_type, pa.TimestampType) or data_type.tz is None:
            raise ValueError(f"{name} 必须是带时区的 timestamp 列")
    asset_type = table.schema.field("asset").type
    if isinstance(asset_type, pa.DictionaryType):
        asset_type = asset_type.value_type
    if not (pa.types.is_string(asset_type) or pa.types.is_large_string(asset_type)):
        raise ValueError("asset 必须是字符串列")
    for name in ("buy_price", "sell_price", "quantity"):
        data_type = table.schema.field(name).type
        if not (
            pa.types.is_integer(data_type)
            or pa.types.is_floating(data_type)
            or pa.types.is_decimal(data_type)
        ):
            raise ValueError(f"{name} 必须是数值列")


def _analyze_record(record: Mapping[str, object], row_number: int) -> TradeResult:
    prefix = f"第 {row_number} 行的"
    start = _aware_datetime(record["period_start"], f"{prefix} period_start")
    end = _aware_datetime(record["period_end"], f"{prefix} period_end")
    # 夏令时回拨时，本地钟面时间可能倒退；按 UTC 比较实际时间先后。
    if start.astimezone(timezone.utc) >= end.astimezone(timezone.utc):
        raise ValueError(f"{prefix} period_end 必须晚于 period_start")

    asset = record["asset"]
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError(f"{prefix} asset 必须是非空字符串")
    buy_price = _positive_number(record["buy_price"], f"{prefix} buy_price")
    sell_price = _positive_number(record["sell_price"], f"{prefix} sell_price")
    quantity = _positive_number(record["quantity"], f"{prefix} quantity")
    pnl = _finite_result((sell_price - buy_price) * quantity, f"{prefix} pnl")
    return TradeResult(start, end, asset, buy_price, sell_price, quantity, pnl)


def _positive_number(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{field_name} 必须是有限正数")
    try:
        number = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"{field_name} 必须是有限正数") from error
    if not isfinite(number) or number <= 0:
        raise ValueError(f"{field_name} 必须是有限正数")
    return number


def _aware_datetime(value: object, field_name: str) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError(f"{field_name} 必须是非空且带时区的时间")
    return value


def _finite_result(value: float, field_name: str) -> float:
    if not isfinite(value):
        raise ValueError(f"{field_name} 超出可表示的有限数值范围")
    return value
