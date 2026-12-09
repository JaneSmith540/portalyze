"""绘图模块 demo：展示如何复用计算入口。"""

from .calculate import _Calculate
from .tools.time import _demo_display_period


class _Plot:
    """由 Portfolio 自动创建的内部绘图入口。"""

    def __init__(self, calculate: _Calculate) -> None:
        self._calculate = calculate

    def equity(self) -> str:
        """返回净值图占位说明；当前不会生成真实图表。"""
        summary = str(self._calculate.summary())
        period = _demo_display_period()
        return f"[DEMO] 净值图入口；演示展示周期：{period}。尚未绘图。\n{summary}"
