"""检查研究组合的收益口径及持有期观测。"""

import math
from datetime import date
from decimal import Decimal

import pyarrow as pa


def _return_columns(
    daily_return: str | None,
    price: str | None,
    forward_return: str | None,
    delisted: str | None,
) -> list[str]:
    """先核对参数组合，避免为无效请求读取行情。"""
    sources = [s for s in (daily_return, price, forward_return) if s is not None]
    if len(sources) != 1:
        raise ValueError("请在 daily_return、price 和 forward_return 中指定一列。")
    source = sources[0]
    if not isinstance(source, str) or not source:
        raise ValueError(f"宇宙表中找不到收益或价格列 {source}。")
    if delisted is not None:
        if daily_return is None:
            raise ValueError("delisted 只能与已含退市结算的 daily_return 一起使用。")
        if not isinstance(delisted, str) or not delisted:
            raise ValueError(f"宇宙表中找不到退市标记列 {delisted}。")
        sources.append(delisted)
    return sources


def _return_source(
    table: pa.Table,
    daily_return: str | None,
    price: str | None,
    forward_return: str | None,
    delisted: str | None,
) -> str:
    source = _return_columns(daily_return, price, forward_return, delisted)[0]
    if source not in table.column_names:
        raise ValueError(f"宇宙表中找不到收益或价格列 {source}。")
    if delisted is not None:
        if delisted not in table.column_names:
            raise ValueError(f"宇宙表中找不到退市标记列 {delisted}。")
        if not pa.types.is_boolean(table[delisted].type):
            raise ValueError(f"退市标记列 {delisted} 必须为布尔值。")
    return source


def _observation(
    value: object, day: date, asset: str, column: str, *, price: bool = False
) -> float:
    """缺失标的和无效持有期数据都不能以零收益代替。"""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{day} 标的 {asset} 缺少有效的 {column} 数据。")
    number = float(value)
    if not math.isfinite(number) or (number <= 0 if price else number < -1):
        rule = "有限正价格" if price else "不低于 -1 的有限简单收益率"
        raise ValueError(f"{day} 标的 {asset} 的 {column} 应为{rule}。")
    return number


def _exit_flag(value: object, day: date, asset: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{day} 标的 {asset} 的退市标记缺失。")
    return value


def _require_live_member(value: object, day: date, asset: str) -> None:
    if _exit_flag(value, day, asset):
        raise ValueError(
            f"{day} 标的 {asset} 已退市，不能再次入选。请清空该日评分，保留退市日总收益。"
        )


def _check_growth(value: float, day: date) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{day} 的组合计算结果超出有限数值范围。")
    return value
