"""用已知价格和收益核对各档的持有期表现。"""

from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pytest

from portalyze import Portfolio


def test_printable_groups_and_returns_without_initial_cash() -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/examples/factors.csv"
    groups = Portfolio(sample).research.group_by_factor(
        "score", groups=5, frequency="1m"
    )
    assert "weight" in str(groups)
    assert groups.members.num_rows == 20
    assert groups.schedule["status"].to_pylist() == ["formed", "formed"]

    result = groups.performance(price="adj_close")
    output = str(result)
    assert "-2.00%" in output and "3.00%" in output
    assert "H-L" in output and "5.00%" in output
    assert result.periods["return"].to_pylist() == pytest.approx(
        [-0.02, -0.01, 0, 0.01, 0.03, 0.05]
    )


def test_incomplete_period_is_clear_when_printing() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30)],
            "asset": ["A"],
            "score": [1],
            "price": [5],
        }
    )
    groups = Portfolio(table).research.group_by_factor(
        "score", groups=1, frequency="1m"
    )
    result = groups.performance(price="price")
    assert result.periods.num_rows == 0
    assert "暂无完整持有期" in str(result)


def test_deciles_drift_and_rebalance_after_settlement() -> None:
    """每档买两只。第三天排名反转，当天收盘先结算原组合。"""
    days = [datetime(2026, 1, day) for day in (5, 6, 7, 8)]
    ranks = list(range(20))
    prices = [
        [100.0] * 20,
        [99.0, 99.0] + [100.0] * 16 + [104.0, 100.0],
        [99.0, 99.0] + [100.0] * 18,
        [108.9, 108.9] + [100.0] * 18,
    ]
    table = pa.table(
        {
            "timestamp": [d for d in days for _ in ranks],
            "asset": [f"A{i:02}" for i in ranks] * 4,
            "score": ranks + [None] * 20 + ranks[::-1] * 2,
            "price": [price for row in prices for price in row],
        }
    )
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=10, frequency="signal"
    )
    result = study.performance(price="price")
    assert result.daily is not None
    daily = {(r["date"], r["group"]): r for r in result.daily.to_pylist()}
    first, second, third, last = [d.date() for d in days]
    assert daily[first, "D10"]["nav"] == 1
    assert daily[second, "D1"]["return"] == pytest.approx(-0.01)
    assert daily[second, "D10"]["return"] == pytest.approx(0.02)
    assert daily[second, "H-L"]["return"] == pytest.approx(0.03)
    assert daily[second, "H-L"]["nav"] is None
    # D10 两只股票都回到 100，份额不变才能恰好回到净值 1。
    assert daily[third, "D10"]["nav"] == pytest.approx(1)
    assert daily[last, "D10"]["return"] == pytest.approx(0.10)
    periods = {(r["start_date"], r["group"]): r for r in result.periods.to_pylist()}
    assert periods[first, "D10"]["end_date"] == third
    assert periods[first, "H-L"]["return"] == pytest.approx(0.01)
    assert periods[third, "D10"]["nav"] == pytest.approx(1.10)


def test_delisting_proceeds_stay_in_cash() -> None:
    """A 的收益已包含退市结算。余款 0.3 留作现金，只有 B 的 0.5 再涨 10%。"""
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, d) for d in (5, 6, 7) for _ in range(4)],
            "asset": list("ABCD") * 2 + list("BCDE"),
            "score": [1, 2, 3, 4] + [None] * 4 + [2, 3, 4, 5],
            "ret": [None] * 4 + [-0.4, 0, 0, 0] + [0.1, 0, 0, None],
            "exit": [False] * 4 + [True] + [False] * 7,
        }
    )
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=2, frequency="signal"
    )
    result = study.performance(daily_return="ret", delisted="exit")
    assert result.daily is not None
    low = [r for r in result.daily.to_pylist() if r["group"] == "D1"]
    assert [r["nav"] for r in low] == pytest.approx([1, 0.80, 0.85])
    assert low[-1]["return"] == pytest.approx(0.85 / 0.80 - 1)


@pytest.mark.parametrize("missing_row", [True, False])
def test_missing_quote_does_not_remove_an_original_member(missing_row: bool) -> None:
    """持有期缺行或缺价都不能倒推剔除期初的 A。"""
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, d) for d in (5, 6, 7) for _ in range(2)],
            "asset": ["A", "B"] * 3,
            "score": [1, 2, None, None, 1, 2],
            "price": [100, 100, None, 101, 102, 103],
        }
    )
    if missing_row:
        table = table.take([0, 1, 3, 4, 5])
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=2, frequency="signal"
    )
    assert study.members["asset"].to_pylist() == ["A", "B", "A", "B"]
    with pytest.raises(ValueError) as exc:
        study.performance(price="price")
    assert "2026-01-06" in str(exc.value) and "A" in str(exc.value)


def test_forward_returns_belong_to_starting_members() -> None:
    """月末标签描述下月收益。D 到下月已不在表中，仍计入上期高分档。"""
    start, end = datetime(2024, 1, 31), datetime(2024, 2, 29)
    table = pa.table(
        {
            "timestamp": [start] * 4 + [end] * 4,
            "asset": list("ABCD") + list("ABCE"),
            "score": [1, 2, 3, 4, 4, 3, 2, 1],
            "ret_month": [-0.01, -0.03, 0.03, 0.01] + [None] * 4,
        }
    )
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=2, frequency="1m"
    )
    result = study.performance(forward_return="ret_month")
    assert result.daily is None
    assert result.periods.num_rows == 3
    rows = {r["group"]: r for r in result.periods.to_pylist()}
    assert rows["D1"]["start_date"] == start.date()
    assert rows["D1"]["end_date"] == end.date()
    assert rows["D1"]["return"] == pytest.approx(-0.02)
    assert rows["D2"]["return"] == pytest.approx(0.02)
    assert rows["H-L"]["return"] == pytest.approx(0.04)
    assert rows["H-L"]["nav"] is None


def test_zero_nav_does_not_hide_the_next_portfolios_return() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, d) for d in (5, 6, 7) for _ in range(2)],
            "asset": list("ABABAB"),
            "score": [1, 2, 2, 1, 2, 1],
            "ret": [None, None, -1.0, 0.0, 0.0, 0.10],
        }
    )
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=2, frequency="1d"
    )
    result = study.performance(daily_return="ret")
    assert result.daily is not None
    for output in (result.daily, result.periods):
        last = output.to_pylist()[-3:]
        assert last[0]["nav"] == 0
        assert last[0]["return"] == pytest.approx(0.10)
        assert last[-1]["return"] == pytest.approx(-0.10)


def test_delisting_on_rebalance_date_cannot_create_a_new_position() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, d) for d in (5, 6) for _ in range(2)],
            "asset": list("ABAB"),
            "score": [1, 2, 1, 2],
            "ret": [None, None, -0.5, 0.1],
            "exit": [False, False, True, False],
        }
    )
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=2, frequency="1d"
    )
    with pytest.raises(ValueError, match="2026-01-06.*A.*退市"):
        study.performance(daily_return="ret", delisted="exit")


def test_performance_requires_one_explicit_source() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 5)],
            "asset": ["A"],
            "score": [1],
        }
    )
    study = Portfolio(table).research.group_by_factor(
        factor="score", groups=1, frequency="1d"
    )
    with pytest.raises(ValueError, match="daily_return"):
        study.performance()
    with pytest.raises(ValueError, match="daily_return"):
        study.performance(price="price", daily_return="ret")
    with pytest.raises(ValueError, match="ret_month"):
        study.performance(forward_return="ret_month")
