"""用真实公开接口核对目录，避免新增模块或方法后遗漏帮助。"""

import inspect
import json
import re
from pathlib import Path
from textwrap import dedent

import pytest

import portalyze as pl
from portalyze import Portfolio


def test_catalog_without_portfolio(capsys: pytest.CaptureFixture[str]) -> None:
    pl.list()
    assert "功能总览" in capsys.readouterr().out
    pl.list("回撤")
    assert "p.calculate.max_drawdown(" in capsys.readouterr().out


def test_group_nav_example(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """从中文关键词找到绘图入口，按帮助示例完成分组、计算和绘图。"""
    pl.list("因子分层")
    assert "p.plot.group_nav(result)" in capsys.readouterr().out
    p = Portfolio(Path(__file__).resolve().parents[1] / "docs/examples/factors.csv")
    p.list()
    overview = capsys.readouterr().out
    assert "group_nav" in overview and "group_nav [DEMO]" not in overview
    assert "equity [DEMO]" in overview and "report [DEMO]" in overview

    p.plot.list("group_nav")
    usage = capsys.readouterr().out
    assert "DEMO" not in usage and "initial_cash" not in usage
    monkeypatch.chdir(tmp_path)
    exec(dedent(usage.split("  示例\n")[1]), {"p": p})
    assert (tmp_path / "group_nav.html").is_file()


def test_catalog_covers_public_api(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """从对象找入口，查询各层目录都不应读取文件或要求初始现金。"""
    p = Portfolio(tmp_path / "missing.csv")
    modules = {
        name: obj
        for name, obj in vars(p).items()
        if not name.startswith("_") and not callable(obj)
    }
    assert {"view", "calculate", "research", "plot"} <= modules.keys()
    assert "report" not in modules

    p.list()
    overview = capsys.readouterr().out
    names = re.findall(r'p\.list\("([a-z_]\w*)"\)', overview)
    assert sorted(names) == sorted(modules)

    for name, module in modules.items():
        methods = {
            method
            for method, _ in inspect.getmembers(type(module), inspect.isroutine)
            if not method.startswith("_") and method != "list"
        }
        p.list(name)
        listing = capsys.readouterr().out
        calls = re.findall(r"p\.(\w+\.\w+)\(", listing)
        assert sorted(calls) == sorted(f"{name}.{method}" for method in methods)

        local = getattr(module, "list", None)
        if local is not None:
            local()
            assert capsys.readouterr().out == listing

        for method in methods:
            path = f"{name}.{method}"
            p.list(path)
            usage = capsys.readouterr().out
            assert f"p.{path}(" in usage
            if local is not None:
                local(method)
                assert capsys.readouterr().out == usage


def test_catalog_distinguishes_account_and_demo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = Portfolio(tmp_path / "missing.parquet")
    p.list("calculate.equity")
    account = capsys.readouterr().out
    assert "p.calculate.equity(" in account and "p.plot.equity(" not in account
    assert "DEMO" not in account

    p.list("plot.equity")
    plot = capsys.readouterr().out
    assert "p.plot.equity(" in plot and "p.calculate.equity(" not in plot
    assert "DEMO" in plot

    p.list("报告")
    report = capsys.readouterr().out
    assert "p.plot.report(" in report and "p.report(" not in report
    p.calculate.list("报告")
    assert "未找到功能" in capsys.readouterr().out
    p.list("回撤")
    assert "p.calculate.max_drawdown(" in capsys.readouterr().out
    with pytest.raises(ValueError):
        p.list("   ")


def test_catalog_matches_notebook(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """逐行对照示例里确认过的三层排版。无需运行 Notebook 的其他代码。"""
    path = Path(__file__).parents[1] / "docs/examples/account_analysis.ipynb"
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    saved = "".join(
        "".join(output["text"])
        for cell in cells
        if ".list(" in "".join(cell["source"])
        for output in cell.get("outputs", [])
        if output.get("name") == "stdout"
    )
    p = Portfolio(tmp_path / "missing.csv")
    p.list()
    p.calculate.list()
    p.calculate.list("sharpe")
    # 只忽略示例里手动 print 的等号分隔线，保留目录自身的缩进和换行。
    assert capsys.readouterr().out == re.sub(r"(?m)^=+\n", "", saved)
