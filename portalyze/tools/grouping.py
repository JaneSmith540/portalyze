"""按形成时点排序因子，生成等权分组的初始分配。"""

from dataclasses import dataclass
from decimal import Decimal
from math import isfinite

import pyarrow as pa

from .data import _AnalysisData, _GroupedData, _read_universe
from .time import _formation_time


@dataclass(frozen=True)
class _Stock:
    """只用于分组的单条标的记录。"""

    asset: str | int
    factor: int | float | Decimal


def _equal_weight_groups(
    data: _AnalysisData,
    *,
    factor: str,
    groups: int,
    weighting: str,
    date_col: str,
    asset_col: str,
) -> _GroupedData:
    """每个时点各组均分总资金，组内标的再均分。"""
    if weighting != "equal":
        raise ValueError("weighting 当前只支持 'equal'（等权）")
    if isinstance(groups, bool) or not isinstance(groups, int) or groups < 1:
        raise ValueError("groups 须为正整数")
    columns = [date_col, asset_col, factor]
    if any(not name.strip() for name in columns) or len(set(columns)) != 3:
        raise ValueError("date_col、asset_col 和 factor 须为三个不同的非空列名")
    table = _read_universe(data.universe)
    for name in columns:
        if table.column_names.count(name) != 1:
            raise ValueError(f"宇宙表缺少列或包含重名列：{name}")
    if table.num_rows == 0:
        raise ValueError("宇宙表不能为空，无法形成分组")

    records: list[dict[str, object]] = table.select(columns).to_pylist()
    by_date: dict[str, list[_Stock]] = {}
    seen: set[tuple[str, str | int]] = set()
    time_kinds: set[str] = set()
    for row_number, row in enumerate(records, start=1):
        label, kind = _formation_time(row[date_col], f"第 {row_number} 行的 {date_col}")
        time_kinds.add(kind)
        asset = _asset_value(row[asset_col], f"第 {row_number} 行的 {asset_col}")
        if (label, asset) in seen:
            raise ValueError(
                f"同一 {date_col} 中存在重复 {asset_col}：{label}, {asset}"
            )
        seen.add((label, asset))
        value = _factor_value(row[factor], f"第 {row_number} 行的 {factor}")
        by_date.setdefault(label, []).append(_Stock(asset, value))
    if len(time_kinds) != 1:
        raise ValueError(f"{date_col} 不能混用日期、无时区时间和有时区时间")

    weights: list[dict[str, object]] = []
    summary: list[dict[str, object]] = []
    for label, stocks in sorted(by_date.items()):
        if len(stocks) < groups:
            raise ValueError(
                f"{date_col}={label} 的标的数 {len(stocks)} 少于 groups={groups}"
            )
        stocks.sort(key=lambda stock: (stock.factor, _asset_sort_key(stock.asset)))
        size, remainder = divmod(len(stocks), groups)
        offset = 0
        for number in range(1, groups + 1):
            count = size + (number <= remainder)
            members = stocks[offset : offset + count]
            group_weight = 1.0 / groups
            within_group_weight = 1.0 / count
            weight = group_weight * within_group_weight
            allocation = data.initial_value * weight
            if allocation <= 0:
                raise ValueError("initial_cash 过小，标的资金份额无法用有限浮点数表示")
            for stock in members:
                weights.append(
                    {
                        "date": label,
                        "asset": stock.asset,
                        "factor_value": stock.factor,
                        "group": number,
                        "within_group_weight": within_group_weight,
                        "weight": weight,
                        "allocation": allocation,
                        "mode": data.mode,
                    }
                )
            summary.append(
                {
                    "date": label,
                    "group": number,
                    "asset_count": count,
                    "weight": group_weight,
                    "allocation": data.initial_value * group_weight,
                    "factor_min": members[0].factor,
                    "factor_max": members[-1].factor,
                    "mode": data.mode,
                }
            )
            offset += count

    asset_type = table.schema.field(asset_col).type
    if isinstance(asset_type, pa.DictionaryType):
        asset_type = asset_type.value_type
    if not pa.types.is_integer(asset_type):
        asset_type = pa.string()
    factor_type = table.schema.field(factor).type
    if isinstance(factor_type, pa.DictionaryType):
        factor_type = factor_type.value_type
    return _GroupedData(
        factor=factor,
        groups=groups,
        weights=pa.Table.from_pylist(
            weights, schema=_weights_schema(asset_type, factor_type)
        ),
        summary=pa.Table.from_pylist(summary, schema=_summary_schema(factor_type)),
    )


def _asset_value(value: object, field_name: str) -> str | int:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ValueError(f"{field_name} 须为非空字符串或整数标的代码")
    if isinstance(value, str) and not value.strip():
        raise ValueError(f"{field_name} 须为非空标的代码")
    return value


def _asset_sort_key(asset: str | int) -> tuple[int, int | str]:
    return (0, asset) if isinstance(asset, int) else (1, asset)


def _factor_value(value: object, field_name: str) -> int | float | Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError(f"{field_name} 须为有限数值因子")
    if (isinstance(value, float) and not isfinite(value)) or (
        isinstance(value, Decimal) and not value.is_finite()
    ):
        raise ValueError(f"{field_name} 须为有限数值因子")
    return value


def _weights_schema(asset_type: pa.DataType, factor_type: pa.DataType) -> pa.Schema:
    fields: list[tuple[str, pa.DataType]] = [
        ("date", pa.string()),
        ("asset", asset_type),
        ("factor_value", factor_type),
        ("group", pa.int64()),
        ("within_group_weight", pa.float64()),
        ("weight", pa.float64()),
        ("allocation", pa.float64()),
        ("mode", pa.string()),
    ]
    return pa.schema(fields)


def _summary_schema(factor_type: pa.DataType) -> pa.Schema:
    fields: list[tuple[str, pa.DataType]] = [
        ("date", pa.string()),
        ("group", pa.int64()),
        ("asset_count", pa.int64()),
        ("weight", pa.float64()),
        ("allocation", pa.float64()),
        ("factor_min", factor_type),
        ("factor_max", factor_type),
        ("mode", pa.string()),
    ]
    return pa.schema(fields)
