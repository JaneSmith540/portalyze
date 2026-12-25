"""将资产走势和自定义特征按时间对齐，保留缺失值。"""

import pandas as pd

from .._errors.series_chart import (
    _chart_value,
    _require_chart_series,
    _require_chart_values,
)


def _series_data(result: pd.Series, *, asset: str | None = None) -> dict[str, object]:
    """按观测时点排列，保留同一天内的不同记录和原始时区。"""
    _require_chart_series(result)
    title = str(result.name) if result.name is not None else "自定义特征"
    ordered = result.sort_index()
    if isinstance(ordered.index, pd.MultiIndex):
        frame = ordered.unstack("asset")
    else:
        frame = ordered.to_frame(name=title)
    series = [[_chart_value(v) for v in line] for _, line in frame.items()]
    _require_chart_values(series)
    return {
        "dates": [stamp.isoformat() for stamp in frame.index],
        "series": series,
        "seriesNames": [asset] if asset is not None else frame.columns.tolist(),
        "title": title,
        "kind": "asset" if asset is not None else "feature",
    }
