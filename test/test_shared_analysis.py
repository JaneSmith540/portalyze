"""计算、绘图和报告共用按需读取的账户数据。"""

from html import escape
from pathlib import Path
from shutil import copyfile

import pytest

from portalyze import Portfolio


def test_account_snapshot_is_shared_across_modules(tmp_path: Path) -> None:
    """首次绘图前才提供文件，移走后计算和报告仍能复用同一份账户。"""
    source = tmp_path / "universe.csv"
    portfolio = Portfolio(source, initial_cash=100_000)
    copyfile(Path(__file__).resolve().parents[1] / "docs" / "exampla.csv", source)
    chart = portfolio.plot.equity()
    source.unlink()

    summary = portfolio.calculate.summary()
    report = portfolio.report.html(tmp_path / "report.html")
    html = report.read_text(encoding="utf-8")

    assert summary["total_return"] == pytest.approx(0.0009)
    assert "[DEMO]" in chart
    assert str(summary) in chart
    assert "[DEMO]" in html
    assert escape(chart) in html
