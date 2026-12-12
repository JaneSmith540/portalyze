"""按日期选取观测区间，以及展示层的最小频率 demo。"""

from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from datetime import date

from .._errors.time import _require_date_observations


def _date_window(
    dates: Sequence[date], start: date | None, end: date | None
) -> tuple[int, int]:
    """在已排序的观测日期中找出含两端的区间，返回可用于切片的位置。"""
    first = 0 if start is None else bisect_left(dates, start)
    stop = len(dates) if end is None else bisect_right(dates, end)
    _require_date_observations(first, stop)
    return first, stop


def _demo_display_period() -> str:
    """暂时返回日级标签，后续在这里组织共用时间处理。"""
    return "1d"
