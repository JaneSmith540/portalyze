"""通过 Portfolio 核对持仓分档、档内权重和分组目录。"""

from datetime import datetime
from inspect import Parameter, signature
from pathlib import Path

import pyarrow as pa
import pytest

from portalyze import Portfolio


def test_only_held_assets_with_finite_scores_are_ranked() -> None:
    """同分按代码升序，五只分两档。数量、价格和初始资金不影响等权。"""
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30, 16)] * 9,
            "asset": list("CBDAEFGHI"),
            "quantity": [2, 1, 3, 10, 1, 0, 1, 1, 1],
            "score": [1.0, 1.0, 1.0, -1.0, 2.0, -2.0, None, float("nan"), float("inf")],
            "price": [None] * 9,
        }
    )
    result = Portfolio(table, initial_cash=1).research.group_by_factor(
        factor="score", groups=2, frequency="1m"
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
    assert result.equals(
        Portfolio(table, initial_cash=100_000).research.group_by_factor(
            factor="score", groups=2, frequency="1m"
        )
    )


@pytest.mark.parametrize("dtype", [pa.decimal32(5, 1), pa.decimal64(8, 1)])
def test_decimal_scores_keep_their_type(dtype: pa.DataType) -> None:
    scores = pa.array([2, None, 1], type=dtype)
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 30)] * 3,
            "asset": ["A", "B", "C"],
            "quantity": [1, 1, 1],
            "score": scores,
        }
    )
    rows = Portfolio(table, initial_cash=1).research.group_by_factor(
        factor="score", groups=2, frequency="1d"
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
            "quantity": [1] * 40,
            "score": list(range(20)) + list(reversed(range(20))),
        }
    )
    rows = Portfolio(table, initial_cash=1).research.group_by_factor(
        factor="score", groups=10, frequency="1m"
    )
    assert rows["asset"].to_pylist() == names + names[::-1]
    assert rows["group"].to_pylist() == [f"D{i // 2 + 1}" for i in range(20)] * 2
    assert rows["weight"].to_pylist() == [0.5] * 40


@pytest.mark.parametrize("suffix", ["csv", "parquet"])
def test_insufficient_holdings_skip_only_affected_dates(suffix: str) -> None:
    sample = Path(__file__).resolve().parents[1] / "docs" / f"exampla.{suffix}"
    p = Portfolio(sample, initial_cash=100_000)
    with pytest.warns(
        UserWarning, match="2026-12-03 有 1 只.*2026-12-07 有 0 只"
    ) as caught:
        rows = p.research.group_by_factor(factor="price", groups=2, frequency="1d")
    assert len(caught) == 1
    assert rows["asset"].to_pylist() == ["STOCK_A", "STOCK_B"] * 2
    assert rows["factor_value"].to_pylist() == [10.1, 19.8, 9.8, 20.1]
    assert rows["weight"].to_pylist() == [1.0] * 4


def test_missing_month_end_score_does_not_use_an_earlier_value() -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2024, 2, 28), datetime(2024, 2, 29)],
            "asset": ["A", "A"],
            "quantity": [1, 1],
            "score": [1.0, None],
        }
    )
    p = Portfolio(table, initial_cash=1)
    with pytest.warns(UserWarning, match="2024-02-29 有 0 只"):
        result = p.research.group_by_factor(factor="score", groups=1, frequency="1m")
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
    assert "weight" in usage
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
