"""统一入口：创建一个对象，访问目录、计算、绘图和报告。"""

import math
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pyarrow as pa

from .calculate import _Calculate
from .catalog import _render_catalog
from .plot import _Plot
from .report import _Report
from .tools.analysis import _AnalysisContext
from .tools.data import _AnalysisData


class Portfolio:
    """保存共享输入，并提供并列的计算与绘图入口。"""

    def __init__(
        self,
        universe: str | Path | pa.Table,
        initial_cash: float,
        *,
        timezone: str = "Asia/Shanghai",
    ) -> None:
        if (
            isinstance(initial_cash, bool)
            or not math.isfinite(initial_cash)
            or initial_cash <= 0
        ):
            raise ValueError("initial_cash 必须是有限正数。")
        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError(f"无法识别时区：{timezone}。") from error
        self._data = _AnalysisData(
            universe=universe, initial_cash=float(initial_cash), timezone=timezone
        )
        self._analysis = _AnalysisContext(self._data)
        self.calculate = _Calculate(self._analysis)
        self.plot = _Plot(self._analysis)
        self.report = _Report(self.calculate, self.plot)

    @property
    def universe(self) -> str | Path | pa.Table:
        """查看创建对象时传入的宇宙表或路径。"""
        return self._data.universe

    @property
    def initial_cash(self) -> float:
        """查看创建对象时传入的初始现金。"""
        return self._data.initial_cash

    def list(self, topic: str | None = None) -> None:
        """打印功能总览，或按分类、完整名称、中文关键词查找用法。

        后续扩展：模块及子模块也需提供自己的 list()，例如 p.plot.list()，
        并可继续逐层查看更细的功能目录。各层只展示当前范围内的功能与
        调用示例，共用同一份目录定义。
        """
        print(_render_catalog(topic))
