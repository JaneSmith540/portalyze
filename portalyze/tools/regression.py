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


@dataclass(frozen=True)
class FactorRegression:
    """回归系数、有效观测数和拟合优度。用 summary() 查看系数检验。"""

    alpha: float
    beta: float | dict[str, float]
    nobs: int
    r_squared: float | None
    adj_r_squared: float | None
    _estimates: tuple[tuple[str, float, float], ...] = field(repr=False)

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
) -> tuple[float | None, float | None, NDArray[np.float64]]:
    """使用拟合时同一批有效观测，按同方差 OLS 计算标准误。"""
    nobs, terms = design.shape
    df = nobs - terms
    missing = np.full(terms, np.nan)
    if np.all(target == target[0]):
        return None, None, missing
    if df == 0:
        return 1.0, None, missing

    residual = np.linalg.norm(target - design @ coef)
    # 完全拟合仍可能有舍入误差，不能把它当作波动来检验系数。
    if residual <= np.finfo(float).eps * nobs * np.linalg.norm(target):
        return 1.0, 1.0, missing

    total = np.linalg.norm(target - target.mean())
    ratio = min(float((residual / total) ** 2), 1.0)
    # X = QR 时，(X'X)⁻¹ 的对角元是 R⁻¹ 的各行平方和。
    with _regression_hint():
        r = np.linalg.qr(design, mode="r")
        inverse = np.linalg.solve(r, np.eye(terms))
    std_err = (residual / np.sqrt(df)) * np.linalg.norm(inverse, axis=1)
    return 1 - ratio, 1 - ratio * (nobs - 1) / df, std_err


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
    r_squared, adjusted, std_err = _statistics(design, sample[:, 0], coef)
    labels = ["alpha", *(f"beta[{name}]" for name in factors)]
    estimates = tuple(
        (label, float(value), float(error))
        for label, value, error in zip(labels, coef, std_err, strict=True)
    )
    return FactorRegression(float(coef[0]), beta, nobs, r_squared, adjusted, estimates)
