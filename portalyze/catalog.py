"""功能目录 demo：主类的 list() 从这里读取说明和调用示例。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class _Feature:
    """一项功能的目录信息；不包含具体业务计算。"""

    path: str
    title: str
    description: str
    example: str


_FEATURES: tuple[_Feature, ...] = (
    _Feature(
        path="list",
        title="功能目录",
        description="查看分类、具体方法或中文关键词对应的用法。",
        example='p.list()\np.list("plot")\np.list("净值")',
    ),
    _Feature(
        path="calculate.summary",
        title="指标汇总",
        description="返回初始现金与输入类型的演示说明，尚未计算真实指标。",
        example="print(p.calculate.summary())",
    ),
    _Feature(
        path="plot.equity",
        title="净值图",
        description="复用计算入口，返回日级展示的占位说明，尚未生成图表。",
        example="print(p.plot.equity())",
    ),
    _Feature(
        path="report.html",
        title="HTML 报告",
        description="组合演示文本，在指定位置创建或覆盖 HTML 演示报告。",
        example='path = p.report.html("demo_report.html")\nprint(path)',
    ),
)

_CATEGORIES: dict[str, str] = {
    "list": "目录",
    "calculate": "计算 calculate",
    "plot": "绘图 plot",
    "report": "报告 report",
}


def _render_catalog(topic: str | None) -> str:
    """只展示已登记的演示入口，不启动计算、绘图或文件写入。"""
    if topic is None:
        selected = _FEATURES
    else:
        query = topic.strip().casefold()
        if not query:
            raise ValueError("查询内容不能为空；使用 p.list() 查看总览。")
        exact = next((item for item in _FEATURES if item.path == query), None)
        if exact is not None:
            return _render_feature(exact)
        selected = tuple(
            item
            for item in _FEATURES
            if query in f"{item.path} {item.title} {item.description}".casefold()
        )
        if not selected:
            return f"未找到功能：{topic}。使用 p.list() 查看目录。"

    lines = [
        "Portalyze 架构演示目录 [DEMO]",
        "所有入口均为占位演示；示例中的 p 代表当前 Portfolio 对象。",
        "展示频率约定：最小 1d。",
    ]
    previous = ""
    for item in selected:
        category = item.path.split(".", 1)[0]
        if category != previous:
            lines.append(f"\n{_CATEGORIES[category]}")
            previous = category
        lines.append(f"  {item.title} [DEMO]  {item.example.splitlines()[0]}")
    lines.append('\n查看用法：p.list("plot.equity")')
    return "\n".join(lines)


def _render_feature(feature: _Feature) -> str:
    """具体功能页保留中文说明、数据要求和可复制的示例。"""
    return "\n".join(
        [
            f"{feature.title} [DEMO]",
            f"功能路径：{feature.path}",
            f"作用：{feature.description}",
            "数据要求：演示阶段只保存输入，不读取宇宙表或校验业务字段。",
            "调用示例（p 代表当前对象）：",
            feature.example,
        ]
    )
