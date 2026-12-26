"""因子研究入口，支持分组分析和时间序列回归。"""

from dataclasses import dataclass
from datetime import date
from typing import cast

import pandas as pd
import pyarrow as pa

from ._errors.factor_returns import _return_columns
from ._errors.features import _require_feature_table
from ._errors.parameters import (
    _require_factor_grouping,
    _require_interval,
    _resolve_snapshot_timezone,
)
from ._errors.regression import (
    _require_min_periods,
    _require_regression_request,
    _require_regression_rows,
)
from ._errors.research import _require_numeric_column, _require_research_schedule
from ._errors.universe import _file_version, _require_same_file, _require_wide_fields
from .catalog import _render_catalog
from .tools.account import _read_universe, _read_wide, _timestamp_key
from .tools.data import _AnalysisData
from .tools.dataframe import _to_dataframe
from .tools.factor_returns import FactorPerformance, _performance
from .tools.regression import (
    FactorRegression,
    _factor_regression,
    _rolling_factor_regression,
)
from .tools.research import _group_by_factor, _snapshot_indices


def _regression_frame(
    data: _AnalysisData, asset: str, factor: str | list[str], returns: str
) -> pd.DataFrame:
    """首列是标的，其余列按因子顺序排列。缺失时点仍计入滚动窗口。"""
    names = [asset, factor] if isinstance(factor, str) else [asset, *factor]
    if data.wide is not None:
        _require_wide_fields(data.wide, [returns])
        table = _read_wide(data, names)
        panel = _to_dataframe(table).set_index(table.column_names[0])
    else:
        table = _read_universe(data, columns=("timestamp", "asset", returns))
        _require_feature_table(table)
        _require_numeric_column(table, returns, "收益率")
        frame = _to_dataframe(table)
        # Pandas 2.2.0 透视 Arrow 字典编码的代码列时需要先还原为字符串。
        rows = frame.loc[frame["asset"].isin(names)].astype(
            {"asset": "string[pyarrow]"}
        )
        _require_regression_rows(rows, names)
        panel = rows.pivot(index="timestamp", columns="asset", values=returns)
    ordered: pd.DataFrame = panel[names].sort_index()
    return ordered


def _daily_rows(table: pa.Table, timezone: str) -> dict[date, list[int]]:
    """按分析时区保留每个观测日的最后一份完整截面。"""
    zone = _resolve_snapshot_timezone(timezone)
    snapshots = _snapshot_indices(table)
    dtype = cast(pa.TimestampType, table["timestamp"].type)
    daily: dict[date, list[int]] = {}
    for value in sorted(snapshots):
        rows = snapshots[value]
        _, day = _timestamp_key(value, dtype.unit, bool(dtype.tz), zone, rows[0] + 1)
        daily[day] = rows
    return daily


@dataclass(frozen=True)
class FactorGroups:
    """分组明细、逐日分组状态及计算后续收益所需的原始数据。"""

    members: pa.Table
    schedule: pa.Table
    _table: pa.Table
    _data: _AnalysisData
    _version: tuple[int, ...] | None
    _daily: dict[date, list[int]]
    _portfolios: dict[date, list[dict[int, float]]]

    def __repr__(self) -> str:
        """直接查看分组明细，长表只展示首尾。"""
        if not self.members.num_rows:
            return "没有可展示的分组，请检查分组日历和有效评分。"
        return _to_dataframe(self.members).to_string(index=False, max_rows=20)

    def performance(
        self,
        *,
        daily_return: str | None = None,
        price: str | None = None,
        forward_return: str | None = None,
        delisted: str | None = None,
    ) -> FactorPerformance:
        """选择一列计算收益，返回 daily 日表和 periods 完整持有期表。

        daily_return 是截至当日的简单总收益率，price 是可比的复权价格。
        使用 daily_return 时可用布尔列 delisted 标记已结算退市回报的日期。
        forward_return 是分组日记录的下一完整持有期收益率，仅生成期间表。
        收益率用小数表示。持有期数据缺失时按日期和标的报错。
        """
        _require_research_schedule(self.schedule)
        table = self._table
        fields = _return_columns(daily_return, price, forward_return, delisted)
        missing = [name for name in fields if name not in table.column_names]
        if missing:
            # 持仓按分组时的行号记录，不能拼接另一版本文件里的行情。
            _require_same_file(self._data.universe, self._version)
            quotes = _read_universe(self._data, columns=missing)
            _require_same_file(self._data.universe, self._version)
            for name in quotes.column_names:
                table = table.append_column(name, quotes[name])
        return _performance(
            table,
            self._daily,
            self._portfolios,
            daily_return=daily_return,
            price=price,
            forward_return=forward_return,
            delisted=delisted,
        )


class _Research:
    """通过 p.research 从宇宙表构建研究组合或估计因子暴露。"""

    def __init__(self, data: _AnalysisData) -> None:
        self._data = data

    def factor_regression(
        self, asset: str, factor: str | list[str], *, returns: str = "return"
    ) -> FactorRegression:
        """用标的与一个或多个因子的同期收益做带截距的最小二乘回归。

        asset 和 factor 都是宇宙表中的标的代码。returns 指定共同的收益列，
        直接使用列中数值，不扣无风险收益、不年化。只保留各方都有值的时点。
        factor 为字符串时 beta 是数值，为列表时 beta 按因子代码返回字典。
        用结果的 summary() 查看系数检验，r_squared 和 adj_r_squared 查看拟合优度。
        """
        _require_regression_request(asset, factor, returns)
        frame = _regression_frame(self._data, asset, factor, returns)
        return _factor_regression(frame, factor)

    def rolling_factor_regression(
        self,
        asset: str,
        factor: str | list[str],
        *,
        window: str,
        frequency: str = "1d",
        min_periods: int | None = None,
        returns: str = "return",
    ) -> pd.DataFrame:
        """按指定窗口和更新频率估计截距与因子系数，返回以时间为索引的表。

        window 和 frequency 用 Nd 表示 N 个观测日，Nm 表示 N 个自然月。
        窗口包含当前日或月，按原始时点配对。min_periods 默认是因子数加一。
        窗口内样本不足或无法唯一估计时系数留空，nobs 仍记录有效观测数。
        """
        _require_regression_request(asset, factor, returns)
        span = _require_interval(window, "window")
        step = _require_interval(frequency, "frequency")
        minimum = _require_min_periods(factor, min_periods)
        return _rolling_factor_regression(
            _regression_frame(self._data, asset, factor, returns),
            factor,
            timezone=self._data.timezone,
            window=span,
            frequency=step,
            min_periods=minimum,
        )

    def list(self, topic: str | None = None) -> None:
        """查看因子研究目录，或用 list("factor_regression") 查询回归参数。"""
        print(_render_catalog(topic, scope="research"))

    def group_by_factor(
        self, factor: str, *, groups: int, frequency: str, weight_by: str | None = None
    ) -> FactorGroups:
        """按当期有效评分从低到高分档，忽略账户持仓数量。

        默认档内等权。weight_by 指定分组日的加权列，如 market_cap。
        入选标的的列值须为有限正数，每档按各自的合计值归一化。
        Nd 每 N 个观测日分组，Nm 从首个观测月开始每 N 个自然月分组，
        signal 只取日末有有效评分的日期。同分按标的代码升序。
        返回分组结果。通过 members 取明细，schedule 查分组日历，
        performance() 计算各档持有期收益。
        """
        interval, unit = _require_factor_grouping(factor, groups, frequency, weight_by)
        columns = ["timestamp", "asset", factor]
        if weight_by is not None:
            columns.append(weight_by)
        version = _file_version(self._data.universe)
        table = _read_universe(self._data, columns=columns)
        _require_same_file(self._data.universe, version)
        daily = _daily_rows(table, self._data.timezone)
        result = _group_by_factor(
            table, daily, factor, groups, interval, unit, weight_by
        )
        return FactorGroups(
            result.members,
            result.schedule,
            table,
            self._data,
            version,
            daily,
            result.portfolios,
        )
