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


def _factor_regression(
    frame: pd.DataFrame, asset: str, factor: str | list[str], returns: str
) -> FactorRegression:
    factors = [factor] if isinstance(factor, str) else factor
    names = [asset, *factors]
    # Pandas 2.2.0 透视 Arrow 字典编码的代码列时需要先还原为字符串。
    rows = frame.loc[frame["asset"].isin(names)].astype({"asset": "string[pyarrow]"})
    _require_regression_rows(rows, names)
    # 一行对应一个共同观测时点。显式选列，保留用户指定的因子顺序。
    panel = rows.pivot(index="timestamp", columns="asset", values=returns)[names]
    values = panel.to_numpy(dtype=np.float64, na_value=np.nan)
    sample = values[~np.isnan(values).any(axis=1)]
    nobs = len(sample)
    _require_regression_sample(values, nobs)

    design = np.column_stack((np.ones(nobs), sample[:, 1:]))
    with _regression_hint():
        coef, _, rank, _ = np.linalg.lstsq(design, sample[:, 0], rcond=None)
    _require_regression_fit(int(rank), coef)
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
    return FactorRegression(
        float(coef[0]), beta, nobs, r_squared, adjusted, estimates, variances
    )
