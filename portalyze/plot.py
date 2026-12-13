"""用共用账户数据生成净值图的演示说明。"""

from .tools.account import _AccountHistory
from .tools.formatting import _format_demo_equity
from .tools.metrics import _metric_summary
from .tools.time import _demo_display_period


class _Plot:
    """由 Portfolio 自动创建的内部绘图入口。"""

    def __init__(self, history: _AccountHistory) -> None:
        self._history = history

    def equity(self) -> str:
        """返回净值图占位说明；当前不会生成真实图表。"""
        summary = _metric_summary(self._history.full_period)
        return _format_demo_equity(str(summary), _demo_display_period())
