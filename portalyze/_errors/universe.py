"""检查宇宙表中的列和标的，并给出对应提示。"""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pyarrow as pa


def _resolve_column_map(**columns: str) -> dict[str, str]:
    """校验各字段的来源，只保留与标准名不同的映射。"""
    for field, source in columns.items():
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"{field} 必须是非空的列名。")
    if len(set(columns.values())) != len(columns):
        raise ValueError("不同的标准字段不能使用同一列。")
    return {field: source for field, source in columns.items() if field != source}


def _require_mapped_columns(names: Sequence[str], column_map: dict[str, str]) -> None:
    _require_unique_columns(names)
    for field, source in column_map.items():
        if source not in names:
            raise ValueError(f"宇宙表中找不到 {field} 指定的列：{source}。")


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


def _require_universe_path(value: object) -> str | Path:
    if not isinstance(value, (str, Path)):
        raise TypeError("universe 接受 Parquet/CSV 文件路径或 pyarrow.Table。")
    return value


def _file_version(universe: object) -> tuple[int, ...] | None:
    if isinstance(universe, pa.Table):
        return None
    info = Path(_require_universe_path(universe)).stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _require_same_file(universe: object, version: tuple[int, ...] | None) -> None:
    if _file_version(universe) != version:
        raise ValueError("分组后宇宙表文件已变化，请重新分组后再计算收益。")


@contextmanager
def _csv_read_hint() -> Iterator[None]:
    """给 Arrow 的 CSV 读取错误补充排查提示。"""
    try:
        yield
    except pa.ArrowInvalid as exc:
        raise ValueError(f"CSV 读取失败，请核对字段类型和每行格式：{exc}") from exc


def _require_unique_columns(column_names: Sequence[str]) -> None:
    if len(column_names) != len(set(column_names)):
        raise ValueError("宇宙表不能包含重名列。")


def _require_csv_timestamp(is_timestamp: bool, column: str) -> None:
    if not is_timestamp:
        raise ValueError(
            f"CSV 的 {column} 须填写格式一致的 ISO 8601 时间，例如 "
            "2026-12-01T15:00:00+08:00；整列统一带时区或统一省略时区。"
        )


def _require_snapshot_table(
    column_names: Sequence[str], required_columns: Sequence[str], row_count: int
) -> None:
    """检查持仓快照的列和行数。"""
    _require_unique_columns(column_names)
    missing = [name for name in required_columns if name not in column_names]
    if missing:
        raise ValueError(f"宇宙表缺少必需列：{'、'.join(missing)}。")
    if row_count == 0:
        raise ValueError("宇宙表不能为空；纯现金日期也需提供零持仓的快照记录。")


def _require_arrow_timestamp(is_timestamp: bool) -> None:
    if not is_timestamp:
        raise ValueError("timestamp 必须为 Arrow timestamp 类型，不能使用日期字符串。")


def _require_row_timestamp(value: object, row_number: int) -> int:
    if not isinstance(value, int):
        raise ValueError(f"timestamp 第 {row_number} 行不能为空。")
    return value


def _require_row_asset(value: object, row_number: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"asset 第 {row_number} 行必须是非空字符串。")
    return value


def _require_unique_snapshot(
    key: tuple[int, str], seen: set[tuple[int, str]], row_number: int
) -> None:
    if key in seen:
        _, asset = key
        raise ValueError(
            f"存在重复的 timestamp、asset 组合：第 {row_number} 行 {asset}。"
        )


def _require_unambiguous_timestamp(local_time: datetime, row_number: int) -> None:
    first = local_time.replace(fold=0)
    second = local_time.replace(fold=1)
    if first.utcoffset() != second.utcoffset():
        raise ValueError(
            f"timestamp 第 {row_number} 行处于夏令时切换区间，"
            "请提供已明确时区的时间，避免歧义。"
        )


@contextmanager
def _timestamp_range_hint(row_number: int) -> Iterator[None]:
    """把时间转换溢出标到具体记录行。"""
    try:
        yield
    except OverflowError as exc:
        raise ValueError(f"timestamp 第 {row_number} 行超出支持的时间范围。") from exc
