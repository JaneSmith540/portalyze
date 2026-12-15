"""从宇宙表提取各时点实际持有的标的，保留原始研究字段。"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import pyarrow as pa

from .._errors import universe as universe_errors
from .._errors.account import _require_complete_snapshot, _require_nonnegative_number


@dataclass(frozen=True)
class _HoldingSnapshots:
    """完整观测时间轴包含空仓时点，持仓明细只包含正持仓。"""

    timestamps: pa.ChunkedArray[pa.TimestampScalar]
    positions: pa.Table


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

    indices = pa.array(held_rows, type=pa.int64())
    return _HoldingSnapshots(times.take(first_rows), table.take(indices))
