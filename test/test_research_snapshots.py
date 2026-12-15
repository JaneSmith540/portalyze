"""核对研究股票池的时点和标的，不依赖账户或跨日持仓连续性。"""

from datetime import datetime

import pyarrow as pa
import pytest

from portalyze import Portfolio


def test_universe_can_change_without_affecting_previous_groups() -> None:
    """上期 A 消失，本期 C 新增。无需清仓记录，也不能回头剔除 A。"""
    first, second = datetime(2024, 1, 31), datetime(2024, 2, 29)
    table = pa.table(
        {
            "timestamp": [second, first, first, second],
            "asset": ["B", "B", "A", "C"],
            "score": [1, 2, 1, 2],
        }
    )
    rows = (
        Portfolio(table)
        .research.group_by_factor(factor="score", groups=2, frequency="1m")
        .members
    )
    assert rows["timestamp"].to_pylist() == [first, first, second, second]
    assert rows["asset"].to_pylist() == ["A", "B", "B", "C"]
    assert rows["group"].to_pylist() == ["D1", "D2"] * 2


def test_last_snapshot_preserves_nanoseconds_and_timezone() -> None:
    """最后两份快照仅差一纳秒。同一天只采用最后一份的股票和评分。"""
    times = pa.array([2, 1, 1], type=pa.timestamp("ns", tz="America/New_York"))
    table = pa.table({"timestamp": times, "asset": ["A", "B", "A"], "score": [2, 3, 1]})
    rows = (
        Portfolio(table)
        .research.group_by_factor(factor="score", groups=1, frequency="1d")
        .members
    )
    assert rows["timestamp"].type.equals(times.type)
    assert rows["timestamp"].cast(pa.int64()).to_pylist() == [2]
    assert rows["factor_value"].to_pylist() == [2]


@pytest.mark.parametrize(
    ("times", "assets", "message"),
    [
        ([], [], "空"),
        ([None], ["A"], "timestamp"),
        ([1], [None], "asset"),
        ([1], [" "], "asset"),
        ([1, 1], ["A", "A"], "重复"),
    ],
)
def test_invalid_snapshot_keys(
    times: list[int | None], assets: list[str | None], message: str
) -> None:
    table = pa.table(
        {
            "timestamp": pa.array(times, type=pa.timestamp("us")),
            "asset": pa.array(assets, type=pa.string()),
            "score": [0.5] * len(times),
        }
    )
    with pytest.raises(ValueError, match=message):
        Portfolio(table).research.group_by_factor(
            factor="score", groups=1, frequency="1d"
        )
