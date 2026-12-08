"""用真实 Parquet 文件验证分析入口；每个 test_ 函数描述一种使用场景。"""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from portalyze import analyze_parquet

SAMPLE_PATH = Path(__file__).with_name("universal_table_example.parquet")


def test_analyze_example_parquet() -> None:
    """像使用者一样读取仓库样例，核对手算结果。"""
    # 1. 准备：使用已有的真实文件，以及独立传入的账户初始资金。
    initial_capital = 100_000.0

    # 2. 调用：这就是以后在自己的脚本中调用分析函数的方式。
    result = analyze_parquet(SAMPLE_PATH, initial_capital=initial_capital)

    # 3. 核对：assert 表示“这里的结果必须符合预期”。
    assert result.trade_count == 3
    assert [trade.asset for trade in result.trades] == [
        "STOCK_A",
        "STOCK_B",
        "STOCK_C",
    ]
    # 价格是浮点数，approx 允许极小的计算误差。
    assert [trade.pnl for trade in result.trades] == pytest.approx([120.0, -30.0, 0.0])
    assert result.total_pnl == pytest.approx(90.0)
    assert result.ending_capital == pytest.approx(100_090.0)
    assert result.total_return == pytest.approx(0.0009)  # 90 / 100000，即 0.09%。


def test_initial_capital_is_an_independent_parameter() -> None:
    """同一份买卖记录，换初始资金后盈亏不变，账户收益率会变化。"""
    result = analyze_parquet(str(SAMPLE_PATH), initial_capital=200_000.0)

    assert result.total_pnl == pytest.approx(90.0)
    assert result.ending_capital == pytest.approx(200_090.0)
    assert result.total_return == pytest.approx(0.00045)


def test_missing_file_reports_file_not_found(tmp_path: Path) -> None:
    """文件路径写错时，应收到明确异常。"""
    missing_path = tmp_path / "does_not_exist.parquet"

    # raises 表示：这次调用应该抛出指定异常；没有报错也算测试失败。
    with pytest.raises(FileNotFoundError):
        analyze_parquet(missing_path, initial_capital=100_000.0)


@pytest.mark.parametrize(
    "initial_capital",
    [0.0, -1.0, float("nan"), float("inf"), True],
    ids=["zero", "negative", "nan", "infinity", "boolean"],
)
def test_initial_capital_must_be_a_positive_finite_number(
    initial_capital: float,
) -> None:
    """parametrize 会用上面每个值，分别运行同一条检查。"""
    with pytest.raises(ValueError, match="initial_capital"):
        analyze_parquet(SAMPLE_PATH, initial_capital=initial_capital)


def test_empty_table_keeps_the_initial_capital(tmp_path: Path) -> None:
    """格式正确但没有买卖记录，表示这次没有发生交易。"""
    empty_table = pq.read_table(SAMPLE_PATH).slice(0, 0)
    empty_path = tmp_path / "empty.parquet"
    pq.write_table(empty_table, empty_path)

    result = analyze_parquet(empty_path, initial_capital=100_000.0)

    assert result.trade_count == 0
    assert result.trades == ()
    assert result.total_pnl == pytest.approx(0.0)
    assert result.ending_capital == pytest.approx(100_000.0)
    assert result.total_return == pytest.approx(0.0)


def test_missing_buy_price_column_reports_its_name(tmp_path: Path) -> None:
    """用临时文件模拟缺列，不修改仓库里的原始样例。"""
    incomplete_table = pq.read_table(SAMPLE_PATH).drop(["buy_price"])
    incomplete_path = tmp_path / "missing_buy_price.parquet"
    pq.write_table(incomplete_table, incomplete_path)

    with pytest.raises(ValueError, match="buy_price"):
        analyze_parquet(incomplete_path, initial_capital=100_000.0)


@pytest.mark.parametrize("quantity", [0.0, -1.0], ids=["zero", "negative"])
def test_quantity_must_be_positive(tmp_path: Path, quantity: float) -> None:
    """当前样例口径是一笔已完成的多头买卖，数量必须大于零。"""
    table = pq.read_table(SAMPLE_PATH)
    quantities = pa.array([quantity, 150.0, 100.0], type=pa.float64())
    invalid_table = table.set_column(
        table.column_names.index("quantity"), "quantity", quantities
    )
    invalid_path = tmp_path / "invalid_quantity.parquet"
    pq.write_table(invalid_table, invalid_path)

    with pytest.raises(ValueError, match="quantity"):
        analyze_parquet(invalid_path, initial_capital=100_000.0)


def test_selling_before_buying_is_rejected(tmp_path: Path) -> None:
    """把原始买卖时间交换，模拟数据中日期顺序写反。"""
    table = pq.read_table(SAMPLE_PATH)
    invalid_table = table.set_column(0, "period_start", table.column("period_end"))
    invalid_table = invalid_table.set_column(
        1, "period_end", table.column("period_start")
    )
    invalid_path = tmp_path / "reversed_dates.parquet"
    pq.write_table(invalid_table, invalid_path)

    with pytest.raises(ValueError, match="period_start|period_end"):
        analyze_parquet(invalid_path, initial_capital=100_000.0)


@pytest.mark.parametrize(
    ("column_name", "invalid_price"),
    [("buy_price", 0.0), ("sell_price", float("nan")), ("buy_price", float("inf"))],
    ids=["zero-buy-price", "nan-sell-price", "infinite-buy-price"],
)
def test_prices_must_be_positive_finite_numbers(
    tmp_path: Path, column_name: str, invalid_price: float
) -> None:
    """价格不能为零、NaN 或无穷大。"""
    table = pq.read_table(SAMPLE_PATH)
    prices = pa.array([invalid_price, 20.0, 30.0], type=pa.float64())
    invalid_table = table.set_column(
        table.column_names.index(column_name), column_name, prices
    )
    invalid_path = tmp_path / "invalid_price.parquet"
    pq.write_table(invalid_table, invalid_path)

    with pytest.raises(ValueError, match=column_name):
        analyze_parquet(invalid_path, initial_capital=100_000.0)


@pytest.mark.parametrize("asset", ["", "   ", None], ids=["empty", "blank", "null"])
def test_asset_code_cannot_be_empty(tmp_path: Path, asset: str | None) -> None:
    """缺少标的代码时，不应继续生成看似正常的分析结果。"""
    table = pq.read_table(SAMPLE_PATH)
    assets = pa.array([asset, "STOCK_B", "STOCK_C"], type=pa.string())
    invalid_table = table.set_column(table.column_names.index("asset"), "asset", assets)
    invalid_path = tmp_path / "invalid_asset.parquet"
    pq.write_table(invalid_table, invalid_path)

    with pytest.raises(ValueError, match="asset"):
        analyze_parquet(invalid_path, initial_capital=100_000.0)


def test_daylight_saving_clock_change_uses_actual_time_order(tmp_path: Path) -> None:
    """夏令时回拨时，钟面上的卖出时间较早，实际卖出仍可能更晚。"""
    new_york = ZoneInfo("America/New_York")
    # 01:30 第一次出现时是 UTC 05:30；01:15 第二次出现时是 UTC 06:15。
    bought_at = datetime(2026, 11, 1, 1, 30, tzinfo=new_york, fold=0)
    sold_at = datetime(2026, 11, 1, 1, 15, tzinfo=new_york, fold=1)
    timestamp_type = pa.timestamp("us", tz="America/New_York")
    table = pq.read_table(SAMPLE_PATH).slice(0, 1)
    table = table.set_column(
        0, "period_start", pa.array([bought_at], type=timestamp_type)
    )
    table = table.set_column(1, "period_end", pa.array([sold_at], type=timestamp_type))
    example_path = tmp_path / "daylight_saving_change.parquet"
    pq.write_table(table, example_path)

    result = analyze_parquet(example_path, initial_capital=100_000.0)

    assert result.trade_count == 1
    assert result.total_pnl == pytest.approx(120.0)


def test_empty_table_still_requires_a_string_asset_column(tmp_path: Path) -> None:
    """没有数据行时，也必须检查字段类型，不能把数字列当作标的代码。"""
    empty_table = pq.read_table(SAMPLE_PATH).slice(0, 0)
    invalid_table = empty_table.set_column(
        empty_table.column_names.index("asset"),
        "asset",
        pa.array([], type=pa.int64()),
    )
    invalid_path = tmp_path / "empty_with_numeric_asset.parquet"
    pq.write_table(invalid_table, invalid_path)

    with pytest.raises(ValueError, match="asset"):
        analyze_parquet(invalid_path, initial_capital=100_000.0)
