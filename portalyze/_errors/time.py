"""日期、观测频率和统计区间的校验。"""

import re
from datetime import date, datetime
from typing import Literal


def _parse_frequency(value: str) -> int | Literal["1m"]:
    """固定间隔用观测日数表示，自然月保留 1m。"""
    if not isinstance(value, str):
        raise TypeError('frequency 必须是字符串，例如 "5d"。')
    if value == "1m":
        return "1m"
    if not re.fullmatch(r"[1-9][0-9]*d", value):
        raise ValueError("frequency 请用正整数加小写 d（如 5d、20d）或自然月 1m。")
    try:
        return int(value[:-1])
    except ValueError as error:
        raise ValueError("frequency 中的观测日数过大。") from error


def _require_include_partial(value: bool) -> None:
    if not isinstance(value, bool):
        raise TypeError("include_partial 必须是 True 或 False。")


def _parse_date_bound(value: str | date | None, name: str) -> date | None:
    """接受空边界、date 对象或 YYYY-MM-DD 字符串。"""
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value

    message = f"{name} 必须为 YYYY-MM-DD 字符串或 date 对象。"
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError as error:
            raise ValueError(message) from error
        if value == parsed.isoformat():
            return parsed
    raise ValueError(message)


def _require_date_order(start: date | None, end: date | None) -> None:
    if start is not None and end is not None and start > end:
        raise ValueError("start_time 不能晚于 end_time。")


def _require_date_observations(first: int, stop: int) -> None:
    if first >= stop:
        raise ValueError("指定时间区间内没有账户观测日。")
