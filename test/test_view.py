"""从 Portfolio 预览原始记录，核对行列顺序、取值和行数。"""

from datetime import datetime
from pathlib import Path
from typing import cast

import pandas as pd
import pyarrow as pa
import pytest

from portalyze import Portfolio


@pytest.mark.parametrize("suffix", ["csv", "parquet"])
def test_view_reads_first_five_or_all_file_rows(suffix: str) -> None:
    path = Path(__file__).resolve().parents[1] / "docs" / f"exampla.{suffix}"
    p = Portfolio(path, initial_cash=100_000)

    preview = p.view.head()
    full = p.view.all()

    assert isinstance(preview, pd.DataFrame)
    assert preview.columns.tolist() == [
        "timestamp",
        "asset",
        "quantity",
        "price",
        "buy_amount",
        "sell_amount",
    ]
    assert preview["price"].tolist() == [10.1, 19.8, 9.8, 20.1, 10.2]
    assert full.shape == (8, 6)
    assert pd.isna(full["price"].iloc[-1])
    pd.testing.assert_frame_equal(full.head(), preview)
    pd.testing.assert_frame_equal(p.view.head(100), full)


def test_view_preserves_raw_order_extra_columns_and_nulls() -> None:
    first, second = datetime(2026, 12, 1, 15), datetime(2026, 12, 2, 15)
    table = pa.table(
        {
            "asset": ["B", "A", "C"],
            "score": [None, 0.5, 0.8],
            "timestamp": [second, first, first],
        }
    )
    p = Portfolio(table, initial_cash=100)

    preview = p.view.head(2)
    full = p.view.all()

    assert preview.columns.tolist() == table.column_names
    assert preview["asset"].tolist() == ["B", "A"]
    assert preview["timestamp"].tolist() == [second, first]
    assert pd.isna(preview["score"].iloc[0])
    assert preview["score"].iloc[1] == 0.5
    pd.testing.assert_frame_equal(p.view.head(0), preview.iloc[:0])
    pd.testing.assert_frame_equal(full.head(2), preview)
    assert full["asset"].tolist() == ["B", "A", "C"]
    assert full["score"].iloc[2] == 0.8

    preview.iloc[0, 0] = "X"
    full.iloc[2, 0] = "Y"
    assert table["asset"].to_pylist() == ["B", "A", "C"]


def test_head_checks_row_count_before_reading_file(tmp_path: Path) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100)

    with pytest.raises(ValueError, match="n"):
        p.view.head(-1)
    with pytest.raises(TypeError, match="n"):
        p.view.head(True)
    with pytest.raises(TypeError, match="n"):
        p.view.head(cast(int, 1.5))


def test_view_catalog_does_not_read_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = Portfolio(tmp_path / "missing.parquet", initial_cash=100)

    p.list()
    assert "view" in capsys.readouterr().out
    p.view.list()
    catalog = capsys.readouterr().out
    for method in ("head", "all"):
        assert f"p.view.{method}(" in catalog
        p.view.list(method)
        usage = capsys.readouterr().out
        assert f"p.view.{method}(" in usage
        assert "1d" not in usage
        p.list(f"view.{method}")
        assert capsys.readouterr().out == usage
