"""持仓分析入口。"""

from ._errors.parameters import _require_factor_grouping
from .catalog import _render_catalog
from .tools.account import _read_universe
from .tools.data import _AnalysisData
from .tools.holdings import _extract_holdings, _HoldingSnapshots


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

    def group_by_factor(self, *, factor: str, groups: int, frequency: str) -> str:
        """[DEMO] 预览持仓标的的因子分组设置，返回说明文字。

        factor 为因子列名，groups 为档数。frequency 用 Nd 表示每 N 个观测日，
        用 1m 表示每个自然月。演示不读取宇宙表，也不计算分组或收益。
        """
        _require_factor_grouping(factor, groups, frequency)
        return (
            f"[DEMO] 拟按 {factor} 将持仓标的分为 {groups} 档，"
            f"分组频率为 {frequency}（{self._data.timezone}）。"
            "未读取宇宙表，未执行分组。"
        )
