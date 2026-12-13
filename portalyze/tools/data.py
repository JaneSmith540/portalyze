"""账户各功能入口共用的输入和统计区间。"""

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import pyarrow as pa

from .._errors.metrics import (
    _finite_result,
    _require_equity_observations,
    _require_nonzero_previous_equity,
)
from .._errors.parameters import _require_initial_cash


@dataclass(frozen=True)
class _AnalysisData:
    """同一个 Portfolio 的功能入口共用这份输入。"""

    universe: str | Path | pa.Table
    initial_cash: float
    timezone: str = "Asia/Shanghai"


@dataclass(frozen=True)
class _MetricPeriod:
    """同一统计区间的每日总资产，以及区间开始前的基线。"""

    equity: tuple[float, ...]
    baseline: float

    @cached_property
    def daily_returns(self) -> tuple[float, ...]:
        """按需计算相邻日末资产的收益率，第一天与区间基线比较。"""
        _require_initial_cash(self.baseline)
        _require_equity_observations(self.equity)
        result = []
        previous = self.baseline
        for value in self.equity:
            _require_nonzero_previous_equity(previous)
            result.append(_finite_result(value / previous - 1, "收益率"))
            previous = value
        return tuple(result)


def _describe_universe(universe: object) -> str:
    """只描述输入类型，不读取文件或推断数据内容。"""
    return f"宇宙表输入类型：{type(universe).__name__}（未读取）"
