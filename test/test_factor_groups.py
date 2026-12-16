"""给定每日股票池，核对分组、日历和留给持有期计算的行号。"""

from datetime import date, datetime

import pyarrow as pa
import pytest

from portalyze._errors.research import _require_research_schedule
from portalyze.tools.research import _group_by_factor, _snapshot_indices


def test_groups_keep_original_rows_and_ignore_quantity() -> None:
    day = date(2026, 1, 30)
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30, 15)] * 5,
            "asset": ["C", "A", "D", "B", "E"],
            "quantity": [0, 0, 0, 0, 1],
            "score": [2, 1, 3, 2, None],
        }
    )
    (rows,) = _snapshot_indices(table).values()
    groups = _group_by_factor(table, {day: rows}, "score", 2, 1, "d")
    assert groups.members["asset"].to_pylist() == ["A", "B", "C", "D"]
    assert groups.members["weight"].to_pylist() == [0.5] * 4
    assert groups.portfolios == {day: [{1: 0.5, 3: 0.5}, {0: 0.5, 2: 0.5}]}
    assert groups.schedule["valid"].to_pylist() == [4]


def test_signal_only_forms_on_scored_days() -> None:
    days = [date(2026, 1, d) for d in (5, 6, 7)]
    daily = {day: [i] for i, day in enumerate(days)}
    table = pa.table(
        {
            "timestamp": [datetime(d.year, d.month, d.day) for d in days],
            "asset": ["A", "B", "C"],
            "score": [0.0, float("inf"), 1.0],
        }
    )
    groups = _group_by_factor(table, daily, "score", 1, 1, "signal")
    assert list(groups.portfolios) == [days[0], days[2]]
    assert groups.schedule["status"].to_pylist() == [
        "formed",
        "not_scheduled",
        "formed",
    ]
    _require_research_schedule(groups.schedule)


def test_missing_month_does_not_extend_holding_period() -> None:
    dates = [date(2026, 1, 30), date(2026, 3, 31)]
    table = pa.table(
        {
            "timestamp": [datetime(d.year, d.month, d.day) for d in dates],
            "asset": ["A", "B"],
            "score": [1, 2],
        }
    )
    daily = {day: [i] for i, day in enumerate(dates)}
    groups = _group_by_factor(table, daily, "score", 1, 1, "m")
    assert groups.schedule["status"].to_pylist() == [
        "formed",
        "missing_month",
        "formed",
    ]
    with pytest.raises(ValueError, match="2026-02.*missing_month"):
        _require_research_schedule(groups.schedule)
