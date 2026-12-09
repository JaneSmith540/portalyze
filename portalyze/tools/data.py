"""保存分析上下文，读取等权分组所需的宇宙表。"""

from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Protocol, runtime_checkable

import pyarrow as pa
import pyarrow.parquet as pq


@dataclass(frozen=True)
class _GroupedData:
    """一次分组的规则、逐标的分配和分组汇总。"""

    factor: str
    groups: int
    weights: pa.Table
    summary: pa.Table


@dataclass(frozen=True)
class _AnalysisData:
    """同一个 Portfolio 的功能入口共用这份输入。"""

    universe: object
    initial_cash: float | None = None
    grouping: _GroupedData | None = None

    @property
    def initial_value(self) -> float:
        """未指定现金时，总账户归一化为 1。"""
        return 1.0 if self.initial_cash is None else self.initial_cash

    @property
    def mode(self) -> str:
        """区分归一化份额与金额，避免混淆 allocation 的单位。"""
        return "normalized" if self.initial_cash is None else "cash"


@runtime_checkable
class _ArrowConvertible(Protocol):
    """兼容能转成 Arrow 的表，例如 Polars DataFrame。"""

    def to_arrow(self) -> pa.Table:
        """返回一张 Arrow 表。"""
        ...


def _read_universe(universe: object) -> pa.Table:
    """只在实际分组时读取；初始化对象不会打开输入文件。"""
    if isinstance(universe, pa.Table):
        return universe
    if isinstance(universe, (str, Path)):
        source = Path(universe)
        if not source.is_file():
            raise FileNotFoundError(f"宇宙表文件不存在：{source}")
        try:
            return pq.read_table(source)
        except pa.ArrowInvalid as error:
            raise ValueError(f"无法读取有效的 Parquet 宇宙表：{source}") from error
    if isinstance(universe, _ArrowConvertible):
        table = universe.to_arrow()
        if isinstance(table, pa.Table):
            return table
    raise TypeError("universe 须为 Parquet 路径、PyArrow Table 或提供 to_arrow() 的表")


def _validate_initial_cash(value: object) -> float | None:
    """None 表示归一化账户；金额须为有限正数。"""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("initial_cash 须为有限正数，或省略以使用归一化账户")
    try:
        cash = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError("initial_cash 须为有限正数") from error
    if not isfinite(cash) or cash <= 0:
        raise ValueError("initial_cash 须为有限正数")
    return cash


def _describe_universe(universe: object) -> str:
    """只描述输入类型，不读取文件或推断数据内容。"""
    return f"宇宙表输入类型：{type(universe).__name__}（未读取）"
