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

    @property
    def shortcut(self) -> str | None:
        """只有预览和账户计算方法绑定到了 Portfolio 本身。"""
        return f"p.{self.name}" if self.module in {"view", "calculate"} else None

    def matches(self, query: str) -> bool:
        """允许按功能、参数或返回值查找，结果始终指向实际调用入口。"""
        fields = [
            self.path,
            self.title,
            self.description,
            _MODULES.get(self.module, ""),
        ]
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
        'groups = p.research.group_by_factor("score", groups=5, frequency="1m")\n'
        'print(groups.performance(price="adj_close"))',
        (
            ("factor", "数值因子列名"),
            ("groups", "分组档数，必须为正整数"),
            ("frequency", "Nd 每 N 个观测日，Nm 每 N 个自然月末，signal 按评分日"),
            ("weight_by", '加权列，如 weight_by="market_cap"，入选当日须为有限正数'),
        ),
        data_hint="分组需要 timestamp、asset 和评分列。收益示例另用复权价。",
        arguments="...",
        result=(
            ("groups.members", "分组明细和初始权重 weight"),
            ("groups.schedule", "分组日历和评分覆盖情况"),
            ("groups.performance(...)", "各档收益、净值和高低档收益差"),
        ),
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

# 这些入口不属于四个模块。独立列出，避免把属性、返回对象误写成 p 的方法。
_GROUP_INPUT = (
    "原表需有 timestamp、asset 和评分列。先用 p.research.group_by_factor(...) 分组。"
)
_PATHS = {
    item.path: item
    for item in (
        _Feature(
            "pl.Portfolio",
            "创建分析对象",
            "传入 CSV、Parquet 路径或 PyArrow 表，得到 Portfolio 对象 p。",
            'p = pl.Portfolio("factors.csv")',
            (
                ("universe", "宇宙表或文件路径"),
                ("initial_cash", "账户绩效需要有限正数，预览和因子研究可省略"),
                ("timezone", "分析时区，默认 Asia/Shanghai"),
            ),
            data_hint="先 import portalyze as pl。创建后用 p.head() 预览或 p.list() 查功能。",
        ),
        _Feature(
            "pl.list",
            "查询功能目录",
            "无需创建 Portfolio 即可按模块、中文关键词或调用路径查用法。",
            'pl.list("p.sharpe")',
            data_hint="先 import portalyze as pl。直接调用 pl.list() 打印总览。",
        ),
        _Feature(
            "p.list",
            "查询功能目录",
            "传入模块名、中文关键词或调用路径，打印对应的功能目录或示例。",
            'p.list("回撤")',
            data_hint="p.list() 不读取数据。只查某个模块可用该模块的 list()。",
        ),
        _Feature(
            "p.universe",
            "查看宇宙表来源",
            "返回创建 Portfolio 时传入的路径或 PyArrow 表。",
            "p.universe",
            data_hint="查看原始数据用 p.head() 或 p.all()。",
        ),
        _Feature(
            "p.initial_cash",
            "查看初始现金",
            "返回创建 Portfolio 时指定的初始现金，未指定时为 None。",
            "p.initial_cash",
            data_hint="计算账户绩效前，在 pl.Portfolio(...) 中指定 initial_cash。",
        ),
        _Feature(
            "groups.members",
            "分组明细",
            "PyArrow 表，记录每个分组日的标的、评分、分组和初始权重 weight。",
            "groups.members",
            data_hint=_GROUP_INPUT + "\n用 groups.schedule 核对哪些日期完成了分组。",
        ),
        _Feature(
            "groups.schedule",
            "分组日历",
            "PyArrow 表，记录候选数、有效评分数和分组状态 status。",
            "groups.schedule",
            data_hint=_GROUP_INPUT + "\n用 groups.members 查看分组成功时的持仓和权重。",
        ),
        _Feature(
            "groups.performance",
            "计算分组收益和净值",
            "按各组成员和权重计算收益与净值，返回 FactorPerformance。",
            'result = groups.performance(price="adj_close")',
            (
                ("price", "正数复权价列"),
                ("daily_return", "相邻观测日的简单总收益率列，用小数表示"),
                ("forward_return", "分组日到下次分组日的收益率列，用小数表示"),
                ("delisted", "可选的布尔退市标记列，仅配合含退市结算的 daily_return"),
            ),
            data_hint=(
                _GROUP_INPUT + "\n原表中价格或收益来源三选一。"
                "用 result.daily 看日表，result.periods 看完整持有期。"
            ),
        ),
        _Feature(
            "result.daily",
            "每日收益和净值",
            "使用 price 或 daily_return 时返回 PyArrow 表，用 forward_return 时为 None。",
            "result.daily",
            data_hint="先用 groups.performance(...) 计算各组表现。完整持有期看 result.periods。",
        ),
        _Feature(
            "result.periods",
            "持有期收益和净值",
            "PyArrow 表，含各档持有期收益和期末净值。H-L 只有收益差，净值为空。",
            "result.periods",
            data_hint="先用 groups.performance(...) 计算各组表现。至少两个分组日才有记录。",
        ),
    )
}


def _header(title: str) -> str:
    return f"Portalyze  /  {title}\n" + "─" * 60


def _overview() -> str:
    """模块和方法均从实际登记项生成，模块标题只负责显示。"""
    modules: dict[str, list[_Feature]] = {}
    for item in _FEATURES:
        modules.setdefault(item.module, []).append(item)

    lines = [
        _header("功能总览"),
        '  创建  import portalyze as pl    →    p = pl.Portfolio("factors.csv")',
        "  属性  p.universe · p.initial_cash",
        "  目录  pl.list() · p.list() · 各模块的 list()",
        "",
    ]
    for module, items in modules.items():
        status = "  [DEMO]" if all(item.demo for item in items) else ""
        lines.append(f'  {_MODULES[module]}    p.list("{module}"){status}')
        names = [item.name for item in items]
        for start in range(0, len(names), 4):
            lines.append("    " + " · ".join(names[start : start + 4]))
        for item in items:
            if item.result:
                lines.append("    → " + " · ".join(name for name, _ in item.result))
                lines.append("    → result.daily · result.periods")
        lines.append("")
    lines.append('  搜索  pl.list("回撤")    详情  p.list("p.sharpe")')
    return "\n".join(lines)


def _columns(rows: Sequence[tuple[str, str]], padding: int = 2) -> str:
    """左列只放英文调用或参数名，避免中文字符宽度影响对齐。"""
    width = max(len(key) for key, _ in rows)
    return "\n".join(f"{' ' * padding}{key:<{width}}    {value}" for key, value in rows)


def _details(item: _Feature) -> str:
    status = "  [DEMO]" if item.demo else ""
    lines = [
        _header(f"{_MODULES.get(item.module, item.path)}  /  {item.title}{status}"),
        indent(item.description, "  "),
        indent(item.data_hint, "  "),
    ]
    if item.shortcut:
        lines.append(f"  快捷入口  {item.shortcut}({item.arguments})")
    if item.parameters:
        lines.extend(["", "  参数", _columns(item.parameters, 4)])
    if item.result:
        lines.extend(["", "  分组结果", _columns(item.result, 4)])
        lines.append('  下一步  p.list("groups.performance")')
    lines.extend(["", "  示例", indent(item.example, "    ")])
    return "\n".join(lines)


def _listing(items: tuple[_Feature, ...], query: str) -> str:
    title = _MODULES.get(query, f"搜索「{query}」")
    rows = []
    nested = {key.split("(")[0] for item in items for key, _ in item.result}
    for item in items:
        if item.path in nested:
            continue
        status = "  [DEMO]" if item.demo else ""
        call = item.path
        if item.module in _MODULES:
            call = f"p.{item.path}({item.arguments})"
        alias = f"  ·  {item.shortcut}({item.arguments})" if item.shortcut else ""
        rows.append((call, item.title + status + alias))
        rows.extend(("  " + key, label) for key, label in item.result)
    if query == "research":
        rows.extend(
            ("  " + key, obj.title)
            for key, obj in _PATHS.items()
            if obj.module == "result"
        )
    return "\n".join(
        [_header(title), _columns(rows), "", f'  详情  p.list("{items[0].path}")']
    )


def _render_catalog(topic: str | None, *, scope: str | None = None) -> str:
    """查询目录只读功能清单，不访问宇宙表。"""
    if topic is None and scope is None:
        return _overview()
    query = _require_catalog_query(scope if topic is None else topic.strip().casefold())
    query = query.removesuffix("()").removesuffix("(...)")
    if scope and query == "list":
        query = f"{scope}.list"
    path = query.removeprefix("p.")
    module = path.removesuffix(".list")
    # 分组和业绩对象的属性只在全局和因子研究目录下可见。
    owners = {scope, "groups", "result"} if scope == "research" else {scope}
    available = tuple(
        item
        for item in (*_FEATURES, *_PATHS.values())
        if scope is None or item.module in owners
    )
    if module in _MODULES:
        selected = tuple(item for item in available if item.module == module)
        if not selected:
            return _catalog_not_found_message(topic)
        if path == module:
            return _listing(selected, module)
        return "\n".join(
            [
                _header(f"p.{module}.list  /  {_MODULES[module]}"),
                f"  p.{module}.list() 打印本模块目录，也可传入方法名或关键词。",
                f'  示例  p.{module}.list("{selected[0].name}")',
            ]
        )

    for item in available:
        if query in {item.path.casefold(), item.shortcut}:
            return _details(item)
        if item.module in _MODULES and path == item.path:
            return _details(item)
        if (scope or item.module not in _MODULES) and query == item.name.casefold():
            return _details(item)

    matches = [item for item in available if query and item.matches(query)]
    if not matches:
        return _catalog_not_found_message(topic)
    # 优先显示标题命中项，例如“回撤”先推荐最大回撤，再列出相关指标。
    matches.sort(key=lambda item: query not in item.title.casefold())
    return _listing(tuple(matches), query)
