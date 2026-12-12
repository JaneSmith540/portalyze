"""自定义特征的输入和结果检查。"""

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc


def _require_feature_request(asset: str, transform: object) -> None:
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("asset 必须是标的代码或 `*`。")
    if not callable(transform):
        raise TypeError("特征计算需要一个函数，例如直接传入 t 或 lambda。")


def _require_feature_table(table: pa.Table) -> None:
    column_names = table.column_names
    if len(column_names) != len(set(column_names)):
        raise ValueError("宇宙表不能包含重名列。")
    if "timestamp" not in column_names or "asset" not in column_names:
        raise ValueError("宇宙表必须包含 timestamp 和 asset 列。")
    if table.num_rows == 0:
        raise ValueError("宇宙表没有可用于计算特征的观测。")
    timestamps = table["timestamp"]
    if not pa.types.is_timestamp(timestamps.type) or timestamps.null_count:
        raise ValueError("特征计算需要非空的 Arrow timestamp 列。")

    assets = table["asset"]
    asset_type = assets.type
    if isinstance(asset_type, pa.DictionaryType):
        asset_type = asset_type.value_type
    if not (pa.types.is_string(asset_type) or pa.types.is_large_string(asset_type)):
        raise ValueError("宇宙表的 asset 必须是字符串列。")
    if any(
        not isinstance(value, str) or not value.strip()
        for value in pc.unique(assets).to_pylist()
    ):
        raise ValueError("宇宙表的 asset 必须为非空字符串。")


def _require_unique_feature_times(timestamps: pd.DatetimeIndex, asset: object) -> None:
    if timestamps.has_duplicates:
        raise ValueError(f"标的 {asset} 的 timestamp 不能重复。")


def _require_feature_result(
    result: object, timestamps: pd.DatetimeIndex, asset: object
) -> pd.Series:
    if not isinstance(result, pd.Series):
        raise TypeError(f"标的 {asset} 的特征函数必须返回 Pandas Series。")
    if not result.index.equals(timestamps):
        raise ValueError(f"标的 {asset} 的特征结果必须保留输入的时间索引和顺序。")
    return result
