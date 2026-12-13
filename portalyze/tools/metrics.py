"""账户绩效的纯数学工具；收益均使用小数，例如 0.01 表示 1%。"""

import math
import statistics
from collections.abc import Sequence

from .._errors.metrics import (
    _finite_result,
    _metric_overflow_hint,
    _require_annual_return_observations,
    _require_equity_observations,
    _require_matching_observations,
    _require_risk_free_rate,
    _validate_annualization,
    _validate_returns,
)
from .._errors.parameters import _require_initial_cash
from .data import _MetricPeriod


def _metric_summary(
    period: _MetricPeriod,
    *,
    annualization: int = 252,
    risk_free_rate: float = 0.0,
) -> dict[str, float | None]:
    """计算、绘图和报告按同一口径汇总区间指标。"""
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


def _total_return(equity: Sequence[float], initial_cash: float) -> float:
    """最终账户总资产相对初始现金的累计收益率。"""
    _require_initial_cash(initial_cash)
    _require_equity_observations(equity)
    return _finite_result(equity[-1] / initial_cash - 1, "累计收益率")


def _annual_return(returns: Sequence[float], annualization: int = 252) -> float:
    """按有效观测周期数计算复合年化收益，包含第一天收益。"""
    periods = _validate_annualization(annualization)
    _validate_returns(returns)
    _require_annual_return_observations(returns)
    if -1 in returns:
        return -1.0
    # 等价于 prod(1 + r) ** (annualization / n) - 1；对数形式避免连乘下溢。
    with _metric_overflow_hint("年化收益率"):
        rate = math.fsum(math.log1p(value) for value in returns) / len(returns)
        result = math.expm1(rate * periods)
    return _finite_result(result, "年化收益率")


def _volatility(returns: Sequence[float], annualization: int = 252) -> float | None:
    """年化样本标准差；不足两个日收益时无法估计。"""
    periods = _validate_annualization(annualization)
    _validate_returns(returns)
    if len(returns) < 2:
        return None
    result = statistics.stdev(returns) * math.sqrt(periods)
    return _finite_result(result, "年化波动率")


def _sharpe(
    returns: Sequence[float],
    risk_free_rate: float = 0.0,
    annualization: int = 252,
) -> float | None:
    """年化夏普；risk_free_rate 为年化有效利率，默认不扣无风险收益。"""
    periods = _validate_annualization(annualization)
    _validate_returns(returns)
    _require_risk_free_rate(risk_free_rate)
    if len(returns) < 2:
        return None
    deviation = statistics.stdev(returns)
    if deviation == 0:
        return None
    # 恒定无风险收益的平移不改变样本标准差。
    daily_risk_free = math.expm1(math.log1p(risk_free_rate) / periods)
    mean_excess = statistics.mean(returns) - daily_risk_free
    result = mean_excess / deviation * math.sqrt(periods)
    return _finite_result(result, "夏普比率")


def _max_drawdown(equity: Sequence[float], initial_cash: float) -> float:
    """最深的峰谷跌幅（非正数），把初始现金纳入历史峰值。"""
    _require_initial_cash(initial_cash)
    _require_equity_observations(equity)
    peak = initial_cash
    result = 0.0
    for value in equity:
        peak = max(peak, value)
        result = min(result, value / peak - 1)
    return result


def _calmar(
    returns: Sequence[float],
    equity: Sequence[float],
    initial_cash: float,
    annualization: int = 252,
) -> float | None:
    """复合年化收益除以最大回撤绝对值；没有回撤时不定义。"""
    _validate_annualization(annualization)
    _validate_returns(returns)
    _require_matching_observations(len(returns), len(equity))
    drawdown = _max_drawdown(equity, initial_cash)
    if drawdown == 0:
        return None
    result = _annual_return(returns, annualization) / abs(drawdown)
    return _finite_result(result, "卡玛比率")
