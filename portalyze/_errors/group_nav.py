"""检查分组净值的档位、数值与日期对齐。"""

import math
import re
from datetime import date


def _check_nav_point(
    group: str, day: date, nav: float, seen: dict[date, float]
) -> None:
    if not re.fullmatch(r"D[1-9][0-9]*", group):
        raise ValueError(f"无法识别分组 {group}。")
    if day in seen or nav is None or not math.isfinite(nav):
        raise ValueError(f"{day} 的 {group} 净值重复或无效。")


def _require_aligned_nav(groups: dict[str, dict[date, float]], days: set[date]) -> None:
    if not days:
        raise ValueError("暂无可绘制的净值，请检查分组日期与完整持有期。")
    if any(len(values) != len(days) for values in groups.values()):
        raise ValueError("分组净值缺失，请检查每个观测日是否包含所有档位。")
