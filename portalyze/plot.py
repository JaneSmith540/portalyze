"""提供净值图说明和 HTML 报告演示。"""

from pathlib import Path

from .catalog import _render_catalog
from .tools.account import _AccountHistory
from .tools.formatting import _format_demo_equity
from .tools.metrics import _FullPeriodCache, _metric_summary
from .tools.report import _write_html_report
from .tools.time import _demo_display_period


class _Plot:
    """由 Portfolio 自动创建的内部绘图入口。"""

    def __init__(self, history: _AccountHistory, periods: _FullPeriodCache) -> None:
        self._history = history
        self._periods = periods

    def list(self, topic: str | None = None) -> None:
        """查看绘图与报告演示，或查询单项用法。"""
        print(_render_catalog(topic, scope="plot"))

    def _summary_and_chart(self) -> tuple[str, str]:
        period = self._periods.get(self._history.equity)
        summary = str(_metric_summary(period))
        return summary, _format_demo_equity(summary, _demo_display_period())

    def equity(self) -> str:
        """返回净值图占位说明；当前不会生成真实图表。"""
        _, chart = self._summary_and_chart()
        return chart

    def report(self, path: str | Path) -> Path:
        """在指定路径创建或覆盖演示 HTML 报告，返回文件路径。"""
        summary, chart = self._summary_and_chart()
        return _write_html_report(path, summary, chart)
