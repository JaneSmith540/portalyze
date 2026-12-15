"""因子分组的数据检查和跳过日期的提示。"""

import warnings
from datetime import date

import pyarrow as pa


def _require_factor_column(table: pa.Table, factor: str) -> None:
    if factor not in table.column_names:
        raise ValueError(f"宇宙表中找不到因子列 {factor}。")
    dtype = table[factor].type
    if not (
        pa.types.is_integer(dtype)
        or pa.types.is_floating(dtype)
        or pa.types.is_decimal(dtype)
        or pa.types.is_null(dtype)
    ):
        raise ValueError(f"因子列 {factor} 必须为数值列。")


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
