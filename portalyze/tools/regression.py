"""将资产和因子按原始时间戳对齐，联合估计因子暴露。"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .._errors.regression import (
    _regression_hint,
    _require_regression_fit,
    _require_regression_rows,
    _require_regression_sample,
)


@dataclass(frozen=True)
class FactorRegression:
    """每期截距、因子系数和实际参与回归的观测数。"""

    alpha: float
    beta: float | dict[str, float]
    nobs: int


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
    return FactorRegression(float(coef[0]), beta, nobs)
