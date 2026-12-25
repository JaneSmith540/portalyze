"""核对画布直接使用特征结果，保留原始时间、数值和缺失位置。"""

import json
from datetime import datetime
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo

import pandas as pd
import pyarrow as pa
import pytest

from portalyze import Portfolio


def _payload(path: Path) -> dict[str, object]:
    html = path.read_text(encoding="utf-8")
    data = html.split('<script id="payload" type="application/json">', 1)[1]
    return cast(dict[str, object], json.loads(data.split("</script>", 1)[0]))


def test_plot_rolling_feature(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = Portfolio(Path(__file__).resolve().parents[1] / "docs/exampla.csv")
    name = "MA2</script><script>test()</script>"
    ma2 = p.feature("STOCK_A", lambda rows: rows["price"].rolling(2).mean())
    result = ma2.rename(name)
    before = result.copy()

    # 已有特征值时，绘图无需重新读取宇宙表。
    monkeypatch.chdir(tmp_path)
    path = Portfolio("missing.csv").plot.feature(result)
    assert path.resolve() == tmp_path / "feature.html"
    assert name not in path.read_text(encoding="utf-8")
    data = _payload(path)
    assert data["kind"] == "feature"
    assert data["title"] == name
    assert data["seriesNames"] == [name]
    assert data["series"] == [[None, 9.95, 10.0]]
    pd.testing.assert_series_equal(result, before)


def test_plot_features_align_intraday_observations(tmp_path: Path) -> None:
    zone = ZoneInfo("Asia/Shanghai")
    times = [datetime(2026, 1, 5, hour, tzinfo=zone) for hour in (9, 10, 11, 14)]
    p = Portfolio(
        pa.table(
            {
                "timestamp": [*times, times[0], times[1], times[3]],
                "asset": ["A"] * 4 + ["B"] * 3,
                "price": [1.0, None, 3.0, 4.0, 10.0, 20.0, 40.0],
            }
        )
    )
    result = p.feature("*", lambda rows: rows["price"])
    path = tmp_path / "图表" / "特征.html"
    assert p.plot.feature(result, path=path) == path
    data = _payload(path)
    assert data["dates"] == [t.isoformat() for t in times]
    assert data["seriesNames"] == ["A", "B"]
    # A 有观测但价格缺失，B 缺少整个时点，两者都应留空。
    assert data["series"] == [[1, None, 3, 4], [10, 20, None, 40]]


def test_plot_invalid_feature_keeps_file(tmp_path: Path) -> None:
    p = Portfolio("missing.csv")
    path = tmp_path / "chart.html"
    path.write_text("原图", encoding="utf-8")
    index = pd.DatetimeIndex(["2026-01-05"])
    with pytest.raises(ValueError, match="时间索引"):
        p.plot.feature(pd.Series([1]), path)
    with pytest.raises(TypeError, match="数值"):
        p.plot.feature(pd.Series(["ABC"], index=index), path)
    with pytest.raises(ValueError, match="缺失"):
        p.plot.feature(pd.Series([float("nan")], index=index), path)
    with pytest.raises(ValueError, match="有限"):
        p.plot.feature(pd.Series([float("inf")], index=index), path)
    assert path.read_text(encoding="utf-8") == "原图"
