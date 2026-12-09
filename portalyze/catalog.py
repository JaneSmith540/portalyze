"""功能目录：主类的 list() 从这里读取状态、说明和调用示例。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class _Feature:
    """一项功能的目录信息；不包含具体业务计算。"""

    path: str
    title: str
    description: str
    example: str
    requirements: str
    status: str = "可用"
    requires_grouping: bool = False


_FEATURES: tuple[_Feature, ...] = (
    _Feature(
        path="list",
        title="功能目录",
        description="查看分类、具体方法或中文关键词对应的用法。",
        example='p.list()\np.list("plot")\np.list("净值")',
        requirements="无需额外数据，查询目录不会启动分组或文件写入。",
    ),
    _Feature(
        path="group_by_factor",
        title="因子等权分组",
        description=(
            "按每个形成时点的因子值升序分组，组间均分初始账户，组内等权。"
            "当前只支持 equal 权重，不计算后续收益或连续账户净值。"
        ),
        example='g = p.group_by_factor(factor="score", groups=10)\ng.list()',
        requirements=(
            "需要日期、标的和指定因子列；默认日期列为 date、标的列为 asset。"
            "可用 date_col、asset_col 指定其他列名；每期标的数须不少于组数。"
        ),
    ),
    _Feature(
        path="calculate.summary",
        title="账户与分组汇总",
        description=(
            "分组后返回各期各组的标的数、初始权重和资金份额表。"
            "未分组时仅返回账户信息演示表；尚未计算收益、回撤等绩效指标。"
        ),
        example="print(p.calculate.summary())",
        requirements="初始分配汇总需要先调用 group_by_factor；账户信息无需读取宇宙表。",
    ),
    _Feature(
        path="calculate.weights",
        title="标的初始权重",
        description="返回各标的的因子组别、组内权重、全账户权重和初始资金份额。",
        example="print(p.calculate.weights())",
        requirements="需要先调用 group_by_factor，返回的分组对象提供这项功能。",
        requires_grouping=True,
    ),
    _Feature(
        path="plot.equity",
        title="净值图",
        description="复用计算入口，返回日级展示的占位说明，尚未生成图表。",
        example="print(p.plot.equity())",
        requirements="当前返回 DEMO 文本；真实净值图仍需期间收益或估值路径。",
        status="DEMO",
    ),
    _Feature(
        path="report.html",
        title="HTML 报告",
        description="组合演示文本，在指定位置创建或覆盖 HTML 演示报告。",
        example='path = p.report.html("demo_report.html")\nprint(path)',
        requirements="需要可写的目标路径；报告仍是演示版，不包含真实绩效图表。",
        status="DEMO",
    ),
)

_CATEGORIES: dict[str, str] = {
    "list": "目录",
    "group_by_factor": "分组",
    "calculate": "计算 calculate",
    "plot": "绘图 plot",
    "report": "报告 report",
}


def _render_catalog(topic: str | None, *, is_grouped: bool = False) -> str:
    """展示当前对象的功能状态，不启动分组、绘图或文件写入。"""
    if topic is None:
        selected = _FEATURES
    else:
        query = topic.strip().casefold()
        if not query:
            raise ValueError("查询内容不能为空；使用 p.list() 查看总览。")
        exact = next((item for item in _FEATURES if item.path == query), None)
        if exact is not None:
            return _render_feature(exact, is_grouped=is_grouped)
        selected = tuple(
            item
            for item in _FEATURES
            if query in f"{item.path} {item.title} {item.description}".casefold()
        )
        if not selected:
            return f"未找到功能：{topic}。使用 p.list() 查看目录。"

    lines = [
        "Portalyze 功能目录",
        "示例中的 p 代表当前 Portfolio 对象；DEMO 表示该入口仍为演示。",
        "当前对象：" + ("已完成因子分组。" if is_grouped else "尚未进行因子分组。"),
        "展示频率约定：最小 1d。",
    ]
    previous = ""
    for item in selected:
        category = item.path.split(".", 1)[0]
        if category != previous:
            lines.append(f"\n{_CATEGORIES[category]}")
            previous = category
        status = _feature_status(item, is_grouped=is_grouped)
        lines.append(f"  {item.title} [{status}]  {item.example.splitlines()[0]}")
    lines.append('\n查看用法：p.list("group_by_factor")')
    return "\n".join(lines)


def _render_feature(feature: _Feature, *, is_grouped: bool) -> str:
    """具体功能页保留中文说明、数据要求和可复制的示例。"""
    return "\n".join(
        [
            f"{feature.title} [{_feature_status(feature, is_grouped=is_grouped)}]",
            f"功能路径：{feature.path}",
            f"作用：{feature.description}",
            f"数据要求：{feature.requirements}",
            "调用示例（p 代表当前对象）：",
            feature.example,
        ]
    )


def _feature_status(feature: _Feature, *, is_grouped: bool) -> str:
    """区分真实分组功能、需要先分组的入口与尚未实现的绩效功能。"""
    if feature.path == "calculate.summary":
        return "可用" if is_grouped else "DEMO：账户信息"
    if feature.requires_grouping and not is_grouped:
        return "需先分组"
    return feature.status
