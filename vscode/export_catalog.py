"""在项目根目录运行 uv run --locked python -m vscode.export_catalog 生成补全目录。"""

import inspect
import json
import re
from pathlib import Path
from typing import get_type_hints

from portalyze import Portfolio
from portalyze.catalog import _FEATURES, _MODULES, _PATHS
from portalyze.research import FactorGroups
from portalyze.tools.factor_returns import FactorPerformance
from portalyze.tools.figure import Figure
from portalyze.tools.regression import FactorRegression

OUTPUT = Path(__file__).with_name("catalog.json")
Catalog = dict[str, dict[str, dict[str, str]]]


def _item(
    kind: str, title: str, returns: str, example: str, description: str = ""
) -> dict[str, str]:
    return {
        "kind": kind,
        "title": title,
        "returns": returns,
        "example": example.partition("\n")[0],
        "description": description.partition("\n")[0],
    }


def _type_name(annotation: object) -> str:
    # 去掉实现模块路径，避免在提示里显示 pyarrow.lib.Table 等内部名称。
    return re.sub(r"(?:\w+\.)+", "", inspect.formatannotation(annotation))


def build_catalog() -> Catalog:
    """从真实入口、类型标注和 p.list() 的清单生成静态候选，不读取宇宙表。"""
    p = Portfolio("example.csv")
    # JSON 顺序就是下拉顺序。先列全部模块，再按模块列出实际绑定的快捷入口。
    root: dict[str, dict[str, str]] = {}
    shortcuts: dict[str, dict[str, str]] = {}
    catalog = {"Portfolio": root}
    for module, title in _MODULES.items():
        entries = [item for item in _FEATURES if item.module == module]
        label = title + (" [DEMO]" if all(item.demo for item in entries) else "")
        root[module] = _item("module", label, module, entries[0].example)
        root[module]["group"] = "功能模块"
        obj = getattr(p, module)
        if callable(obj):
            info = _PATHS[f"p.{module}"]
            root[module].update(
                title=info.title,
                description=info.description + info.data_hint,
                example=info.example,
                callResult=_type_name(get_type_hints(obj.__call__)["return"]),
            )
        catalog[module] = {}
        for feature in entries:
            method = getattr(obj, feature.name)
            item = _item(
                "method",
                feature.title + (" [DEMO]" if feature.demo else ""),
                _type_name(inspect.signature(method).return_annotation),
                feature.example,
                feature.description,
            )
            item["group"] = title
            catalog[module][feature.name] = item
            shortcut = getattr(p, feature.name, None) == method
            if shortcut or feature.path == "research.factor_regression":
                item["description"] += feature.data_hint
                item["example"] = feature.example
            if shortcut:
                example = feature.example.replace(f"p.{module}.", "p.")
                shortcuts[feature.name] = {
                    **item,
                    "example": example,
                    "alternate": f"p.{feature.path}",
                }
                item["alternate"] = f"p.{feature.name}"
        catalog[module]["list"] = _item(
            "method", "功能目录", "None", f"p.{module}.list()"
        )
        catalog[module]["list"]["group"] = "帮助"

    root.update(shortcuts)
    for name in ("universe", "initial_cash"):
        prop = getattr(Portfolio, name)
        returns = _type_name(inspect.signature(prop.fget).return_annotation)
        info = _PATHS[f"p.{name}"]
        root[name] = _item(
            "property", info.title, returns, info.example, info.description
        )
        root[name]["group"] = "账户与数据"
    help_item = _PATHS["p.list"]
    root["list"] = _item(
        "method", help_item.title, "None", help_item.example, help_item.description
    )
    root["list"]["group"] = "帮助"

    # 分组结果支持继续点选。复用功能目录中的中文名称，字段类型取自数据类。
    groups = next(item for item in _FEATURES if item.path == "research.group_by_factor")
    catalog["FactorGroups"] = {}
    for path, title in groups.result:
        name = path.removeprefix("groups.").partition("(")[0]
        if name == "performance":
            method = FactorGroups.performance
            info = _PATHS[path.removesuffix("(...)")]
            catalog["FactorGroups"][name] = _item(
                "method",
                title,
                _type_name(inspect.signature(method).return_annotation),
                info.example,
                info.description,
            )
            catalog["FactorGroups"][name]["example"] = info.example
        else:
            returns = _type_name(get_type_hints(FactorGroups)[name])
            catalog["FactorGroups"][name] = _item(
                "property", title, returns, path, _PATHS[path].description
            )
        catalog["FactorGroups"][name]["group"] = "分组结果"

    for model, prefix, label in (
        (FactorPerformance, "result", "组合表现"),
        (FactorRegression, "fit", "回归结果"),
    ):
        fields = catalog[model.__name__] = {}
        for name, annotation in get_type_hints(model).items():
            info = _PATHS[f"{prefix}.{name}"]
            fields[name] = _item(
                "property",
                info.title,
                _type_name(annotation),
                info.example,
                info.description,
            )
            fields[name]["group"] = label

    catalog["Figure"] = {}
    for name in ("path", "show", "save"):
        info = _PATHS[f"fig.{name}"]
        public_field = name == "path"
        annotation = (
            get_type_hints(Figure)[name]
            if public_field
            else get_type_hints(getattr(Figure, name))["return"]
        )
        catalog["Figure"][name] = _item(
            "property" if public_field else "method",
            info.title,
            _type_name(annotation),
            info.example,
            info.description,
        )
        catalog["Figure"][name]["group"] = "图表"

    catalog["portalyze"] = {}
    for name, kind, result in (
        ("Portfolio", "class", "Portfolio"),
        ("list", "method", "None"),
    ):
        info = _PATHS[f"pl.{name}"]
        catalog["portalyze"][name] = _item(
            kind, info.title, result, info.example, info.description + info.data_hint
        )
        catalog["portalyze"][name]["group"] = "Portalyze"
    return catalog


if __name__ == "__main__":
    text = json.dumps(build_catalog(), indent=2, ensure_ascii=False)
    OUTPUT.write_text(text + "\n", encoding="utf-8", newline="\n")
