"""账户绩效的纯数学工具；收益均使用小数，例如 0.01 表示 1%。"""

import math
import statistics
from collections.abc import Sequence


def _validate_annualization(annualization: int) -> float:
    """验证一年包含的观测周期数，避免把布尔值当成整数。"""
    if (
        isinstance(annualization, bool)
        or not isinstance(annualization, int)
        or annualization <= 0
    ):
        raise ValueError("annualization 必须是正整数，例如日级股票数据使用 252。")
    try:
        result = float(annualization)
    except OverflowError as exc:
        raise ValueError("annualization 太大，无法进行有限数值的年化计算。") from exc
    if not math.isfinite(result):
        raise ValueError("annualization 必须能表示为有限数值。")
    return result


def _finite_result(value: float, name: str) -> float:
    """拦截数值溢出，不让无穷大冒充计算结果。"""
    if not math.isfinite(value):
        raise ValueError(f"{name}超出有限数值范围，请检查输入与年化参数。")
    return value


def _validate_equity(equity: Sequence[float], initial_cash: float) -> None:
    """账户基线必须为正，观测资产允许在最后一天归零。"""
    if isinstance(initial_cash, bool) or not math.isfinite(initial_cash):
        raise ValueError("initial_cash 必须是有限正数。")
    if initial_cash <= 0:
        raise ValueError("initial_cash 必须是有限正数。")
    if not equity:
        raise ValueError("至少需要一个账户总资产观测值。")
    if any(not math.isfinite(value) or value < 0 for value in equity):
        raise ValueError("账户总资产必须是有限非负数。")


def _validate_returns(returns: Sequence[float]) -> None:
    """现金账户的单期收益率不能低于 -100%。"""
    if any(not math.isfinite(value) or value < -1 for value in returns):
        raise ValueError("收益率必须是有限数值，且不能低于 -1（亏损 100%）。")


def _daily_returns(equity: Sequence[float], initial_cash: float) -> tuple[float, ...]:
    """相邻日末资产相除；第一天与账户初始现金比较。"""
    _validate_equity(equity, initial_cash)
    result = []
    previous = initial_cash
    for value in equity:
        if previous == 0:
            raise ValueError("账户总资产归零后无法继续计算收益率，请截断到归零日。")
        result.append(_finite_result(value / previous - 1, "收益率"))
        previous = value
    return tuple(result)


def _total_return(equity: Sequence[float], initial_cash: float) -> float:
    """最终账户总资产相对初始现金的累计收益率。"""
    _validate_equity(equity, initial_cash)
    return _finite_result(equity[-1] / initial_cash - 1, "累计收益率")


def _annual_return(returns: Sequence[float], annualization: int = 252) -> float:
    """按有效观测周期数计算复合年化收益，包含第一天收益。"""
    periods = _validate_annualization(annualization)
    _validate_returns(returns)
    if not returns:
        raise ValueError("年化收益至少需要一个收益率观测值。")
    if -1 in returns:
        return -1.0
    # 等价于 prod(1 + r) ** (annualization / n) - 1；对数形式避免连乘下溢。
    try:
        rate = math.fsum(math.log1p(value) for value in returns) / len(returns)
        result = math.expm1(rate * periods)
    except OverflowError as exc:
        raise ValueError("年化收益率超出有限数值范围，请检查输入与年化参数。") from exc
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
    if not math.isfinite(risk_free_rate) or risk_free_rate <= -1:
        raise ValueError("risk_free_rate 必须是大于 -1 的有限年化利率。")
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
    _validate_equity(equity, initial_cash)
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
    if len(returns) != len(equity):
        raise ValueError("收益率与账户总资产的观测数量必须一致。")
    drawdown = _max_drawdown(equity, initial_cash)
    if drawdown == 0:
        return None
    result = _annual_return(returns, annualization) / abs(drawdown)
    return _finite_result(result, "卡玛比率")
