"""单因子和多因子回归的输入与可估计性检查。"""

from collections.abc import Iterator
from contextlib import contextmanager

import numpy as np
import pandas as pd
from numpy.typing import NDArray


def _regression_names(asset: str, factor: str | list[str], returns: str) -> list[str]:
    """校验回归参数，按目标标的、各因子的顺序返回代码。"""
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("asset 必须是单个标的代码。")
    if not isinstance(factor, (str, list)) or not factor:
        raise ValueError("factor 必须是因子代码或非空的因子代码列表。")
    factors = [factor] if isinstance(factor, str) else factor
    if any(not isinstance(name, str) or not name.strip() for name in factors):
        raise ValueError("factor 中的因子代码必须是非空字符串。")
    if asset in factors or len(set(factors)) != len(factors):
        raise ValueError("因子代码不能重复，也不能与目标标的相同。")
    if not isinstance(returns, str) or not returns.strip():
        raise ValueError("returns 必须是收益率列名。")
    return [asset, *factors]


def _require_regression_rows(rows: pd.DataFrame, names: list[str]) -> None:
    missing = set(names).difference(rows["asset"].unique())
    if missing:
        raise ValueError(f"宇宙表中找不到标的或因子：{'、'.join(sorted(missing))}。")
    if rows.duplicated(["timestamp", "asset"]).any():
        raise ValueError("同一标的的 timestamp 不能重复。")


def _require_min_periods(factor: str | list[str], min_periods: int | None) -> int:
    needed = 2 if isinstance(factor, str) else len(factor) + 1
    if min_periods is None:
        return needed
    if (
        isinstance(min_periods, bool)
        or not isinstance(min_periods, int)
        or min_periods < needed
    ):
        raise ValueError(f"min_periods 必须是至少为 {needed} 的整数（因子数加一）。")
    return min_periods


def _require_regression_values(values: NDArray[np.float64]) -> None:
    if np.isinf(values).any():
        raise ValueError("回归收益率不能为无穷大。")


def _require_regression_sample(needed: int, nobs: int) -> None:
    if nobs < needed:
        raise ValueError(
            f"有效观测不足，至少需要 {needed} 个共同观测，实际 {nobs} 个。"
        )


@contextmanager
def _regression_hint() -> Iterator[None]:
    try:
        yield
    except np.linalg.LinAlgError as exc:
        raise ValueError("最小二乘回归未收敛，请检查因子数据。") from exc


def _require_regression_fit(rank: int, coef: NDArray[np.float64]) -> None:
    if rank < len(coef):
        raise ValueError("无法唯一估计回归系数，请检查因子是否为常数或存在共线性。")
    if not np.isfinite(coef).all():
        raise ValueError("回归系数超出有限数值范围，请检查收益率。")
