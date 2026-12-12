"""检查宇宙表中的列和标的，并给出对应提示。"""

from collections.abc import Sequence


def _require_universe_columns(column_names: Sequence[str], field: str) -> None:
    """检查宇宙表的基础列和调用方指定的字段。"""
    if "timestamp" not in column_names or "asset" not in column_names:
        raise ValueError("宇宙表必须包含 timestamp 和 asset 列。")
    if field not in column_names:
        raise ValueError(f"宇宙表中找不到字段：{field}。")


def _require_asset_rows(row_count: int, asset: str) -> None:
    """检查指定标的是否至少匹配一行。"""
    if row_count == 0:
        raise ValueError(f"宇宙表中找不到标的：{asset}。")
