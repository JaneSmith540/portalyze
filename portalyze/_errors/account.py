"""持仓、现金和账户金额相关的用户报错。"""

import math
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from decimal import Decimal

_INITIAL_CASH_MESSAGE = "initial_cash 必须为有限正数。"
_NONNEGATIVE_NUMBER_MESSAGE = "{name} 必须为有限非负数字。"
_ACCOUNT_AMOUNT_MESSAGE = "账户金额超出有限数值范围。"


@contextmanager
def _initial_cash_hint() -> Iterator[None]:
    """给初始现金的数值错误补充正数要求。"""
    try:
        yield
    except ValueError as exc:
        raise ValueError(_INITIAL_CASH_MESSAGE) from exc


def _require_positive_initial_cash(value: float) -> None:
    if value <= 0:
        raise ValueError(_INITIAL_CASH_MESSAGE)


def _require_complete_snapshot(missing_assets: Collection[str]) -> None:
    if missing_assets:
        missing_names = "、".join(sorted(missing_assets))
        raise ValueError(
            f"快照缺少此前仍持有的标的：{missing_names}。"
            "每个时点需提供完整持仓；清仓时需保留 quantity=0 的记录。"
        )


def _require_recorded_purchase(
    asset: str,
    previous_holdings: Collection[str],
    *,
    quantity: float,
    buy_amount: float,
    sell_amount: float,
) -> None:
    if (
        asset not in previous_holdings
        and buy_amount == 0
        and (quantity > 0 or sell_amount > 0)
    ):
        raise ValueError(
            f"标的 {asset} 此前没有持仓，本时点却有持仓或卖出金额。"
            "请提供完整买入金额 buy_amount；账户从全现金开始，暂不支持初始持仓。"
        )


def _require_finite_position_value(value: float, asset: str) -> None:
    if not math.isfinite(value):
        raise ValueError(f"标的 {asset} 的持仓价值超出有限数值范围。")


def _require_sufficient_cash(cash: float, tolerance: float) -> None:
    if cash < -tolerance:
        raise ValueError(
            f"账户现金为负数（{cash:g}）；当前仅支持现金多头账户，不支持借款。"
            "请检查 initial_cash、买卖金额和费用是否正确。"
        )


def _require_nonnegative_number(value: object, name: str) -> float:
    """校验金额或数量，返回可用于计算的浮点值。"""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(_NONNEGATIVE_NUMBER_MESSAGE.format(name=name))
    try:
        number = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(_NONNEGATIVE_NUMBER_MESSAGE.format(name=name)) from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(_NONNEGATIVE_NUMBER_MESSAGE.format(name=name))
    return number


def _require_finite_account_amount(value: float) -> None:
    if not math.isfinite(value):
        raise ValueError(_ACCOUNT_AMOUNT_MESSAGE)


@contextmanager
def _account_amount_overflow_hint() -> Iterator[None]:
    """把求和溢出转换为账户金额错误。"""
    try:
        yield
    except OverflowError as exc:
        raise ValueError(_ACCOUNT_AMOUNT_MESSAGE) from exc
