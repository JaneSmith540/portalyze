"""计算入口：返回结构化的初始分配结果。"""

import pyarrow as pa

from .tools.data import _AnalysisData


class _Calculate:
    """由 Portfolio 自动创建的内部计算入口。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def summary(self) -> pa.Table:
        """分组后返回每期各组的分配汇总；未分组时仅展示账户初始化信息。"""
        if self._data.grouping is not None:
            return self._data.grouping.summary
        return pa.table(
            {
                "mode": [self._data.mode],
                "initial_value": [self._data.initial_value],
                "input_type": [type(self._data.universe).__name__],
                "status": ["[DEMO] 尚未按因子分组，仅显示账户初始化信息"],
            }
        )

    def weights(self) -> pa.Table:
        """返回各标的所属组、组内权重、全账户权重和初始资金份额。"""
        if self._data.grouping is None:
            raise ValueError("请先调用 group_by_factor()，再查看等权分配结果")
        return self._data.grouping.weights
