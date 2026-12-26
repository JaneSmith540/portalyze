"""现金金额的显示格式。"""


def _format_cash(value: float) -> str:
    """仅格式化用户传入的现金，不进行指标计算。"""
    return f"{value:,.2f}"
