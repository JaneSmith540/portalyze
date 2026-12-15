"""因子研究入口，按因子分档，再按需评价各档表现。"""

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, cast, overload

import pyarrow as pa

from ._errors.parameters import _require_factor_grouping, _resolve_snapshot_timezone
from ._errors.research import _require_research_schedule
from .catalog import _render_catalog
from .tools.account import _read_universe, _timestamp_key
from .tools.data import _AnalysisData
from .tools.factor_returns import FactorPerformance, _performance
from .tools.research import _group_by_factor, _snapshot_indices


def _daily_rows(table: pa.Table, timezone: str) -> dict[date, list[int]]:
    """按分析时区保留每个观测日的最后一份完整截面。"""
    zone = _resolve_snapshot_timezone(timezone)
    snapshots = _snapshot_indices(table)
    dtype = cast(pa.TimestampType, table["timestamp"].type)
    daily: dict[date, list[int]] = {}
    for value in sorted(snapshots):
        rows = snapshots[value]
        _, day = _timestamp_key(value, dtype.unit, bool(dtype.tz), zone, rows[0] + 1)
        daily[day] = rows
    return daily


@dataclass(frozen=True)
class FactorGroups:
    """分组明细、逐日分组状态及计算后续收益所需的原始数据。"""

    members: pa.Table
    schedule: pa.Table
    _table: pa.Table = field(repr=False)
    _daily: dict[date, list[int]] = field(repr=False)
    _portfolios: dict[date, list[list[int]]] = field(repr=False)

    def performance(
        self,
        *,
        daily_return: str | None = None,
        price: str | None = None,
        forward_return: str | None = None,
        delisted: str | None = None,
    ) -> FactorPerformance:
        """选择一列计算收益，返回 daily 日表和 periods 完整持有期表。

        daily_return 是截至当日的简单总收益率，price 是可比的复权价格。
        使用 daily_return 时可用布尔列 delisted 标记已结算退市回报的日期。
        forward_return 是分组日记录的下一完整持有期收益率，仅生成期间表。
        收益率用小数表示。持有期数据缺失时按日期和标的报错。
        """
        _require_research_schedule(self.schedule)
        return _performance(
            self._table,
            self._daily,
            self._portfolios,
            daily_return=daily_return,
            price=price,
            forward_return=forward_return,
            delisted=delisted,
        )


class _Research:
    """通过 p.research 从宇宙表构建研究组合。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def list(self, topic: str | None = None) -> None:
        """查看因子研究目录，或用 list("group_by_factor") 查询分组参数。"""
        print(_render_catalog(topic, scope="research"))

    @overload
    def group_by_factor(
        self,
        *,
        factor: str,
        groups: int,
        frequency: str,
        details: Literal[False] = False,
    ) -> pa.Table: ...

    @overload
    def group_by_factor(
        self, *, factor: str, groups: int, frequency: str, details: Literal[True]
    ) -> FactorGroups: ...

    def group_by_factor(
        self, *, factor: str, groups: int, frequency: str, details: bool = False
    ) -> pa.Table | FactorGroups:
        """按当期有效评分从低到高分档，档内等权，忽略账户持仓数量。

        Nd 每 N 个观测日分组，Nm 从首个观测月开始每 N 个自然月分组，
        signal 只取日末有有效评分的日期。同分按标的代码升序。
        默认返回 timestamp、asset、factor_value、group、weight 五列。
        details=True 同时提供分组日历和 performance() 持有期计算。
        """
        interval, unit = _require_factor_grouping(factor, groups, frequency, details)
        table = _read_universe(self._data.universe)
        daily = _daily_rows(table, self._data.timezone)
        result = _group_by_factor(table, daily, factor, groups, interval, unit)
        if not details:
            return result.members
        return FactorGroups(
            result.members, result.schedule, table, daily, result.portfolios
        )
