"""核对时间序列到曲线数据的转换，不依赖图表渲染。"""

from pathlib import Path

import pandas as pd
import pytest

from portalyze import Portfolio
from portalyze.tools.series_chart import _series_data


def test_series_and_one_column_keep_times_and_values() -> None:
    times = pd.date_range("2026-01-05 09:30", periods=3, freq="ns", tz="Asia/Shanghai")
    prices = pd.Series([10, pd.NA, 12], index=times[::-1], name="price", dtype="Int64")
    before = prices.copy()
    data = _series_data(prices, asset="A")
    assert data == {
        "dates": [t.isoformat() for t in times],
        "series": [[12, None, 10]],
        "seriesNames": ["A"],
        "title": "price",
        "kind": "asset",
    }
    assert _series_data(prices) == _series_data(prices.to_frame())
    pd.testing.assert_series_equal(prices, before)


def test_features_align_by_time_and_asset() -> None:
    p = Portfolio(Path(__file__).resolve().parents[1] / "docs/exampla.csv")
    values = p.feature("*", lambda rows: rows["price"].rolling(2).mean()).rename("MA2")
    data = _series_data(values)
    assert data["kind"] == "feature"
    assert data["title"] == "MA2"
    assert data["seriesNames"] == ["STOCK_A", "STOCK_B"]
    # 首次观测无均价，A 后两日无记录，B 最后一日价格缺失。
    assert data["series"] == [
        [None, pytest.approx(9.95), 10, None, None],
        [None, pytest.approx(19.95), pytest.approx(20.05), pytest.approx(19.9), None],
    ]
    with pytest.raises(ValueError, match="一条序列"):
        _series_data(values, asset="A")


def test_chart_requires_one_metric_and_unique_times() -> None:
    times = pd.DatetimeIndex(["2026-01-05"])
    with pytest.raises(ValueError, match="选择一列"):
        _series_data(pd.DataFrame({"price": [10], "volume": [200]}, index=times))
    with pytest.raises(ValueError, match="时间索引"):
        _series_data(pd.Series([10]))
    with pytest.raises(ValueError, match="重复"):
        _series_data(pd.Series([10, 11], index=times.repeat(2)))
    with pytest.raises(TypeError, match="数值"):
        _series_data(pd.Series(["abc"], index=times))
    with pytest.raises(ValueError, match="缺失"):
        _series_data(pd.Series([float("nan")], index=times))
    with pytest.raises(ValueError, match="有限"):
        _series_data(pd.Series([float("inf")], index=times))
