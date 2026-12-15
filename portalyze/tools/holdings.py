"""从宇宙表提取各时点实际持有的标的，保留原始研究字段。"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

import pyarrow as pa

from .._errors import universe as universe_errors
from .._errors.account import _require_complete_snapshot, _require_nonnegative_number
from .._errors.holdings import _require_factor_column, _warn_skipped_groups


@dataclass(frozen=True)
class _HoldingSnapshots:
    """完整观测时间轴包含空仓时点，持仓明细只包含正持仓。"""

    timestamps: pa.ChunkedArray[pa.TimestampScalar]
    positions: pa.Table
    source_rows: list[int]  # 每个时点的首行在原表中的行号，用于时间校验提示
    offsets: list[int]  # 第 i 个时点的持仓位于 [offsets[i], offsets[i + 1])


def _extract_holdings(table: pa.Table) -> _HoldingSnapshots:
    """按时点升序提取持仓，同一时点按原表顺序保留各标的。"""
    universe_errors._require_snapshot_table(
        table.column_names, ("timestamp", "asset", "quantity"), table.num_rows
    )
    times = table["timestamp"]
    universe_errors._require_arrow_timestamp(pa.types.is_timestamp(times.type))

    # 用原始整数时间分组，避免转为 Python datetime 时丢失纳秒精度。
    by_time: dict[int, list[int]] = defaultdict(list)
    for i, value in enumerate(times.cast(pa.int64()).to_pylist()):
        key = universe_errors._require_row_timestamp(value, i + 1)
        by_time[key].append(i)

    first_rows: list[int] = []
    held_rows: list[int] = []
    offsets = [0]
    missing: set[str] = set()
    for timestamp in sorted(by_time):
        rows = by_time[timestamp]
        first_rows.append(rows[0])
        assets = table["asset"].take(rows).to_pylist()
        quantities = table["quantity"].take(rows).to_pylist()
        seen: set[tuple[int, str]] = set()
        current: set[str] = set()
        for i, asset, quantity in zip(rows, assets, quantities, strict=True):
            name = universe_errors._require_row_asset(asset, i + 1)
            key_pair = (timestamp, name)
            universe_errors._require_unique_snapshot(key_pair, seen, i + 1)
            seen.add(key_pair)
            # 上期的持仓本期必须有记录，包含已清仓的零数量记录。
            missing.discard(name)
            if _require_nonnegative_number(quantity, f"quantity 第 {i + 1} 行") > 0:
                held_rows.append(i)
                current.add(name)
        _require_complete_snapshot(missing)
        missing = current
        offsets.append(len(held_rows))

    indices = pa.array(held_rows, type=pa.int64())
    return _HoldingSnapshots(
        times.take(first_rows),
        table.take(indices),
        [i + 1 for i in first_rows],
        offsets,
    )


def _group_by_factor(
    snapshots: _HoldingSnapshots, indices: dict[date, int], factor: str, groups: int
) -> pa.Table:
    """只给分组时点的有效持仓分档。余数从最低档开始每档多分一只。"""
    positions = snapshots.positions
    _require_factor_column(positions, factor)
    scores = positions[factor]
    floating = pa.types.is_floating(scores.type)
    ranked: list[int] = []
    labels: list[str] = []
    weights: list[float] = []
    skipped: dict[date, int] = {}
    for day, i in indices.items():
        start, stop = snapshots.offsets[i : i + 2]
        values = scores.slice(start, stop - start).to_pylist()
        valid = [
            j
            for j, value in enumerate(values)
            if value is not None and (not floating or math.isfinite(value))
        ]
        if len(valid) < groups:
            skipped[day] = len(valid)
            continue

        assets = positions["asset"].slice(start, stop - start).to_pylist()
        valid.sort(key=lambda j: (values[j], assets[j]))
        ranked.extend(start + j for j in valid)
        size, extra = divmod(len(valid), groups)
        for group in range(1, groups + 1):
            count = size + (group <= extra)
            labels.extend([f"D{group}"] * count)
            weights.extend([1.0 / count] * count)

    _warn_skipped_groups(skipped, groups, factor)
    rows = pa.array(ranked, type=pa.int64())
    return pa.Table.from_arrays(
        [
            positions["timestamp"].take(rows),
            positions["asset"].take(rows),
            scores.take(rows),
            pa.array(labels, type=pa.string()),
            pa.array(weights, type=pa.float64()),
        ],
        names=["timestamp", "asset", "factor_value", "group", "weight"],
    )
