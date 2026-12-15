"""从公开入口核对账户和绘图的观测频率。"""

from datetime import date, datetime, timezone
from inspect import Parameter, signature
from pathlib import Path
from typing import cast

import pyarrow as pa
import pytest

from portalyze import Portfolio

SAMPLE = Path(__file__).resolve().parents[1] / "docs" / "exampla.parquet"


def test_period_returns_include_intermediate_trades_and_partial_tail() -> None:
    """五个观测日按两日一期，第三日的卖出必须计入第二期。"""
    p = Portfolio(SAMPLE, initial_cash=100_000)
    daily = p.equity(frequency="1d")
    summary = p.summary()

    result = p.calculate.equity(frequency="2d")

    assert result["date"].to_pylist() == [date(2026, 12, day) for day in (2, 4, 7)]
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
    result = p.equity(frequency="5d")

    assert result["date"].to_pylist() == [date(2026, 12, 7)]
    assert result["return"].to_pylist() == pytest.approx([0.0009])
    assert p.equity(frequency="20d").equals(result)
    chart = p.plot.equity(frequency="5d")
    assert "5d" in chart and "1 个观测点" in chart and str(p.summary()) in chart
    report = p.plot.report(tmp_path / "demo.html", frequency="5d")
    assert "5d" in report.read_text(encoding="utf-8")


def test_monthly_equity_uses_local_month_ends() -> None:
    """两个年份的二月各算一期。闰日最后一笔在北京时间已是三月。"""
    times = [
        datetime(2023, 2, 28, 12, tzinfo=timezone.utc),
        datetime(2024, 2, 28, 12, tzinfo=timezone.utc),
        datetime(2024, 2, 29, 15, tzinfo=timezone.utc),
        datetime(2024, 2, 29, 17, tzinfo=timezone.utc),
        datetime(2024, 4, 30, 12, tzinfo=timezone.utc),
        datetime(2024, 5, 15, 12, tzinfo=timezone.utc),
    ]
    table = pa.table(
        {
            "timestamp": times,
            "asset": ["A"] * 6,
            "quantity": [1] * 6,
            "price": [110, 130, 99, 90, 100, 105],
            "buy_amount": [100, 0, 0, 0, 0, 0],
            "sell_amount": [0] * 6,
        }
    )
    p = Portfolio(table, initial_cash=100)
    monthly = p.equity(frequency="1m")
    assert monthly["date"].to_pylist() == [
        date(2023, 2, 28),
        date(2024, 2, 29),
        date(2024, 3, 1),
        date(2024, 4, 30),
        date(2024, 5, 15),
    ]
    assert monthly["return"].to_pylist() == pytest.approx(
        [0.1, -0.1, -9 / 99, 10 / 90, 0.05]
    )
    assert "5 个观测点" in p.plot.equity(frequency="1m")
    utc = Portfolio(table, initial_cash=100, timezone="UTC")
    assert utc.equity(frequency="1m")["equity"].to_pylist() == [110, 90, 100, 105]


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
        p.plot.report(tmp_path / "demo.html", frequency=invalid)


def test_frequency_is_required_and_must_be_a_string() -> None:
    p = Portfolio(SAMPLE, initial_cash=100_000)
    for method in (p.equity, p.calculate.equity, p.plot.equity, p.plot.report):
        assert signature(method).parameters["frequency"].default is Parameter.empty
    with pytest.raises(TypeError, match="frequency"):
        p.equity(frequency=cast(str, 5))
