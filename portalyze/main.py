"""通过一个对象访问宇宙表预览、账户计算、持仓分析、绘图和报告。"""

from pathlib import Path

import pyarrow as pa

from ._errors.parameters import _require_initial_cash, _require_timezone
from .calculate import _Calculate
from .catalog import _render_catalog
from .holdings import _Holdings
from .plot import _Plot
from .tools.account import _AccountHistory
from .tools.data import _AnalysisData
from .tools.metrics import _FullPeriodCache
from .view import _View


class Portfolio:
    """预览宇宙表、计算账户绩效和构建研究组合。绘图和报告仍为 demo。"""

    def __init__(
        self,
        universe: str | Path | pa.Table,
        initial_cash: float | None = None,
        *,
        timezone: str = "Asia/Shanghai",
    ) -> None:
        """预览和因子研究可省略初始现金，计算账户绩效时需要提供。"""
        if initial_cash is not None:
            initial_cash = _require_initial_cash(initial_cash)
        _require_timezone(timezone)
        self._data = _AnalysisData(
            universe=universe, initial_cash=initial_cash, timezone=timezone
        )
        self.view = _View(self._data)
        history = _AccountHistory(self._data)
        periods = _FullPeriodCache(self._data.initial_cash)
        self.calculate = _Calculate(history, periods)
        self.holdings = _Holdings(self._data)
        self.plot = _Plot(history, periods)

        self.head = self.view.head
        self.all = self.view.all

        self.summary = self.calculate.summary
        self.returns = self.calculate.returns
        self.volatility = self.calculate.volatility
        self.sharpe = self.calculate.sharpe
        self.max_drawdown = self.calculate.max_drawdown
        self.calmar = self.calculate.calmar
        self.equity = self.calculate.equity
        self.feature = self.calculate.feature

    @property
    def universe(self) -> str | Path | pa.Table:
        """查看创建对象时传入的宇宙表或路径。"""
        return self._data.universe

    @property
    def initial_cash(self) -> float | None:
        """查看创建对象时传入的初始现金，未指定时为 None。"""
        return self._data.initial_cash

    def list(self, topic: str | None = None) -> None:
        """打印功能总览，或按分类、完整名称、中文关键词查找用法。

        后续扩展：模块及子模块也需提供自己的 list()，例如 p.plot.list()，
        并可继续逐层查看更细的功能目录。各层只展示当前范围内的功能与
        调用示例，共用同一份目录定义。
        """
        print(_render_catalog(topic))
