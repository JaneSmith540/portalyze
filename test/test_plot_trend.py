"""同一入口按 asset 切换单个标的价格和账户日末总资产。"""

import json
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pytest

from portalyze import Portfolio


def _chart_data(path: Path) -> dict[str, object]:
    html = path.read_text(encoding="utf-8")
    payload = html.split('<script id="payload" type="application/json">', 1)[1]
    data: dict[str, object] = json.loads(payload.split("</script>", 1)[0])
    return data


def test_switch_asset_to_account_keeps_both_charts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/exampla.csv"
    p = Portfolio(sample, initial_cash=100_000)
    monkeypatch.chdir(tmp_path)
    stock = p.plot.trend(asset="STOCK_A")
    account = p.plot.trend(asset="account")
    assert stock.resolve() == tmp_path / "asset.html"
    assert account.resolve() == tmp_path / "account.html"
    assert _chart_data(stock)["series"] == [[10.1, 9.8, 10.2]]

    data = _chart_data(account)
    daily = p.equity().to_pylist()
    assert data["kind"] == "account"
    assert data["dates"] == [day["date"].isoformat() for day in daily]
    assert data["series"] == [[100_030, 99_895, 100_120, 100_090, 100_090]]
    assert data["series"] == [[day["equity"] for day in daily]]
    assert data["series"] == [[day["cash"] + day["positions_value"] for day in daily]]


def test_account_requires_cash_and_rejects_price_column(tmp_path: Path) -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/exampla.csv"
    path = tmp_path / "账户.html"
    with pytest.raises(ValueError, match="initial_cash"):
        Portfolio(sample).plot.trend(asset="account", path=path)
    p = Portfolio(sample, initial_cash=100_000)
    with pytest.raises(ValueError, match="column"):
        p.plot.trend(asset="account", column="price", path=path)
    assert not path.exists()
    assert p.plot.trend(asset="account", path=path) == path
    assert path.is_file()


def test_asset_chart_keeps_raw_prices_and_times(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    early, noon, late = [datetime(2026, 1, 5, hour) for hour in (9, 12, 15)]
    p = Portfolio(
        pa.table(
            {
                "timestamp": [late, early, noon, early],
                "asset": ["A", "A", "A", "OTHER_ASSET"],
                "price": [102, 100, None, 321],
                "adj_close": [51, 50, 50.5, 999],
            }
        )
    )
    monkeypatch.chdir(tmp_path)
    for args, column, values in (
        ({}, "price", [100, None, 102]),
        ({"column": "adj_close"}, "adj_close", [50, 50.5, 51]),
    ):
        path = p.plot.trend(asset="A", **args)
        assert path.resolve() == tmp_path / "asset.html"
        assert "OTHER_ASSET" not in path.read_text(encoding="utf-8")
        data = _chart_data(path)
        assert data["kind"] == "asset"
        assert data["seriesNames"] == ["A"]
        assert data["title"] == column
        assert data["series"] == [values]
        assert data["dates"] == [t.isoformat() for t in (early, noon, late)]


def test_asset_chart_rejects_unknown_asset_and_column(tmp_path: Path) -> None:
    p = Portfolio(Path(__file__).resolve().parents[1] / "docs/examples/factors.csv")
    path = tmp_path / "单资产.html"
    assert p.plot.trend(asset="J", column="adj_close", path=path) == path
    before = path.read_bytes()
    with pytest.raises(ValueError, match="标的"):
        p.plot.trend(asset="*", path=path)
    with pytest.raises(ValueError, match="NO_SUCH_ASSET"):
        p.plot.trend(asset="NO_SUCH_ASSET", column="adj_close", path=path)
    with pytest.raises(ValueError, match="price"):
        p.plot.trend(asset="J", path=path)
    assert path.read_bytes() == before
