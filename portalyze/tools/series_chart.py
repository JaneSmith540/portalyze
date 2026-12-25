"""将单个指标的各条曲线按观测时刻对齐。"""

import pandas as pd

from .._errors.series_chart import (
    _chart_value,
    _require_chart_series,
    _require_chart_values,
)


def _series_data(
    result: pd.Series | pd.DataFrame, *, asset: str | None = None
) -> dict[str, object]:
    """保留原始观测时刻与时区。缺失值和标的缺少的观测均留空。"""
    ordered = _require_chart_series(result, asset).sort_index()
    title = str(ordered.name) if ordered.name is not None else "自定义特征"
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
