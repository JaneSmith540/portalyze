"""核对各时点的持仓明细和包含空仓时点的原始时间轴。"""

from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import cast

import pyarrow as pa
import pytest

from portalyze import Portfolio


@pytest.mark.parametrize("suffix", ["csv", "parquet"])
def test_closed_positions_drop_out_but_equity_keeps_cash_flows(suffix: str) -> None:
    sample = Path(__file__).resolve().parents[1] / "docs" / f"exampla.{suffix}"
    p = Portfolio(sample, initial_cash=100_000)
    snapshots = p.research._snapshots()

    times = cast(list[datetime], snapshots.timestamps.to_pylist())
    counts = Counter(cast(list[datetime], snapshots.positions["timestamp"].to_pylist()))
    assert [t.day for t in times] == [1, 2, 3, 4, 7]
    assert [counts[t] for t in times] == [2, 2, 1, 0, 0]
    assert p.equity()["cash"].to_pylist() == [91_000, 91_000, 97_120, 100_090, 100_090]
    assert p.returns() == pytest.approx(0.0009)


def test_intraday_positions_keep_original_columns_and_factor_nulls() -> None:
    """同一时点保留 B、A 的输入顺序，间隔一纳秒的快照也分别处理。"""
    times = pa.array([2, 1, 3, 1, 2], type=pa.timestamp("ns", tz="America/New_York"))
    table = pa.table(
        {
            "timestamp": times,
            "asset": ["A", "B", "A", "A", "B"],
            "quantity": [2, 1, 0, 3, 0],
            "score": [0.8, None, 0.4, 0.7, 0.6],
            "industry": ["X", "Y", "X", "X", "Y"],
        }
    )
    snapshots = Portfolio(table, initial_cash=1).research._snapshots()

    assert snapshots.timestamps.type.equals(times.type)
    assert snapshots.timestamps.cast(pa.int64()).to_pylist() == [1, 2, 3]
    assert snapshots.positions.equals(table.take([1, 3, 0]), check_metadata=True)


def test_all_cash_keeps_timestamps_and_empty_positions_schema() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 5), datetime(2026, 1, 6)],
            "asset": ["A", "A"],
            "quantity": [0, 0],
            "score": [0.5, None],
        }
    )
    snapshots = Portfolio(table, initial_cash=1).research._snapshots()

    assert snapshots.timestamps.equals(table["timestamp"])
    assert snapshots.positions.equals(table.slice(0, 0), check_metadata=True)


@pytest.mark.parametrize("quantity", [-1, None, float("nan"), float("inf"), True])
def test_invalid_quantity_cannot_be_silently_filtered(quantity: object) -> None:
    table = pa.table(
        {"timestamp": [datetime(2026, 1, 5)], "asset": ["A"], "quantity": [quantity]}
    )
    with pytest.raises(ValueError, match="quantity"):
        Portfolio(table, initial_cash=1).research._snapshots()


@pytest.mark.parametrize(
    ("times", "assets", "message"),
    [([1, 1], ["A", "A"], "重复"), ([1, 2], ["A", "B"], "缺少.*A")],
)
def test_snapshot_validation_includes_zero_quantity_rows(
    times: list[int], assets: list[str], message: str
) -> None:
    table = pa.table(
        {
            "timestamp": pa.array(times, type=pa.timestamp("us")),
            "asset": assets,
            "quantity": [1, 0],
        }
    )
    with pytest.raises(ValueError, match=message):
        Portfolio(table, initial_cash=1).research._snapshots()
