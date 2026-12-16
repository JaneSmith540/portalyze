"""从公开入口读取样例，检查分组、收益和显示。"""

from datetime import datetime
from pathlib import Path
from typing import cast

import pyarrow as pa
import pytest

from portalyze import Portfolio


def test_market_cap_changes_weights_and_performance_only() -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/examples/factors.csv"
    research = Portfolio(sample).research
    equal = research.group_by_factor("score", groups=5, frequency="1m")
    weighted = research.group_by_factor(
        "score", groups=5, frequency="1m", weight_by="market_cap"
    )
    assert equal.schedule.equals(weighted.schedule)
    assert equal.members.drop(["weight"]).equals(weighted.members.drop(["weight"]))
    assert equal.members["weight"].to_pylist()[:2] == [0.5, 0.5]
    # 首月 D1 的 A、B 市值分别为 100、300。下月两只股票的评分顺序反转。
    weights = cast(list[float], weighted.members["weight"].to_pylist())
    assert weights[:2] == [0.25, 0.75]
    assert weights[10:12] == pytest.approx([297 / 394, 97 / 394])
    for i in range(0, len(weights), 2):
        assert sum(weights[i : i + 2]) == pytest.approx(1.0)
    periods = weighted.performance(price="adj_close").periods
    assert periods["return"].to_pylist() == pytest.approx(
        [-0.015, -0.01, 0, 0.01, 0.025, 0.04]
    )


def test_weights_reset_only_at_formation() -> None:
    """A 先涨 20% 再回到原价。换档后 A 的权重从 25% 升至 75%。"""
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, d) for d in range(5, 9) for _ in range(2)],
            "asset": list("AB") * 4,
            "score": [1, 2, None, None, 1, 2, 1, 2],
            "size": [1, 3, None, None, 3, 1, 1, 3],
            "ret": [None, None, 0.2, 0, 100 / 120 - 1, 0, 0.2, 0],
            "next": [0.0, 0, None, None, 0.2, 0, None, None],
        }
    )
    groups = Portfolio(table).research.group_by_factor(
        "score", groups=1, frequency="signal", weight_by="size"
    )
    result = groups.performance(daily_return="ret")
    assert result.daily is not None
    assert result.daily["nav"].to_pylist()[::2] == pytest.approx([1, 1.05, 1, 1.15])
    labels = groups.performance(forward_return="next")
    for periods in (result.periods, labels.periods):
        assert periods["return"].to_pylist()[::2] == pytest.approx([0, 0.15])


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
