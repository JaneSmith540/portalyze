"""直接调用 Portfolio 的业务测试：准备小表、执行函数、核对手算结果。"""

import csv
from collections.abc import Sequence
from datetime import date, datetime, timezone
from html import escape
from math import sqrt
from pathlib import Path
from typing import cast

import pyarrow as pa
import pytest

from portalyze import Portfolio

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "docs" / "exampla.parquet"
CSV_COLUMNS = ("timestamp", "asset", "quantity", "price", "buy_amount", "sell_amount")


def _write_csv(
    tmp_path: Path,
    rows: Sequence[Sequence[object]],
    *,
    columns: Sequence[str] = CSV_COLUMNS,
    filename: str = "universe.csv",
) -> Path:
    """在 pytest 提供的临时目录中准备 CSV，空价格由 None 表示。"""
    path = tmp_path / filename
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def _snapshots(
    timestamps: list[datetime],
    quantities: list[float],
    prices: Sequence[float | None],
    *,
    assets: list[str] | None = None,
    buy_amounts: list[float] | None = None,
    sell_amounts: list[float] | None = None,
    fees: list[float] | None = None,
) -> pa.Table:
    """只帮助准备测试表；没有传入的买卖金额默认为零。"""
    size = len(timestamps)
    time_column = (
        pa.array(timestamps) if timestamps else pa.array([], type=pa.timestamp("us"))
    )
    columns = {
        "timestamp": time_column,
        "asset": pa.array(assets if assets is not None else ["STOCK_A"] * size),
        "quantity": pa.array(quantities, type=pa.float64()),
        "price": pa.array(prices, type=pa.float64()),
        "buy_amount": pa.array(
            buy_amounts if buy_amounts is not None else [0.0] * size,
            type=pa.float64(),
        ),
        "sell_amount": pa.array(
            sell_amounts if sell_amounts is not None else [0.0] * size,
            type=pa.float64(),
        ),
    }
    if fees is not None:
        columns["fees"] = pa.array(fees, type=pa.float64())
    return pa.table(columns)


def _price_portfolio(prices: list[float]) -> Portfolio:
    """花 100 元买一股并继续持有，让收盘价直接等于账户总资产。"""
    return Portfolio(
        _snapshots(
            [datetime(2026, 12, day + 1, 15) for day in range(len(prices))],
            [1.0] * len(prices),
            prices,
            buy_amounts=[100.0] + [0.0] * (len(prices) - 1),
        ),
        initial_cash=100.0,
    )


@pytest.mark.parametrize("suffix", ["parquet", "csv"])
def test_read_real_file_and_reconstruct_daily_account(suffix: str) -> None:
    """实际使用：同一份样例的两种文件都能查看每天的现金和总资产。"""
    # 准备：初始 10 万元，样例覆盖买入、持有、卖出和完全空仓。
    p = Portfolio(SAMPLE_PATH.with_suffix(f".{suffix}"), initial_cash=100_000.0)

    # 执行：不需要自己写 pandas 或逐笔计算代码。
    equity = p.calculate.equity()
    total_return = p.calculate.returns()

    # 核对：这些数字可以逐行对照 docs/universe_table.md 手算。
    assert equity.column_names == [
        "date",
        "cash",
        "positions_value",
        "equity",
        "return",
    ]
    assert equity["date"].to_pylist() == [
        date(2026, 12, 1),
        date(2026, 12, 2),
        date(2026, 12, 3),
        date(2026, 12, 4),
        date(2026, 12, 7),
    ]
    assert equity["cash"].to_pylist() == pytest.approx(
        [91_000, 91_000, 97_120, 100_090, 100_090]
    )
    assert equity["positions_value"].to_pylist() == pytest.approx(
        [9_030, 8_895, 3_000, 0, 0]
    )
    assert equity["equity"].to_pylist() == pytest.approx(
        [100_030, 99_895, 100_120, 100_090, 100_090]
    )
    assert equity["return"].to_pylist() == pytest.approx(
        [30 / 100_000, -135 / 100_030, 225 / 99_895, -30 / 100_120, 0]
    )
    assert total_return == pytest.approx(0.0009)


def test_csv_and_parquet_produce_the_same_account_and_metrics() -> None:
    """同样的记录换一种文件格式，账户明细和指标应完全对应。"""
    # 准备：读取 docs 中并排放置的两种格式。
    parquet = Portfolio(SAMPLE_PATH, initial_cash=100_000.0)
    csv_portfolio = Portfolio(SAMPLE_PATH.with_suffix(".csv"), initial_cash=100_000.0)

    # 执行：两次都调用用户公开使用的计算入口。
    csv_equity = csv_portfolio.calculate.equity()
    csv_metrics = csv_portfolio.calculate.summary()

    # 核对：价格空值、时间和所有账户指标都应保持相同含义。
    assert csv_equity.equals(parquet.calculate.equity())
    assert csv_metrics == pytest.approx(parquet.calculate.summary())


def test_csv_accepts_uppercase_extension_and_explicit_fees(tmp_path: Path) -> None:
    """CSV 后缀大小写均可，手续费会按实际金额扣除一次。"""
    # 准备：先花 100 元买入，后来收回 110 元，两次费用各 1 元。
    path = _write_csv(
        tmp_path,
        [
            ["2026-12-01 15:00:00", "STOCK_A", 10, 12, 100, 0, 1],
            ["2026-12-02 15:00:00", "STOCK_A", 0, None, 0, 110, 1],
        ],
        columns=(*CSV_COLUMNS, "fees"),
        filename="universe.CSV",
    )
    p = Portfolio(path, initial_cash=200.0)

    equity = p.calculate.equity()

    assert equity["cash"].to_pylist() == pytest.approx([99, 208])
    assert equity["equity"].to_pylist() == pytest.approx([219, 208])
    assert p.calculate.returns() == pytest.approx(0.04)


def test_csv_preserves_numeric_looking_asset_codes(tmp_path: Path) -> None:
    """000001 和 1 是两个字符串代码，各自的持仓都应保留。"""
    path = _write_csv(
        tmp_path,
        [
            ["2026-12-01 15:00:00", "000001", 1, 10, 10, 0],
            ["2026-12-01 15:00:00", "1", 1, 20, 20, 0],
        ],
    )

    equity = Portfolio(path, initial_cash=100.0).calculate.equity()

    assert equity["cash"].to_pylist() == pytest.approx([70])
    assert equity["positions_value"].to_pylist() == pytest.approx([30])


@pytest.mark.parametrize(
    ("first_time", "second_time"),
    [
        ("2026-12-01T23:30:00Z", "2026-12-02T00:30:00Z"),
        ("2026-12-02T07:30:00+08:00", "2026-12-02T08:30:00+08:00"),
    ],
    ids=["utc-z", "beijing-offset"],
)
def test_csv_timezone_offsets_follow_the_analysis_timezone(
    tmp_path: Path, first_time: str, second_time: str
) -> None:
    """同两个时刻在北京时间里属于同一天，在 UTC 里跨过午夜。"""
    path = _write_csv(
        tmp_path,
        [
            [first_time, "STOCK_A", 1, 110, 100, 0],
            [second_time, "STOCK_A", 1, 105, 0, 0],
        ],
    )

    beijing = Portfolio(path, initial_cash=100.0).calculate.equity()
    utc = Portfolio(path, initial_cash=100.0, timezone="UTC").calculate.equity()

    assert beijing["date"].to_pylist() == [date(2026, 12, 2)]
    assert beijing["equity"].to_pylist() == pytest.approx([105])
    assert utc["date"].to_pylist() == [date(2026, 12, 1), date(2026, 12, 2)]


@pytest.mark.parametrize(
    ("first_time", "second_time"),
    [
        ("2026-12-01 23:30:00", "2026-12-02 00:30:00"),
        ("2026-12-01", "2026-12-02"),
    ],
    ids=["local-datetime", "local-date"],
)
def test_csv_local_timestamps_use_the_default_timezone(
    tmp_path: Path, first_time: str, second_time: str
) -> None:
    """省略时区时使用北京时间；纯日期按该日零点解释。"""
    path = _write_csv(
        tmp_path,
        [
            [first_time, "STOCK_A", 1, 110, 100, 0],
            [second_time, "STOCK_A", 1, 105, 0, 0],
        ],
    )

    equity = Portfolio(path, initial_cash=100.0).calculate.equity()

    assert equity["date"].to_pylist() == [date(2026, 12, 1), date(2026, 12, 2)]


def test_csv_keeps_distinct_submicrosecond_snapshots(tmp_path: Path) -> None:
    """两个相邻纳秒快照分别记录买入和卖出，现金流应累计到账户。"""
    path = _write_csv(
        tmp_path,
        [
            ["2026-12-01T10:00:00.000000001+08:00", "STOCK_A", 1, 100, 100, 0],
            ["2026-12-01T10:00:00.000000002+08:00", "STOCK_A", 0, 110, 0, 110],
        ],
    )

    equity = Portfolio(path, initial_cash=100.0).calculate.equity()

    assert equity["equity"].to_pylist() == pytest.approx([110])


@pytest.mark.parametrize(
    ("columns", "row"),
    [
        (CSV_COLUMNS, ["bad-time", "STOCK_A", 0, None, 0, 0]),
        (CSV_COLUMNS[:-1], ["2026-12-01 15:00:00", "STOCK_A", 0, None, 0]),
        (
            ("timestamp", "asset", "quantity", "price", "buy_amount", "price"),
            ["2026-12-01 15:00:00", "STOCK_A", 0, None, 0, None],
        ),
        (CSV_COLUMNS, ["2026-12-01 15:00:00", "STOCK_A", 0, "NaN", 0, 0]),
    ],
    ids=["bad-timestamp", "missing-column", "duplicate-header", "nonfinite-price"],
)
def test_invalid_csv_inputs_raise_clear_errors(
    tmp_path: Path, columns: Sequence[str], row: Sequence[object]
) -> None:
    """时间、表头和数值都遵循同一份宇宙表约定。"""
    path = _write_csv(tmp_path, [row], columns=columns)

    with pytest.raises(ValueError):
        Portfolio(path, initial_cash=100.0).calculate.returns()


def test_duplicate_csv_records_are_rejected(tmp_path: Path) -> None:
    """同一时点、同一标的应有一条完整记录。"""
    row = ["2026-12-01 15:00:00", "STOCK_A", 1, 100, 100, 0]
    path = _write_csv(tmp_path, [row, row])

    with pytest.raises(ValueError):
        Portfolio(path, initial_cash=200.0).calculate.returns()


def test_four_core_metrics_match_a_hand_calculated_example() -> None:
    """三天赚 10%、亏 10%、持平，最后比最初少 1%。"""
    # 准备：总资产依次为 110、99、99 元。
    p = _price_portfolio([110.0, 99.0, 99.0])

    # 执行：用一年 3 期，让这个小样本的年化计算也能直接手算。
    result = p.calculate.summary(annualization=3)

    # 核对：日收益 [0.1, -0.1, 0] 的样本标准差为 0.1。
    assert p.calculate.returns() == pytest.approx(-0.01)
    assert p.calculate.returns(annualized=True, annualization=3) == pytest.approx(-0.01)
    assert p.calculate.volatility(annualization=3) == pytest.approx(0.1 * sqrt(3))
    assert p.calculate.sharpe(annualization=3) == pytest.approx(0.0, abs=1e-12)
    assert p.calculate.max_drawdown() == pytest.approx(-0.1)
    assert p.calculate.calmar(annualization=3) == pytest.approx(-0.1)
    assert result == pytest.approx(
        {
            "total_return": -0.01,
            "annual_return": -0.01,
            "annual_volatility": 0.1 * sqrt(3),
            "sharpe": 0.0,
            "max_drawdown": -0.1,
            "calmar": -0.1,
        },
        abs=1e-12,
    )


def test_metric_time_range_uses_the_previous_close_as_its_baseline() -> None:
    """区间开始前的一天提供收益基准，更早的峰值不参与回撤。"""
    p = _price_portfolio([200.0, 120.0, 108.0, 118.8, 240.0])
    start, end = "2026-12-03", date(2026, 12, 4)

    # 以 120 为基准，区间两天分别亏 10% 和赚 10%，累计亏 1%。
    result = p.calculate.summary(annualization=2, start_time=start, end_time=end)
    assert result == pytest.approx(
        {
            "total_return": -0.01,
            "annual_return": -0.01,
            "annual_volatility": 0.2,
            "sharpe": 0.0,
            "max_drawdown": -0.1,
            "calmar": -0.1,
        },
        abs=1e-12,
    )
    assert p.calculate.returns(start_time=start, end_time=end) == pytest.approx(-0.01)
    assert p.calculate.returns(
        annualized=True, annualization=2, start_time=start, end_time=end
    ) == pytest.approx(-0.01)
    assert p.calculate.volatility(
        annualization=2, start_time=start, end_time=end
    ) == pytest.approx(0.2)
    assert p.calculate.sharpe(
        annualization=2, start_time=start, end_time=end
    ) == pytest.approx(0.0, abs=1e-12)
    assert p.calculate.max_drawdown(start_time=start, end_time=end) == pytest.approx(
        -0.1
    )
    assert p.calculate.calmar(
        annualization=2, start_time=start, end_time=end
    ) == pytest.approx(-0.1)


def test_metric_time_range_allows_either_bound_or_neither() -> None:
    """省略任意一端时使用该端的完整数据。"""
    p = _price_portfolio([200.0, 120.0, 108.0, 118.8, 240.0])

    assert p.calculate.returns(start_time="2026-12-03") == pytest.approx(1.0)
    assert p.calculate.returns(end_time="2026-12-04") == pytest.approx(0.188)
    assert p.calculate.summary(
        annualization=5, start_time="2026-11-30", end_time="2026-12-31"
    ) == pytest.approx(p.calculate.summary(annualization=5))


@pytest.mark.parametrize(
    ("start_time", "end_time", "message"),
    [
        ("20261201", None, "start_time 必须为 YYYY-MM-DD"),
        (None, "2026-02-30", "end_time 必须为 YYYY-MM-DD"),
        (datetime(2026, 12, 1, 15), None, "start_time 必须为 YYYY-MM-DD"),
        ("2026-12-02", "2026-12-01", "start_time 不能晚于 end_time"),
        ("2026-12-03", None, "没有账户观测日"),
        (None, "2026-11-30", "没有账户观测日"),
    ],
)
def test_invalid_metric_time_ranges_raise_value_error(
    start_time: str | date | None, end_time: str | date | None, message: str
) -> None:
    """格式错误、起止颠倒或没有观测时，提示具体原因。"""
    p = _price_portfolio([110.0, 99.0])

    with pytest.raises(ValueError, match=message):
        p.calculate.returns(start_time=start_time, end_time=end_time)


def test_metric_time_range_uses_local_dates_and_skips_days_without_observations() -> (
    None
):
    """跨过北京午夜的记录按当地日期筛选，并使用最近一次观测作基准。"""
    p = Portfolio(
        _snapshots(
            [
                datetime(2026, 12, 1, 15, 59, tzinfo=timezone.utc),
                datetime(2026, 12, 2, 16, tzinfo=timezone.utc),
            ],
            [1.0, 1.0],
            [120.0, 132.0],
            buy_amounts=[100.0, 0.0],
        ),
        initial_cash=100.0,
    )

    day = "2026-12-03"
    assert p.calculate.returns(start_time=day, end_time=day) == pytest.approx(0.1)
    assert p.calculate.volatility(start_time=day, end_time=day) is None
    assert p.calculate.sharpe(start_time=day, end_time=day) is None


def test_metric_time_range_can_end_at_zero_equity_without_computing_later_returns() -> (
    None
):
    """允许区间结束时归零，并拒绝以零资产作为区间起点。"""
    p = _price_portfolio([110.0, 99.0, 0.0, 100.0])

    summary = p.calculate.summary(annualization=3, end_time="2026-12-03")
    assert summary["total_return"] == -1.0
    assert summary["annual_return"] == -1.0
    assert summary["max_drawdown"] == -1.0
    with pytest.raises(ValueError, match="区间开始前的账户总资产必须为正数"):
        p.calculate.returns(start_time="2026-12-04")


def test_use_actual_trade_amount_and_deduct_fees_once() -> None:
    """买入实际花 100 元，估值却为 120 元，不能拿估值猜成交金额。"""
    table = _snapshots(
        [datetime(2026, 12, day, 15) for day in (1, 2, 3)],
        [10.0, 10.0, 0.0],
        [12.0, 11.0, None],
        buy_amounts=[100.0, 0.0, 0.0],
        sell_amounts=[0.0, 0.0, 110.0],
        fees=[1.0, 0.0, 1.0],
    )
    p = Portfolio(table, initial_cash=200.0)

    equity = p.calculate.equity()

    assert equity["cash"].to_pylist() == pytest.approx([99, 99, 208])
    assert equity["equity"].to_pylist() == pytest.approx([219, 209, 208])
    assert p.calculate.returns() == pytest.approx(0.04)


def test_intraday_round_trip_accumulates_all_cash_flows() -> None:
    """日内先买后卖，不能只保留最后一条卖出记录来计算现金。"""
    table = _snapshots(
        [
            datetime(2026, 12, 1, 10),
            datetime(2026, 12, 1, 15),
            datetime(2026, 12, 2, 15),
        ],
        [10.0, 0.0, 0.0],
        [10.0, None, None],
        buy_amounts=[100.0, 0.0, 0.0],
        sell_amounts=[0.0, 110.0, 0.0],
    )
    p = Portfolio(table, initial_cash=100.0)

    equity = p.calculate.equity()

    assert equity.num_rows == 2
    assert equity["cash"].to_pylist() == pytest.approx([110, 110])
    assert equity["equity"].to_pylist() == pytest.approx([110, 110])
    assert equity["return"].to_pylist() == pytest.approx([0.1, 0])


def test_same_interval_can_contain_both_buy_and_sell_amounts() -> None:
    """一个快照区间内已经完成往返交易，期末可以没有持仓。"""
    table = _snapshots(
        [datetime(2026, 12, 1, 15)],
        [0.0],
        [None],
        buy_amounts=[100.0],
        sell_amounts=[120.0],
    )

    p = Portfolio(table, initial_cash=1_000.0)

    assert p.calculate.equity()["equity"].to_pylist() == pytest.approx([1_020])
    assert p.calculate.returns() == pytest.approx(0.02)


def test_drawdown_includes_initial_cash_as_the_starting_peak() -> None:
    """第一天就亏损时，回撤仍要从最初的 100 元算起。"""
    p = _price_portfolio([90.0, 95.0])

    drawdown = p.calculate.max_drawdown()

    assert drawdown == pytest.approx(-0.1)
    assert p.calculate.calmar(annualization=2) == pytest.approx(-0.5)


def test_sharpe_converts_annual_risk_free_rate_to_daily_rate() -> None:
    """一年 2 期、年无风险利率 21%，每期应先换算为 10%。"""
    p = _price_portfolio([110.0, 99.0, 99.0])

    result = p.calculate.sharpe(risk_free_rate=0.21, annualization=2)

    assert result == pytest.approx(-sqrt(2))


def test_undefined_ratios_return_none_instead_of_infinity() -> None:
    """账户始终不变时，波动为零，夏普和卡玛没有可除的风险值。"""
    p = _price_portfolio([100.0, 100.0, 100.0])

    result = p.calculate.summary()

    assert result["total_return"] == pytest.approx(0.0)
    assert result["annual_volatility"] == pytest.approx(0.0)
    assert result["sharpe"] is None
    assert result["calmar"] is None


def test_one_day_is_not_enough_to_estimate_sample_volatility() -> None:
    """一天能算总收益，但不能估计样本标准差。"""
    p = _price_portfolio([110.0])

    assert p.calculate.returns() == pytest.approx(0.1)
    assert p.calculate.volatility() is None
    assert p.calculate.sharpe() is None
    assert p.calculate.calmar() is None


def test_terminal_total_loss_is_a_minus_one_return() -> None:
    """持仓最终变为零价值时，应得到亏损 100%，而不是零收益。"""
    p = _price_portfolio([100.0, 0.0])

    result = p.calculate.summary(annualization=2)

    assert result["total_return"] == pytest.approx(-1.0)
    assert result["annual_return"] == pytest.approx(-1.0)
    assert result["max_drawdown"] == pytest.approx(-1.0)
    assert result["calmar"] == pytest.approx(-1.0)


def test_unsorted_input_is_sorted_before_account_reconstruction() -> None:
    """文件行顺序可以不同，账户仍按时间先后计算。"""
    table = _snapshots(
        [datetime(2026, 12, 2, 15), datetime(2026, 12, 1, 15)],
        [1.0, 1.0],
        [120.0, 110.0],
        buy_amounts=[0.0, 100.0],
    )

    p = Portfolio(table, initial_cash=100.0)

    assert p.calculate.equity()["equity"].to_pylist() == pytest.approx([110, 120])


def test_default_timezone_groups_utc_times_into_beijing_days() -> None:
    """UTC 午夜两侧的两个时点，在北京时间里可能属于同一天。"""
    table = _snapshots(
        [
            datetime(2026, 12, 1, 23, 30, tzinfo=timezone.utc),
            datetime(2026, 12, 2, 0, 30, tzinfo=timezone.utc),
        ],
        [1.0, 1.0],
        [110.0, 105.0],
        buy_amounts=[100.0, 0.0],
    )

    beijing = Portfolio(table, initial_cash=100.0).calculate.equity()
    utc = Portfolio(table, initial_cash=100.0, timezone="UTC").calculate.equity()

    assert beijing["date"].to_pylist() == [date(2026, 12, 2)]
    assert beijing["equity"].to_pylist() == pytest.approx([105])
    assert utc["date"].to_pylist() == [date(2026, 12, 1), date(2026, 12, 2)]


def test_naive_timestamps_are_interpreted_in_default_timezone() -> None:
    """没写时区的北京时间，不能先当作 UTC 再向后平移八小时。"""
    table = _snapshots(
        [datetime(2026, 12, 1, 23, 30), datetime(2026, 12, 2, 0, 30)],
        [1.0, 1.0],
        [110.0, 105.0],
        buy_amounts=[100.0, 0.0],
    )

    equity = Portfolio(table, initial_cash=100.0).calculate.equity()

    assert equity["date"].to_pylist() == [date(2026, 12, 1), date(2026, 12, 2)]


@pytest.mark.parametrize(
    "timestamp", [datetime(2024, 3, 10, 2, 30), datetime(2024, 11, 3, 1, 30)]
)
def test_dst_transition_requires_an_explicit_timezone(timestamp: datetime) -> None:
    """纽约春季跳过和秋季重复的本地时间都需要明确时区。"""
    table = _snapshots([timestamp], [0.0], [None])
    p = Portfolio(table, initial_cash=100, timezone="America/New_York")

    with pytest.raises(ValueError, match="第 1 行.*夏令时.*明确时区"):
        p.calculate.equity()


def test_unsupported_universe_type_is_rejected_when_read() -> None:
    """首次读取不支持的输入时，提示可用的文件路径和表类型。"""
    p = Portfolio(cast(str, 123), initial_cash=100)

    with pytest.raises(TypeError, match=r"Parquet/CSV 文件路径或 pyarrow\.Table"):
        p.calculate.returns()


def test_missing_required_column_is_rejected() -> None:
    """缺少估值价格时，库应报错，不能自行猜价格。"""
    table = _snapshots([datetime(2026, 12, 1, 15)], [1.0], [100.0]).drop(["price"])

    with pytest.raises(ValueError):
        Portfolio(table, initial_cash=100.0).calculate.returns()


def test_empty_table_is_rejected() -> None:
    """没有任何观测，不应返回一个看似正常的零收益。"""
    with pytest.raises(ValueError):
        Portfolio(_snapshots([], [], []), initial_cash=100.0).calculate.returns()


def test_duplicate_asset_at_same_timestamp_is_rejected() -> None:
    """同一时点同一标的重复两行，会把持仓算两次。"""
    row = _snapshots([datetime(2026, 12, 1, 15)], [1.0], [100.0])

    with pytest.raises(ValueError, match="重复.*第 2 行 STOCK_A"):
        Portfolio(pa.concat_tables([row, row]), initial_cash=100.0).calculate.returns()


@pytest.mark.parametrize("price", [None, float("nan"), float("inf"), -1.0])
def test_invalid_price_for_a_held_asset_is_rejected(price: float | None) -> None:
    """仍有持仓时，必须提供有效估值价格，不能跳过这部分资产。"""
    table = _snapshots([datetime(2026, 12, 1, 15)], [1.0], [price], buy_amounts=[100.0])

    with pytest.raises(ValueError):
        Portfolio(table, initial_cash=100.0).calculate.returns()


def test_negative_quantity_is_rejected() -> None:
    """首版是现金多头账户，负数量不能被误当普通持仓接受。"""
    table = _snapshots([datetime(2026, 12, 1, 15)], [-1.0], [100.0])

    with pytest.raises(ValueError):
        Portfolio(table, initial_cash=100.0).calculate.returns()


@pytest.mark.parametrize(
    ("field", "value"),
    [("buy_amount", -1.0), ("sell_amount", float("inf")), ("fees", float("nan"))],
)
def test_invalid_cash_flow_is_rejected(field: str, value: float) -> None:
    """买卖金额与费用都必须有效，不能让坏数据传播成 NaN 指标。"""
    table = _snapshots([datetime(2026, 12, 1, 15)], [0.0], [None], fees=[0.0])
    table = table.set_column(
        table.schema.get_field_index(field),
        field,
        pa.array([value], type=pa.float64()),
    )

    with pytest.raises(ValueError):
        Portfolio(table, initial_cash=100.0).calculate.returns()


def test_unrecorded_disappearance_of_a_position_is_rejected() -> None:
    """A 还持有着，下一张完整快照不能不说明卖出就把 A 丢掉。"""
    table = _snapshots(
        [datetime(2026, 12, 1, 15), datetime(2026, 12, 2, 15)],
        [1.0, 1.0],
        [100.0, 50.0],
        assets=["STOCK_A", "STOCK_B"],
        buy_amounts=[100.0, 50.0],
    )

    with pytest.raises(ValueError):
        Portfolio(table, initial_cash=200.0).calculate.returns()


def test_new_position_without_a_purchase_is_rejected() -> None:
    """最初全是现金，不能凭空出现一笔没有买入金额的持仓。"""
    table = _snapshots(
        [datetime(2026, 12, 1, 15)],
        [1.0],
        [100.0],
    )

    with pytest.raises(ValueError, match="STOCK_A.*买入金额 buy_amount"):
        Portfolio(table, initial_cash=100.0).calculate.returns()


def test_sale_without_a_previous_position_or_current_purchase_is_rejected() -> None:
    """既没有原持仓、本区间也没买入，就不能凭空收到卖出金额。"""
    table = _snapshots(
        [datetime(2026, 12, 1, 15)],
        [0.0],
        [None],
        sell_amounts=[100.0],
    )

    with pytest.raises(ValueError, match="STOCK_A.*买入金额 buy_amount"):
        Portfolio(table, initial_cash=100.0).calculate.returns()


def test_spending_more_cash_than_available_is_rejected() -> None:
    """只有 100 元却支出 101 元，不应悄悄变成借款账户。"""
    table = _snapshots(
        [datetime(2026, 12, 1, 15)],
        [1.0],
        [101.0],
        buy_amounts=[101.0],
    )

    with pytest.raises(ValueError):
        Portfolio(table, initial_cash=100.0).calculate.returns()


def test_account_requires_cash_before_reading_the_universe(tmp_path: Path) -> None:
    p = Portfolio(tmp_path / "missing.csv")
    assert p.initial_cash is None

    for calculate in (p.summary, p.calculate.equity, p.plot.equity):
        with pytest.raises(ValueError, match="initial_cash"):
            calculate()
    with pytest.raises(ValueError, match="initial_cash"):
        p.returns(start_time="2026-01-01")
    with pytest.raises(ValueError, match="initial_cash"):
        p.plot.report(tmp_path / "report.html")


@pytest.mark.parametrize(
    "initial_cash", [0.0, -100.0, True, float("nan"), float("inf")]
)
def test_invalid_initial_cash_is_rejected(initial_cash: float) -> None:
    """显式传入初始现金时，创建对象就检查金额。"""
    with pytest.raises(ValueError, match="initial_cash"):
        Portfolio(SAMPLE_PATH, initial_cash=initial_cash)


def test_bad_metric_parameters_raise_clear_errors() -> None:
    """年化期数不能是零，无风险年利率也不能低于或等于 -100%。"""
    p = _price_portfolio([110.0, 99.0, 99.0])

    with pytest.raises(ValueError):
        p.calculate.volatility(annualization=0)
    with pytest.raises(ValueError):
        p.calculate.sharpe(risk_free_rate=-1.0)


def test_module_catalog_shows_how_to_call_a_metric(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """忘记参数时，可以直接从对象查询用法，不用翻外部文档。"""
    p = _price_portfolio([110.0, 99.0, 99.0])

    p.calculate.list("sharpe")

    output = capsys.readouterr().out
    assert "sharpe" in output
    assert "risk_free_rate" in output
    assert "annualization" in output


def test_plot_writes_html_report(tmp_path: Path) -> None:
    """从绘图入口保存含账户摘要和净值图说明的演示报告。"""
    p = Portfolio(SAMPLE_PATH, initial_cash=100_000)
    path = tmp_path / "report.html"

    assert p.plot.report(path) == path
    assert not hasattr(p, "report")
    html = path.read_text(encoding="utf-8")
    assert f"<pre>{escape(str(p.calculate.summary()))}</pre>" in html
    assert f"<pre>{escape(p.plot.equity())}</pre>" in html


def test_plot_and_calculate_share_account_history(tmp_path: Path) -> None:
    """首次绘图才需要文件，之后计算指标沿用相同的账户快照。"""
    source = tmp_path / "universe.parquet"
    p = Portfolio(source, initial_cash=100_000)
    source.write_bytes(SAMPLE_PATH.read_bytes())
    chart = p.plot.equity()
    source.unlink()

    assert str(p.calculate.summary()) in chart
