"""通过 Portfolio 核对研究组合分档、档内权重和分组目录。"""

from datetime import datetime
from inspect import Parameter, signature
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

from portalyze import Portfolio


def test_original_cnn_sample_forms_five_groups_without_trades() -> None:
    sample = Path(__file__).resolve().parents[1] / "docs" / "example2.parquet"
    close = datetime(2014, 7, 31, 16, tzinfo=ZoneInfo("America/New_York"))
    score = "cnn_score_i20_r20"
    table = pq.read_table(sample, filters=pc.field("timestamp") == close)
    assert set(table["quantity"].to_pylist()) == {0.0}
    p = Portfolio(table, timezone="America/New_York")
    rows = p.research.group_by_factor(
        factor=score, groups=5, frequency="signal"
    ).members
    assert rows.num_rows == 5648
    labels = rows["group"].to_pylist()
    assert [labels.count(f"D{i}") for i in range(1, 6)] == [
        1130,
        1130,
        1130,
        1129,
        1129,
    ]
    missing_price = {
        s["asset"]
        for s in table.select(["asset", "price", score]).to_pylist()
        if s[score] is not None and s["price"] is None
    }
    assert len(missing_price) == 74
    assert missing_price <= set(rows["asset"].to_pylist())


def test_finite_scores_are_ranked_without_positions_or_prices() -> None:
    """同分按代码升序。持仓全为零且缺价时，仍能把五只股票分成两档。"""
    invalid = [float("-inf"), None, float("nan"), float("inf")]
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30, 16)] * 9,
            "asset": list("CBDAEFGHI"),
            "quantity": [0] * 9,
            "score": [1.0, 1.0, 1.0, -1.0, 2.0, *invalid],
            "price": [None] * 9,
        }
    )
    result = (
        Portfolio(table)
        .research.group_by_factor(factor="score", groups=2, frequency="1m")
        .members
    )
    assert result.column_names == [
        "timestamp",
        "asset",
        "factor_value",
        "group",
        "weight",
    ]
    assert result["asset"].to_pylist() == list("ABCDE")
    assert result["factor_value"].to_pylist() == [-1, 1, 1, 1, 2]
    assert result["group"].to_pylist() == ["D1", "D1", "D1", "D2", "D2"]
    assert result["weight"].to_pylist() == pytest.approx([1 / 3] * 3 + [0.5] * 2)
    minimal = table.select(["timestamp", "asset", "score"])
    p = Portfolio(minimal, initial_cash=100_000)
    assert result.equals(
        p.research.group_by_factor(factor="score", groups=2, frequency="1m").members
    )


@pytest.mark.parametrize("dtype", [pa.decimal32(5, 1), pa.decimal64(8, 1)])
def test_decimal_scores_keep_their_type(dtype: pa.DataType) -> None:
    scores = pa.array([2, None, 1], type=dtype)
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30)] * 3,
            "asset": ["A", "B", "C"],
            "score": scores,
        }
    )
    rows = (
        Portfolio(table)
        .research.group_by_factor(factor="score", groups=2, frequency="1d")
        .members
    )
    assert rows["asset"].to_pylist() == ["C", "A"]
    assert rows["factor_value"].type == dtype


def test_deciles_are_recomputed_at_each_month_end() -> None:
    """每只股票在第二个月的排名反转，验证组别没有沿用上月。"""
    names = [f"A{i:02}" for i in range(20)]
    table = pa.table(
        {
            "timestamp": [datetime(2024, 1, 31)] * 20 + [datetime(2024, 2, 29)] * 20,
            "asset": names * 2,
            "score": list(range(20)) + list(reversed(range(20))),
        }
    )
    rows = (
        Portfolio(table)
        .research.group_by_factor(factor="score", groups=10, frequency="1m")
        .members
    )
    assert rows["asset"].to_pylist() == names + names[::-1]
    assert rows["group"].to_pylist() == [f"D{i // 2 + 1}" for i in range(20)] * 2
    assert rows["weight"].to_pylist() == [0.5] * 40


@pytest.mark.parametrize("suffix", ["csv", "parquet"])
def test_closed_assets_still_have_scores_and_cash_flows(suffix: str) -> None:
    """12 月 3 日已卖出的 A 仍有价格，参与分组。账户照常计入卖出款。"""
    sample = Path(__file__).resolve().parents[1] / "docs" / f"exampla.{suffix}"
    p = Portfolio(sample, initial_cash=100_000)
    with pytest.warns(
        UserWarning, match="2026-12-04 有 1 只.*2026-12-07 有 0 只"
    ) as caught:
        rows = p.research.group_by_factor(
            factor="price", groups=2, frequency="1d"
        ).members
    assert len(caught) == 1
    assert rows["asset"].to_pylist() == ["STOCK_A", "STOCK_B"] * 3
    assert rows["factor_value"].to_pylist() == [10.1, 19.8, 9.8, 20.1, 10.2, 20.0]
    assert rows["weight"].to_pylist() == [1.0] * 6
    assert p.equity()["cash"].to_pylist() == [91_000, 91_000, 97_120, 100_090, 100_090]
    assert p.returns() == pytest.approx(0.0009)


def test_missing_month_end_score_does_not_use_an_earlier_value() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2024, 2, 28), datetime(2024, 2, 29)],
            "asset": ["A", "A"],
            "score": [1.0, None],
        }
    )
    p = Portfolio(table)
    with pytest.warns(UserWarning, match="2024-02-29 有 0 只"):
        result = p.research.group_by_factor(
            factor="score", groups=1, frequency="1m"
        ).members
    assert result.num_rows == 0
    assert result.schema.types == [
        pa.timestamp("us"),
        pa.string(),
        pa.float64(),
        pa.string(),
        pa.float64(),
    ]


@pytest.mark.parametrize("factor", ["missing", "asset"])
def test_factor_must_be_an_existing_numeric_column(factor: str) -> None:
    p = Portfolio(
        Path(__file__).resolve().parents[1] / "docs/exampla.csv", initial_cash=1
    )
    with pytest.raises(ValueError, match=factor):
        p.research.group_by_factor(factor=factor, groups=2, frequency="1d")


@pytest.mark.parametrize("invalid", [None, 0.0, -1.0, float("nan"), float("inf")])
def test_weight_values_are_checked_only_for_selected_assets(
    invalid: float | None,
) -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30)] * 3,
            "asset": ["A", "B", "C"],
            "score": [2, None, 1],
            "all_scores": [2, 3, 1],
            "size": [1e308, invalid, 1e308],
        }
    )
    research = Portfolio(table).research
    groups = research.group_by_factor(
        "score", groups=1, frequency="1m", weight_by="size"
    )
    assert groups.members["weight"].to_pylist() == [0.5, 0.5]
    with pytest.raises(ValueError, match="2026-01-30.*B.*size"):
        research.group_by_factor(
            "all_scores", groups=1, frequency="1m", weight_by="size"
        )


@pytest.mark.parametrize("column", [" ", "missing", "asset"])
def test_invalid_weight_column(column: str) -> None:
    sample = Path(__file__).resolve().parents[1] / "docs/examples/factors.csv"
    with pytest.raises(ValueError, match="weight_by|加权列"):
        Portfolio(sample).research.group_by_factor(
            "score", groups=5, frequency="1m", weight_by=column
        )


def test_grouping_frequency_is_required(tmp_path: Path) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100_000)
    parameters = signature(p.research.group_by_factor).parameters
    assert parameters["frequency"].default is Parameter.empty


def test_research_catalog(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100_000)
    p.list()
    overview = capsys.readouterr().out
    assert 'p.list("research")' in overview
    assert "holdings" not in overview
    assert not hasattr(p, "holdings")

    p.research.list()
    listing = capsys.readouterr().out
    assert "p.research.group_by_factor(" in listing
    assert "p.calculate." not in listing

    p.list("research")
    assert capsys.readouterr().out == listing

    p.research.list("group_by_factor")
    usage = capsys.readouterr().out
    assert "[DEMO]" not in usage and 'frequency="1m"' in usage
    assert "weight" in usage and "groups.members" in usage
    assert 'weight_by="market_cap"' in usage
    assert "groups.performance(" in usage
    p.list("research.group_by_factor")
    assert capsys.readouterr().out == usage


@pytest.mark.parametrize(
    ("factor", "groups", "frequency", "field"),
    [
        (" ", 10, "1m", "factor"),
        ("score", 0, "5d", "groups"),
        ("score", 10, "0d", "frequency"),
        ("score", 10, "1w", "frequency"),
        ("score", 10, "0m", "frequency"),
        ("score", 10, "01m", "frequency"),
    ],
)
def test_group_by_factor_checks_settings(
    factor: str, groups: int, frequency: str, field: str
) -> None:
    p = Portfolio("missing.csv", initial_cash=100_000)
    with pytest.raises(ValueError, match=field):
        p.research.group_by_factor(factor=factor, groups=groups, frequency=frequency)
