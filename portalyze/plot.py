"""从共享宇宙表中取出可交给 Pandas 和 Matplotlib 的绘图序列。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .tools.analysis import _AnalysisContext
from .tools.series import _to_series

if TYPE_CHECKING:
    import pandas as pd


class _Plot:
    """由 Portfolio 创建；不负责定义指标或绘图库的绘图风格。"""

    def __init__(self, analysis: _AnalysisContext) -> None:
        self._analysis = analysis

    def series(self, asset: str, field: str) -> pd.Series:
        """选择单个标的字段，返回按当地日期排序的 Pandas Series。

        缺失值保留为空值；同一标的同一天有多条记录时取最后一条。
        调用 Series.plot() 需要安装项目的 plot 额外依赖。
        """
        return _to_series(
            self._analysis.table,
            asset,
            field,
            self._analysis.data.timezone,
        )

    def equity(self) -> str:
        """保留原有的净值图演示入口；实际绘图请使用返回的 Series。"""
        return (
            "[DEMO] 净值图入口尚未提供固定图表；"
            "请用 p.plot.series(...) 选取数据，再调用 Pandas/Matplotlib。"
        )
