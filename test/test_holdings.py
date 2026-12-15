"""通过 Portfolio 验证持仓分析的演示入口。"""

from inspect import Parameter, signature
from pathlib import Path

import pytest

from portalyze import Portfolio


@pytest.mark.parametrize("frequency", ["1d", "5d", "20d", "1m"])
def test_group_by_factor_previews_settings_without_reading(
    tmp_path: Path, frequency: str
) -> None:
    p = Portfolio(tmp_path / "missing.parquet", initial_cash=100_000)
    preview = p.holdings.group_by_factor(
        factor="cnn_score_i20_r20", groups=10, frequency=frequency
    )

    assert preview.startswith("[DEMO]")
    assert "cnn_score_i20_r20" in preview and "10 档" in preview
    assert frequency in preview


def test_grouping_frequency_is_required(tmp_path: Path) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100_000)
    parameters = signature(p.holdings.group_by_factor).parameters
    assert parameters["frequency"].default is Parameter.empty


def test_holdings_catalog(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p = Portfolio(tmp_path / "missing.csv", initial_cash=100_000)
    p.list()
    assert "holdings" in capsys.readouterr().out
    p.holdings.list()
    listing = capsys.readouterr().out
    assert "p.holdings.group_by_factor(" in listing
    assert "p.calculate." not in listing

    p.holdings.list("group_by_factor")
    usage = capsys.readouterr().out
    assert "[DEMO]" in usage and 'frequency="1m"' in usage
    p.list("holdings.group_by_factor")
    assert capsys.readouterr().out == usage


@pytest.mark.parametrize(
    ("factor", "groups", "frequency", "field"),
    [
        (" ", 10, "1m", "factor"),
        ("score", 0, "5d", "groups"),
        ("score", 10, "0d", "frequency"),
    ],
)
def test_group_by_factor_checks_settings(
    factor: str, groups: int, frequency: str, field: str
) -> None:
    p = Portfolio("missing.csv", initial_cash=100_000)
    with pytest.raises(ValueError, match=field):
        p.holdings.group_by_factor(factor=factor, groups=groups, frequency=frequency)
