"""从账户、行情或已计算的结果绘图。"""

from pathlib import Path

import pandas as pd

from ._errors.features import _require_feature_table
from ._errors.plot import (
    _require_plot_asset,
    _require_plot_data,
    _require_regression_observations,
)
from ._errors.universe import _require_universe_columns
from .catalog import _render_catalog
from .tools.account import _AccountHistory, _read_universe
from .tools.dataframe import _to_dataframe
from .tools.factor_returns import FactorPerformance
from .tools.features import _calculate_feature
from .tools.figure import Figure, _present
from .tools.formatting import _format_demo_equity
from .tools.group_nav import _nav_data
from .tools.line_chart import _chart_html
from .tools.metrics import _FullPeriodCache, _metric_summary
from .tools.regression import FactorRegression
from .tools.report import _write_html_report
from .tools.series_chart import _series_data
from .tools.time import _demo_display_period


def _regression_data(fit: FactorRegression) -> dict[str, object]:
    """每个点保留原时间，横坐标按因子收益取值，拟合线直接使用已估计的系数。"""
    rows = _require_regression_observations(fit._observations)
    asset, factor = rows.columns
    x = rows[factor]
    # 与 summary() 共用原始估计值，即使调用者后来修改了 beta 字典。
    _, beta, _ = fit._estimates[1]
    return {
        "kind": "regression",
        "title": f"{asset} × {factor}",
        "xLabel": factor,
        "yLabel": asset,
        "dates": [stamp.isoformat() for stamp in pd.DatetimeIndex(rows.index)],
        "xValues": x.tolist(),
        "seriesNames": ["同期观测", "拟合线"],
        "series": [rows[asset].tolist(), (fit.alpha + beta * x).tolist()],
        "alpha": fit.alpha,
        "beta": beta,
        "rSquared": fit.r_squared,
    }


class _Plot:
    """由 Portfolio 自动创建的内部绘图入口。"""

    def __init__(self, history: _AccountHistory, periods: _FullPeriodCache) -> None:
        self._history = history
        self._periods = periods

    def list(self, topic: str | None = None) -> None:
        """查看绘图与报告目录，或查询单项用法。"""
        print(_render_catalog(topic, scope="plot"))

    def __call__(
        self,
        data: pd.Series
        | pd.DataFrame
        | FactorPerformance
        | FactorRegression
        | None = None,
        *,
        asset: str | None = None,
        column: str | None = None,
        path: str | Path | None = None,
    ) -> Figure:
        """画已有结果，或用 asset 选择单个标的和账户总资产。

        p.plot(result) 直接使用特征、单列时间序列或分组业绩。
        p.plot(fit) 用单因子回归的有效观测画散点和拟合线。
        p.plot(asset="account") 画日末总资产，指定标的代码时默认画 price。
        默认用浏览器预览。指定 path 时只保存 HTML，同名文件会覆盖。
        """
        if data is None:
            payload = self._asset_data(_require_plot_asset(asset, column), column)
        else:
            _require_plot_data(data, asset, column, FactorPerformance, FactorRegression)
            if isinstance(data, FactorPerformance):
                payload = _nav_data(data.daily, data.periods)
            elif isinstance(data, FactorRegression):
                payload = _regression_data(data)
            else:
                payload = _series_data(data)
        return _present(_chart_html(payload), path)

    def _asset_data(self, asset: str, column: str | None) -> dict[str, object]:
        if asset == "account":
            return {
                "kind": "account",
                "title": "账户总资产",
                "seriesNames": ["账户总资产"],
                "dates": [day.date.isoformat() for day in self._history.daily],
                "series": [self._history.equity],
            }

        field = column or "price"
        table = _read_universe(
            self._history.data, columns=("timestamp", "asset", field)
        )
        _require_feature_table(table)
        _require_universe_columns(table.column_names, field)
        frame = _to_dataframe(table)
        values = _calculate_feature(frame, asset, lambda rows: rows[field])
        return _series_data(values, asset=asset)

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
