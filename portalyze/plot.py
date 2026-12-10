"""低代码绘图入口：从标的字段生成图表规格，再选择输出格式。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from .tools.analysis import _AnalysisContext
from .tools.report import _write_html
from .tools.series import _daily_series, _rolling_mean


class _Plot:
    """由 Portfolio 创建；与 calculate 平级，共用分析上下文。"""

    def __init__(self, analysis: _AnalysisContext) -> None:
        self._analysis = analysis

    def series(self, asset: str, field: str) -> _SeriesExpression:
        """选择一个标的的数值字段，按本地日期取每天最后一条记录。

        空值、包含空值的日期及未出现在输入中的日期均予以保留。
        """
        dates, values = _daily_series(
            self._analysis.table,
            asset,
            field,
            self._analysis.data.timezone,
        )
        return _SeriesExpression(asset, field, dates, values)


@dataclass(frozen=True)
class _SeriesExpression:
    """一个已经按日期对齐的标的数值序列。"""

    asset: str
    field: str
    dates: tuple[date, ...]
    values: tuple[float | None, ...]

    def rolling_mean(self, window: int = 5) -> _PlotSpec:
        """生成简单移动平均折线；不完整窗口或含空值的窗口保留为空。"""
        values = _rolling_mean(self.values, window)
        return _PlotSpec(
            title=f"{self.asset} {self.field} MA{window}",
            dates=self.dates,
            values=values,
            value_label=f"{self.field} 移动平均",
        )


@dataclass(frozen=True)
class _PlotSpec:
    """图表内容与样式信息；输出由底层 report 工具负责。"""

    title: str
    dates: tuple[date, ...]
    values: tuple[float | None, ...]
    value_label: str

    def report(self, output: Literal["html"], *, path: str | Path) -> Path:
        """把当前图表写成自包含 HTML 文件，并返回文件路径。"""
        if output != "html":
            raise ValueError("当前只支持 html 输出。")
        return _write_html(
            path,
            title=self.title,
            dates=self.dates,
            values=self.values,
            value_label=self.value_label,
        )
