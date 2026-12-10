"""核对低代码移动平均绘图和 HTML 输出。"""

from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pytest

from portalyze import Portfolio
from portalyze.tools.series import _daily_series, _rolling_mean


def _table() -> pa.Table:
    """准备带日内重复记录和空价格的小型行情表。"""
    return pa.table(
        {
            "timestamp": pa.array(
                [
                    datetime(2026, 12, 1, 9),
                    datetime(2026, 12, 1, 16),
                    datetime(2026, 12, 2, 16),
                    datetime(2026, 12, 3, 16),
                    datetime(2026, 12, 4, 16),
                    datetime(2026, 12, 5, 16),
                    datetime(2026, 12, 6, 16),
                    datetime(2026, 12, 7, 16),
                ],
                type=pa.timestamp("us"),
            ),
            "asset": ["STOCK_A"] * 8,
            "price": pa.array([8.0, 10.0, 12.0, 14.0, None, 16.0, 18.0, 20.0]),
        }
    )


def test_daily_series_uses_last_local_day_observation_and_keeps_nulls() -> None:
    """同日取末条，显式空值不删除。"""
    dates, values = _daily_series(_table(), "STOCK_A", "price", "Asia/Shanghai")

    assert [day.isoformat() for day in dates] == [
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
        "2026-12-05",
        "2026-12-06",
        "2026-12-07",
    ]
    assert values == (10.0, 12.0, 14.0, None, 16.0, 18.0, 20.0)


def test_rolling_mean_requires_a_complete_non_null_window() -> None:
    """窗口未满或含空值时输出空值，后续完整窗口恢复计算。"""
    assert _rolling_mean((10.0, 12.0, 14.0, None, 16.0, 18.0, 20.0), 2) == (
        None,
        11.0,
        13.0,
        None,
        None,
        17.0,
        19.0,
    )


def test_rolling_mean_rejects_invalid_window() -> None:
    with pytest.raises(ValueError, match="window"):
        _rolling_mean((1.0, 2.0), 0)


def test_plot_report_writes_self_contained_html_with_gap(tmp_path: Path) -> None:
    """公开调用生成本地 HTML；缺失值让线段断开。"""
    portfolio = Portfolio(_table(), initial_cash=100.0)
    output = tmp_path / "charts" / "stock_a_ma2.html"

    result = (
        portfolio.plot.series("STOCK_A", "price")
        .rolling_mean(2)
        .report("html", path=output)
    )

    html = output.read_text(encoding="utf-8")
    assert result == output
    assert "<svg " in html
    assert "STOCK_A price MA2" in html
    assert html.count("<polyline ") == 2


def test_plot_requires_a_numeric_field_and_existing_asset() -> None:
    portfolio = Portfolio(_table(), initial_cash=100.0)

    with pytest.raises(ValueError, match="找不到标的"):
        portfolio.plot.series("MISSING", "price")
    with pytest.raises(ValueError, match="数值类型"):
        portfolio.plot.series("STOCK_A", "asset")
