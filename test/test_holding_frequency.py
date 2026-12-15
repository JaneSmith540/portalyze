"""按完整观测日历或实际评分日选择研究组合的分组时点。"""

from datetime import datetime, timezone

import pyarrow as pa
import pytest

from portalyze import Portfolio


def _portfolio(
    times: list[datetime], scores: list[float | None] | None = None
) -> Portfolio:
    table = pa.table(
        {
            "timestamp": times,
            "asset": ["A"] * len(times),
            "score": list(range(len(times))) if scores is None else scores,
        }
    )
    return Portfolio(table, timezone="America/New_York")


@pytest.mark.parametrize(
    ("frequency", "indices"), [("2d", [2, 4]), ("5d", [5]), ("20d", [])]
)
def test_count_observation_days_including_days_without_scores(
    frequency: str, indices: list[int]
) -> None:
    """第 2 天有两次快照，第 3 天无评分。按 2d 分组时，第 5 天不单独成期。"""
    times = [
        datetime(2026, 1, 2, 16),
        datetime(2026, 1, 5, 10),
        datetime(2026, 1, 5, 16),
        datetime(2026, 1, 6, 16),
        datetime(2026, 1, 7, 16),
        datetime(2026, 1, 8, 16),
    ]
    p = _portfolio(times, [1, 1, 1, None, 1, 1])
    rows = p.holdings.group_by_factor(
        factor="score", groups=1, frequency=frequency
    ).members
    assert rows["timestamp"].to_pylist() == [times[i] for i in indices]


@pytest.mark.parametrize(
    ("frequency", "indices"),
    [("1m", [0, 2, 4, 5]), ("2m", [2, 5]), ("3m", [4]), ("12m", [])],
)
def test_month_ends_use_last_observation_in_analysis_timezone(
    frequency: str, indices: list[int]
) -> None:
    """纽约当地分别为 12 月 31 日、1 月 30/31 日、2 月 28/29 日和 3 月 27 日。"""
    times = [
        datetime(2024, 1, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 1, 30, 21, tzinfo=timezone.utc),
        datetime(2024, 2, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 2, 29, 1, tzinfo=timezone.utc),
        datetime(2024, 3, 1, 1, tzinfo=timezone.utc),
        datetime(2024, 3, 27, 20, tzinfo=timezone.utc),
    ]
    p = _portfolio(times)
    rows = p.holdings.group_by_factor(
        factor="score", groups=1, frequency=frequency
    ).members
    assert rows["timestamp"].to_pylist() == [times[i] for i in indices]


def test_missing_target_month_does_not_shift_later_groups() -> None:
    """从 11 月起每两个月分组。2 月缺失，下一次仍在 4 月。"""
    times = [
        datetime(2023, 11, 15),
        datetime(2023, 12, 29),
        datetime(2024, 1, 31),
        datetime(2024, 3, 29),
        datetime(2024, 4, 30),
        datetime(2024, 5, 31),
    ]
    p = _portfolio(times)
    study = p.holdings.group_by_factor(factor="score", groups=1, frequency="2m")
    assert study.members["timestamp"].to_pylist() == [times[1], times[4]]
    missing = study.schedule.to_pylist()[3]
    assert missing["month"] == "2024-02" and missing["date"] is None
    assert missing["status"] == "missing_month"
    with pytest.raises(ValueError, match="2024-02"):
        study.performance(forward_return="ret")


def test_unavailable_scores_are_reported_and_do_not_extend_the_holding_period() -> None:
    times = [datetime(2026, 1, d) for d in (5, 6, 7)]
    p = _portfolio(times, [1.0, None, 0.1])
    with pytest.warns(UserWarning, match="2026-01-06"):
        study = p.holdings.group_by_factor(factor="score", groups=1, frequency="1d")
    assert study.schedule["status"].to_pylist() == ["formed", "no_signal", "formed"]
    assert study.schedule["valid"].to_pylist() == [1, 0, 1]
    with pytest.raises(ValueError, match="2026-01-06.*no_signal"):
        study.performance(forward_return="ret")


@pytest.mark.filterwarnings("error::UserWarning")
def test_signal_uses_only_finite_day_end_scores() -> None:
    """8 月起截取季频样例，仍选 9 月底。盘中有分但日末缺失时不分组。"""
    times = [
        datetime(2014, 8, 29, 10),
        datetime(2014, 8, 29, 16),
        datetime(2014, 9, 30, 16),
        datetime(2014, 10, 31, 16),
        datetime(2014, 11, 28, 16),
        datetime(2014, 12, 31, 16),
    ]
    p = _portfolio(times, [0.8, None, 0.0, float("inf"), float("nan"), 0.7])
    rows = p.holdings.group_by_factor(
        factor="score", groups=1, frequency="signal"
    ).members
    assert rows["timestamp"].to_pylist() == [times[2], times[5]]


def test_signal_warns_when_too_few_stocks_have_scores() -> None:
    p = _portfolio([datetime(2024, 1, 30), datetime(2024, 1, 31)], [None, 0.5])
    with pytest.warns(UserWarning, match="2024-01-31 有 1 只") as caught:
        groups = p.holdings.group_by_factor("score", groups=2, frequency="signal")
    assert groups.members.num_rows == 0
    assert "没有可展示的分组" in str(groups)
    assert "2024-01-30" not in str(caught[0].message)


def test_ambiguous_local_timestamp_requires_explicit_timezone() -> None:
    p = _portfolio([datetime(2024, 11, 3, 1, 30)])
    with pytest.raises(ValueError, match="夏令时"):
        p.holdings.group_by_factor(factor="score", groups=1, frequency="1d")
