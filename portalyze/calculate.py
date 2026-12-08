"""计算模块 demo：演示功能入口与共用工具之间的连接。"""

from .tools.data import _AnalysisData, _describe_universe
from .tools.formatting import _format_cash


class _Calculate:
    """由 Portfolio 自动创建的内部计算入口。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def summary(self) -> str:
        """返回演示文本；这里尚未计算收益、盈亏或风险指标。"""
        cash = _format_cash(self._data.initial_cash)
        source = _describe_universe(self._data.universe)
        return f"[DEMO] 指标汇总入口；初始现金：{cash}；{source}。尚未执行绩效计算。"
