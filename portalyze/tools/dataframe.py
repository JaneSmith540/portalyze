"""将宇宙表转换为 Pandas DataFrame。"""

import pandas as pd
import pyarrow as pa


def _to_dataframe(table: pa.Table) -> pd.DataFrame:
    """按宇宙表原有顺序返回全部行列，保留 Arrow 类型和空值。

    每行仍对应一个时点和一个标的，timestamp 和 asset 都保留为普通列。
    """
    return table.to_pandas(ignore_metadata=True, types_mapper=pd.ArrowDtype)
