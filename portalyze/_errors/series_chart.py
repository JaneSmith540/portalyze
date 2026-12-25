"""检查曲线的时间索引和数值。"""

import math
from decimal import Decimal
from numbers import Real

import pandas as pd


def _require_trend_request(asset: str, column: str | None) -> None:
    if not isinstance(asset, str) or not asset.strip() or asset == "*":
        raise ValueError('asset 请传入单个标的代码或 "account"。')
    if asset == "account" and column is not None:
        raise ValueError('asset="account" 固定绘制账户总资产，请省略 column。')
    if column is not None and (
        not isinstance(column, str)
        or not column.strip()
        or column in {"timestamp", "asset"}
    ):
        raise ValueError('column 应为数值列名，例如 "price" 或 "adj_close"。')


def _require_chart_series(result: pd.Series) -> None:
    if not isinstance(result, pd.Series):
        raise TypeError("请传入 p.feature(...) 返回的 Pandas Series。")
    if result.empty:
        raise ValueError("序列为空，没有可绘制的观测。")
    index = result.index
    times = index
    if isinstance(index, pd.MultiIndex):
        if list(index.names) != ["timestamp", "asset"]:
            raise ValueError("多标的序列需要 (timestamp, asset) 时间索引。")
        times = index.get_level_values("timestamp")
        assets = index.get_level_values("asset").unique()
        if any(not isinstance(a, str) or not a.strip() for a in assets):
            raise ValueError("标的代码 asset 必须为非空字符串。")
    if not isinstance(times, pd.DatetimeIndex) or times.hasnans:
        raise ValueError("序列需要不含缺失值的时间索引 DatetimeIndex。")
    if index.has_duplicates:
        raise ValueError("同一标的的时间索引不能重复。")


def _chart_value(value: object) -> float | None:
    if value is None or value is pd.NA:
        return None
    if isinstance(value, bool) or not isinstance(value, (Real, Decimal)):
        raise TypeError("曲线只支持数值，请检查所选列或自定义特征的结果。")
    number = float(value)
    if math.isnan(number):
        return None
    if not math.isfinite(number):
        raise ValueError("曲线中的非缺失值必须为有限数值。")
    return number


def _require_chart_values(series: list[list[float | None]]) -> None:
    if not any(value is not None for row in series for value in row):
        raise ValueError("全部观测值均缺失，没有可绘制的数值。")
