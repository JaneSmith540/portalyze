"""统一分组时点，并保留展示层最小频率 1d 的约定。"""

from datetime import date, datetime, timezone


def _formation_time(value: object, field_name: str) -> tuple[str, str]:
    """保留分组时点；有时区时间统一为 UTC，不截断成日。"""
    parsed: date | datetime
    if isinstance(value, (date, datetime)):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as error:
                raise ValueError(
                    f"{field_name} 须为日期、时间或 ISO 日期字符串"
                ) from error
    else:
        raise ValueError(f"{field_name} 须为非空日期或时间")
    if isinstance(parsed, datetime):
        if parsed.utcoffset() is not None:
            return parsed.astimezone(timezone.utc).isoformat(), "aware"
        return parsed.isoformat(), "naive"
    return parsed.isoformat(), "date"


def _demo_display_period() -> str:
    """暂时返回日级标签，后续在这里组织共用时间处理。"""
    return "1d"
