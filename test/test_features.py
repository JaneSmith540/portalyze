"""从 Portfolio 调用自定义特征并核对原始观测。"""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import cast

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from portalyze import Portfolio


@pytest.mark.parametrize("file_input", [False, True])
def test_feature_supports_several_fields_and_either_callback_style(
    tmp_path: Path, file_input: bool
) -> None:
    first, second = datetime(2026, 12, 1, 15), datetime(2026, 12, 2, 15)
    table = pa.table(
        {
            "timestamp": [second, first, first],
            "asset": ["A", "B", "A"],
            "price": [21.0, 99.0, 20.0],
            "volume": [3, 9, 5],
        }
    )
    universe: pa.Table | Path = table
    if file_input:
        universe = tmp_path / "features.parquet"
        pq.write_table(table, universe)
    p = Portfolio(universe, initial_cash=100)

    def estimated_turnover(frame: pd.DataFrame) -> pd.Series:
        assert frame.columns.tolist() == ["asset", "price", "volume"]
        assert frame["asset"].tolist() == ["A", "A"]
        return frame["price"] * frame["volume"]

    result = p.calculate.feature("A", estimated_turnover)
    assert isinstance(result.index, pd.DatetimeIndex)
    assert result.index.name == "timestamp"
    assert result.index.tolist() == [first, second]
    assert result.tolist() == [100.0, 63.0]
    pd.testing.assert_series_equal(
        result, p.calculate.feature("A", lambda frame: frame["price"] * frame["volume"])
    )


def test_feature_runs_rolling_separately_for_each_asset_and_keeps_missing_values() -> (
    None
):
    first = datetime(2026, 12, 1, 15)
    second = datetime(2026, 12, 2, 15)
    third = datetime(2026, 12, 3, 15)
    p = Portfolio(
        pa.table(
            {
                "timestamp": [third, second, third, first, first, second],
                "asset": ["B", "A", "A", "B", "A", "B"],
                "price": [30.0, 4.0, None, 10.0, 2.0, 20.0],
            }
        ),
        initial_cash=100,
    )

    result = p.calculate.feature("*", lambda frame: frame["price"].rolling(2).mean())

    assert isinstance(result.index, pd.MultiIndex)
    assert result.index.names == ["timestamp", "asset"]
    assert result.index.tolist() == [
        (first, "A"),
        (first, "B"),
        (second, "A"),
        (second, "B"),
        (third, "A"),
        (third, "B"),
    ]
    assert result.isna().tolist() == [True, True, False, False, True, False]
    assert result.dropna().tolist() == [3.0, 15.0, 25.0]


def test_feature_rejects_unknown_assets_and_invalid_callback_results() -> None:
    p = Portfolio(
        pa.table(
            {
                "timestamp": [datetime(2026, 12, 1)],
                "asset": ["A"],
                "price": [20.0],
            }
        ),
        initial_cash=100,
    )

    with pytest.raises(ValueError, match="UNKNOWN"):
        p.calculate.feature("UNKNOWN", lambda frame: frame["price"])
    with pytest.raises(ValueError, match="索引"):
        p.calculate.feature("A", lambda frame: frame["price"].reset_index(drop=True))

    def non_series(frame: pd.DataFrame) -> pd.DataFrame:
        return frame

    with pytest.raises(TypeError, match="Series"):
        p.calculate.feature("A", cast(Callable[[pd.DataFrame], pd.Series], non_series))
