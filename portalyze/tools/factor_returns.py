"""按形成日的初始权重跟踪各档。持有期内不重新归一化存续标的权重。"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from typing import cast

import pyarrow as pa

from .._errors.factor_returns import (
    _check_growth,
    _exit_flag,
    _observation,
    _require_live_member,
    _return_source,
)


@dataclass(frozen=True)
class FactorPerformance:
    """各档及最高档减最低档的收益。只有日频数据才生成 daily。"""

    daily: pa.Table | None
    periods: pa.Table

    def __repr__(self) -> str:
        """展示已完成的持有期，底层表仍保留原始小数。"""
        if not self.periods.num_rows:
            return "暂无完整持有期，需要至少两个分组日。"
        return self.periods.to_pandas().to_string(
            index=False,
            max_rows=22,
            na_rep="—",
            formatters={"return": "{:.2%}".format},
        )


@dataclass
class _Results:
    """每个时点依次写入低分到高分各档，再写入同期的收益差。"""

    rows: list[dict[str, object]]
    periods: bool

    def append(
        self,
        end: date,
        returns: Sequence[float | None],
        nav: list[float],
        start: date | None = None,
    ) -> None:
        dates = (
            {"start_date": start, "end_date": end} if self.periods else {"date": end}
        )
        for i, (ret, level) in enumerate(zip(returns, nav, strict=True), start=1):
            self.rows.append({**dates, "group": f"D{i}", "return": ret, "nav": level})
        low, high = returns[0], returns[-1]
        spread = None if low is None or high is None else high - low
        self.rows.append({**dates, "group": "H-L", "return": spread, "nav": None})

    def table(self) -> pa.Table:
        dates = ["start_date", "end_date"] if self.periods else ["date"]
        schema = pa.schema(
            [(name, pa.date32()) for name in dates]
            + [("group", pa.string()), ("return", pa.float64()), ("nav", pa.float64())]
        )
        return pa.Table.from_pylist(self.rows, schema=schema)


def _performance(
    table: pa.Table,
    daily: dict[date, list[int]],
    portfolios: dict[date, list[dict[int, float]]],
    *,
    price: str | None,
    daily_return: str | None,
    forward_return: str | None,
    delisted: str | None,
) -> FactorPerformance:
    source = _return_source(table, daily_return, price, forward_return, delisted)
    assets = cast(list[str], table["asset"].to_pylist())
    values = table[source].to_pylist()
    periods = _Results([], periods=True)
    first = next(iter(portfolios))
    nav = [1.0] * len(portfolios[first])

    if forward_return is not None:
        # 标签写在形成日，只使用已到达下一分组日的区间。
        for start, end in pairwise(portfolios):
            returns = [
                math.fsum(
                    _observation(values[r], start, assets[r], source) * weight
                    for r, weight in rows.items()
                )
                for rows in portfolios[start]
            ]
            nav = [
                _check_growth(x * (1 + r), end)
                for x, r in zip(nav, returns, strict=True)
            ]
            periods.append(end, returns, nav, start)
        return FactorPerformance(None, periods.table())

    exits = table[delisted].to_pylist() if delisted is not None else None
    if exits is not None:
        for formation, batches in portfolios.items():
            for batch in batches:
                for member in batch:
                    _require_live_member(exits[member], formation, assets[member])
    history = _Results([], periods=False)
    history.append(first, [None] * len(nav), nav)
    start = first
    capital = nav.copy()
    previous = [1.0] * len(nav)
    # 按形成日的原表行号记录各标的自建仓以来的增长倍数。
    wealth: dict[int, float] = {}
    cash: set[int] = set()
    for day, rows in daily.items():
        if day <= first:
            continue
        current = {assets[r]: r for r in rows}
        cumulative: list[float] = []
        daily_returns: list[float | None] = []
        for k, members in enumerate(portfolios[start]):
            for member in members:
                if member in cash:
                    continue
                asset = assets[member]
                row = current.get(asset)
                observation = _observation(
                    values[row] if row is not None else None,
                    day,
                    asset,
                    source,
                    price=price is not None,
                )
                if price is not None:
                    base = _observation(values[member], start, asset, price, price=True)
                    value = observation / base
                else:
                    value = wealth.get(member, 1.0) * (1 + observation)
                    if (
                        exits is not None
                        and row is not None
                        and _exit_flag(exits[row], day, asset)
                    ):
                        # 退市日总收益已结算，回收款以现金保留至下次分组。
                        cash.add(member)
                wealth[member] = _check_growth(value, day)

            growth = math.fsum(wealth[r] * weight for r, weight in members.items())
            cumulative.append(growth - 1)
            level = _check_growth(capital[k] * growth, day)
            # 日收益以本期头寸为基准。累计净值归零后，下一期仍能观察新组合收益。
            daily_returns.append(
                _check_growth(growth / previous[k] - 1, day) if previous[k] else None
            )
            previous[k] = growth
            nav[k] = level

        history.append(day, daily_returns, nav)
        if day in portfolios:
            # 当日收益仍归旧组合，当日形成的新组合从下一段开始持有。
            periods.append(day, cumulative, nav, start)
            start = day
            capital = nav.copy()
            previous = [1.0] * len(nav)
            wealth.clear()
            cash.clear()
    return FactorPerformance(history.table(), periods.table())
