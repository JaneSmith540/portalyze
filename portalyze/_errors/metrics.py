"""绩效指标的输入检查和数值错误提示。"""

import math
from collections.abc import Iterator, Sequence
from contextlib import contextmanager


def _validate_annualization(annualization: int) -> float:
    """确认年化周期数是可用正整数，返回计算使用的浮点值。"""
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


def _require_equity_observations(equity: Sequence[float]) -> None:
    """至少有一个观测，且每个账户总资产都是有限非负数。"""
    if not equity:
        raise ValueError("至少需要一个账户总资产观测值。")
    if any(not math.isfinite(value) or value < 0 for value in equity):
        raise ValueError("账户总资产必须是有限非负数。")


def _validate_returns(returns: Sequence[float]) -> None:
    """现金账户的单期收益率不能低于 -100%。"""
    if any(not math.isfinite(value) or value < -1 for value in returns):
        raise ValueError("收益率必须是有限数值，且不能低于 -1（亏损 100%）。")


def _require_nonzero_previous_equity(previous: float) -> None:
    """前一期资产归零后无法继续计算收益率。"""
    if previous == 0:
        raise ValueError("账户总资产归零后无法继续计算收益率，请截断到归零日。")


def _require_positive_period_baseline(baseline: float) -> None:
    if baseline <= 0:
        raise ValueError("区间开始前的账户总资产必须为正数。")


def _require_annual_return_observations(returns: Sequence[float]) -> None:
    """计算年化收益至少需要一个观测。"""
    if not returns:
        raise ValueError("年化收益至少需要一个收益率观测值。")


@contextmanager
def _metric_overflow_hint(name: str) -> Iterator[None]:
    """为指标计算中的数值溢出补充提示，并保留原始异常。"""
    try:
        yield
    except OverflowError as exc:
        raise ValueError(f"{name}超出有限数值范围，请检查输入与年化参数。") from exc


def _require_risk_free_rate(risk_free_rate: float) -> None:
    """确认无风险收益率是大于 -1 的有限年化利率。"""
    if not math.isfinite(risk_free_rate) or risk_free_rate <= -1:
        raise ValueError("risk_free_rate 必须是大于 -1 的有限年化利率。")


def _require_matching_observations(return_count: int, equity_count: int) -> None:
    """确认收益率与总资产的观测可逐期对应。"""
    if return_count != equity_count:
        raise ValueError("收益率与账户总资产的观测数量必须一致。")
