"""从同一份功能清单生成总览、模块目录和用法示例。"""

from collections.abc import Sequence
from dataclasses import dataclass
from textwrap import indent

from ._errors.catalog import _catalog_not_found_message, _require_catalog_query


@dataclass(frozen=True)
class _Feature:
    """一项公开方法的调用方式、参数和示例。"""

    path: str
    title: str
    description: str
    example: str
    parameters: tuple[tuple[str, str], ...] = ()
    data_hint: str = "需要账户快照和初始现金 initial_cash。"
    demo: bool = False
    arguments: str = ""
    result: tuple[tuple[str, str], ...] = ()

    @property
    def module(self) -> str:
        return self.path.split(".")[0]

    @property
    def name(self) -> str:
        return self.path.split(".")[1]

    def matches(self, query: str) -> bool:
        """允许按功能、参数或返回值查找，结果始终指向实际调用入口。"""
        fields = [self.path, self.title, self.description, _MODULES[self.module]]
        for key, label in self.parameters + self.result:
            fields.extend((key, label))
        return any(query in text.casefold() for text in fields)


_VIEW_DATA_HINT = "支持 CSV、Parquet 和 PyArrow Table。使用路径时会读取整个文件。"
_ANNUALIZATION = ("annualization", "每年观测日数，默认 252")
_RISK_FREE = ("risk_free_rate", "年化无风险利率，默认 0")
_DATES = (
    ("start_time", "起始日，含当天，默认从首日开始"),
    ("end_time", "截止日，含当天，默认到最后一天"),
)
_FACTOR_EXAMPLE = (
    'groups = p.research.group_by_factor("score", groups=5, frequency="1m")\n'
    'result = groups.performance(price="adj_close")'
)

_FEATURES: tuple[_Feature, ...] = (
    _Feature(
        "view.head",
        "预览前几行",
        "按原始顺序返回前 n 行的 Pandas DataFrame，保留所有列和缺失值。",
        "p.view.head()\np.view.head(10)",
        (("n", "非负整数，默认 5，传入 0 时只保留列"),),
        data_hint=_VIEW_DATA_HINT,
    ),
    _Feature(
        "view.all",
        "查看完整宇宙表",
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
        (_ANNUALIZATION, _RISK_FREE, *_DATES),
    ),
    _Feature(
        "calculate.returns",
        "收益率",
        "计算账户收益率，结果用小数表示。",
        "p.calculate.returns()\np.calculate.returns(annualized=True)\n"
        'p.calculate.returns(start_time="2026-12-02", end_time="2026-12-04")',
        (
            ("annualized", "默认 False 计算累计收益，True 计算复合年化收益"),
            _ANNUALIZATION,
            *_DATES,
        ),
    ),
    _Feature(
        "calculate.volatility",
        "年化波动率",
        "日收益的样本标准差乘年化系数平方根，少于两日返回 None。",
        "p.calculate.volatility()\np.calculate.volatility(annualization=365)",
        (_ANNUALIZATION, *_DATES),
    ),
    _Feature(
        "calculate.sharpe",
        "夏普比率",
        "按每日超额收益计算年化夏普比率，无法定义时返回 None。",
        "p.calculate.sharpe()\np.calculate.sharpe(risk_free_rate=0.02)\n"
        'p.calculate.sharpe(end_time="2026-12-04")',
        (_RISK_FREE, _ANNUALIZATION, *_DATES),
    ),
    _Feature(
        "calculate.calmar",
        "卡玛比率",
        "复合年化收益除以最大回撤绝对值，没有回撤时返回 None。",
        "p.calculate.calmar()",
        (_ANNUALIZATION, *_DATES),
    ),
    _Feature(
        "calculate.max_drawdown",
        "最大回撤",
        "计算区间内最大跌幅，区间起点也计入峰值。结果为负数或零。",
        "p.calculate.max_drawdown()",
        _DATES,
    ),
    _Feature(
        "calculate.equity",
        "每日账户明细",
        "返回含每日现金、持仓市值、总资产和收益率的 PyArrow 表。",
        "p.calculate.equity()",
    ),
    _Feature(
        "calculate.feature",
        "自定义特征",
        "按标的分别计算特征，函数接收按时间排序的 DataFrame。",
        'p.calculate.feature("*", lambda rows: rows["price"].rolling(2).mean())',
        (
            ("asset", '标的代码，传入 "*" 时逐个计算全部标的'),
            ("transform", "返回同索引 Pandas Series 的函数"),
        ),
        data_hint="需要 timestamp、asset 和函数用到的列。",
        arguments="asset, transform",
    ),
    _Feature(
        "research.group_by_factor",
        "按因子分组",
        "按有效评分从低到高分档，默认档内等权。D1 评分最低。",
        _FACTOR_EXAMPLE + "\nprint(result)",
        (
            ("factor", "数值因子列名"),
            ("groups", "分组档数，必须为正整数"),
            ("frequency", "Nd 每 N 个观测日，Nm 每 N 个自然月末，signal 按评分日"),
            ("weight_by", '加权列，如 weight_by="market_cap"，入选当日须为有限正数'),
        ),
        data_hint="分组需要 timestamp、asset 和评分列。收益示例另用复权价。"
        "算出 result 后可用 p.plot.group_nav(result) 画图。",
        arguments="...",
        result=(
            ("groups.members", "分组明细和初始权重 weight"),
            ("groups.schedule", "分组日历和评分覆盖情况"),
            ("groups.performance(...)", "计算各档收益、净值和高低档收益差"),
        ),
    ),
    _Feature(
        "plot.group_nav",
        "因子分层 · 分组净值图",
        "生成离线可视化页面，默认写入 group_nav.html 并返回路径。"
        "用浏览器打开后勾选要比较的组。",
        _FACTOR_EXAMPLE + "\np.plot.group_nav(result)",
        (
            ("result", "groups.performance(...) 算出的各组收益和净值"),
            ("path", "保存路径，默认写入 group_nav.html，已有同名文件会覆盖"),
        ),
        data_hint="示例按 score 分组，用复权价 adj_close 算净值，无需初始现金。",
        arguments="result",
    ),
    _Feature(
        "plot.trend",
        "单个标的价格与账户总资产走势",
        "单个资产默认画 price，写入 asset.html。"
        '传入 asset="account" 画日末总资产，需账户快照和 initial_cash，写入 account.html。',
        'p.plot.trend(asset="STOCK_A")\np.plot.trend(asset="account")',
        (
            ("asset", '单个标的代码，或小写保留字 "account" 表示账户'),
            ("column", '仅单标的可指定数值列，如 column="adj_close"。缺失处断开'),
            ("path", "HTML 保存路径，已有同名文件会覆盖，返回文件路径"),
        ),
        data_hint="单标的只需 timestamp、asset 和所选列。"
        "账户总资产为日末现金加持仓市值，与 p.equity() 的 equity 列一致。",
        arguments="asset",
    ),
    _Feature(
        "plot.feature",
        "自定义特征曲线",
        "将 p.feature() 已算出的数值绘成曲线，缺失处断开。"
        "默认写入 feature.html 并返回路径。",
        'result = p.feature("STOCK_A", lambda df: df["price"].rolling(2).mean()).rename("MA2")\n'
        "p.plot.feature(result)",
        (
            (
                "result",
                '单标的数值 Series，或 p.feature("*", ...) 返回的多标的数值 Series',
            ),
            ("path", "HTML 保存路径，已有同名文件会覆盖"),
        ),
        data_hint="示例用 STOCK_A 的 price 计算两期均价。绘图直接使用结果，无需初始现金。",
        arguments="result",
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
        "在指定位置创建或覆盖演示报告，返回文件路径。",
        'p.plot.report("demo_report.html")',
        (("path", "HTML 文件保存路径"),),
        demo=True,
        arguments="path",
    ),
)

_MODULES = {
    "view": "数据预览",
    "calculate": "账户计算",
    "research": "因子研究",
    "plot": "绘图报告",
}


def _header(title: str) -> str:
    return f"Portalyze  /  {title}\n" + "─" * 60


def _overview() -> str:
    """模块和方法均从实际登记项生成，模块标题只负责显示。"""
    modules: dict[str, list[_Feature]] = {}
    for item in _FEATURES:
        modules.setdefault(item.module, []).append(item)

    lines = [_header("功能总览")]
    for module, items in modules.items():
        lines.append(f'  {_MODULES[module]}    p.list("{module}")')
        names = [item.name + (" [DEMO]" if item.demo else "") for item in items]
        for start in range(0, len(names), 4):
            lines.append("    " + " · ".join(names[start : start + 4]))
        for item in items:
            if item.result:
                lines.append("    → " + " · ".join(name for name, _ in item.result))
        lines.append("")
    lines.append('  搜索  p.list("回撤")    详情  p.list("calculate.sharpe")')
    return "\n".join(lines)


def _columns(rows: Sequence[tuple[str, str]], padding: int = 2) -> str:
    """左列只放英文调用或参数名，避免中文字符宽度影响对齐。"""
    width = max(len(key) for key, _ in rows)
    return "\n".join(f"{' ' * padding}{key:<{width}}    {value}" for key, value in rows)


def _details(item: _Feature) -> str:
    status = "  [DEMO]" if item.demo else ""
    lines = [
        _header(f"{_MODULES[item.module]}  /  {item.title}{status}"),
        indent(item.description, "  "),
        indent(item.data_hint, "  "),
    ]
    if item.parameters:
        lines.extend(["", "  参数", _columns(item.parameters, 4)])
    if item.result:
        lines.extend(["", "  分组结果", _columns(item.result, 4)])
    lines.extend(["", "  示例", indent(item.example, "    ")])
    return "\n".join(lines)


def _listing(items: tuple[_Feature, ...], query: str) -> str:
    title = _MODULES.get(query, f"搜索「{query}」")
    rows = []
    for item in items:
        status = "  [DEMO]" if item.demo else ""
        rows.append((f"p.{item.path}({item.arguments})", item.title + status))
        rows.extend(("  " + key, label) for key, label in item.result)
    return "\n".join(
        [_header(title), _columns(rows), "", f'  详情  p.list("{items[0].path}")']
    )


def _render_catalog(topic: str | None, *, scope: str | None = None) -> str:
    """查询目录只读功能清单，不访问宇宙表。"""
    if topic is None and scope is None:
        return _overview()
    query = _require_catalog_query(scope if topic is None else topic.strip().casefold())
    available = tuple(
        item for item in _FEATURES if scope is None or item.module == scope
    )
    if query in _MODULES:
        selected = tuple(item for item in available if item.module == query)
    else:
        for item in available:
            if query == item.path or (scope and query == item.name):
                return _details(item)
        matches = [item for item in available if item.matches(query)]
        # 优先显示标题命中项，例如“回撤”先推荐最大回撤，再列出相关指标。
        matches.sort(key=lambda item: query not in item.title.casefold())
        selected = tuple(matches)
    if not selected:
        return _catalog_not_found_message(topic)
    return _listing(selected, query)
