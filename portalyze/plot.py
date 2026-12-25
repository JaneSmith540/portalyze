"""提供因子分组净值图及账户报告演示。"""

from pathlib import Path

from ._errors.plot import _require_performance
from .catalog import _render_catalog
from .tools.account import _AccountHistory
from .tools.factor_returns import FactorPerformance
from .tools.formatting import _format_demo_equity
from .tools.group_nav import _write_group_nav
from .tools.metrics import _FullPeriodCache, _metric_summary
from .tools.report import _write_html_report
from .tools.time import _demo_display_period


class _Plot:
    """由 Portfolio 自动创建的内部绘图入口。"""

    def __init__(self, history: _AccountHistory, periods: _FullPeriodCache) -> None:
        self._history = history
        self._periods = periods

    def list(self, topic: str | None = None) -> None:
        """查看绘图与报告目录，或查询单项用法。"""
        print(_render_catalog(topic, scope="plot"))

    def group_nav(
        self, result: FactorPerformance, path: str | Path = "group_nav.html"
    ) -> Path:
        """将 groups.performance() 算出的各档净值写入离线交互图，返回路径。

        使用日净值，只有持有期收益时连接起点与各期末净值。无需账户持仓。
        默认在当前工作目录创建或覆盖 group_nav.html，可用 path 另选文件。
        """
        _require_performance(result, FactorPerformance)
        return _write_group_nav(result.daily, result.periods, path)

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
