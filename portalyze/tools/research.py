"""按当期评分分档，再计算每档的初始权重。"""

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Literal, cast

import pyarrow as pa

from .._errors import universe as universe_errors
from .._errors.research import (
    _require_numeric_column,
    _require_weight_value,
    _warn_skipped_groups,
)


def _snapshot_indices(table: pa.Table) -> dict[int, list[int]]:
    """按原始时间戳归集行号，避免 Python datetime 丢失纳秒精度。"""
    universe_errors._require_snapshot_table(
        table.column_names, ("timestamp", "asset"), table.num_rows
    )
    times = table["timestamp"]
    universe_errors._require_arrow_timestamp(pa.types.is_timestamp(times.type))
    by_time: dict[int, list[int]] = defaultdict(list)
    for i, value in enumerate(times.cast(pa.int64()).to_pylist()):
        key = universe_errors._require_row_timestamp(value, i + 1)
        by_time[key].append(i)

    for timestamp, rows in by_time.items():
        seen: set[tuple[int, str]] = set()
        assets = table["asset"].take(rows).to_pylist()
        for i, asset in zip(rows, assets, strict=True):
            name = universe_errors._require_row_asset(asset, i + 1)
            key_pair = (timestamp, name)
            universe_errors._require_unique_snapshot(key_pair, seen, i + 1)
            seen.add(key_pair)
    return by_time


@dataclass(frozen=True)
class _Formations:
    members: pa.Table
    schedule: pa.Table
    # 每档按形成日的原表行号保存初始权重，持有期内无需重新取值。
    portfolios: dict[date, list[dict[int, float]]]


def _group_weights(
    table: pa.Table, members: list[int], day: date, weight_by: str | None
) -> dict[int, float]:
    if weight_by is None:
        return dict.fromkeys(members, 1.0 / len(members))

    values = table[weight_by].take(members).to_pylist()
    assets = cast(list[str], table["asset"].take(members).to_pylist())
    sizes = [
        _require_weight_value(value, day, asset, weight_by)
        for value, asset in zip(values, assets, strict=True)
    ]
    # 先缩放，避免多个很大的有限值相加时溢出。
    peak = max(sizes)
    scaled = [value / peak for value in sizes]
    total = math.fsum(scaled)
    return {row: size / total for row, size in zip(members, scaled, strict=True)}


def _group_by_factor(
    table: pa.Table,
    daily: dict[date, list[int]],
    factor: str,
    groups: int,
    interval: int,
    unit: Literal["d", "m", "signal"],
    weight_by: str | None = None,
) -> _Formations:
    """每个观测日都记录状态，只有分组成功时才生成标的明细。"""
    _require_numeric_column(table, factor, "因子")
    if weight_by is not None:
        _require_numeric_column(table, weight_by, "加权")
    scores = table[factor]
    floating = pa.types.is_floating(scores.type)
    month_ends = {d.year * 12 + d.month - 1: d for d in daily}
    first_month = next(iter(month_ends))
    ranked: list[int] = []
    labels: list[str] = []
    weights: list[float] = []
    skipped: dict[date, int] = {}
    portfolios: dict[date, list[dict[int, float]]] = {}
    calendar: list[tuple[str, date | None, int, int, str]] = []

    for n, (day, rows) in enumerate(daily.items(), start=1):
        values = scores.take(rows).to_pylist()
        valid = [
            j
            for j, value in enumerate(values)
            if value is not None and (not floating or math.isfinite(value))
        ]
        month = day.year * 12 + day.month - 1
        if unit == "signal":
            due = bool(valid)
        elif unit == "m":
            due = month_ends[month] == day and (month - first_month + 1) % interval == 0
        else:
            due = n % interval == 0

        if not due:
            status = "not_scheduled"
        elif len(valid) < groups:
            status = "insufficient" if valid else "no_signal"
            skipped[day] = len(valid)
        else:
            status = "formed"
        calendar.append((day.isoformat()[:7], day, len(rows), len(valid), status))
        if status != "formed":
            continue

        assets = table["asset"].take(rows).to_pylist()
        valid.sort(key=lambda j: (values[j], assets[j]))
        ordered = [rows[j] for j in valid]
        size, extra = divmod(len(ordered), groups)
        portfolios[day] = []
        start = 0
        for group in range(1, groups + 1):
            count = size + (group <= extra)
            batch = _group_weights(
                table, ordered[start : start + count], day, weight_by
            )
            portfolios[day].append(batch)
            start += count
            labels.extend([f"D{group}"] * count)
            weights.extend(batch.values())
        ranked.extend(ordered)

    if unit == "m":
        # 整月缺失时只记录月份，不能凭空补出一个交易日。
        for month in range(first_month + interval - 1, max(month_ends) + 1, interval):
            if month not in month_ends:
                year, m = divmod(month, 12)
                calendar.append(
                    (f"{year:04d}-{m + 1:02d}", None, 0, 0, "missing_month")
                )
        calendar.sort(key=lambda row: row[0])
    _warn_skipped_groups(skipped, groups, factor)
    rows_taken = pa.array(ranked, type=pa.int64())
    members = pa.Table.from_arrays(
        [
            table["timestamp"].take(rows_taken),
            table["asset"].take(rows_taken),
            scores.take(rows_taken),
            pa.array(labels, type=pa.string()),
            pa.array(weights, type=pa.float64()),
        ],
        names=["timestamp", "asset", "factor_value", "group", "weight"],
    )
    months, dates, counts, coverage, statuses = zip(*calendar, strict=True)
    schedule = pa.table(
        {
            "month": months,
            "date": pa.array(dates, type=pa.date32()),
            "candidates": counts,
            "valid": coverage,
            "status": statuses,
        }
    )
    return _Formations(members, schedule, portfolios)
