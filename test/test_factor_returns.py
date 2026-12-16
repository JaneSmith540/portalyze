"""直接给出各日的行号和分组，核对持有期收益与净值。"""

from datetime import date

import pyarrow as pa
import pytest

from portalyze._errors.factor_returns import _return_source
from portalyze.tools.factor_returns import _performance

FIRST, SECOND, THIRD, LAST = (date(2026, 1, day) for day in range(5, 9))


def test_deciles_drift_and_rebalance_after_settlement() -> None:
    """第三天调换高低档。先结算当日收益，次日才使用新分组。"""
    table = pa.table(
        {
            "asset": [f"A{i:02}" for i in range(20)] * 4,
            "price": [100.0] * 20
            + [99.0, 99.0]
            + [100.0] * 16
            + [104.0, 100.0]
            + [99.0, 99.0]
            + [100.0] * 18
            + [108.9, 108.9]
            + [100.0] * 18,
        }
    )
    daily = {
        day: list(range(i * 20, i * 20 + 20))
        for i, day in enumerate((FIRST, SECOND, THIRD, LAST))
    }
    portfolios = {
        FIRST: [{i: 0.5, i + 1: 0.5} for i in range(0, 20, 2)],
        THIRD: [{i: 0.5, i + 1: 0.5} for i in range(58, 39, -2)],
        LAST: [{i: 0.5, i + 1: 0.5} for i in range(78, 59, -2)],
    }
    result = _performance(
        table,
        daily,
        portfolios,
        price="price",
        daily_return=None,
        forward_return=None,
        delisted=None,
    )
    assert result.daily is not None
    rows = {(r["date"], r["group"]): r for r in result.daily.to_pylist()}
    assert rows[FIRST, "D10"]["nav"] == 1
    assert rows[SECOND, "D1"]["return"] == pytest.approx(-0.01)
    assert rows[SECOND, "D10"]["return"] == pytest.approx(0.02)
    assert rows[SECOND, "H-L"]["return"] == pytest.approx(0.03)
    assert rows[SECOND, "H-L"]["nav"] is None
    # D10 两只股票都回到 100，期间不重置权重才能恰好回到净值 1。
    assert rows[THIRD, "D10"]["nav"] == pytest.approx(1)
    assert rows[LAST, "D10"]["return"] == pytest.approx(0.10)
    periods = {(r["start_date"], r["group"]): r for r in result.periods.to_pylist()}
    assert periods[FIRST, "D10"]["end_date"] == THIRD
    assert periods[FIRST, "H-L"]["return"] == pytest.approx(0.01)
    assert periods[THIRD, "D10"]["nav"] == pytest.approx(1.10)


def test_delisting_proceeds_stay_in_cash() -> None:
    """A 退市结算后余款 0.3 留作现金，下一天只有 B 的 0.5 涨 10%。"""
    table = pa.table(
        {
            "asset": list("ABABB"),
            "ret": [None, None, -0.4, 0.0, 0.1],
            "exit": [False, False, True, False, False],
        }
    )
    result = _performance(
        table,
        {FIRST: [0, 1], SECOND: [2, 3], THIRD: [4]},
        {FIRST: [{0: 0.5, 1: 0.5}], THIRD: [{4: 1.0}]},
        price=None,
        daily_return="ret",
        forward_return=None,
        delisted="exit",
    )
    assert result.daily is not None
    rows = [r for r in result.daily.to_pylist() if r["group"] == "D1"]
    assert [r["nav"] for r in rows] == pytest.approx([1, 0.80, 0.85])
    assert rows[-1]["return"] == pytest.approx(0.85 / 0.80 - 1)


@pytest.mark.parametrize("rows", [[], [1]])
def test_missing_row_or_quote_is_reported(rows: list[int]) -> None:
    table = pa.table({"asset": ["A", "A"], "price": [100, None]})
    with pytest.raises(ValueError, match="2026-01-06.*A.*price"):
        _performance(
            table,
            {FIRST: [0], SECOND: rows},
            {FIRST: [{0: 1.0}]},
            price="price",
            daily_return=None,
            forward_return=None,
            delisted=None,
        )


def test_forward_returns_belong_to_starting_members() -> None:
    """D 到下月已不在表中，仍计入上期高分档。"""
    start, end = date(2024, 1, 31), date(2024, 2, 29)
    table = pa.table(
        {
            "asset": list("ABCDABCE"),
            "ret_month": [-0.01, -0.03, 0.03, 0.01] + [None] * 4,
        }
    )
    result = _performance(
        table,
        {start: [0, 1, 2, 3], end: [4, 5, 6, 7]},
        {
            start: [{0: 0.5, 1: 0.5}, {2: 0.5, 3: 0.5}],
            end: [{7: 0.5, 6: 0.5}, {5: 0.5, 4: 0.5}],
        },
        price=None,
        daily_return=None,
        forward_return="ret_month",
        delisted=None,
    )
    assert result.daily is None
    assert result.periods["return"].to_pylist() == pytest.approx([-0.02, 0.02, 0.04])
    assert result.periods["start_date"].to_pylist() == [start] * 3
    assert result.periods["end_date"].to_pylist() == [end] * 3


def test_zero_nav_does_not_hide_the_next_portfolios_return() -> None:
    table = pa.table({"asset": list("ABABAB"), "ret": [None, None, -1, 0, 0, 0.1]})
    result = _performance(
        table,
        {FIRST: [0, 1], SECOND: [2, 3], THIRD: [4, 5]},
        {
            FIRST: [{0: 1.0}, {1: 1.0}],
            SECOND: [{3: 1.0}, {2: 1.0}],
            THIRD: [{5: 1.0}, {4: 1.0}],
        },
        price=None,
        daily_return="ret",
        forward_return=None,
        delisted=None,
    )
    assert result.daily is not None
    for output in (result.daily, result.periods):
        last = output.to_pylist()[-3:]
        assert last[0]["nav"] == 0
        assert last[0]["return"] == pytest.approx(0.10)
        assert last[-1]["return"] == pytest.approx(-0.10)


def test_reject_reselection_on_delisting_date() -> None:
    table = pa.table({"asset": ["A", "A"], "ret": [None, -0.5], "exit": [False, True]})
    with pytest.raises(ValueError, match="2026-01-06.*A.*退市"):
        _performance(
            table,
            {FIRST: [0], SECOND: [1]},
            {FIRST: [{0: 1.0}], SECOND: [{1: 1.0}]},
            price=None,
            daily_return="ret",
            forward_return=None,
            delisted="exit",
        )


def test_requires_one_explicit_source() -> None:
    table = pa.table({"price": [100], "ret": [0.0]})
    with pytest.raises(ValueError, match="daily_return"):
        _return_source(table, None, None, None, None)
    with pytest.raises(ValueError, match="daily_return"):
        _return_source(table, "ret", "price", None, None)
    with pytest.raises(ValueError, match="ret_month"):
        _return_source(table, None, None, "ret_month", None)
