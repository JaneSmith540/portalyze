"""从用户实际写下的调用路径查询帮助，不读取数据文件。"""

import inspect

import pytest

import portalyze as pl


def test_shortcuts_match_full_paths(capsys: pytest.CaptureFixture[str]) -> None:
    p = pl.Portfolio("missing.csv")
    for name, bound in vars(p).items():
        if name.startswith("_") or not inspect.ismethod(bound):
            continue
        owner = "view" if hasattr(p.view, name) else "calculate"
        p.list(f"p.{owner}.{name}()")
        full = capsys.readouterr().out
        assert f"p.{owner}.{name}(" in full and f"p.{name}(" in full
        pl.list(f"p.{name}()")
        assert capsys.readouterr().out == full

    p.plot.list("p.equity()")
    assert "未找到功能" in capsys.readouterr().out
    p.plot.list("equity()")
    assert "DEMO" in capsys.readouterr().out
    p.list("p.report()")
    assert "未找到功能" in capsys.readouterr().out


def test_directory_paths(capsys: pytest.CaptureFixture[str]) -> None:
    for path in ("pl.Portfolio", "p.universe", "p.initial_cash", "pl.list", "p.list"):
        pl.list(path)
        assert f"  /  {path}  /  " in capsys.readouterr().out
    p = pl.Portfolio("missing.csv")
    for module in ("view", "calculate", "research", "plot"):
        path = f"p.{module}.list()"
        pl.list(path)
        help_text = capsys.readouterr().out
        assert path in help_text and "示例" in help_text
        getattr(p, module).list("list")
        assert capsys.readouterr().out == help_text


def test_input_help_without_file(capsys: pytest.CaptureFixture[str]) -> None:
    p = pl.Portfolio("missing.csv", timestamp="月份")
    pl.list("pl.Portfolio")
    usage = capsys.readouterr().out
    assert 'timestamp="月份"' in usage and "原始列名" in usage
    assert "p.head(n)" in usage and "p.feature()" in usage
    for lookup in (pl.list, p.list):
        for topic in ("字段映射", "懒加载", "按需读取", "timestamp"):
            lookup(topic)
            assert capsys.readouterr().out == usage
    p.research.list("字段映射")
    assert "未找到功能" in capsys.readouterr().out


def test_research_result_paths(capsys: pytest.CaptureFixture[str]) -> None:
    p = pl.Portfolio("missing.csv")
    p.research.list()
    listing = capsys.readouterr().out
    for path in (
        "groups.members",
        "groups.schedule",
        "groups.performance",
        "result.daily",
        "result.periods",
        "fit.alpha",
        "fit.beta",
        "fit.nobs",
        "fit.r_squared",
        "fit.adj_r_squared",
        "fit.summary()",
        "fit.risk_decomposition()",
    ):
        assert path in listing
        p.research.list(path)
        details = capsys.readouterr().out
        assert path in details and "示例" in details
        assert "initial_cash" not in details
        p.calculate.list(path)
        assert "未找到功能" in capsys.readouterr().out
    pl.list("groups.performance()")
    usage = capsys.readouterr().out
    assert 'result = groups.performance(price="adj_close")' in usage
    assert "重新分组" in usage
    assert all(
        name in usage
        for name in ("daily_return", "forward_return", "result.daily", "result.periods")
    )
    pl.list("result.daily")
    daily = capsys.readouterr().out
    assert "forward_return" in daily and "None" in daily


def test_factor_regression_examples(capsys: pytest.CaptureFixture[str]) -> None:
    p = pl.Portfolio("missing.csv")
    p.research.list("回归")
    usage = capsys.readouterr().out
    assert 'factor="MARKET"' in usage and 'factor=["MARKET", "SMB", "HML"]' in usage
    assert 'fit.beta["MARKET"]' in usage and "returns" in usage
    assert "print(fit.summary())" in usage and "fit.r_squared" in usage
    assert "print(fit.risk_decomposition())" in usage
    assert "p.plot(fit)" in usage
    assert "p.research.rolling_factor_regression(" in usage
    pl.list("factor_regression")
    full = capsys.readouterr().out
    assert (
        "p.research.factor_regression(" in full
        and "rolling_factor_regression" not in full
    )
    pl.list("fit.beta")
    beta = capsys.readouterr().out
    assert "字符串" in beta and "字典" in beta


def test_rolling_regression_help(capsys: pytest.CaptureFixture[str]) -> None:
    p = pl.Portfolio("missing.csv")
    p.research.list("滚动回归")
    usage = capsys.readouterr().out
    assert 'window="3d", min_periods=3' in usage and 'p.plot(rolling["beta"])' in usage
    assert 'window="36m", frequency="1m"' in usage
    assert "beta[MARKET]" in usage and "nobs" in usage and "NaN" in usage
    pl.list("p.research.rolling_factor_regression")
    assert capsys.readouterr().out == usage


def test_scatter_search_links_research_and_plot(
    capsys: pytest.CaptureFixture[str],
) -> None:
    pl.list("散点")
    listing = capsys.readouterr().out
    assert "p.research.factor_regression" in listing and "p.plot" in listing
    pl.Portfolio("missing.csv").research.list("散点")
    assert "p.plot(fit)" in capsys.readouterr().out


def test_risk_decomposition_help(capsys: pytest.CaptureFixture[str]) -> None:
    pl.list("风险分解")
    assert "fit.risk_decomposition()" in capsys.readouterr().out
    pl.list("fit.risk_decomposition")
    risk = capsys.readouterr().out
    assert all(
        key in risk
        for key in ("total", "systematic", "idiosyncratic", "variance", "share")
    )


def test_summary_help_distinguishes_account_and_fit(
    capsys: pytest.CaptureFixture[str],
) -> None:
    pl.list("summary")
    listing = capsys.readouterr().out
    assert "p.calculate.summary()" in listing and "fit.summary()" in listing
    p = pl.Portfolio("missing.csv")
    p.research.list("summary")
    help_text = capsys.readouterr().out
    assert "fit.summary()" in help_text
    assert all(key in help_text for key in ("coef", "std_err", "t_stat", "p_value"))
    p.calculate.list("summary")
    assert "fit.summary" not in capsys.readouterr().out


def test_plot_is_callable_and_still_lists_members(
    capsys: pytest.CaptureFixture[str],
) -> None:
    p = pl.Portfolio("missing.csv")
    assert callable(p.plot)
    p.plot.list()
    listing = capsys.readouterr().out
    assert 'p.plot(asset="account")' in listing and "p.plot(result)" in listing
    assert "p.plot(fit)" in listing
    assert listing.count("[DEMO]") == 2
    for path in ("fig.path", "fig.show", "fig.save"):
        assert path in listing
        p.plot.list(path)
        assert path in capsys.readouterr().out
    for lookup, key in (
        (pl.list, "p.plot"),
        (pl.list, "p.plot()"),
        (p.plot.list, "因子分层"),
        (p.plot.list, "散点"),
        (p.plot.list, "价格"),
        (pl.list, "字体"),
        (p.plot.list, "中文字体"),
    ):
        lookup(key)
        usage = capsys.readouterr().out
        assert "p.feature(" in usage and 'p.plot(asset="STOCK_A")' in usage
        assert (
            'groups.performance(price="adj_close")' in usage
            and "fig = p.plot(result)" in usage
        )
        assert "initial_cash" in usage and "fig.show()" in usage
        assert 'fit = p.research.factor_regression("STOCK_A", "MARKET")' in usage
        assert "fig = p.plot(fit)" in usage and "拟合线" in usage
        assert "「样式」" in usage and "英文字体" in usage
