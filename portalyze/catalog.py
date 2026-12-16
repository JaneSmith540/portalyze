"""逐层展示功能：总览、模块目录，再到具体方法的参数和示例。"""

from dataclasses import dataclass

from ._errors.catalog import _catalog_not_found_message, _require_catalog_query


@dataclass(frozen=True)
class _Feature:
    """一项功能的中文说明与最短调用示例。"""

    path: str
    title: str
    description: str
    example: str
    demo: bool = False
    data_hint: str = (
        "数据：CSV、Parquet 或 PyArrow 宇宙表和 initial_cash；最小展示频率为 1d。"
    )


_VIEW_DATA_HINT = "支持 CSV、Parquet 和 PyArrow Table。使用文件路径时会读取整个文件。"

_FEATURES: tuple[_Feature, ...] = (
    _Feature(
        "view.head",
        "预览原始宇宙表前几行",
        "按输入顺序返回前 n 行的 Pandas DataFrame，保留所有列和缺失值。"
        "n 为非负整数，默认 5，传入 0 时只保留列。",
        "p.view.head()\np.view.head(10)",
        data_hint=_VIEW_DATA_HINT,
    ),
    _Feature(
        "view.all",
        "查看完整原始宇宙表",
        "按输入顺序返回全部记录的 Pandas DataFrame，保留所有列和缺失值。",
        "df = p.view.all()",
        data_hint=_VIEW_DATA_HINT,
    ),
    _Feature(
        "calculate.summary",
        "指标汇总",
        "一次查看收益、年化收益、波动率、夏普、最大回撤和卡玛。",
        "p.calculate.summary()\n"
        'p.calculate.summary(start_time="2026-12-02", end_time="2026-12-04")',
    ),
    _Feature(
        "calculate.returns",
        "收益率",
        "默认累计收益；annualized=True 为复合年化收益。结果用小数表示。",
        "p.calculate.returns()\np.calculate.returns(annualized=True)\n"
        'p.calculate.returns(start_time="2026-12-02", end_time="2026-12-04")',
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
        "p.calculate.sharpe()\np.calculate.sharpe(risk_free_rate=0.02)\n"
        'p.calculate.sharpe(end_time="2026-12-04")',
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
        "相对于区间内账户峰值的最大跌幅，区间起点也计入峰值。结果为负数或零。",
        "p.calculate.max_drawdown()",
    ),
    _Feature(
        "calculate.equity",
        "每日账户明细",
        "查看每日现金、持仓市值、总资产和收益率，不需要自己整理 pandas。",
        "p.calculate.equity()",
    ),
    _Feature(
        "calculate.feature",
        "自定义特征",
        "用户函数接收单个标的按时间排序的数据表。传入 '*' 时逐个计算全部标的。",
        'p.calculate.feature("*", lambda rows: rows["price"].rolling(2).mean())',
        data_hint="提供 timestamp、asset 和自定义函数需要的列即可。",
    ),
    _Feature(
        "research.group_by_factor",
        "按因子分组并计算档内权重",
        "指定 factor、groups、frequency，按当期股票池的有效评分从低到高分档。"
        "Nd 每 N 个观测日，Nm 从首月起每 N 个自然月，signal 按实际评分日。"
        '默认等权，指定 weight_by="market_cap" 可按分组日市值加权。'
        "用 groups.members 取明细和权重 weight，groups.schedule 查分组日历。",
        'groups = p.research.group_by_factor("score", groups=5, frequency="1m")\n'
        'print(groups.performance(price="adj_close"))',
        data_hint="分组只需 timestamp、asset 和评分列。示例用复权价格计算各档收益。",
    ),
    _Feature(
        "plot.equity",
        "净值图",
        "返回日级展示的占位说明，尚未生成图表。",
        "p.plot.equity()",
        demo=True,
    ),
    _Feature(
        "plot.report",
        "HTML 报告",
        "在指定位置创建或覆盖带 DEMO 标识的演示报告。",
        'p.plot.report("demo_report.html")',
        demo=True,
    ),
)

_CATEGORIES: dict[str, str] = {
    "view": "预览原始宇宙表",
    "calculate": "账户计算：收益、波动率、夏普、卡玛及账户明细",
    "research": "因子研究（分档、持有期收益和净值）",
    "plot": "绘图与报告 [DEMO]",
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
    query = _require_catalog_query(scope if topic is None else topic.strip().casefold())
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
        return "\n".join(
            [
                f"{exact.title}{status}：{exact.path}",
                exact.description,
                exact.data_hint,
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
        return _catalog_not_found_message(topic)
    return "\n".join(
        ["可用功能（p 代表当前 Portfolio 对象）："]
        + [
            f"{item.title}{' [DEMO]' if item.demo else ''}  {item.example.splitlines()[0]}"
            for item in selected
        ]
        + [f'查看参数可用 p.list("{selected[0].path}")。']
    )
