"""把宇宙表中的单标的数值列整理成 Pandas Series。"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.compute as pc

if TYPE_CHECKING:
    import pandas as pd


def _to_series(table: pa.Table, asset: str, field: str, timezone: str) -> pd.Series:
    """按本地日期取每天最后一条观测，并保留空值。"""
    try:
        import pandas as pd
    except ImportError as error:
        raise ImportError(
            "绘图序列需要 Pandas；请使用 `pip install 'portalyze[plot]'` 安装绘图依赖。"
        ) from error
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("asset 必须是非空字符串。")
    if len(table.column_names) != len(set(table.column_names)):
        raise ValueError("宇宙表不能包含重名列。")
    missing = [
        name for name in ("timestamp", "asset", field) if name not in table.column_names
    ]
    if missing:
        raise ValueError(f"宇宙表缺少绘图必需字段：{'、'.join(missing)}。")
    if table.schema.field("asset").type != pa.string():
        raise ValueError("绘图字段 asset 必须为字符串类型。")
    field_type = table.schema.field(field).type
    if not (
        pa.types.is_integer(field_type)
        or pa.types.is_floating(field_type)
        or pa.types.is_decimal(field_type)
    ):
        raise ValueError(f"绘图字段 {field} 必须是数值类型。")

    selected = table.filter(
        pc.equal(table["asset"], pa.scalar(asset, type=pa.string()))
    )
    if selected.num_rows == 0:
        raise ValueError(f"宇宙表中找不到标的：{asset}。")
    timestamps = pd.DatetimeIndex(selected["timestamp"].to_pylist())
    if timestamps.hasnans:
        raise ValueError("绘图字段 timestamp 不能包含空值。")
    if timestamps.tz is None:
        timestamps = timestamps.tz_localize(
            timezone, ambiguous="raise", nonexistent="raise"
        )
    else:
        timestamps = timestamps.tz_convert(timezone)
    if timestamps.has_duplicates:
        raise ValueError(f"标的 {asset} 存在重复 timestamp 记录，无法确定绘图值。")

    values = selected[field].to_pylist()
    series = pd.Series(
        values,
        index=timestamps.normalize(),
        name=f"{asset}.{field}",
        dtype="float64",
    ).sort_index()
    if not series.dropna().map(math.isfinite).all():
        raise ValueError(f"绘图字段 {field} 必须是有限数值或空值。")
    daily = series.groupby(level=0, sort=True).agg(lambda values: values.iloc[-1])
    daily.index = pd.DatetimeIndex(daily.index).tz_localize(None).rename("date")
    return daily
