"""统一入口：创建一个对象，访问目录、计算、绘图和报告。"""

from __future__ import annotations

from copy import copy
from dataclasses import replace

from .calculate import _Calculate
from .catalog import _render_catalog
from .plot import _Plot
from .report import _Report
from .tools.data import _AnalysisData, _validate_initial_cash
from .tools.grouping import _equal_weight_groups


class Portfolio:
    """组合分析入口：支持按因子分组和初始等权分配。"""

    def __init__(self, universe: object, initial_cash: float | None = None) -> None:
        self._initialize(_AnalysisData(universe, _validate_initial_cash(initial_cash)))

    def _initialize(self, data: _AnalysisData) -> None:
        self._data = data
        self.calculate = _Calculate(self._data)
        self.plot = _Plot(self.calculate)
        self.report = _Report(self.calculate, self.plot)

    @property
    def universe(self) -> object:
        """查看创建对象时传入的宇宙表或路径。"""
        return self._data.universe

    @property
    def initial_cash(self) -> float | None:
        """None 表示归一化账户，分析时的初始总量为 1。"""
        return self._data.initial_cash

    def group_by_factor(
        self,
        factor: str,
        groups: int = 10,
        weighting: str = "equal",
        *,
        date_col: str = "date",
        asset_col: str = "asset",
    ) -> Portfolio:
        """按各形成时点的因子升序分组，返回独立的等权分析视图。

        组号从 1 开始，最高组具有最高因子值。并列因子按标的代码排序，
        数量不能整除时较低组先多分一个标的。各组初始资金均分、组内均分。
        这里只计算初始分配，不推断调仓、持有期或收益路径。
        """
        result = _equal_weight_groups(
            self._data,
            factor=factor,
            groups=groups,
            weighting=weighting,
            date_col=date_col,
            asset_col=asset_col,
        )
        view = copy(self)
        view._initialize(replace(self._data, grouping=result))
        return view

    def list(self, topic: str | None = None) -> None:
        """打印功能总览，或按分类、完整名称、中文关键词查找用法。

        后续扩展：模块及子模块也需提供自己的 list()，例如 p.plot.list()，
        并可继续逐层查看更细的功能目录。各层只展示当前范围内的功能与
        调用示例，共用同一份目录定义。
        """
        print(_render_catalog(topic, is_grouped=self._data.grouping is not None))
