"""从共享宇宙表中提取标的的日级数值序列。"""

import math
from datetime import date
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.compute as pc

from .account import _timestamp_key


def _daily_series(
    table: pa.Table, asset: str, field: str, timezone: str
) -> tuple[tuple[date, ...], tuple[float | None, ...]]:
    """按当地日期取指定标的的最后一条观测，并保留空值。"""
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("asset 必须是非空字符串。")
    if not isinstance(field, str) or not field.strip():
        raise ValueError("field 必须是非空字段名。")
    if len(table.column_names) != len(set(table.column_names)):
        raise ValueError("宇宙表不能包含重名列。")
    missing = [
        name for name in ("timestamp", "asset", field) if name not in table.column_names
    ]
    if missing:
        raise ValueError(f"宇宙表缺少绘图必需字段：{'、'.join(missing)}。")
    timestamp_type = table.schema.field("timestamp").type
    if not pa.types.is_timestamp(timestamp_type):
        raise ValueError("绘图字段 timestamp 必须为 Arrow timestamp 类型。")
    if table.schema.field("asset").type != pa.string():
        raise ValueError("绘图字段 asset 必须为字符串类型。")
    field_type = table.schema.field(field).type
    if not (
        pa.types.is_integer(field_type)
        or pa.types.is_floating(field_type)
        or pa.types.is_decimal(field_type)
    ):
        raise ValueError(f"绘图字段 {field} 必须是数值类型。")

    timezone_info = ZoneInfo(timezone)
    selected = table.filter(
        pc.equal(table["asset"], pa.scalar(asset, type=pa.string()))
    )
    if selected.num_rows == 0:
        raise ValueError(f"宇宙表中找不到标的：{asset}。")
    raw_timestamps = selected["timestamp"].cast(pa.int64()).to_pylist()
    raw_values = selected[field].to_pylist()
    observations: list[tuple[int, date, float | None]] = []
    for row_number, (raw_timestamp, raw_value) in enumerate(
        zip(raw_timestamps, raw_values, strict=True), start=1
    ):
        if raw_timestamp is None:
            raise ValueError(f"timestamp 第 {row_number} 行不能为空。")
        timestamp, local_date = _timestamp_key(
            raw_timestamp,
            timestamp_type.unit,
            bool(timestamp_type.tz),
            timezone_info,
            row_number,
        )
        if raw_value is None:
            value = None
        else:
            value = float(raw_value)
            if not math.isfinite(value):
                raise ValueError(
                    f"绘图字段 {field} 第 {row_number} 行必须是有限数值或空值。"
                )
        observations.append((timestamp, local_date, value))

    observations.sort(key=lambda observation: observation[0])
    for previous, current in zip(observations, observations[1:], strict=False):
        if previous[0] == current[0]:
            raise ValueError(f"标的 {asset} 存在重复 timestamp 记录，无法确定绘图值。")
    daily: dict[date, float | None] = {}
    for _, local_date, value in observations:
        daily[local_date] = value
    dates = tuple(sorted(daily))
    return dates, tuple(daily[day] for day in dates)


def _rolling_mean(
    values: tuple[float | None, ...], window: int
) -> tuple[float | None, ...]:
    """只在完整窗口内且无缺失值时计算简单移动平均。"""
    if isinstance(window, bool) or not isinstance(window, int) or window < 1:
        raise ValueError("window 必须是大于等于 1 的整数。")
    result: list[float | None] = []
    for index in range(len(values)):
        start = index - window + 1
        if start < 0:
            result.append(None)
            continue
        sample = values[start : index + 1]
        if any(value is None for value in sample):
            result.append(None)
            continue
        result.append(
            math.fsum(value for value in sample if value is not None) / window
        )
    return tuple(result)
