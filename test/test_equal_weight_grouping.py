"""像实际使用一样分组，并用几行可手算的数据核对初始资金分配。"""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pytest

from portalyze import Portfolio

SAMPLE_PATH = Path(__file__).with_name("factor_universe_example.parquet")


def _universe(asset_count: int = 20) -> pa.Table:
    """只生成一个形成日的小样本，供错误输入和边界场景使用。"""
    return pa.table(
        {
            "date": [date(2026, 12, 1)] * asset_count,
            "asset": [f"STOCK_{index:02d}" for index in range(1, asset_count + 1)],
            "score": [float(index) for index in range(1, asset_count + 1)],
        }
    )


def test_real_parquet_uses_one_normalized_account() -> None:
    """两期各 20 只标的分十组：每组 0.1，每只 0.05。"""
    # 1. 准备：读取仓库中的真实 Parquet 文件，不传现金就使用归一化账户。
    p = Portfolio(SAMPLE_PATH)

    # 2. 调用：这是使用者在自己的脚本里可以直接调用的分析入口。
    grouped = p.group_by_factor(factor="score", groups=10)
    summary = grouped.calculate.summary()
    weights = grouped.calculate.weights()

    # 3. 核对：两期各十组，组内各两只；资金份额都是事先手算的常数。
    assert summary.num_rows == 20
    assert summary.column("asset_count").to_pylist() == [2] * 20
    assert summary.column("weight").to_pylist() == pytest.approx([0.1] * 20)
    assert summary.column("allocation").to_pylist() == pytest.approx([0.1] * 20)
    assert summary.column("mode").to_pylist() == ["normalized"] * 20
    assert weights.num_rows == 40
    assert weights.column("within_group_weight").to_pylist() == pytest.approx(
        [0.5] * 40
    )
    assert weights.column("weight").to_pylist() == pytest.approx([0.05] * 40)
    assert weights.column("allocation").to_pylist() == pytest.approx([0.05] * 40)
    assert grouped.initial_cash is None


def test_factor_ranking_is_separate_for_each_formation_date() -> None:
    """第二期因子顺序反转，股票应在第二期进入相反的组。"""
    grouped = Portfolio(SAMPLE_PATH).group_by_factor(factor="score", groups=10)
    membership = {
        (row["date"], row["asset"]): row["group"]
        for row in grouped.calculate.weights().to_pylist()
    }

    assert membership[("2026-12-01", "STOCK_01")] == 1
    assert membership[("2026-12-01", "STOCK_20")] == 10
    assert membership[("2026-12-02", "STOCK_01")] == 10
    assert membership[("2026-12-02", "STOCK_20")] == 1


def test_cash_is_shared_by_the_ten_groups() -> None:
    """总账户十万元，十组各一万元，组内两只各五千元。"""
    grouped = Portfolio(SAMPLE_PATH, initial_cash=100_000.0).group_by_factor(
        factor="score", groups=10, weighting="equal"
    )

    assert grouped.calculate.summary().column("allocation").to_pylist() == (
        pytest.approx([10_000.0] * 20)
    )
    assert grouped.calculate.weights().column("allocation").to_pylist() == (
        pytest.approx([5_000.0] * 40)
    )
    assert grouped.calculate.summary().column("mode").to_pylist() == ["cash"] * 20


def test_uneven_group_sizes_still_receive_equal_group_allocations() -> None:
    """23 只分十组：前三组各三只，其余七组各两只，组间仍各占 0.1。"""
    grouped = Portfolio(_universe(23)).group_by_factor(factor="score", groups=10)
    summary = grouped.calculate.summary()
    positions = grouped.calculate.weights().to_pylist()

    assert summary.column("asset_count").to_pylist() == [3, 3, 3, 2, 2, 2, 2, 2, 2, 2]
    assert summary.column("weight").to_pylist() == pytest.approx([0.1] * 10)
    assert positions[0]["weight"] == pytest.approx(1 / 30)
    assert positions[-1]["weight"] == pytest.approx(0.05)
    # 将所有标的权重相加，核对仍然只分配了一个完整账户。
    total_weight = pc.sum(grouped.calculate.weights().column("weight")).as_py()
    assert total_weight == pytest.approx(1.0)


def test_tied_factors_use_numeric_asset_order_and_ignore_input_row_order() -> None:
    """因子并列时用标的编号稳定排序，编号 2 应排在 10 前面。"""
    table = pa.table(
        {
            "date": ["2026-12-01"] * 4,
            "asset": [10, 2, 20, 1],
            "score": [0.5] * 4,
        }
    )
    original = Portfolio(table).group_by_factor(factor="score", groups=2)
    reversed_rows = table.take(pa.array([3, 2, 1, 0]))
    repeated = Portfolio(reversed_rows).group_by_factor(factor="score", groups=2)
    rows = original.calculate.weights().to_pylist()

    assert {row["asset"]: row["group"] for row in rows} == {1: 1, 2: 1, 10: 2, 20: 2}
    assert repeated.calculate.weights().equals(original.calculate.weights())


def test_large_integer_factors_keep_exact_values_and_ranking() -> None:
    """超过浮点数精确范围的大整数，也要按原值排序和返回。"""
    base = 2**53
    # 中间两个值转成 float 后会相同，可能把本应在第三名的 A 错排到第二名。
    table = pa.table(
        {
            "date": [date(2026, 12, 1)] * 4,
            "asset": ["STOCK_A", "STOCK_B", "STOCK_C", "STOCK_D"],
            "score": pa.array(
                [base + 4, base + 6, base + 3, base + 2], type=pa.int64()
            ),
        }
    )

    grouped = Portfolio(table).group_by_factor(factor="score", groups=2)
    weights = grouped.calculate.weights()
    summary = grouped.calculate.summary()

    assert weights.column("factor_value").type == pa.int64()
    assert weights.column("factor_value").to_pylist() == [
        base + 2,
        base + 3,
        base + 4,
        base + 6,
    ]
    assert {row["asset"]: row["group"] for row in weights.to_pylist()} == {
        "STOCK_D": 1,
        "STOCK_C": 1,
        "STOCK_A": 2,
        "STOCK_B": 2,
    }
    assert summary.column("factor_min").to_pylist() == [base + 2, base + 4]
    assert summary.column("factor_max").to_pylist() == [base + 3, base + 6]


def test_decimal_factors_keep_exact_values_and_ranking() -> None:
    """高精度因子的微小差别会决定分组，不能被浮点转换抹掉。"""
    first = Decimal("1.000000000000000001")
    second = Decimal("1.000000000000000002")
    third = Decimal("1.000000000000000003")
    fourth = Decimal("1.000000000000000004")
    factor_type = pa.decimal128(38, 18)
    table = pa.table(
        {
            "date": [date(2026, 12, 1)] * 4,
            "asset": ["STOCK_A", "STOCK_B", "STOCK_C", "STOCK_D"],
            "score": pa.array([third, fourth, second, first], type=factor_type),
        }
    )

    grouped = Portfolio(table).group_by_factor(factor="score", groups=2)
    weights = grouped.calculate.weights()
    summary = grouped.calculate.summary()

    assert weights.column("factor_value").type == factor_type
    assert weights.column("factor_value").to_pylist() == [
        first,
        second,
        third,
        fourth,
    ]
    assert {row["asset"]: row["group"] for row in weights.to_pylist()} == {
        "STOCK_D": 1,
        "STOCK_C": 1,
        "STOCK_A": 2,
        "STOCK_B": 2,
    }
    assert summary.column("factor_min").to_pylist() == [first, third]
    assert summary.column("factor_max").to_pylist() == [second, fourth]


def test_custom_column_names_can_use_existing_project_fields() -> None:
    """不用先改原表，直接告诉库日期、标的和因子各是哪一列。"""
    table = _universe().rename_columns(["formation_date", "permno", "probability"])
    grouped = Portfolio(table).group_by_factor(
        factor="probability", groups=10, date_col="formation_date", asset_col="permno"
    )

    assert grouped.calculate.summary().num_rows == 10
    assert grouped.calculate.weights().column("weight").to_pylist() == pytest.approx(
        [0.05] * 20
    )


def test_grouping_returns_an_independent_analysis_view() -> None:
    """从原对象创建分组视图，原对象仍可用于其他分析。"""
    original = Portfolio(_universe())
    grouped = original.group_by_factor(factor="score", groups=10)

    assert grouped is not original
    assert grouped.calculate.weights().num_rows == 20
    with pytest.raises(ValueError, match="分组|group"):
        original.calculate.weights()


def test_intraday_formation_times_are_not_merged_into_one_day() -> None:
    """同一天两个时点分别形成组合，不能因为展示最小 1d 就混在一起。"""
    first = _universe().set_column(
        0, "date", pa.array([datetime(2026, 12, 1, 9, 30)] * 20)
    )
    second = _universe().set_column(
        0, "date", pa.array([datetime(2026, 12, 1, 9, 31)] * 20)
    )
    grouped = Portfolio(pa.concat_tables([first, second])).group_by_factor(
        factor="score", groups=10
    )

    assert grouped.calculate.summary().num_rows == 20
    assert len(set(grouped.calculate.weights().column("date").to_pylist())) == 2


@pytest.mark.parametrize("weighting", ["market_cap", "value", "unsupported"])
def test_only_equal_weighting_is_supported(weighting: str) -> None:
    """暂不支持的权重方式应明确报错。"""
    with pytest.raises(ValueError, match="equal|等权"):
        Portfolio(_universe()).group_by_factor(factor="score", weighting=weighting)


@pytest.mark.parametrize("groups", [0, -1, True, 1.5])
def test_group_count_must_be_a_positive_integer(groups: int) -> None:
    """组数不能是零、负数、布尔值或小数。"""
    with pytest.raises(ValueError, match="groups|组"):
        Portfolio(_universe()).group_by_factor(factor="score", groups=groups)


def test_each_formation_date_needs_enough_assets() -> None:
    """九只股票无法组成十个有资金的非空组合。"""
    with pytest.raises(ValueError, match="组|groups|标的"):
        Portfolio(_universe(9)).group_by_factor(factor="score", groups=10)


@pytest.mark.parametrize("missing_column", ["date", "asset", "score"])
def test_missing_column_reports_its_name(missing_column: str) -> None:
    """日期、标的或目标因子缺列时，错误应指出缺少哪一列。"""
    table = _universe().drop([missing_column])
    with pytest.raises(ValueError, match=missing_column):
        Portfolio(table).group_by_factor(factor="score", groups=10)


@pytest.mark.parametrize(
    "factor_value", [None, float("nan"), float("inf"), True, "bad"]
)
def test_factor_values_must_be_finite_numbers(factor_value: object) -> None:
    """因子中的空值和无效数值不能被悄悄删掉后再分组。"""
    table = _universe()
    invalid_scores: pa.BooleanArray | pa.StringArray | pa.DoubleArray
    if isinstance(factor_value, bool):
        invalid_scores = pa.array([factor_value] * 20, type=pa.bool_())
    elif isinstance(factor_value, str):
        invalid_scores = pa.array([factor_value] * 20, type=pa.string())
    else:
        invalid_scores = pa.array([factor_value] + [2.0] * 19, type=pa.float64())
    table = table.set_column(2, "score", invalid_scores)

    with pytest.raises(ValueError, match="score|因子"):
        Portfolio(table).group_by_factor(factor="score", groups=10)


def test_duplicate_asset_in_one_formation_is_rejected() -> None:
    """同一期同一股票重复出现会重复分配资金，必须明确拒绝。"""
    table = _universe()
    duplicated = pa.concat_tables([table, table.slice(0, 1)])
    with pytest.raises(ValueError, match="重复|duplicate"):
        Portfolio(duplicated).group_by_factor(factor="score", groups=10)


@pytest.mark.parametrize("asset", [None, "", "   "])
def test_asset_identifier_cannot_be_empty(asset: str | None) -> None:
    """每笔初始权重都必须能对应到具体的标的。"""
    identifiers = [asset] + [f"STOCK_{index:02d}" for index in range(2, 21)]
    table = _universe().set_column(1, "asset", pa.array(identifiers))
    with pytest.raises(ValueError, match="asset|标的"):
        Portfolio(table).group_by_factor(factor="score", groups=10)


@pytest.mark.parametrize("formation_date", [None, "not-a-date"])
def test_formation_date_must_be_valid(formation_date: str | None) -> None:
    """日期缺失或无法解释时，不能将数据混进任意一个形成期。"""
    table = _universe().set_column(0, "date", pa.array([formation_date] * 20))
    with pytest.raises(ValueError, match="date|日期|时间"):
        Portfolio(table).group_by_factor(factor="score", groups=10)


@pytest.mark.parametrize("initial_cash", [0.0, -1.0, float("nan"), float("inf"), True])
def test_initial_cash_must_be_positive_when_provided(initial_cash: float) -> None:
    """省略现金有归一化含义，但显式给出的现金必须是有限正数。"""
    with pytest.raises(ValueError, match="initial_cash|现金|初始"):
        Portfolio(_universe(), initial_cash=initial_cash)
