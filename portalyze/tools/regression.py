"""将资产和因子按原始时间戳对齐，联合估计因子暴露。"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from .._errors.regression import (
    _regression_hint,
    _require_regression_fit,
    _require_regression_rows,
    _require_regression_sample,
    _require_regression_values,
)

_Variances = tuple[float, float, float]  # 标的、联合拟合值、残差


@dataclass(frozen=True)
class FactorRegression:
    """回归系数、有效观测数和拟合优度。用 summary() 查看系数检验。"""

    alpha: float
    beta: float | dict[str, float]
    nobs: int
    r_squared: float | None
    adj_r_squared: float | None
    _estimates: tuple[tuple[str, float, float], ...] = field(repr=False)
    _variances: _Variances = field(repr=False)
    _observations: pd.DataFrame | None = field(default=None, repr=False, compare=False)

    def risk_decomposition(self) -> pd.DataFrame:
        """把标的收益方差拆成所选因子共同解释的部分和剩余部分。

        variance 是同一批有效观测的样本方差，未年化。share 是各项占总方差
        的比例，用小数表示。总方差为零时，比例为 NaN。
        """
        result: pd.DataFrame = pd.DataFrame(
            {"variance": self._variances},
            index=["total", "systematic", "idiosyncratic"],
        )
        total = self._variances[0]
        result["share"] = result["variance"] / total if total else np.nan
        return result

    def summary(self) -> pd.DataFrame:
        """返回各系数的估计值、经典标准误、t 统计量和双侧 p 值。

        检验各系数是否为零。完全拟合或无残差自由度时，后三列留空。
        """
        from scipy.special import stdtr

        result: pd.DataFrame = pd.DataFrame.from_records(
            self._estimates, columns=["term", "coef", "std_err"], index="term"
        )
        result["t_stat"] = result["coef"] / result["std_err"]
        df = self.nobs - len(result)
        # 直接算较小的一侧，避免 1 - CDF 在极端 t 值时损失精度。
        result["p_value"] = (
            2 * stdtr(df, -np.abs(result["t_stat"].to_numpy())) if df > 0 else np.nan
        )
        return result


def _statistics(
    design: NDArray[np.float64], target: NDArray[np.float64], coef: NDArray[np.float64]
) -> tuple[float | None, float | None, NDArray[np.float64], _Variances]:
    """在同一批有效观测上计算拟合优度、经典标准误和方差分解。"""
    nobs, terms = design.shape
    df = nobs - terms
    missing = np.full(terms, np.nan)
    if np.all(target == target[0]):
        return None, None, missing, (0.0, 0.0, 0.0)
    total = np.linalg.norm(target - target.mean())
    variance = float(total**2 / (nobs - 1))
    if df == 0:
        return 1.0, None, missing, (variance, variance, 0.0)

    fitted = design @ coef
    residual = np.linalg.norm(target - fitted)
    # 完全拟合仍可能有舍入误差，不能把它当作波动来检验系数。
    if residual <= np.finfo(float).eps * nobs * np.linalg.norm(target):
        return 1.0, 1.0, missing, (variance, variance, 0.0)

    # 联合拟合值保留因子间的协方差。三项共用 n−1，区别于估计标准误用的 df。
    systematic = float(np.var(fitted, ddof=1))
    variances = (variance, systematic, float(residual**2 / (nobs - 1)))
    ratio = min(float((residual / total) ** 2), 1.0)
    # X = QR 时，(X'X)⁻¹ 的对角元是 R⁻¹ 的各行平方和。
    with _regression_hint():
        r = np.linalg.qr(design, mode="r")
        inverse = np.linalg.solve(r, np.eye(terms))
    std_err = (residual / np.sqrt(df)) * np.linalg.norm(inverse, axis=1)
    return 1 - ratio, 1 - ratio * (nobs - 1) / df, std_err, variances


def _regression_panel(
    frame: pd.DataFrame, asset: str, factor: str | list[str], returns: str
) -> tuple[pd.Index, list[str], NDArray[np.float64]]:
    """保留所选代码的全部时点，缺失行也要参与确定窗口边界。"""
    factors = [factor] if isinstance(factor, str) else factor
    names = [asset, *factors]
    # Pandas 2.2.0 透视 Arrow 字典编码的代码列时需要先还原为字符串。
    rows = frame.loc[frame["asset"].isin(names)].astype({"asset": "string[pyarrow]"})
    _require_regression_rows(rows, names)
    # 一行对应一个共同观测时点。显式选列，保留用户指定的因子顺序。
    panel = rows.pivot(index="timestamp", columns="asset", values=returns)
    panel = panel[names].sort_index()
    values = panel.to_numpy(dtype=np.float64, na_value=np.nan)
    _require_regression_values(values)
    return panel.index, factors, values


def _least_squares(
    sample: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64], int]:
    design = np.column_stack((np.ones(len(sample)), sample[:, 1:]))
    with _regression_hint():
        coef, _, rank, _ = np.linalg.lstsq(design, sample[:, 0], rcond=None)
    return design, np.asarray(coef, dtype=np.float64), int(rank)


def _factor_regression(
    frame: pd.DataFrame, asset: str, factor: str | list[str], returns: str
) -> FactorRegression:
    index, factors, values = _regression_panel(frame, asset, factor, returns)
    valid = np.flatnonzero(~np.isnan(values).any(axis=1))
    sample = values[valid]
    nobs = len(sample)
    _require_regression_sample(values.shape[1], nobs)
    design, coef, rank = _least_squares(sample)
    _require_regression_fit(rank, coef)
    beta: float | dict[str, float]
    if isinstance(factor, str):
        beta = float(coef[1])
    else:
        beta = {name: float(coef[i]) for i, name in enumerate(factors, start=1)}
    r_squared, adjusted, std_err, variances = _statistics(design, sample[:, 0], coef)
    labels = ["alpha", *(f"beta[{name}]" for name in factors)]
    estimates = tuple(
        (label, float(value), float(error))
        for label, value, error in zip(labels, coef, std_err, strict=True)
    )
    # 单因子图只需保留本次实际拟合的两列，避免绘图时重新读取或配对。
    observations = (
        pd.DataFrame(sample, index=index[valid], columns=[asset, *factors])
        if len(factors) == 1
        else None
    )
    return FactorRegression(
        float(coef[0]),
        beta,
        nobs,
        r_squared,
        adjusted,
        estimates,
        variances,
        observations,
    )


def _rolling_factor_regression(
    frame: pd.DataFrame,
    asset: str,
    factor: str | list[str],
    returns: str,
    *,
    timezone: str,
    window: tuple[int, str],
    frequency: tuple[int, str],
    min_periods: int,
) -> pd.DataFrame:
    index, factors, values = _regression_panel(frame, asset, factor, returns)
    times = pd.DatetimeIndex(index, name="timestamp")
    local = times.tz_convert(timezone) if times.tz is not None else times
    # 观测日连续编号，自然月按日历编号。缺失整月不会延长回看范围。
    days, _ = pd.factorize(local.date)
    months = local.year.to_numpy(dtype=np.int64) * 12 + local.month.to_numpy()
    periods = {"d": days, "m": months}
    step, unit = frequency
    ticks = periods[unit]
    ends = np.flatnonzero(np.r_[ticks[1:] != ticks[:-1], True])
    ends = ends[(ticks[ends] - ticks[0] + 1) % step == 0]
    length, unit = window
    clock = periods[unit]
    starts = np.searchsorted(clock, clock[ends] - length + 1)

    # 先按日历选窗口，再映射到完整样本，不能用窗口外的有效行补缺。
    valid = np.flatnonzero(~np.isnan(values).any(axis=1))
    sample = values[valid]
    left = np.searchsorted(valid, starts)
    right = np.searchsorted(valid, ends, side="right")
    nobs = right - left
    estimates = np.full((len(ends), values.shape[1]), np.nan)
    for i in np.flatnonzero(nobs >= min_periods):
        _, coef, rank = _least_squares(sample[left[i] : right[i]])
        if rank == len(coef):
            _require_regression_fit(rank, coef)
            estimates[i] = coef

    betas = ["beta"] if isinstance(factor, str) else [f"beta[{f}]" for f in factors]
    result: pd.DataFrame = pd.DataFrame(
        estimates, index=times[ends], columns=["alpha", *betas]
    )
    result["nobs"] = nobs
    return result
