"""现金和净值图说明的演示格式。"""


def _format_cash(value: float) -> str:
    """仅格式化用户传入的现金，不进行指标计算。"""
    return f"{value:,.2f}"


def _format_demo_equity(summary: str, frequency: str, points: int) -> str:
    """生成净值图占位说明。"""
    return (
        f"[DEMO] 净值图按 {frequency} 展示，共 {points} 个观测点。尚未绘图。\n"
        f"以下指标按日计算。\n{summary}"
    )
