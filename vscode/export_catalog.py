"""在项目根目录运行 uv run --locked python -m vscode.export_catalog 生成补全目录。"""

import inspect
import json
import re
from pathlib import Path
from typing import get_type_hints

from portalyze import Portfolio
from portalyze.catalog import _FEATURES, _MODULES
from portalyze.research import FactorGroups
from portalyze.tools.factor_returns import FactorPerformance

OUTPUT = Path(__file__).with_name("catalog.json")
Catalog = dict[str, dict[str, dict[str, str]]]


def _item(
    kind: str, title: str, returns: str, example: str, description: str = ""
) -> dict[str, str]:
    return {
        "kind": kind,
        "title": title,
        "returns": returns,
        "example": example,
        "description": description.partition("\n")[0],
    }


def _example(module: str, example: str) -> str:
    # 分组和画图的示例需要连续执行。其他示例每行是一种独立用法。
    if module in {"research", "plot"}:
        return example
    return example.partition("\n")[0]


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
        root[module] = _item(
            "module", label, module, _example(module, entries[0].example)
        )
        root[module]["group"] = "功能模块"
        catalog[module] = {}
        for feature in entries:
            method = getattr(getattr(p, module), feature.name)
            item = _item(
                "method",
                feature.title + (" [DEMO]" if feature.demo else ""),
                _type_name(inspect.signature(method).return_annotation),
                _example(module, feature.example),
                feature.description,
            )
            item["group"] = title
            catalog[module][feature.name] = item
            if getattr(p, feature.name, None) == method:
                example = item["example"].replace(f"p.{module}.", "p.")
                shortcuts[feature.name] = {**item, "example": example}
        catalog[module]["list"] = _item(
            "method", "功能目录", "None", f"p.{module}.list()"
        )
        catalog[module]["list"]["group"] = "帮助"

    root.update(shortcuts)
    for name, title in (("universe", "宇宙表"), ("initial_cash", "初始现金")):
        prop = getattr(Portfolio, name)
        returns = _type_name(inspect.signature(prop.fget).return_annotation)
        root[name] = _item("property", title, returns, f"p.{name}", prop.__doc__)
        root[name]["group"] = "账户与数据"
    root["list"] = _item("method", "功能目录", "None", "p.list()")
    root["list"]["group"] = "帮助"

    # 分组结果支持继续点选。复用功能目录中的中文名称，字段类型取自数据类。
    groups = next(item for item in _FEATURES if item.path == "research.group_by_factor")
    catalog["FactorGroups"] = {}
    for path, title in groups.result:
        name = path.removeprefix("groups.").partition("(")[0]
        if name == "performance":
            method = FactorGroups.performance
            catalog["FactorGroups"][name] = _item(
                "method",
                title,
                _type_name(inspect.signature(method).return_annotation),
                catalog["plot"]["group_nav"]["example"],
                "按组内权重计算收益和净值。示例用 price 指定复权价列，"
                "得到的 result 可以直接传给 p.plot.group_nav。",
            )
        else:
            returns = _type_name(get_type_hints(FactorGroups)[name])
            catalog["FactorGroups"][name] = _item("property", title, returns, path)
        catalog["FactorGroups"][name]["group"] = "分组结果"

    catalog["FactorPerformance"] = {}
    for name, title in (("daily", "每日收益和净值"), ("periods", "持有期收益和净值")):
        returns = _type_name(get_type_hints(FactorPerformance)[name])
        catalog["FactorPerformance"][name] = _item(
            "property", title, returns, f"result.{name}"
        )
        catalog["FactorPerformance"][name]["group"] = "组合表现"
    return catalog


if __name__ == "__main__":
    text = json.dumps(build_catalog(), indent=2, ensure_ascii=False)
    OUTPUT.write_text(text + "\n", encoding="utf-8", newline="\n")
