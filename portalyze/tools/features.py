"""对指定标的的观测应用用户提供的特征函数。"""

from collections.abc import Callable
from typing import cast

import pandas as pd

from .._errors.features import _require_feature_result, _require_unique_feature_times
from .._errors.universe import _require_asset_rows

_FeatureFunction = Callable[[pd.DataFrame], pd.Series]


def _feature_for_asset(
    rows: pd.DataFrame, asset: object, transform: _FeatureFunction
) -> pd.Series:
    """按时间整理单个标的，并让特征结果与输入观测一一对应。"""
    ordered = rows.sort_values("timestamp").set_index("timestamp")
    timestamps = pd.DatetimeIndex(ordered.index, name="timestamp")
    _require_unique_feature_times(timestamps, asset)
    ordered.index = timestamps.copy(deep=True)

    result = _require_feature_result(transform(ordered), timestamps, asset)
    output: pd.Series = result.copy(deep=False)
    output.index = timestamps
    return output


def _calculate_feature(
    frame: pd.DataFrame, asset: str, transform: _FeatureFunction
) -> pd.Series:
    """每只标的独立计算，合并时用时间和标的标识结果。"""
    if asset != "*":
        rows = frame.loc[frame["asset"] == asset]
        _require_asset_rows(len(rows), asset)
        return _feature_for_asset(rows, asset, transform)

    features = {
        name: _feature_for_asset(rows, name, transform)
        for name, rows in frame.groupby("asset", sort=False, observed=True)
    }
    result: pd.Series = pd.concat(features, names=["asset", "timestamp"])
    index = cast(pd.MultiIndex, result.index)
    result.index = index.reorder_levels(["timestamp", "asset"])
    return result.sort_index()
