"""数据工具 demo：保存共享输入，暂不规定宇宙表的正式格式。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class _AnalysisData:
    """同一个 Portfolio 的功能入口共用这份输入。"""

    universe: object
    initial_cash: float


def _describe_universe(universe: object) -> str:
    """只描述输入类型，不读取文件或推断数据内容。"""
    return f"宇宙表输入类型：{type(universe).__name__}（未读取）"
