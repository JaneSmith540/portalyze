"""账户各功能入口共用的输入。"""

from dataclasses import dataclass, field
from pathlib import Path

import pyarrow as pa


@dataclass(frozen=True)
class _AnalysisData:
    """同一个 Portfolio 的功能入口共用这份输入。"""

    universe: str | Path | pa.Table
    initial_cash: float | None
    timezone: str = "Asia/Shanghai"
    column_map: dict[str, str] = field(default_factory=dict)
    wide: str | None = None


def _describe_universe(universe: object) -> str:
    """只描述输入类型，不读取文件或推断数据内容。"""
    return f"宇宙表输入类型：{type(universe).__name__}（未读取）"
