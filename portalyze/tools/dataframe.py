"""将宇宙表转换为 Pandas DataFrame。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .._errors.dependencies import _pandas_install_hint

if TYPE_CHECKING:
    import pandas as pd
    import pyarrow as pa


def _to_dataframe(table: pa.Table) -> pd.DataFrame:
    """按宇宙表原有顺序返回全部行列，保留 Arrow 类型和空值。

    每行仍对应一个时点和一个标的，timestamp 和 asset 都保留为普通列。
    """
    with _pandas_install_hint(feature="DataFrame 转换"):
        import pandas as pd

    return table.to_pandas(ignore_metadata=True, types_mapper=pd.ArrowDtype)
