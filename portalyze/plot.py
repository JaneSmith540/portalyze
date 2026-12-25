"""绘制资产走势、研究结果和自定义特征，提供账户报告演示。"""

from pathlib import Path

import pandas as pd

from ._errors.features import _require_feature_table
from ._errors.plot import _require_performance
from ._errors.series_chart import _require_trend_request
from ._errors.universe import _require_universe_columns
from .catalog import _render_catalog
from .tools.account import _AccountHistory, _read_universe
from .tools.dataframe import _to_dataframe
from .tools.factor_returns import FactorPerformance
from .tools.features import _calculate_feature
from .tools.formatting import _format_demo_equity
from .tools.group_nav import _nav_data
from .tools.line_chart import _write_chart
from .tools.metrics import _FullPeriodCache, _metric_summary
from .tools.report import _write_html_report
from .tools.series_chart import _series_data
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
        return _write_chart(_nav_data(result.daily, result.periods), path)

    def trend(
        self,
        asset: str,
        *,
        column: str | None = None,
        path: str | Path | None = None,
    ) -> Path:
        """画账户总资产或单个标的的走势，写入或覆盖离线 HTML 并返回路径。

        asset="account" 画每日末现金加持仓市值，需初始现金和持仓快照，默认写入 account.html。
        传标的代码时默认画原始 price，可用 column 改选数值列，缺失处断开。
        单标的无需持仓或初始现金，默认写入 asset.html。
        """
        _require_trend_request(asset, column)
        if asset == "account":
            return _write_chart(
                {
                    "kind": "account",
                    "title": "账户总资产",
                    "seriesNames": ["账户总资产"],
                    "dates": [day.date.isoformat() for day in self._history.daily],
                    "series": [self._history.equity],
                },
                "account.html" if path is None else path,
            )

        if column is None:
            column = "price"
        table = _read_universe(self._history.data.universe)
        _require_feature_table(table)
        _require_universe_columns(table.column_names, column)
        frame = _to_dataframe(table.select(["timestamp", "asset", column]))
        values = _calculate_feature(frame, asset, lambda rows: rows[column])
        return _write_chart(
            _series_data(values, asset=asset), "asset.html" if path is None else path
        )

    def feature(self, result: pd.Series, path: str | Path = "feature.html") -> Path:
        """绘制 p.feature() 返回的数值序列，写入或覆盖离线 HTML 并返回路径。

        保留观测时刻与缺失值。传入多标的结果时，每个标的一条线。
        直接使用 result，无需重新读取宇宙表或计算特征。
        """
        return _write_chart(_series_data(result), path)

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
