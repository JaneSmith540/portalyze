"""预览原始宇宙表和观测日期。"""

from datetime import date

import pandas as pd

from ._errors.parameters import _require_preview_rows
from ._errors.time import _require_include_partial
from .catalog import _render_catalog
from .tools.account import _observation_dates, _read_universe
from .tools.data import _AnalysisData
from .tools.dataframe import _to_dataframe
from .tools.time import _Frequency


class _View:
    """通过 p.view 查看原始记录，无需计算每日账户。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def head(self, n: int = 5) -> pd.DataFrame:
        """返回前 n 行的 DataFrame，保留原始行列顺序和缺失值。

        n 必须是非负整数。传入 0 时只保留列，超过总行数时返回全部记录。
        """
        _require_preview_rows(n)
        table = _read_universe(self._data.universe)
        return _to_dataframe(table.slice(0, min(n, table.num_rows)))

    def all(self) -> pd.DataFrame:
        """返回完整宇宙表的 DataFrame，保留原始行列顺序和缺失值。"""
        return _to_dataframe(_read_universe(self._data.universe))

    def dates(
        self, *, frequency: str = "1d", include_partial: bool = True
    ) -> tuple[date, ...]:
        """返回分析时区下各期最后一个观测日，只需要 timestamp 列。

        Nd 表示每 N 个观测日，1m 取各自然月的最后一个观测日。
        include_partial=False 时省略未满 N 日或尚未确认结束的尾月。
        """
        schedule = _Frequency(frequency)
        _require_include_partial(include_partial)
        dates = _observation_dates(self._data)
        ends = schedule.end_indices(dates, include_partial=include_partial)
        return tuple(dates[i] for i in ends)

    def list(self, topic: str | None = None) -> None:
        """查看预览功能，或用 p.view.list("head") 查询参数和示例。"""
        print(_render_catalog(topic, scope="view"))
