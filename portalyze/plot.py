"""提供净值图说明和 HTML 报告演示。"""

from pathlib import Path

from .tools.account import _AccountHistory
from .tools.formatting import _format_demo_equity
from .tools.metrics import _FullPeriodCache, _metric_summary
from .tools.report import _write_html_report
from .tools.time import _Frequency


class _Plot:
    """由 Portfolio 自动创建的内部绘图入口。"""

    def __init__(self, history: _AccountHistory, periods: _FullPeriodCache) -> None:
        self._history = history
        self._periods = periods

    def _summary_and_chart(self, frequency: str) -> tuple[str, str]:
        schedule = _Frequency(frequency)
        period = self._periods.get(self._history.equity)
        ends = schedule.end_indices(self._history.dates)
        summary = str(_metric_summary(period))
        return summary, _format_demo_equity(summary, frequency, len(ends))

    def equity(self, *, frequency: str = "1d") -> str:
        """演示净值图的展示频率和点数，指标仍按日计算。"""
        _, chart = self._summary_and_chart(frequency)
        return chart

    def report(self, path: str | Path, *, frequency: str = "1d") -> Path:
        """创建或覆盖演示 HTML 报告，frequency 控制图表展示周期。"""
        summary, chart = self._summary_and_chart(frequency)
        return _write_html_report(path, summary, chart)
