"""将研究模块已算出的分组净值写入独立 HTML，不重新计算收益。"""

import json
from datetime import date
from importlib.resources import files
from pathlib import Path
from typing import cast

import pyarrow as pa

from .._errors.plot import _check_nav_point, _require_aligned_nav


def _nav_data(daily: pa.Table | None, periods: pa.Table) -> dict[str, object]:
    table = daily if daily is not None else periods
    day_key = "date" if daily is not None else "end_date"
    groups: dict[str, dict[date, float]] = {}
    days: set[date] = set()
    for row in table.select([day_key, "group", "nav"]).to_pylist():
        group, day, nav = row["group"], row[day_key], row["nav"]
        if group == "H-L":
            continue  # 最高档与最低档的收益率差没有对应净值。
        values = groups.setdefault(group, {})
        _check_nav_point(group, day, nav, values)
        values[day] = nav
        days.add(day)

    _require_aligned_nav(groups, days)
    names = sorted(groups, key=lambda name: int(name[1:]))
    dates = sorted(days)
    series = [[groups[name][day] for day in dates] for name in names]
    if daily is None:
        # forward_return 只提供各期末净值。补上初始净值，不插入期间内的日数据。
        dates.insert(0, min(cast(list[date], periods["start_date"].to_pylist())))
        for line in series:
            line.insert(0, 1.0)
    return {
        "dates": [day.isoformat() for day in dates],
        "groupNames": names,
        "series": series,
        "frequency": "daily" if daily is not None else "periods",
    }


def _write_group_nav(
    daily: pa.Table | None, periods: pa.Table, path: str | Path
) -> Path:
    """只嵌入日期、档位和净值。离线使用时无需额外资源或服务。"""
    data = json.dumps(_nav_data(daily, periods), allow_nan=False, separators=(",", ":"))
    assets = files("portalyze").joinpath("_charts")
    page = assets.joinpath("group_nav.html").read_text(encoding="utf-8")
    for name in ("canvas.css", "chart.js", "editor.js"):
        page = page.replace(
            f"@@{name}@@", assets.joinpath(name).read_text(encoding="utf-8")
        )
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        page.replace("@@DATA@@", data.replace("<", r"\u003c")), encoding="utf-8"
    )
    return destination
