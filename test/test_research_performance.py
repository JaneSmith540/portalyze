"""从公开入口读取样例，检查分组、收益和显示。"""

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
