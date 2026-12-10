"""在计算与绘图入口之间共享读取后的数据和账户序列。"""

from functools import cached_property

import pyarrow as pa

from .account import _build_daily_equity, _DailyEquity, _read_universe
from .data import _AnalysisData


class _AnalysisContext:
    """缓存同一个 Portfolio 的输入表和每日账户结果。"""

    def __init__(self, data: _AnalysisData) -> None:
        self.data = data

    @cached_property
    def table(self) -> pa.Table:
        """只读取一次原始宇宙表，供各平级入口共用。"""
        return _read_universe(self.data.universe)

    @cached_property
    def daily_equity(self) -> tuple[_DailyEquity, ...]:
        """只重建一次账户序列。"""
        return _build_daily_equity(self.data, self.table)
