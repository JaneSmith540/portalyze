"""直接用标的和因子的收益序列核对回归，无需账户或持仓。"""

from datetime import datetime

import pyarrow as pa
import pytest

from portalyze import Portfolio


def _table(**series: list[float | None]) -> pa.Table:
    return pa.Table.from_pylist(
        [
            {"timestamp": datetime(2026, 1, 5, hour), "asset": asset, "return": value}
            for asset, values in series.items()
            for hour, value in enumerate(values, start=9)
        ]
    )


def test_single_factor_returns_scalar_or_named_beta() -> None:
    # 去掉 A 的首行后，9 点只有 M，13 点只有 A，不能按行号配对。
    table = _table(A=[0, 0.01, 0.03, 0.05, 0.8], M=[0.9, 0, 0.01, 0.02])
    p = Portfolio(table.slice(1))
    result = p.research.factor_regression(asset="A", factor="M")
    assert result.nobs == 3
    assert result.alpha == pytest.approx(0.01)
    assert result.beta == pytest.approx(2)
    named = p.research.factor_regression("A", ["M"])
    assert named.beta == pytest.approx({"M": 2})


def test_dictionary_codes_and_minimum_observations() -> None:
    table = _table(A=[1, 3], M=[0, 1])
    table = table.set_column(1, "asset", table["asset"].dictionary_encode())
    result = Portfolio(table).research.factor_regression("A", "M")
    assert result.nobs == 2
    assert result.beta == pytest.approx(2)


def test_multiple_factors_use_the_same_complete_intraday_observations() -> None:
    # 前四期 A = 0.01 + 2M - 0.5S + 残差，残差 (+1,-1,-1,+1) × 0.001
    # 与截距、M、S 均正交。其余三期分别有空值、NaN 和缺行。
    table = _table(
        A=[0.001, -0.011, 0.029, 0.021, 0.5, float("nan"), 0.7],
        M=[-0.01, -0.01, 0.01, 0.01, 0.3, 0.4],
        S=[-0.02, 0, 0, 0.02, None, 0.1, 0.2],
    ).rename_columns(["timestamp", "asset", "excess"])
    p = Portfolio(table)
    result = p.research.factor_regression("A", ["S", "M"], returns="excess")
    assert result.nobs == 4
    assert result.alpha == pytest.approx(0.01)
    assert isinstance(result.beta, dict)
    assert list(result.beta) == ["S", "M"]
    assert result.beta == pytest.approx({"S": -0.5, "M": 2})


@pytest.mark.parametrize(
    ("asset", "factor", "message"),
    [
        ("X", "M", "找不到.*X"),
        ("A", "X", "找不到.*X"),
        ("A", [], "factor"),
        ("A", "", "factor"),
        ("A", ["M", "M"], "重复"),
        ("A", "A", "目标标的"),
    ],
)
def test_invalid_selection(asset: str, factor: str | list[str], message: str) -> None:
    p = Portfolio(_table(A=[1, 2, 3, 4], M=[2, 3, 4, 5]))
    with pytest.raises(ValueError, match=message):
        p.research.factor_regression(asset, factor)


def test_duplicate_asset_at_same_timestamp() -> None:
    table = _table(A=[1, 2, 3], M=[2, 3, 4])
    p = Portfolio(pa.concat_tables([table, table.slice(0, 1)]))
    with pytest.raises(ValueError, match="timestamp.*重复"):
        p.research.factor_regression("A", "M")


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ([0, 1, 2, float("inf")], "无穷"),
        ([None, 1, None, None], "有效观测不足"),
        ([2, 2, 2, 2], "常数"),
    ],
)
def test_invalid_observations(values: list[float | None], message: str) -> None:
    p = Portfolio(_table(A=[1, 2, 3, 4], M=values))
    with pytest.raises(ValueError, match=message):
        p.research.factor_regression("A", "M")


def test_collinear_factors_with_intercept() -> None:
    p = Portfolio(_table(A=[1, 2, 3, 4], M=[0, 1, 2, 3], S=[1, 3, 5, 7]))
    with pytest.raises(ValueError, match="共线"):
        p.research.factor_regression("A", ["M", "S"])
