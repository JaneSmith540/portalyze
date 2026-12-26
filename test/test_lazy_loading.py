"""核对文件读取边界，不能先读完整表再丢弃无关列。"""

from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pyarrow as pa
import pyarrow.csv as pcsv
import pyarrow.parquet as pq
import pytest

from portalyze import Portfolio


def test_csv_preview_stops_before_invalid_later_batch(tmp_path: Path) -> None:
    path = tmp_path / "preview.csv"
    # 超过 Arrow 默认的首个 1 MiB 批次，末行的价格只有读取全表时才会解析。
    path.write_text(
        "asset,price\n" + "000001,10\n" * 130_000 + "000002,invalid\n",
        encoding="utf-8",
    )
    p = Portfolio(path)
    assert p.head(1)["asset"].tolist() == ["000001"]
    with pytest.raises(ValueError, match="CSV"):
        p.all()


def test_csv_loads_mapped_columns_as_needed(tmp_path: Path) -> None:
    path = tmp_path / "data.csv"
    path.write_text(
        '月份,代码,"评分,一",市值,收盘价,fees\n'
        "2025-01-31,000001,1,10,100,无关\n"
        "2025-02-28,000001,2,20,105,无关\n",
        encoding="utf-8-sig",
    )
    with patch.object(pcsv, "read_csv", wraps=pcsv.read_csv) as read:
        p = Portfolio(
            path, timestamp="月份", asset="代码", price="收盘价", quantity="未提供"
        )
        p.list()
        read.assert_not_called()
        groups = p.research.group_by_factor(
            "评分,一", groups=1, frequency="1m", weight_by="市值"
        )
        assert read.call_args.kwargs["convert_options"].include_columns == [
            "月份",
            "代码",
            "评分,一",
            "市值",
        ]
        with pytest.raises(ValueError, match="daily_return"):
            groups.performance(price="price", daily_return="ret")
        groups.performance(price="市值")
        assert read.call_count == 1
        result = groups.performance(price="price")
        assert result.periods["return"][0].as_py() == pytest.approx(0.05)
        assert read.call_args.kwargs["convert_options"].include_columns == ["收盘价"]
        p.plot(asset="000001", path=tmp_path / "stock.html")
        assert read.call_args.kwargs["convert_options"].include_columns == [
            "月份",
            "代码",
            "收盘价",
        ]
    with pytest.raises(ValueError, match="CSV"):
        p.all()


def test_account_reads_only_snapshot_fields_and_reuses_history(tmp_path: Path) -> None:
    path = tmp_path / "account.csv"
    path.write_text(
        "timestamp,asset,quantity,price,buy_amount,sell_amount,费用,score\n"
        "2025-01-31,A,2,12,20,0,1,90\n",
        encoding="utf-8",
    )
    p = Portfolio(path, 100, fees="费用")
    with patch.object(pcsv, "read_csv", wraps=pcsv.read_csv) as read:
        assert p.equity()["equity"].to_pylist() == [103]
        assert p.returns() == pytest.approx(0.03)
        assert read.call_count == 1
        fields = read.call_args.kwargs["convert_options"].include_columns
        assert "费用" in fields and "score" not in fields


def test_changed_file_cannot_supply_returns_for_old_groups(tmp_path: Path) -> None:
    path = tmp_path / "series.csv"
    path.write_text(
        "timestamp,asset,score,price\n2025-01-31,A,1,10\n", encoding="utf-8"
    )
    groups = Portfolio(path).research.group_by_factor("score", groups=1, frequency="1m")
    path.write_text(
        "timestamp,asset,score,price\n2025-01-31,B,2,100\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="重新分组"):
        groups.performance(price="price")


def test_parquet_projection_and_preview(tmp_path: Path) -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2025, 1, day) for day in (1, 1, 2, 2)],
            "asset": ["A", "M", "A", "M"],
            "return": [0.01, 0, 0.03, 0.01],
            "extra": [1, 2, 3, 4],
        }
    )
    path = tmp_path / "returns.parquet"
    pq.write_table(table, path, row_group_size=1)
    p = Portfolio(path)
    with patch.object(
        pq.ParquetFile, "read", autospec=True, side_effect=pq.ParquetFile.read
    ) as read:
        assert p.head(0).columns.tolist() == table.column_names
        assert p.head(2)["extra"].tolist() == [1, 2]
        read.assert_not_called()
        assert p.research.factor_regression("A", "M").beta == pytest.approx(2)
        assert read.call_args.kwargs["columns"] == ["timestamp", "asset", "return"]
    assert p.feature("A", lambda rows: rows["extra"]).tolist() == [1, 3]
