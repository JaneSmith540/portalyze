"""统一绘图入口只取用户选定的数据，保留原始计算口径。"""

import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pytest

from portalyze import Portfolio
from portalyze.tools.figure import Figure

DOCS = Path(__file__).resolve().parents[1] / "docs"


def _data(fig: Figure) -> dict[str, object]:
    html = fig.path.read_text(encoding="utf-8")
    raw = html.split('<script id="payload" type="application/json">', 1)[1]
    payload: dict[str, object] = json.loads(raw.split("</script>", 1)[0])
    return payload


def test_switch_between_price_and_account(tmp_path: Path) -> None:
    p = Portfolio(DOCS / "exampla.csv", initial_cash=100_000)
    stock = p.plot(asset="STOCK_A", path=tmp_path / "stock.html")
    account = p.plot(asset="account", path=tmp_path / "account.html")
    assert _data(stock)["series"] == [[10.1, 9.8, 10.2]]
    assert _data(stock)["seriesNames"] == ["STOCK_A"]
    daily = p.equity().to_pylist()
    data = _data(account)
    assert data["dates"] == [row["date"].isoformat() for row in daily]
    assert data["series"] == [[100_030, 99_895, 100_120, 100_090, 100_090]]
    assert data["series"] == [[row["cash"] + row["positions_value"] for row in daily]]


def test_use_existing_results_without_reading_universe(tmp_path: Path) -> None:
    stocks = Portfolio(DOCS / "examples/factors.csv")
    groups = stocks.research.group_by_factor("score", groups=5, frequency="1m")
    result = groups.performance(price="adj_close")
    values = stocks.feature("J", lambda rows: rows["adj_close"])
    fig = stocks.plot(asset="J", column="adj_close", path=tmp_path / "stock.html")
    assert _data(fig)["series"] == [[100, 104]]

    p = Portfolio(tmp_path / "does-not-exist.csv")
    for data in (values, values.to_frame()):
        assert _data(p.plot(data, path=tmp_path / "x.html"))["series"] == [[100, 104]]
    nav = _data(p.plot(result, path=tmp_path / "nav.html"))
    assert nav["seriesNames"] == ["D1", "D2", "D3", "D4", "D5"]


@pytest.mark.parametrize("factor", ["MARKET", ["MARKET"]])
def test_plot_regression_uses_paired_observations(
    tmp_path: Path, factor: str | list[str]
) -> None:
    # 标的逆序，市场缺 9 点且 12 点为 NaN。相同市场收益的散点都应保留。
    times = [datetime(2026, 1, 5, hour, tzinfo=timezone.utc) for hour in range(9, 15)]
    table = pa.table(
        {
            "timestamp": times[::-1] + times[1:],
            "asset": ["STOCK_A"] * 6 + ["MARKET"] * 5,
            "return": [3, 7, 99, 1, 5, 99, 2, 0, float("nan"), 2, 0],
        }
    )
    fit = Portfolio(table).research.factor_regression("STOCK_A", factor)
    if isinstance(fit.beta, dict):
        fit.beta["MARKET"] = 0  # 修改公开字典不应改变原始拟合线。
    p = Portfolio(tmp_path / "does-not-exist.csv")
    data = _data(p.plot(fit, path=tmp_path / "regression.html"))
    assert data["kind"] == "regression"
    assert (data["xLabel"], data["yLabel"]) == ("MARKET", "STOCK_A")
    assert data["dates"] == [times[i].isoformat() for i in (1, 2, 4, 5)]
    assert data["xValues"] == [2, 0, 2, 0]
    assert data["alpha"] == pytest.approx(2)
    assert data["beta"] == pytest.approx(2)
    assert data["series"] == [[5, 1, 7, 3], pytest.approx([6, 2, 6, 2])]


def test_reject_ambiguous_inputs_before_writing(tmp_path: Path) -> None:
    p = Portfolio(DOCS / "exampla.csv")
    path = tmp_path / "chart.html"
    data = p.feature("STOCK_A", lambda rows: rows["price"])
    with pytest.raises(ValueError, match="asset"):
        p.plot(path=path)
    with pytest.raises(ValueError, match="asset"):
        p.plot(data, asset="account", path=path)
    with pytest.raises(ValueError, match="column"):
        p.plot(data, column="price", path=path)
    with pytest.raises(ValueError, match="column"):
        p.plot(asset="account", column="price", path=path)
    with pytest.raises(ValueError, match="initial_cash"):
        p.plot(asset="account", path=path)
    with pytest.raises(ValueError, match="NO_SUCH_ASSET"):
        p.plot(asset="NO_SUCH_ASSET", path=path)
    stocks = Portfolio(DOCS / "examples/regression.csv")
    fit = stocks.research.factor_regression("STOCK_A", ["MARKET", "SMB"])
    with pytest.raises(ValueError, match="单因子"):
        p.plot(fit, path=path)
    assert not path.exists()
