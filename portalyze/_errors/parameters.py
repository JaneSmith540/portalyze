"""账户输入和预览的参数检查与报错。"""

import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _require_initial_cash(initial_cash: float) -> None:
    """检查初始现金是否为有限正数。"""
    if (
        isinstance(initial_cash, bool)
        or not math.isfinite(initial_cash)
        or initial_cash <= 0
    ):
        raise ValueError("initial_cash 必须是有限正数。")


def _require_preview_rows(n: int) -> None:
    """在读取宇宙表前检查预览行数。"""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("预览行数 n 必须是整数。")
    if n < 0:
        raise ValueError("预览行数 n 不能为负数。")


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
