"""按持仓的完整观测序列和分析时区选择分组时点。"""

from datetime import datetime, timezone

import pyarrow as pa
import pytest

from portalyze import Portfolio


def _portfolio(times: list[datetime], quantities: list[int]) -> Portfolio:
    table = pa.table(
        {
            "timestamp": times,
            "asset": ["A"] * len(times),
            "quantity": quantities,
            "score": list(range(len(times))),
        }
    )
    return Portfolio(table, initial_cash=1, timezone="America/New_York")


@pytest.mark.parametrize(
    ("frequency", "indices"), [("2d", [2, 4]), ("5d", [5]), ("20d", [])]
)
def test_count_observation_days_including_cash_days(
    frequency: str, indices: list[int]
) -> None:
    """第 2 天有两次快照，第 3 天空仓。按 2d 分组时，第 5 天不单独成期。"""
    times = [
        datetime(2026, 1, 2, 16),
        datetime(2026, 1, 5, 10),
        datetime(2026, 1, 5, 16),
        datetime(2026, 1, 6, 16),
        datetime(2026, 1, 7, 16),
        datetime(2026, 1, 8, 16),
    ]
    p = _portfolio(times, [1, 1, 1, 0, 1, 1])
    rows = p.holdings.group_by_factor(factor="score", groups=1, frequency=frequency)
    assert rows["timestamp"].to_pylist() == [times[i] for i in indices]


def test_month_ends_use_last_observation_in_analysis_timezone() -> None:
    """纽约当地分别为 12 月 31 日、1 月 30/31 日、2 月 28/29 日和 3 月 27 日。"""
    times = [
        datetime(2024, 1, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 1, 30, 21, tzinfo=timezone.utc),
        datetime(2024, 2, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 2, 29, 1, tzinfo=timezone.utc),
        datetime(2024, 3, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 3, 27, 20, tzinfo=timezone.utc),
    ]
    p = _portfolio(times, [1] * len(times))
    rows = p.holdings.group_by_factor(factor="score", groups=1, frequency="1m")
    assert rows["timestamp"].to_pylist() == [times[i] for i in (0, 2, 4, 5)]


def test_ambiguous_local_timestamp_requires_explicit_timezone() -> None:
    p = _portfolio([datetime(2024, 11, 3, 1, 30)], [1])
    with pytest.raises(ValueError, match="夏令时"):
        p.holdings.group_by_factor(factor="score", groups=1, frequency="1d")
