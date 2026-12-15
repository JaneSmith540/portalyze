"""持仓分析入口。"""

from datetime import date
from typing import Literal, cast

import pyarrow as pa

from ._errors.parameters import _require_factor_grouping, _resolve_snapshot_timezone
from .catalog import _render_catalog
from .tools.account import _read_universe, _timestamp_key
from .tools.data import _AnalysisData
from .tools.holdings import _extract_holdings, _group_by_factor, _HoldingSnapshots


def _grouping_indices(
    snapshots: _HoldingSnapshots, timezone: str, interval: int, unit: Literal["d", "m"]
) -> dict[date, int]:
    """按分析时区选取分组日及其最后一份快照，空仓日也计入观测日。"""
    zone = _resolve_snapshot_timezone(timezone)
    times = snapshots.timestamps
    dtype = times.type
    raw = cast(list[int], times.cast(pa.int64()).to_pylist())
    daily: dict[date, int] = {}
    for i, value in enumerate(raw):
        _, day = _timestamp_key(
            value, dtype.unit, bool(dtype.tz), zone, snapshots.source_rows[i]
        )
        daily[day] = i

    if unit == "m":
        # 从首个观测月起按自然月计数。缺月跳过，后续分组月份不顺延。
        month_ends = {day.year * 12 + day.month: day for day in daily}
        first_month = next(iter(month_ends))
        return {
            day: daily[day]
            for month, day in month_ends.items()
            if (month - first_month + 1) % interval == 0
        }
    return {day: daily[day] for day in list(daily)[interval - 1 :: interval]}


class _Holdings:
    """通过 p.holdings 分析组合中持有的标的。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def _snapshots(self) -> _HoldingSnapshots:
        """按需读取持仓明细，供持仓分析使用。"""
        return _extract_holdings(_read_universe(self._data.universe))

    def list(self, topic: str | None = None) -> None:
        """查看持仓分析目录，或用 list("group_by_factor") 查询分组参数。"""
        print(_render_catalog(topic, scope="holdings"))

    def group_by_factor(self, *, factor: str, groups: int, frequency: str) -> pa.Table:
        """按数值因子从低到高把持仓分为 groups 档，各档独立等权。

        Nd 在第 N、2N… 个观测日分组。Nm 从首个观测月起，在第 N、2N…
        个自然月的最后一个观测日分组。目标月无记录时跳过，后续月份不顺延。
        按分析时区取日末快照，忽略缺失和非有限因子值，同分按标的代码升序。
        有效持仓不足时发出警告并跳过该日。返回 PyArrow 表，包含原始 timestamp、
        asset、factor_value、档位 group（从 D1 开始）和档内权重 weight。
        """
        interval, unit = _require_factor_grouping(factor, groups, frequency)
        snapshots = self._snapshots()
        indices = _grouping_indices(snapshots, self._data.timezone, interval, unit)
        return _group_by_factor(snapshots, indices, factor, groups)
