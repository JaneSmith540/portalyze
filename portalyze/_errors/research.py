"""因子分组的数据检查和跳过日期的提示。"""

import math
import warnings
from datetime import date
from decimal import Decimal

import pyarrow as pa


def _require_numeric_column(table: pa.Table, column: str, label: str) -> None:
    if table.schema.get_field_index(column) < 0:
        raise ValueError(f"宇宙表中找不到{label}列 {column}。")
    dtype = table[column].type
    if not (
        pa.types.is_integer(dtype)
        or pa.types.is_floating(dtype)
        or pa.types.is_decimal(dtype)
        or pa.types.is_null(dtype)
    ):
        raise ValueError(f"{label}列 {column} 必须为数值列。")


def _require_weight_value(
    value: int | float | Decimal | None, day: date, asset: str, column: str
) -> float:
    number = float(value) if value is not None else math.nan
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{day} 标的 {asset} 的加权列 {column} 必须为有限正数。")
    return number


def _warn_skipped_groups(skipped: dict[date, int], groups: int, factor: str) -> None:
    """每次分组只提示一次，列举前三个有效评分不足的日期。"""
    if not skipped:
        return
    examples = "、".join(
        f"{day} 有 {count} 只" for day, count in list(skipped.items())[:3]
    )
    warnings.warn(
        f"因子 {factor} 有效评分不足 {groups} 只，未能分组的日期有 {len(skipped)} 个"
        f"（{examples}{'等' if len(skipped) > 3 else ''}）。",
        UserWarning,
        stacklevel=4,
    )


def _require_research_schedule(schedule: pa.Table) -> None:
    """缺少应调仓的信号时拒绝假设旧组合继续持有或全部转为现金。"""
    for row in schedule.to_pylist():
        if row["status"] in ("no_signal", "insufficient", "missing_month"):
            when = row["date"] or row["month"]
            raise ValueError(
                f"{when} 无法形成分组（{row['status']}），请检查评分或分组频率。"
            )
    if "formed" not in schedule["status"].to_pylist():
        raise ValueError("区间内没有可用于计算收益的分组日。")
