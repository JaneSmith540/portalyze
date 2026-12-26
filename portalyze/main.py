"""通过一个对象访问宇宙表预览、账户计算、因子研究和绘图。"""

from pathlib import Path

import pyarrow as pa

from ._errors.parameters import _require_initial_cash, _require_timezone
from ._errors.universe import _resolve_column_map
from .calculate import _Calculate
from .catalog import _render_catalog
from .plot import _Plot
from .research import _Research
from .tools.account import _AccountHistory
from .tools.data import _AnalysisData
from .tools.metrics import _FullPeriodCache
from .view import _View


class Portfolio:
    """预览宇宙表、计算账户绩效、构建研究组合并绘制交互图表。"""

    def __init__(
        self,
        universe: str | Path | pa.Table,
        initial_cash: float | None = None,
        *,
        timezone: str = "Asia/Shanghai",
        timestamp: str = "timestamp",
        asset: str = "asset",
        quantity: str = "quantity",
        price: str = "price",
        buy_amount: str = "buy_amount",
        sell_amount: str = "sell_amount",
        fees: str = "fees",
        wide: str | None = None,
    ) -> None:
        """预览、标的绘图和因子研究可省略初始现金，账户绩效和总资产图需要提供。

        用标准字段名指定原表列名，例如 timestamp="月份"。预览保留原表列名。
        默认使用长表。单字段宽表用 wide 指定各标的列的含义，如 "return" 或 "price"。
        """
        if initial_cash is not None:
            initial_cash = _require_initial_cash(initial_cash)
        _require_timezone(timezone)
        self._data = _AnalysisData(
            universe=universe,
            initial_cash=initial_cash,
            timezone=timezone,
            wide=wide,
            column_map=_resolve_column_map(
                wide=wide,
                timestamp=timestamp,
                asset=asset,
                quantity=quantity,
                price=price,
                buy_amount=buy_amount,
                sell_amount=sell_amount,
                fees=fees,
            ),
        )
        self.view = _View(self._data)
        history = _AccountHistory(self._data)
        periods = _FullPeriodCache(self._data.initial_cash)
        self.calculate = _Calculate(history, periods)
        self.research = _Research(self._data)
        self.plot = _Plot(history)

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

        例如 p.list("research") 和 p.research.list() 都会列出因子研究入口。
        传入完整方法名或中文关键词可继续查询。查看目录不会读取数据。
        """
        print(_render_catalog(topic))
