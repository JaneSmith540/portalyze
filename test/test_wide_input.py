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


def _returns() -> pd.DataFrame:
    frame: pd.DataFrame = pd.DataFrame(
        {
            "月份": [datetime(2026, month, 1) for month in range(1, 7)],
            "中国石化": [0.01, 0.03, None, 0.06, 0.02, -0.01],
            "上证指数": [0.00, 0.01, None, 0.02, 0.03, -0.02],
            "规模": [0.01, -0.01, 0.02, 0.00, -0.01, 0.03],
            "国债": [None, 0.002, 0.003, 0.002, None, 0.001],
            "备注": ["月度"] * 6,
        }
    )
    return frame


@pytest.mark.parametrize("factor", ["上证指数", ["规模", "上证指数"]])
def test_wide_matches_long_regression(factor: str | list[str]) -> None:
    frame = _returns()
    rows = frame.melt(
        id_vars="月份",
        value_vars=["中国石化", "上证指数", "规模"],
        var_name="asset",
        value_name="return",
    )
    wide = Portfolio(pa.Table.from_pandas(frame), timestamp="月份", wide="return")
    long = Portfolio(pa.Table.from_pandas(rows), timestamp="月份")
    fit = wide.research.factor_regression("中国石化", factor)
    expected = long.research.factor_regression("中国石化", factor)
    assert fit.nobs == expected.nobs == 5
    pd.testing.assert_frame_equal(fit.summary(), expected.summary())

    # 三月缺失仍占一个窗口位置，国债缺值不影响入选月份。
    roll = wide.research.rolling_factor_regression("中国石化", factor, window="3m")
    assert roll["nobs"].tolist() == [1, 2, 2, 2, 2, 3]
    pd.testing.assert_frame_equal(
        roll, long.research.rolling_factor_regression("中国石化", factor, window="3m")
    )


def test_wide_csv_preview_and_projection(tmp_path: Path) -> None:
    path = tmp_path / "月收益.csv"
    frame = _returns()
    frame.to_csv(path, index=False)
    with patch.object(pcsv, "read_csv", wraps=pcsv.read_csv) as read:
        p = Portfolio(path, timestamp="月份", wide="return")
        read.assert_not_called()
        fit = p.research.factor_regression("中国石化", "上证指数")
        assert fit.nobs == 5
        columns = read.call_args.kwargs["convert_options"].include_columns
        assert set(columns) == {"月份", "中国石化", "上证指数"}
    assert p.head(1).columns.tolist() == frame.columns.tolist()
    assert p.all()["备注"].tolist() == frame["备注"].tolist()
    assert p.plot(fit, path=tmp_path / "fit.html").path.is_file()


def test_wide_prices_read_only_requested_asset(tmp_path: Path) -> None:
    path = tmp_path / "prices.parquet"
    table = pa.table(
        {
            "timestamp": ["原列", "原列"],
            "日期": [datetime(2026, 2, 1), datetime(2026, 1, 1)],
            "000001": [11, 10],
            "备注": ["甲", "乙"],
        }
    )
    pq.write_table(table, path)
    p = Portfolio(path, timestamp="日期", wide="price")
    with patch.object(
        pq.ParquetFile, "read", autospec=True, side_effect=pq.ParquetFile.read
    ) as read:
        assert p.feature("000001", lambda rows: rows["price"]).tolist() == [10, 11]
        assert p.plot(asset="000001", path=tmp_path / "price.html").path.is_file()
        assert all(
            call.kwargs["columns"] == ["日期", "000001"] for call in read.call_args_list
        )
    assert p.all()["timestamp"].tolist() == ["原列", "原列"]
    with pytest.raises(ValueError, match="timestamp"):
        p.feature("timestamp", lambda rows: rows["price"])


@pytest.mark.parametrize("scores", [[2.5, 1.5], [Decimal("2.5"), Decimal("1.5")]])
def test_wide_all_assets_and_grouping(scores: list[float | Decimal]) -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2026, 1, 1), datetime(2026, 1, 2)],
            "A": [1, 2],
            "B": scores,
        }
    )
    p = Portfolio(table, wide="score")
    assert p.feature("*", lambda rows: rows["score"]).tolist() == [1, 2.5, 2, 1.5]
    groups = p.research.group_by_factor("score", groups=2, frequency="1d")
    assert groups.members["asset"].to_pylist() == ["A", "B", "B", "A"]
    with pytest.raises(ValueError, match="price"):
        groups.performance(price="price")


def test_wide_invalid_inputs() -> None:
    for name in ("", "asset", "timestamp"):
        with pytest.raises(ValueError, match="wide"):
            Portfolio("missing.csv", wide=name)
    with pytest.raises(ValueError, match="timestamp"):
        Portfolio("missing.csv", asset="代码", wide="price")
    with pytest.raises(ValueError, match="return"):
        Portfolio("missing.csv", wide="price").research.factor_regression("A", "M")
    table = pa.Table.from_pandas(_returns())
    p = Portfolio(table, timestamp="月份", wide="return")
    with pytest.raises(ValueError, match="不存在"):
        p.research.factor_regression("中国石化", "不存在")
    with pytest.raises(ValueError, match="数值"):
        p.research.factor_regression("中国石化", "备注")
    with pytest.raises(ValueError, match="重复"):
        duplicate = Portfolio(
            pa.concat_tables([table, table]), timestamp="月份", wide="return"
        )
        duplicate.research.factor_regression("中国石化", "上证指数")
