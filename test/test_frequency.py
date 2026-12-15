"""从公开入口核对观测日期、期末账户和各期收益。"""

from datetime import date, datetime, timezone
from pathlib import Path
from typing import cast

import pyarrow as pa
import pytest

from portalyze import Portfolio

SAMPLE = Path(__file__).resolve().parents[1] / "docs" / "exampla.parquet"


def test_period_returns_include_intermediate_trades_and_partial_tail() -> None:
    """五个观测日按两日一期，第三日的卖出必须计入第二期。"""
    p = Portfolio(SAMPLE, initial_cash=100_000)
    daily = p.equity()
    summary = p.summary()

    result = p.calculate.equity(frequency="2d")

    expected = (date(2026, 12, 2), date(2026, 12, 4), date(2026, 12, 7))
    assert p.dates(frequency="2d") == expected
    assert result["date"].to_pylist() == list(expected)
    assert result["cash"].to_pylist() == [91_000, 100_090, 100_090]
    assert result["positions_value"].to_pylist() == [8_895, 0, 0]
    assert result["equity"].to_pylist() == [99_895, 100_090, 100_090]
    assert result["return"].to_pylist() == pytest.approx(
        [-105 / 100_000, 195 / 99_895, 0]
    )
    assert p.equity(frequency="1d").equals(daily)
    assert p.summary() == summary


def test_five_observations_span_weekend(tmp_path: Path) -> None:
    """样例从周二到次周一，周末不打断五日周期。"""
    p = Portfolio(SAMPLE.with_suffix(".csv"), initial_cash=100_000)

    assert p.equity(frequency="5d")["return"].to_pylist() == pytest.approx([0.0009])
    assert p.equity(frequency="20d").equals(p.equity(frequency="5d"))
    assert p.dates(frequency="5d") == (date(2026, 12, 7),)
    chart = p.plot.equity(frequency="5d")
    assert "5d" in chart and "1 个观测点" in chart and str(p.summary()) in chart
    report = p.plot.report(tmp_path / "demo.html", frequency="5d")
    assert "5d" in report.read_text(encoding="utf-8")


def test_factor_dates_use_local_days_without_account_fields() -> None:
    """按当地观测日排序去重，缺失评分和跨月不影响计数。"""
    first = datetime(2025, 12, 31, 15, tzinfo=timezone.utc)
    later = datetime(2025, 12, 31, 17, tzinfo=timezone.utc)
    monday = datetime(2026, 1, 5, 12, tzinfo=timezone.utc)
    last = datetime(2026, 2, 2, 12, tzinfo=timezone.utc)
    table = pa.table(
        {
            "timestamp": [last, later, first, later, monday],
            "asset": ["A", "A", "A", "B", "A"],
            "score": [None, 0.5, 0.4, 0.7, 0.8],
        }
    )
    p = Portfolio(table, initial_cash=1)
    dec, jan = date(2025, 12, 31), date(2026, 1, 1)
    assert p.view.dates() == (dec, jan, monday.date(), last.date())
    assert p.dates(frequency="2d") == (jan, last.date())
    utc = Portfolio(table, initial_cash=1, timezone="UTC")
    assert utc.dates(frequency="2d") == (monday.date(), last.date())
    assert utc.dates(frequency="2d", include_partial=False) == (monday.date(),)


def test_twenty_days_across_months() -> None:
    """每满 20 个观测日才结束一期，尾期可单独保留。"""
    days = [datetime(2026, month, day) for month in (1, 2) for day in range(1, 22)]
    p = Portfolio(pa.table({"timestamp": days}), initial_cash=1)
    full = (date(2026, 1, 20), date(2026, 2, 19))
    assert p.dates(frequency="20d", include_partial=False) == full
    assert p.dates(frequency="20d") == (*full, date(2026, 2, 21))
    assert p.dates(frequency="60d", include_partial=False) == ()
    assert p.dates(frequency="1m") == (date(2026, 1, 21), date(2026, 2, 21))
    assert p.dates(frequency="1m", include_partial=False) == (date(2026, 1, 21),)


def test_months_follow_portfolio_timezone() -> None:
    """同一天的两条 UTC 记录在北京时间分属两个月。"""
    times = [datetime(2024, 2, 29, hour, tzinfo=timezone.utc) for hour in (15, 17)]
    table = pa.table({"timestamp": times})
    beijing = Portfolio(table, initial_cash=1)
    utc = Portfolio(table, initial_cash=1, timezone="UTC")
    assert beijing.dates(frequency="1m") == (date(2024, 2, 29), date(2024, 3, 1))
    assert utc.dates(frequency="1m") == (date(2024, 2, 29),)


def test_monthly_equity_uses_last_observation_in_each_year_and_month() -> None:
    """两年二月分别计入，缺月不补，三月底休市取周五，月收益跳过月内波动。"""
    days = [
        datetime(2023, 2, 28),
        datetime(2024, 2, 28),
        datetime(2024, 2, 29),
        datetime(2024, 3, 29),
        datetime(2024, 4, 30),
        datetime(2024, 5, 31),
    ]
    table = pa.table(
        {
            "timestamp": days,
            "asset": ["A"] * 6,
            "quantity": [1] * 6,
            "price": [110, 130, 99, 99, 100, 105],
            "buy_amount": [100, 0, 0, 0, 0, 0],
            "sell_amount": [0] * 6,
        }
    )
    p = Portfolio(table, initial_cash=100)
    monthly = p.equity(frequency="1m")
    expected = tuple(days[i].date() for i in (0, 2, 3, 4, 5))
    assert monthly["date"].to_pylist() == list(expected)
    assert monthly["return"].to_pylist() == pytest.approx([0.1, -0.1, 0, 1 / 99, 0.05])
    assert "5 个观测点" in p.plot.equity(frequency="1m")
    assert p.equity().num_rows == 6

    # 2 月 28 日在平年是月末，在闰年还差一天。3 月 29 日需看到跨月才确认。
    for count, complete in [(1, 1), (2, 1), (3, 2), (4, 2), (5, 4), (6, 5)]:
        partial = Portfolio(table.slice(0, count), initial_cash=100)
        assert (
            partial.dates(frequency="1m", include_partial=False) == expected[:complete]
        )


@pytest.mark.parametrize("invalid", ["0d", "1w", "2m", "1q", "5", "1.5d", "-1d"])
def test_reject_invalid_frequencies_before_reading(
    tmp_path: Path, invalid: str
) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100_000)

    with pytest.raises(ValueError, match="frequency"):
        p.equity(frequency=invalid)
    with pytest.raises(ValueError, match="frequency"):
        p.plot.equity(frequency=invalid)
    with pytest.raises(ValueError, match="frequency"):
        p.dates(frequency=invalid)


def test_reject_wrong_parameter_types(tmp_path: Path) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100_000)
    with pytest.raises(TypeError, match="frequency"):
        p.dates(frequency=cast(str, 5))
    with pytest.raises(TypeError, match="include_partial"):
        p.dates(frequency="5d", include_partial=cast(bool, "False"))


def test_dates_require_unambiguous_time_column() -> None:
    timestamps = pa.array([datetime(2024, 1, 31)])
    for table in (
        pa.table({"asset": ["A"]}),
        pa.table([timestamps, timestamps], names=["timestamp", "timestamp"]),
        pa.table({"timestamp": pa.array([None], type=pa.timestamp("us"))}),
    ):
        with pytest.raises(ValueError, match="timestamp"):
            Portfolio(table, initial_cash=1).dates(frequency="1m")
