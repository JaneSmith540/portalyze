"""将宇宙表中单个标的的字段转换为 Pandas Series。"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pyarrow as pa
import pyarrow.compute as pc

from .._errors.dependencies import _pandas_install_hint
from .._errors.universe import _require_asset_rows, _require_universe_columns

if TYPE_CHECKING:
    import pandas as pd


def _to_series(table: pa.Table, asset: str, field: str) -> pd.Series:
    """按 timestamp 排序并保留空值，返回指定标的字段的 Series。"""
    with _pandas_install_hint(feature="Series 转换"):
        import pandas as pd

    _require_universe_columns(table.column_names, field)
    selected = table.filter(
        pc.equal(
            table["asset"], pa.scalar(asset, type=table.schema.field("asset").type)
        )
    )
    _require_asset_rows(selected.num_rows, asset)

    result = pd.Series(
        selected[field].to_pylist(),
        index=pd.DatetimeIndex(selected["timestamp"].to_pylist(), name="timestamp"),
        name=f"{asset}.{field}",
    )
    return result.sort_index()
