"""确保 VS Code 补全目录与公开方法、属性和 p.list() 同步。"""

import json
from typing import get_type_hints

from portalyze import Portfolio
from portalyze.research import FactorGroups
from portalyze.tools.factor_returns import FactorPerformance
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
        if not name.startswith("_") and not callable(value)
    }
    owners = {
        "Portfolio": p,
        **modules,
        "FactorGroups": FactorGroups,
        "FactorPerformance": FactorPerformance,
    }
    assert catalog.keys() == owners.keys()
    for name, obj in owners.items():
        # 字典相等不检查键的顺序，下拉框按 JSON 中的顺序展示。
        assert list(catalog[name]) == list(expected[name]), regenerate
        fields = get_type_hints(obj) if isinstance(obj, type) else {}
        public = {key for key in [*dir(obj), *fields] if not key.startswith("_")}
        assert catalog[name].keys() == public, name
        for key, item in catalog[name].items():
            # 摘取目录中的首个示例后，代码仍须完整。只检查语法，不执行。
            compile(item["example"], f"{name}.{key}", "exec")
