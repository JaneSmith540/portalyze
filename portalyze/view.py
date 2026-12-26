"""按输入顺序预览原始宇宙表。"""

import pandas as pd

from ._errors.parameters import _require_preview_rows
from .catalog import _render_catalog
from .tools.account import _read_universe
from .tools.data import _AnalysisData
from .tools.dataframe import _to_dataframe


class _View:
    """通过 p.view 查看原始记录，无需计算每日账户。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def head(self, n: int = 5) -> pd.DataFrame:
        """返回前 n 行的 DataFrame，保留原始行列顺序和缺失值。

        n 必须是非负整数。传入 0 时只保留列，超过总行数时返回全部记录。
        """
        _require_preview_rows(n)
        table = _read_universe(self._data, raw=True)
        return _to_dataframe(table.slice(0, min(n, table.num_rows)))

    def all(self) -> pd.DataFrame:
        """返回完整宇宙表的 DataFrame，保留原始行列顺序和缺失值。"""
        return _to_dataframe(_read_universe(self._data, raw=True))

    def list(self, topic: str | None = None) -> None:
        """查看预览功能，或用 p.view.list("head") 查询参数和示例。"""
        print(_render_catalog(topic, scope="view"))
