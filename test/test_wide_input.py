"""用同一组月收益核对宽表与手动转成长表的结果。"""

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pyarrow as pa
import pyarrow.csv as pcsv
import pyarrow.parquet as pq
import pytest

from portalyze import Portfolio


@pytest.fixture
def monthly() -> pa.Table:
    return pa.table(
        {
            "月份": [datetime(2026, month, 1) for month in range(1, 7)],
            "timestamp": ["原列"] * 6,
            "中国石化": [0.01, 0.03, None, 0.06, 0.02, -0.01],
            "上证指数": [0.00, 0.01, None, 0.02, 0.03, -0.02],
            "规模": [0.01, -0.01, 0.02, 0.00, -0.01, 0.03],
            "国债": [None, 0.002, 0.003, 0.002, None, 0.001],
            "备注": ["月度"] * 6,
        }
    )


@pytest.mark.parametrize("factor", ["上证指数", ["规模", "上证指数"]])
def test_wide_regression(monthly: pa.Table, factor: str | list[str]) -> None:
    rows = monthly.to_pandas().melt(
        id_vars="月份",
        value_vars=["中国石化", "上证指数", "规模"],
        var_name="asset",
        value_name="return",
    )
    wide = Portfolio(monthly, timestamp="月份", wide="return").research
    long = Portfolio(pa.Table.from_pandas(rows), timestamp="月份").research
    fit = wide.factor_regression("中国石化", factor)
    expected = long.factor_regression("中国石化", factor)
    assert fit.nobs == expected.nobs == 5
    pd.testing.assert_frame_equal(fit.summary(), expected.summary())

    # 三月缺失仍占一个窗口位置，国债缺值不影响入选月份。
    roll = wide.rolling_factor_regression("中国石化", factor, window="3m")
    assert roll["nobs"].tolist() == [1, 2, 2, 2, 2, 3]
    expected_roll = long.rolling_factor_regression("中国石化", factor, window="3m")
    pd.testing.assert_frame_equal(roll, expected_roll)


def test_wide_csv_preview_and_projection(tmp_path: Path, monthly: pa.Table) -> None:
    path = tmp_path / "月收益.csv"
    pcsv.write_csv(monthly, path)
    with patch.object(pcsv, "read_csv", wraps=pcsv.read_csv) as read:
        p = Portfolio(path, timestamp="月份", wide="return")
        read.assert_not_called()
        fit = p.research.factor_regression("中国石化", "上证指数")
        assert fit.nobs == 5
        columns = read.call_args.kwargs["convert_options"].include_columns
        assert set(columns) == {"月份", "中国石化", "上证指数"}
    assert p.head(1).columns.tolist() == monthly.column_names
    assert p.all()["备注"].tolist() == monthly["备注"].to_pylist()
    assert p.plot(fit, path=tmp_path / "fit.html").path.is_file()


def test_wide_prices(tmp_path: Path, monthly: pa.Table) -> None:
    path = tmp_path / "prices.parquet"
    table = monthly.take([1, 0]).append_column("000001", pa.array([11, 10]))
    pq.write_table(table, path)
    p = Portfolio(path, timestamp="月份", wide="price")
    with patch.object(
        pq.ParquetFile, "read", autospec=True, side_effect=pq.ParquetFile.read
    ) as read:
        assert p.feature("000001", lambda rows: rows["price"]).tolist() == [10, 11]
        assert p.plot(asset="000001", path=tmp_path / "price.html").path.is_file()
        read.assert_called()
        for call in read.call_args_list:
            assert call.kwargs["columns"] == ["月份", "000001"]
    assert p.all()["timestamp"].tolist() == ["原列", "原列"]
    with pytest.raises(ValueError, match="timestamp"):
        p.feature("timestamp", lambda rows: rows["price"])


@pytest.mark.parametrize("scores", [[2.5, 1.5], [Decimal("2.5"), Decimal("1.5")]])
def test_wide_all_assets_and_grouping(scores: list[float | Decimal]) -> None:
    dates = [datetime(2026, 1, 1), datetime(2026, 1, 2)]
    table = pa.table({"timestamp": dates, "A": [1, 2], "B": scores})
    p = Portfolio(table, wide="score")
    assert p.feature("*", lambda rows: rows["score"]).tolist() == [1, 2.5, 2, 1.5]
    groups = p.research.group_by_factor("score", groups=2, frequency="1d")
    assert groups.members["asset"].to_pylist() == ["A", "B", "B", "A"]
    with pytest.raises(ValueError, match="price"):
        groups.performance(price="price")


def test_wide_invalid_inputs(monthly: pa.Table) -> None:
    for name in ("", "asset", "timestamp"):
        with pytest.raises(ValueError, match="wide"):
            Portfolio("missing.csv", wide=name)
    with pytest.raises(ValueError, match="timestamp"):
        Portfolio("missing.csv", asset="代码", wide="price")
    with pytest.raises(ValueError, match="return"):
        Portfolio("missing.csv", wide="price").research.factor_regression("A", "M")
    p = Portfolio(monthly, timestamp="月份", wide="return")
    with pytest.raises(ValueError, match="不存在"):
        p.research.factor_regression("中国石化", "不存在")
    with pytest.raises(ValueError, match="数值"):
        p.research.factor_regression("中国石化", "备注")
    duplicate = Portfolio(monthly.take([0, 0]), timestamp="月份", wide="return")
    with pytest.raises(ValueError, match="重复"):
        duplicate.research.factor_regression("中国石化", "上证指数")
