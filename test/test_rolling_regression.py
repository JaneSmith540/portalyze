"""手算每个窗口的有效时点与回归系数。"""

from collections.abc import Sequence
from datetime import datetime, timezone

import pandas as pd
import pyarrow as pa
import pytest

from portalyze import Portfolio


def _table(times: list[datetime], **series: Sequence[float | None]) -> pa.Table:
    return pa.Table.from_pylist(
        [
            {"timestamp": times[i], "asset": asset, "return": value}
            for asset, values in series.items()
            for i, value in enumerate(values)
        ]
    )


def test_daily_windows_use_local_dates_and_all_paired_timestamps() -> None:
    # 东京时间 2 日有一个时点，3 日有两个。7 日缺值仍占一个观测日。
    times = [
        datetime(2026, 1, day, hour, tzinfo=timezone.utc)
        for day, hour in [(2, 14), (2, 15), (2, 16), (7, 11), (8, 12), (9, 10)]
    ]
    table = _table(times, A=[1, 3, 5, None, 9, 100], M=[0, 1, 2, 3, 4, 5])
    p = Portfolio(table, timezone="Asia/Tokyo")
    roll = p.research.rolling_factor_regression
    result = roll("A", "M", window="3d", min_periods=3)
    assert isinstance(result.index, pd.DatetimeIndex)
    assert result.index.tolist() == [times[i] for i in (0, 2, 3, 4, 5)]
    assert list(result.columns) == ["alpha", "beta", "nobs"]
    assert result["nobs"].tolist() == [1, 3, 3, 3, 2]
    assert result.iloc[[0, 4], :2].isna().all().all()
    assert result["alpha"].iloc[1:4].tolist() == pytest.approx([1, 1, 1])
    assert result["beta"].iloc[1:4].tolist() == pytest.approx([2, 2, 2])
    every_two = roll("A", "M", window="3d", frequency="2d")
    assert every_two.index.tolist() == [times[2], times[4]]


def test_missing_month_neither_shifts_output_nor_extends_window() -> None:
    # 4 月只有无关标的，6 月只有因子。4 至 6 月只剩 5 月能配对。
    dates = [(1, 30), (2, 1), (2, 20), (3, 1), (5, 1), (6, 1)]
    times = [datetime(2026, month, day) for month, day in dates]
    table = _table(times, A=[1, 3, 5, 7, 9], M=[0, 1, 2, 3, 4, 5])
    other = _table([datetime(2025, 12, 1), datetime(2026, 4, 1)], X=[0, 1])
    p = Portfolio(pa.concat_tables([table, other]))
    result = p.research.rolling_factor_regression("A", "M", window="3m", frequency="2m")
    assert result.index.tolist() == [times[2], times[5]]
    assert result.iloc[0].tolist() == pytest.approx([1, 2, 3])
    assert result.iloc[1, :2].isna().all()
    assert result["nobs"].tolist() == [3, 1]


def test_monthly_minimum_is_independent_of_window_length() -> None:
    times = [datetime(2020 + i // 12, i % 12 + 1, 1) for i in range(37)]
    market = [i / 100 for i in range(37)]
    stock = [None if i < 13 else 0.01 + 2 * value for i, value in enumerate(market)]
    p = Portfolio(_table(times, A=stock, M=market))
    result = p.research.rolling_factor_regression(
        "A", "M", window="36m", frequency="1m", min_periods=24
    )
    assert result["nobs"].tolist() == [0] * 13 + list(range(1, 25))
    assert result.iloc[:36, :2].isna().all().all()
    assert result.iloc[36].tolist() == pytest.approx([0.01, 2, 24])


def test_multifactor_recovers_after_collinear_window() -> None:
    # A = 1 - S + 3M，前三天 S = 1 + 2M，第四天起可以区分两个因子。
    times = [datetime(2026, 1, day) for day in range(1, 5)]
    table = _table(times, A=[0, 1, 2, 4], M=[0, 1, 2, 3], S=[1, 3, 5, 6])
    p = Portfolio(table.rename_columns(["timestamp", "asset", "excess"]))
    result = p.research.rolling_factor_regression(
        "A", ["S", "M"], window="3d", returns="excess"
    )
    assert list(result.columns) == ["alpha", "beta[S]", "beta[M]", "nobs"]
    assert result["nobs"].tolist() == [1, 2, 3, 3]
    assert result.iloc[:3, :3].isna().all().all()
    assert result.iloc[3].tolist() == pytest.approx([1, -1, 3, 3])


@pytest.mark.parametrize(
    ("window", "frequency", "minimum", "message"),
    [
        ("0d", "1d", 3, "window"),
        ("3d", "10000000000000000000m", 3, "frequency"),
        ("3m", "signal", 3, "frequency"),
        ("3d", "1d", 2, "min_periods"),
    ],
)
def test_invalid_rolling_parameters(
    window: str, frequency: str, minimum: int, message: str
) -> None:
    p = Portfolio(_table([datetime(2026, 1, 1)], A=[1], M=[0], S=[2]))
    with pytest.raises(ValueError, match=message):
        p.research.rolling_factor_regression(
            "A", ["M", "S"], window=window, frequency=frequency, min_periods=minimum
        )
