"""逐层展示功能：总览、模块目录，再到具体方法的参数和示例。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class _Feature:
    """一项功能的中文说明与最短调用示例。"""

    path: str
    title: str
    description: str
    example: str
    demo: bool = False


_FEATURES: tuple[_Feature, ...] = (
    _Feature(
        "calculate.summary",
        "指标汇总",
        "一次查看收益、年化收益、波动率、夏普、最大回撤和卡玛。",
        "p.calculate.summary()",
    ),
    _Feature(
        "calculate.returns",
        "收益率",
        "默认累计收益；annualized=True 为复合年化收益。结果用小数表示。",
        "p.calculate.returns()\np.calculate.returns(annualized=True)",
    ),
    _Feature(
        "calculate.volatility",
        "年化波动率",
        "日收益的样本标准差乘年化系数平方根；少于两日返回 None。",
        "p.calculate.volatility()\np.calculate.volatility(annualization=365)",
    ),
    _Feature(
        "calculate.sharpe",
        "夏普比率",
        "risk_free_rate 为年化有效利率，默认 0；annualization 默认 252。",
        "p.calculate.sharpe()\np.calculate.sharpe(risk_free_rate=0.02)",
    ),
    _Feature(
        "calculate.calmar",
        "卡玛比率",
        "复合年化收益除以最大回撤绝对值；没有回撤时返回 None。",
        "p.calculate.calmar()",
    ),
    _Feature(
        "calculate.max_drawdown",
        "最大回撤",
        "相对于此前账户峰值的最大跌幅，包含初始资金基线；结果为负数或零。",
        "p.calculate.max_drawdown()",
    ),
    _Feature(
        "calculate.equity",
        "每日账户明细",
        "查看每日现金、持仓市值、总资产和收益率，不需要自己整理 pandas。",
        "p.calculate.equity()",
    ),
    _Feature(
        "plot.series",
        "绘图数据序列",
        "按标的和字段返回 Pandas Series；可以用 Pandas 处理后直接调用 Series.plot()。",
        'p.plot.series("STOCK_A", "price")',
    ),
    _Feature(
        "plot.equity",
        "净值图",
        "绘图入口演示；实际绘图可用 plot.series() 返回的数据。",
        "p.plot.equity()",
        demo=True,
    ),
    _Feature(
        "report.html",
        "HTML 报告",
        "在指定位置创建或覆盖带 DEMO 标识的演示报告。",
        'p.report.html("demo_report.html")',
        demo=True,
    ),
)

_CATEGORIES: dict[str, str] = {
    "calculate": "账户计算：收益、波动率、夏普、卡玛及账户明细",
    "plot": "绘图数据与演示入口",
    "report": "报告 [DEMO]",
}


def _render_catalog(topic: str | None, *, scope: str | None = None) -> str:
    """查目录不读取数据、不启动计算；模块目录只显示自身范围。"""
    if topic is None and scope is None:
        return "\n".join(
            ["Portalyze 功能总览"]
            + [
                f'{name}  {label}  → p.list("{name}")'
                for name, label in _CATEGORIES.items()
            ]
            + ['查看具体用法：p.list("calculate.sharpe")，也可按中文关键词查找。']
        )
    query = scope if topic is None else topic.strip().casefold()
    if not query:
        raise ValueError("查询内容不能为空；使用 list() 查看目录。")
    available = tuple(
        item for item in _FEATURES if scope is None or item.path.startswith(f"{scope}.")
    )
    if scope is not None and topic is not None and not query.startswith(f"{scope}."):
        exact_query = f"{scope}.{query}"
    else:
        exact_query = query
    exact = next((item for item in available if item.path == exact_query), None)
    if exact is not None:
        status = " [DEMO]" if exact.demo else ""
        data_description = (
            "数据：Pandas Series，按 Portfolio 的时区归到当地日期；缺失值保留为 NaN。"
            if exact.path == "plot.series"
            else "数据：CSV、Parquet 或 PyArrow 宇宙表和 initial_cash；最小展示频率为 1d。"
        )
        return "\n".join(
            [
                f"{exact.title}{status}：{exact.path}",
                exact.description,
                data_description,
                "调用示例：",
                exact.example,
            ]
        )
    selected = tuple(
        item
        for item in available
        if query in f"{item.path} {item.title} {item.description}".casefold()
    )
    if not selected:
        return f"未找到功能：{topic}。使用 list() 查看目录。"
    return "\n".join(
        ["可用功能（p 代表当前 Portfolio 对象）："]
        + [
            f"{item.title}{' [DEMO]' if item.demo else ''}  {item.example.splitlines()[0]}"
            for item in selected
        ]
        + ['查看参数：p.list("calculate.sharpe") 或 p.calculate.list("sharpe")。']
    )
