"""核对分组研究结果与离线净值图中的日期、档位和净值。"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import cast

import pyarrow as pa
import pytest

from portalyze import Portfolio
from portalyze.tools.factor_returns import FactorPerformance


def _payload(path: Path) -> dict[str, object]:
    html = path.read_text(encoding="utf-8")
    match = re.search(
        r'<script id="payload" type="application/json">(.*?)</script>', html, re.S
    )
    assert match is not None
    return cast(dict[str, object], json.loads(match[1]))


def test_daily_nav_from_price(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/examples/factors.csv"
    p = Portfolio(sample)
    groups = p.research.group_by_factor("score", groups=5, frequency="1m")
    result = groups.performance(price="adj_close")
    monkeypatch.chdir(tmp_path)
    path = p.plot.group_nav(result)
    assert path.resolve() == tmp_path / "group_nav.html"
    data = _payload(path)
    assert data["frequency"] == "daily"
    assert data["dates"] == ["2026-01-30", "2026-02-27"]
    assert data["groupNames"] == ["D1", "D2", "D3", "D4", "D5"]
    # H-L 是 5% 的收益差，没有净值。D5 的 I、J 等权，平均上涨 3%。
    assert data["series"] == [[1, v] for v in (0.98, 0.99, 1.0, 1.01, 1.03)]


def test_period_nav_in_numeric_order(tmp_path: Path) -> None:
    """只有持有期收益时保留初始净值和期末净值，不虚构期间内的日数据。"""
    returns = [i / 100 for i in range(10)]
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30)] * 10 + [datetime(2026, 2, 27)] * 10,
            "asset": list("ABCDEFGHIJ") * 2,
            "score": list(range(10)) * 2,
            "next": returns + [None] * 10,
        }
    )
    p = Portfolio(table)
    groups = p.research.group_by_factor("score", groups=10, frequency="1m")
    result = groups.performance(forward_return="next")
    path = tmp_path / "图表" / "十档.html"
    assert p.plot.group_nav(result, path=path) == path
    data = _payload(path)
    assert data["frequency"] == "periods"
    assert data["dates"] == ["2026-01-30", "2026-02-27"]
    assert data["groupNames"] == [f"D{i}" for i in range(1, 11)]
    assert data["series"] == [[1, 1 + value] for value in returns]


def test_incomplete_period_keeps_available_daily_nav(tmp_path: Path) -> None:
    """还没到下一分组日，日收益能画图，持有期收益不能。"""
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 29), datetime(2026, 1, 30)],
            "asset": ["A", "A"],
            "score": [1, None],
            "next": [0.1, None],
            "ret": [None, 0.1],
        }
    )
    p = Portfolio(table)
    groups = p.research.group_by_factor("score", groups=1, frequency="signal")
    path = tmp_path / "nav.html"
    p.plot.group_nav(groups.performance(daily_return="ret"), path=path)
    assert _payload(path)["series"] == [[1, 1.1]]
    original = path.read_bytes()
    with pytest.raises(TypeError, match="performance"):
        p.plot.group_nav(cast(FactorPerformance, groups), path=path)
    with pytest.raises(ValueError, match="完整持有期"):
        p.plot.group_nav(groups.performance(forward_return="next"), path=path)
    assert path.read_bytes() == original
