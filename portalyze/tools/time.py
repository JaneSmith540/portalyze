"""按分析时区的观测日期选择区间和期末位置。"""

from bisect import bisect_left, bisect_right
from calendar import monthrange
from collections.abc import Sequence
from datetime import date
from itertools import pairwise

from .._errors.time import _parse_frequency, _require_date_observations


def _date_window(
    dates: Sequence[date], start: date | None, end: date | None
) -> tuple[int, int]:
    """在已排序的观测日期中找出含两端的区间，返回可用于切片的位置。"""
    first = 0 if start is None else bisect_left(dates, start)
    stop = len(dates) if end is None else bisect_right(dates, end)
    _require_date_observations(first, stop)
    return first, stop


class _Frequency:
    """各入口共用同一套日期规则，调用时指定频率，不改变原始数据。"""

    def __init__(self, frequency: str) -> None:
        self._rule = _parse_frequency(frequency)

    def end_indices(
        self, dates: Sequence[date], *, include_partial: bool = True
    ) -> Sequence[int]:
        """在升序且不重复的观测日中取期末，按需保留最后不足一期的日期。"""
        if self._rule == "1m":
            return _month_ends(dates, include_partial)
        step = self._rule
        ends = range(step - 1, len(dates), step)
        if include_partial and len(dates) % step:
            return (*ends, len(dates) - 1)
        return ends


def _month_ends(dates: Sequence[date], include_partial: bool) -> list[int]:
    """跨月前的最后一个观测日即为该月期末，跳过整月无记录的月份。"""
    ends = [
        i
        for i, (day, following) in enumerate(pairwise(dates))
        if (day.year, day.month) != (following.year, following.month)
    ]
    if dates:
        last = dates[-1]
        # 没有后续月份时，仅凭表中记录无法推断交易所休市安排。
        if include_partial or last.day == monthrange(last.year, last.month)[1]:
            ends.append(len(dates) - 1)
    return ends
