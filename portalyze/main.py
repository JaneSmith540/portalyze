"""统一入口：创建一个对象，访问目录、计算、绘图和报告。"""

from .calculate import _Calculate
from .catalog import _render_catalog
from .plot import _Plot
from .report import _Report
from .tools.data import _AnalysisData


class Portfolio:
    """架构 demo；目前只保存输入，不读取文件或计算真实绩效。"""

    def __init__(self, universe: object, initial_cash: float) -> None:
        self._data = _AnalysisData(universe=universe, initial_cash=initial_cash)
        self.calculate = _Calculate(self._data)
        self.plot = _Plot(self.calculate)
        self.report = _Report(self.calculate, self.plot)

    @property
    def universe(self) -> object:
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
