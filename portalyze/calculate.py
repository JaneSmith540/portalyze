"""账户计算入口：共用一次读取的每日资产，提供收益与风险指标。"""

from datetime import date
from functools import cached_property

import pandas as pd
import pyarrow as pa

from ._errors.features import _require_feature_request, _require_feature_table
from ._errors.metrics import _require_positive_period_baseline
from ._errors.time import _parse_date_bound, _require_date_order
from .catalog import _render_catalog
from .tools.account import _build_daily_equity, _DailyEquity, _read_universe
from .tools.data import _AnalysisData
from .tools.dataframe import _to_dataframe
from .tools.features import _calculate_feature, _FeatureFunction
from .tools.metrics import (
    _annual_return,
    _calmar,
    _max_drawdown,
    _MetricPeriod,
    _sharpe,
    _total_return,
    _volatility,
)
from .tools.time import _date_window


class _Calculate:
    """由 Portfolio 创建；用户直接调用 p.calculate 中的方法。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    @cached_property
    def _daily(self) -> tuple[_DailyEquity, ...]:
        """首次计算时读取并校验，后续指标共用同一份账户序列。"""
        return _build_daily_equity(self._data)

    @cached_property
    def _dates(self) -> tuple[date, ...]:
        """账户时区下已排序的日末观测日期。"""
        return tuple(day.date for day in self._daily)

    @cached_property
    def _full_period(self) -> _MetricPeriod:
        """全区间以初始现金作为计算基线。"""
        return _MetricPeriod(
            tuple(day.equity for day in self._daily), self._data.initial_cash
        )

    def _metric_period(
        self, start_time: str | date | None, end_time: str | date | None
    ) -> _MetricPeriod:
        """从完整账户历史选出统计区间，并带上前一期总资产。"""
        if start_time is None and end_time is None:
            return self._full_period

        start = _parse_date_bound(start_time, "start_time")
        end = _parse_date_bound(end_time, "end_time")
        _require_date_order(start, end)
        first, stop = _date_window(self._dates, start, end)
        full = self._full_period
        baseline = full.equity[first - 1] if first else full.baseline
        _require_positive_period_baseline(baseline)
        return _MetricPeriod(full.equity[first:stop], baseline)

    def list(self, topic: str | None = None) -> None:
        """只查看账户计算功能，或继续查找其中的具体用法。"""
        print(_render_catalog(topic, scope="calculate"))

    def feature(self, asset: str, transform: _FeatureFunction) -> pd.Series:
        """计算标的的自定义特征，传入 "*" 时逐个计算全部标的。

        函数接收按 timestamp 升序排列的单标的 DataFrame，返回同索引的 Series。
        单标的结果按 timestamp 索引，全标的结果按 (timestamp, asset) 索引。
        """
        _require_feature_request(asset, transform)
        table = _read_universe(self._data.universe)
        _require_feature_table(table)
        return _calculate_feature(_to_dataframe(table), asset, transform)

    def returns(
        self,
        *,
        annualized: bool = False,
        annualization: int = 252,
        start_time: str | date | None = None,
        end_time: str | date | None = None,
    ) -> float:
        """累计收益率；annualized=True 时返回复合年化收益率，均为小数。"""
        period = self._metric_period(start_time, end_time)
        if annualized:
            return _annual_return(period.daily_returns, annualization=annualization)
        return _total_return(period.equity, period.baseline)

    def volatility(
        self,
        *,
        annualization: int = 252,
        start_time: str | date | None = None,
        end_time: str | date | None = None,
    ) -> float | None:
        """年化波动率；样本标准差，少于两日返回 None。"""
        period = self._metric_period(start_time, end_time)
        return _volatility(period.daily_returns, annualization=annualization)

    def sharpe(
        self,
        *,
        risk_free_rate: float = 0.0,
        annualization: int = 252,
        start_time: str | date | None = None,
        end_time: str | date | None = None,
    ) -> float | None:
        """夏普比率；risk_free_rate 是年化有效利率，无法定义时返回 None。"""
        period = self._metric_period(start_time, end_time)
        return _sharpe(
            period.daily_returns,
            risk_free_rate=risk_free_rate,
            annualization=annualization,
        )

    def max_drawdown(
        self,
        *,
        start_time: str | date | None = None,
        end_time: str | date | None = None,
    ) -> float:
        """最大回撤，返回负数或零；区间基线也参与峰值计算。"""
        period = self._metric_period(start_time, end_time)
        return _max_drawdown(period.equity, period.baseline)

    def calmar(
        self,
        *,
        annualization: int = 252,
        start_time: str | date | None = None,
        end_time: str | date | None = None,
    ) -> float | None:
        """复合年化收益除以最大回撤绝对值；没有回撤时返回 None。"""
        period = self._metric_period(start_time, end_time)
        return _calmar(
            period.daily_returns,
            period.equity,
            period.baseline,
            annualization=annualization,
        )

    def equity(self) -> pa.Table:
        """查看每日日期、现金、持仓市值、总资产和收益率，便于核对。"""
        period = self._full_period
        return pa.Table.from_arrays(
            [
                pa.array(self._dates, type=pa.date32()),
                pa.array([day.cash for day in self._daily], type=pa.float64()),
                pa.array(
                    [day.positions_value for day in self._daily], type=pa.float64()
                ),
                pa.array(period.equity, type=pa.float64()),
                pa.array(period.daily_returns, type=pa.float64()),
            ],
            names=["date", "cash", "positions_value", "equity", "return"],
        )

    def summary(
        self,
        *,
        annualization: int = 252,
        risk_free_rate: float = 0.0,
        start_time: str | date | None = None,
        end_time: str | date | None = None,
    ) -> dict[str, float | None]:
        """一次取得常用指标；None 表示该指标在当前数据下无法定义。"""
        period = self._metric_period(start_time, end_time)
        return {
            "total_return": _total_return(period.equity, period.baseline),
            "annual_return": _annual_return(
                period.daily_returns, annualization=annualization
            ),
            "annual_volatility": _volatility(
                period.daily_returns, annualization=annualization
            ),
            "sharpe": _sharpe(
                period.daily_returns,
                risk_free_rate=risk_free_rate,
                annualization=annualization,
            ),
            "max_drawdown": _max_drawdown(period.equity, period.baseline),
            "calmar": _calmar(
                period.daily_returns,
                period.equity,
                period.baseline,
                annualization=annualization,
            ),
        }
