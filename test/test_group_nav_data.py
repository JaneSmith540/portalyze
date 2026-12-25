"""核对分组研究结果转换后的日期、档位与净值。"""

from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pytest

from portalyze import Portfolio
from portalyze.tools.group_nav import _nav_data


def test_daily_nav_from_price() -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/examples/factors.csv"
    groups = Portfolio(sample).research.group_by_factor(
        "score", groups=5, frequency="1m"
    )
    result = groups.performance(price="adj_close")
    # H-L 是 5% 的收益差，没有净值。D5 的 I、J 等权，平均上涨 3%。
    assert _nav_data(result.daily, result.periods) == {
        "kind": "group_nav",
        "title": "分组净值",
        "frequency": "daily",
        "dates": ["2026-01-30", "2026-02-27"],
        "seriesNames": ["D1", "D2", "D3", "D4", "D5"],
        "series": [[1, v] for v in (0.98, 0.99, 1.0, 1.01, 1.03)],
    }


def test_period_nav_in_numeric_order() -> None:
    """只有持有期收益时保留初始净值和期末净值。"""
    returns = [i / 100 for i in range(10)]
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30)] * 10 + [datetime(2026, 2, 27)] * 10,
            "asset": list("ABCDEFGHIJ") * 2,
            "score": list(range(10)) * 2,
            "next": returns + [None] * 10,
        }
    )
    groups = Portfolio(table).research.group_by_factor(
        "score", groups=10, frequency="1m"
    )
    result = groups.performance(forward_return="next")
    data = _nav_data(result.daily, result.periods)
    assert data["title"] == "分组净值（持有期）"
    assert data["frequency"] == "periods"
    assert data["dates"] == ["2026-01-30", "2026-02-27"]
    assert data["seriesNames"] == [f"D{i}" for i in range(1, 11)]
    assert data["series"] == [[1, 1 + value] for value in returns]


def test_incomplete_period_keeps_available_daily_nav() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 29), datetime(2026, 1, 30)],
            "asset": ["A", "A"],
            "score": [1, None],
            "next": [0.1, None],
            "ret": [None, 0.1],
        }
    )
    groups = Portfolio(table).research.group_by_factor(
        "score", groups=1, frequency="signal"
    )
    daily = groups.performance(daily_return="ret")
    assert _nav_data(daily.daily, daily.periods)["series"] == [[1, 1.1]]
    empty = groups.performance(forward_return="next")
    with pytest.raises(ValueError, match="完整持有期"):
        _nav_data(empty.daily, empty.periods)
