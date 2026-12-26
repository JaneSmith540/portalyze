"""从原表预览和分析结果两侧核对字段映射。"""

from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from portalyze import Portfolio


def test_csv_mapping_keeps_original_columns_and_overrides_defaults(
    tmp_path: Path,
) -> None:
    path = tmp_path / "stocks.csv"
    header = "timestamp,月份,asset,代码,price,收盘价,评分"
    path.write_text(
        f"{header}\n"
        "原始标签,2025-01-31,000003,000001,停用,10,2\n"
        "原始标签,2025-01-31,000004,000002,停用,11,1\n",
        encoding="utf-8",
    )
    p = Portfolio(path, timestamp="月份", asset="代码", price="收盘价")
    assert p.head().columns.tolist() == header.split(",")
    preview = p.all()
    assert preview["timestamp"].tolist() == ["原始标签", "原始标签"]
    assert preview["asset"].tolist() == ["000003", "000004"]
    values = p.feature("000001", lambda rows: rows["price"])
    assert values.index.tolist() == [datetime(2025, 1, 31)]
    assert values.tolist() == [10]
    groups = p.research.group_by_factor("评分", groups=2, frequency="1m")
    assert groups.members["asset"].to_pylist() == ["000002", "000001"]


@pytest.mark.parametrize("parquet", [False, True])
def test_account_uses_mapped_columns(tmp_path: Path, parquet: bool) -> None:
    table = pa.table(
        {
            "timestamp": [datetime(2025, 1, 15)],
            "月份": [datetime(2025, 1, 31)],
            "asset": ["A"],
            "持仓": [2],
            "收盘价": [12],
            "买入": [20],
            "卖出": [0],
            "费用": [1],
        }
    )
    source: pa.Table | Path = table
    if parquet:
        source = tmp_path / "account.parquet"
        pq.write_table(table, source)
    p = Portfolio(
        source,
        100,
        timestamp="月份",
        quantity="持仓",
        price="收盘价",
        buy_amount="买入",
        sell_amount="卖出",
        fees="费用",
    )
    equity = p.equity()
    assert equity["date"].to_pylist() == [datetime(2025, 1, 31).date()]
    assert equity["equity"].to_pylist() == [103]  # 100 - 20 - 1 + 2 × 12
    assert p.universe is source
    assert p.all()["timestamp"].tolist() == [datetime(2025, 1, 15)]


def test_missing_mapping_does_not_fall_back_to_standard_column(tmp_path: Path) -> None:
    path = tmp_path / "late.csv"
    p = Portfolio(path, timestamp="月份")
    path.write_text("timestamp,asset,price\n2025-01-15,A,10\n", encoding="utf-8")
    with pytest.raises(ValueError, match="月份"):
        p.feature("A", lambda rows: rows["price"])


def test_invalid_mapping_rejected_before_reading() -> None:
    with pytest.raises(ValueError, match="timestamp"):
        Portfolio("missing.csv", timestamp=" ")
    with pytest.raises(ValueError, match="同一列"):
        Portfolio("missing.csv", timestamp="日期", asset="日期")
