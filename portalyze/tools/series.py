"""将宇宙表中单个标的的字段转换为 Pandas Series。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.compute as pc

if TYPE_CHECKING:
    import pandas as pd


def _to_series(table: pa.Table, asset: str, field: str) -> pd.Series:
    """按 timestamp 排序并保留空值，返回指定标的字段的 Series。"""
    try:
        import pandas as pd
    except ImportError as error:
        raise ImportError(
            "Series 转换需要 Pandas；请安装 `portalyze[plot]`。"
        ) from error

    if "timestamp" not in table.column_names or "asset" not in table.column_names:
        raise ValueError("宇宙表必须包含 timestamp 和 asset 列。")
    if field not in table.column_names:
        raise ValueError(f"宇宙表中找不到字段：{field}。")

    selected = table.filter(
        pc.equal(
            table["asset"], pa.scalar(asset, type=table.schema.field("asset").type)
        )
    )
    if selected.num_rows == 0:
        raise ValueError(f"宇宙表中找不到标的：{asset}。")

    result = pd.Series(
        selected[field].to_pylist(),
        index=pd.DatetimeIndex(selected["timestamp"].to_pylist(), name="timestamp"),
        name=f"{asset}.{field}",
    )
    return result.sort_index()
