"""核对宇宙表字段转成 Pandas Series 后可直接绘图。"""

from datetime import datetime

import matplotlib
import pandas as pd
import pyarrow as pa
import pytest
from matplotlib.axes import Axes

from portalyze import Portfolio


def _table() -> pa.Table:
    """准备带日内重复记录和空价格的小型行情表。"""
    return pa.table(
        {
            "timestamp": pa.array(
                [
                    datetime(2026, 12, 1, 9),
                    datetime(2026, 12, 1, 16),
                    datetime(2026, 12, 2, 16),
                    datetime(2026, 12, 3, 16),
                    datetime(2026, 12, 4, 16),
                    datetime(2026, 12, 5, 16),
                    datetime(2026, 12, 6, 16),
                    datetime(2026, 12, 7, 16),
                ],
                type=pa.timestamp("us"),
            ),
            "asset": ["STOCK_A"] * 8,
            "price": pa.array([8.0, 10.0, 12.0, 14.0, None, 16.0, 18.0, 20.0]),
        }
    )


def test_series_uses_last_daily_record_and_preserves_missing_values() -> None:
    portfolio = Portfolio(_table(), initial_cash=100.0)

    prices = portfolio.plot.series("STOCK_A", "price")

    assert isinstance(prices, pd.Series)
    assert prices.name == "STOCK_A.price"
    assert prices.index.name == "date"
    assert prices.index.tolist() == list(pd.date_range("2026-12-01", periods=7))
    assert prices.iloc[:3].tolist() == [10.0, 12.0, 14.0]
    assert pd.isna(prices.iloc[3])
    assert prices.iloc[4:].tolist() == [16.0, 18.0, 20.0]


def test_series_supports_pandas_transform_and_matplotlib_plot() -> None:
    matplotlib.use("Agg")
    portfolio = Portfolio(_table(), initial_cash=100.0)
    prices = portfolio.plot.series("STOCK_A", "price")
    ma2 = prices.rolling(window=2).mean()

    assert ma2.isna().tolist() == [True, False, False, True, True, False, False]
    assert ma2.dropna().tolist() == [11.0, 13.0, 17.0, 19.0]
    axes = ma2.plot()

    assert isinstance(axes, Axes)
    assert len(axes.lines) == 1
    axes.clear()


def test_series_requires_existing_asset_and_numeric_field() -> None:
    portfolio = Portfolio(_table(), initial_cash=100.0)

    with pytest.raises(ValueError, match="找不到标的"):
        portfolio.plot.series("MISSING", "price")
    with pytest.raises(ValueError, match="数值类型"):
        portfolio.plot.series("STOCK_A", "asset")
