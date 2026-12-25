"""确保 VS Code 补全目录与公开方法、属性和 p.list() 同步。"""

import inspect
import json
from typing import get_type_hints

import pytest

import portalyze as pl
from portalyze import Portfolio
from portalyze.research import FactorGroups
from portalyze.tools.factor_returns import FactorPerformance
from portalyze.tools.figure import Figure
from portalyze.tools.regression import FactorRegression
from vscode.export_catalog import OUTPUT, build_catalog


def test_vscode_catalog_matches_public_api() -> None:
    catalog = json.loads(OUTPUT.read_text(encoding="utf-8"))
    expected = build_catalog()
    regenerate = "请运行 uv run --locked python -m vscode.export_catalog"
    assert catalog == expected, regenerate
    p = Portfolio("missing.csv")
    modules = {
        name: value
        for name, value in vars(p).items()
        if not name.startswith("_") and not inspect.ismethod(value)
    }
    owners = {
        "Portfolio": p,
        **modules,
        "FactorGroups": FactorGroups,
        "FactorPerformance": FactorPerformance,
        "FactorRegression": FactorRegression,
        "Figure": Figure,
    }
    # 包级 list 可显式访问，但不在 __all__ 中，避免覆盖 Python 内置 list。
    top = catalog.pop("portalyze")
    assert set(top) == {*pl.__all__, "list"}
    for name, entry in top.items():
        assert callable(getattr(pl, name))
        compile(entry["example"], f"pl.{name}", "exec")
    assert catalog.keys() == owners.keys()
    plot = catalog["Portfolio"]["plot"]
    assert plot["returns"] == "plot" and plot["callResult"] == "Figure"
    assert "p.plot(asset=" in plot["example"] and "p.plot(result)" in plot["example"]
    for name, obj in owners.items():
        # 字典相等不检查键的顺序，下拉框按 JSON 中的顺序展示。
        assert list(catalog[name]) == list(expected[name]), regenerate
        fields = get_type_hints(obj) if isinstance(obj, type) else {}
        public = {key for key in [*dir(obj), *fields] if not key.startswith("_")}
        assert catalog[name].keys() == public, name
        for key, item in catalog[name].items():
            # 包括多行示例。这里只检查语法，不执行。
            compile(item["example"], f"{name}.{key}", "exec")


def test_completion_paths_have_help(capsys: pytest.CaptureFixture[str]) -> None:
    """每个补全选项都能用相同的路径查目录，包括属性和结果对象。"""
    prefixes = {
        "portalyze": "pl",
        "Portfolio": "p",
        "FactorGroups": "groups",
        "FactorPerformance": "result",
        "FactorRegression": "fit",
        "Figure": "fig",
    }
    for owner, entries in build_catalog().items():
        for name, entry in entries.items():
            path = f"{prefixes.get(owner, 'p.' + owner)}.{name}"
            pl.list(path)
            usage = capsys.readouterr().out
            assert "未找到功能" not in usage and path in usage, path
            if "alternate" in entry:
                assert entry["alternate"] in usage, path
