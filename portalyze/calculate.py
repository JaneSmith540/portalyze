"""账户计算入口：共用一次读取的每日资产，提供收益与风险指标。"""

from functools import cached_property

import pyarrow as pa

from .catalog import _render_catalog
from .tools.account import _DailyEquity
from .tools.analysis import _AnalysisContext
from .tools.metrics import (
    _annual_return,
    _calmar,
    _daily_returns,
    _max_drawdown,
    _sharpe,
    _total_return,
    _volatility,
)


class _Calculate:
    """由 Portfolio 创建；用户直接调用 p.calculate 中的方法。"""

    def __init__(self, analysis: _AnalysisContext) -> None:
        self._analysis = analysis

    @cached_property
    def _daily(self) -> tuple[_DailyEquity, ...]:
        """首次计算时读取并校验，后续指标共用同一份账户序列。"""
        return self._analysis.daily_equity

    @cached_property
    def _values(self) -> tuple[float, ...]:
        """每日账户总资产；包含现金和持仓市值。"""
        return tuple(day.equity for day in self._daily)

    @cached_property
    def _returns(self) -> tuple[float, ...]:
        """每日简单收益；首日以 initial_cash 为基线。"""
        return _daily_returns(self._values, self._analysis.data.initial_cash)

    def list(self, topic: str | None = None) -> None:
        """只查看账户计算功能，或继续查找其中的具体用法。"""
        print(_render_catalog(topic, scope="calculate"))

    def returns(self, *, annualized: bool = False, annualization: int = 252) -> float:
        """累计收益率；annualized=True 时返回复合年化收益率，均为小数。"""
        if annualized:
            return _annual_return(self._returns, annualization=annualization)
        return _total_return(self._values, self._analysis.data.initial_cash)

    def volatility(self, *, annualization: int = 252) -> float | None:
        """年化波动率；样本标准差，少于两日返回 None。"""
        return _volatility(self._returns, annualization=annualization)

    def sharpe(
        self, *, risk_free_rate: float = 0.0, annualization: int = 252
    ) -> float | None:
        """夏普比率；risk_free_rate 是年化有效利率，无法定义时返回 None。"""
        return _sharpe(
            self._returns,
            risk_free_rate=risk_free_rate,
            annualization=annualization,
        )

    def max_drawdown(self) -> float:
        """最大回撤，返回负数或零；初始现金也参与历史峰值计算。"""
        return _max_drawdown(self._values, self._analysis.data.initial_cash)

    def calmar(self, *, annualization: int = 252) -> float | None:
        """复合年化收益除以最大回撤绝对值；没有回撤时返回 None。"""
        return _calmar(
            self._returns,
            self._values,
            self._analysis.data.initial_cash,
            annualization=annualization,
        )

    def equity(self) -> pa.Table:
        """查看每日日期、现金、持仓市值、总资产和收益率，便于核对。"""
        return pa.Table.from_arrays(
            [
                pa.array([day.date for day in self._daily], type=pa.date32()),
                pa.array([day.cash for day in self._daily], type=pa.float64()),
                pa.array(
                    [day.positions_value for day in self._daily], type=pa.float64()
                ),
                pa.array(self._values, type=pa.float64()),
                pa.array(self._returns, type=pa.float64()),
            ],
            names=["date", "cash", "positions_value", "equity", "return"],
        )

    def summary(
        self, *, annualization: int = 252, risk_free_rate: float = 0.0
    ) -> dict[str, float | None]:
        """一次取得常用指标；None 表示该指标在当前数据下无法定义。"""
        return {
            "total_return": self.returns(),
            "annual_return": self.returns(annualized=True, annualization=annualization),
            "annual_volatility": self.volatility(annualization=annualization),
            "sharpe": self.sharpe(
                risk_free_rate=risk_free_rate, annualization=annualization
            ),
            "max_drawdown": self.max_drawdown(),
            "calmar": self.calmar(annualization=annualization),
        }
