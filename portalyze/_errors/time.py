"""日期参数和统计区间的校验。"""

from datetime import date, datetime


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
