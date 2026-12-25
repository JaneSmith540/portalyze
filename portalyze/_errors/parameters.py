"""账户输入、预览和因子研究的参数检查与报错。"""

import math
import re
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _require_initial_cash(initial_cash: float | None) -> float:
    """返回账户计算需要的初始现金。"""
    if initial_cash is None:
        raise ValueError("计算账户绩效需在创建 Portfolio 时传入 initial_cash。")
    if (
        isinstance(initial_cash, bool)
        or not math.isfinite(initial_cash)
        or initial_cash <= 0
    ):
        raise ValueError("initial_cash 必须是有限正数。")
    return float(initial_cash)


def _require_preview_rows(n: int) -> None:
    """在读取宇宙表前检查预览行数。"""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("预览行数 n 必须是整数。")
    if n < 0:
        raise ValueError("预览行数 n 不能为负数。")


def _require_factor_grouping(
    factor: str, groups: int, frequency: str, weight_by: str | None
) -> tuple[int, Literal["d", "m", "signal"]]:
    """读取宇宙表前检查分组参数，返回间隔和单位。"""
    if not isinstance(factor, str) or not factor.strip():
        raise ValueError("factor 必须是非空的因子列名。")
    if weight_by is not None and (
        not isinstance(weight_by, str) or not weight_by.strip()
    ):
        raise ValueError("weight_by 必须是非空的列名。")
    if isinstance(groups, bool) or not isinstance(groups, int) or groups < 1:
        raise ValueError("groups 必须是正整数。")
    if isinstance(frequency, str) and frequency == "signal":
        return 1, "signal"
    return _require_interval(frequency, "frequency", alternative="或 signal")


def _require_interval(
    value: str, name: str, *, alternative: str = ""
) -> tuple[int, Literal["d", "m"]]:
    """分组和滚动回归共用观测日或自然月间隔。"""
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]*[dm]", value):
        raise ValueError(f"{name} 请用正整数加小写 d 或 m（如 5d、1m）{alternative}。")
    try:
        interval = int(value[:-1])
    except ValueError as exc:
        raise ValueError(f"{name} 中的间隔过大。") from exc
    if interval > 2**63 - 1:
        raise ValueError(f"{name} 中的间隔过大。")
    return interval, "m" if value.endswith("m") else "d"


def _require_timezone(timezone: str) -> None:
    """检查能否识别用户指定的时区。"""
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"无法识别时区：{timezone}。") from error


def _resolve_snapshot_timezone(name: str) -> ZoneInfo:
    """读取快照时使用的 IANA 时区。"""
    if not isinstance(name, str) or not name:
        raise ValueError("timezone 必须是有效的时区名称，例如 Asia/Shanghai。")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            f"无法识别时区 {name!r}，请使用 Asia/Shanghai 等 IANA 名称。"
        ) from exc
