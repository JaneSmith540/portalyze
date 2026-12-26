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


_VIEW_DATA_HINT = "支持 CSV、Parquet 和 PyArrow Table。"
_ANNUALIZATION = ("annualization", "每年观测日数，默认 252")
_RISK_FREE = ("risk_free_rate", "年化无风险利率，默认 0")
_DATES = (
    ("start_time", "起始日，含当天，默认从首日开始"),
    ("end_time", "截止日，含当天，默认到最后一天"),
)
_REGRESSION_PATHS = {"research.factor_regression", "research.rolling_factor_regression"}
_FIT_HINT = '先用 fit = p.research.factor_regression("STOCK_A", "MARKET") 拟合。'
_FIT_FIELDS = (
    _Feature(
        "fit.alpha",
        "截距",
        "各因子收益都为零时，模型估计的标的收益，单位与输入收益相同。",
        "fit.alpha",
        data_hint=_FIT_HINT,
    ),
    _Feature(
        "fit.beta",
        "因子系数",
        "factor 传字符串时返回数值。传列表时按输入顺序返回以因子代码为键的字典，只有一个因子也一样。",
        "fit.beta",
        data_hint=_FIT_HINT,
    ),
    _Feature(
        "fit.nobs",
        "有效样本数",
        "标的和所有因子都有有效收益的共同时间点数量。",
        "fit.nobs",
        data_hint=_FIT_HINT,
    ),
    _Feature(
        "fit.r_squared",
        "决定系数 R²",
        "模型解释的标的收益变动比例。标的收益恒定时返回 None。",
        "fit.r_squared",
        data_hint=_FIT_HINT,
    ),
    _Feature(
        "fit.adj_r_squared",
        "调整后的决定系数 R²",
        "按样本量和因子数调整 R²。标的收益恒定或残差自由度为零时返回 None。",
        "fit.adj_r_squared",
        data_hint=_FIT_HINT,
    ),
    _Feature(
        "fit.summary",
        "参数汇总与显著性检验",
        "返回 Pandas DataFrame，按 alpha、beta[MARKET] 等逐行列出系数 coef、"
        "经典同方差 OLS 标准误 std_err、t 统计量 t_stat 和检验系数为零的双侧 p_value。"
        "完全拟合或无残差自由度时，后三列留空。",
        "fit.summary()",
        data_hint=_FIT_HINT,
    ),
    _Feature(
        "fit.risk_decomposition",
        "风险分解",
        "返回 Pandas DataFrame，将标的收益的总方差 total 分为所选因子共同解释的系统性风险 systematic "
        "和模型未解释的特质风险 idiosyncratic。方差 variance 使用拟合时的同一批有效样本，分母为 n−1，不年化。"
        "share 用小数表示占比，总方差为零时整列为 NaN。",
        "fit.risk_decomposition()",
        data_hint=_FIT_HINT,
    ),
)

_FEATURES: tuple[_Feature, ...] = (
    _Feature(
        "view.head",
        "预览前几行",
        "按原始顺序返回前 n 行的 Pandas DataFrame，保留所有列和缺失值。",
        "p.view.head()\np.view.head(10)",
        (("n", "非负整数，默认 5，传入 0 时只保留列"),),
        data_hint=_VIEW_DATA_HINT + "使用路径时按批读取，取够前 n 行即停止。",
    ),
    _Feature(
        "view.all",
        "查看完整宇宙表",
        "按输入顺序返回全部记录的 Pandas DataFrame，保留所有列和缺失值。",
        "df = p.view.all()",
        data_hint=_VIEW_DATA_HINT + "使用路径时会读取整个文件。",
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
        data_hint="需要 timestamp、asset 和函数用到的列。自定义函数可以访问任意列，因此会读取整表。",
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
        data_hint="分组只加载 timestamp、asset、评分列和指定的加权列。调用 groups.performance() 时再补读价格或收益列。",
        arguments="...",
        result=(
            ("groups.members", "分组明细和初始权重 weight"),
            ("groups.schedule", "分组日历和评分覆盖情况"),
            ("groups.performance(...)", "各档收益、净值和高低档收益差"),
        ),
    ),
    _Feature(
        "research.factor_regression",
        "单因子回归与多因子回归 · 单因子散点图",
        '用带截距的普通最小二乘法拟合标的收益。直接使用 returns 指定的列（默认 "return"），不自动扣除无风险收益。',
        "import portalyze as pl\n\n"
        'p = pl.Portfolio("docs/examples/regression.csv")\n'
        'fit = p.research.factor_regression(asset="STOCK_A", factor="MARKET")\n'
        "print(fit.beta, fit.r_squared, fit.adj_r_squared)\n"
        "print(fit.summary())\n"
        "print(fit.risk_decomposition())\n"
        "p.plot(fit)  # 单因子散点图与拟合线\n\n"
        'fit = p.research.factor_regression(asset="STOCK_A", factor=["MARKET", "SMB", "HML"])\n'
        'print(fit.alpha, fit.beta["MARKET"], fit.nobs)',
        (
            ("asset", "要解释收益的标的代码"),
            ("factor", "因子的标的代码或代码列表，分别返回数值或字典形式的 beta"),
            ("returns", '收益列名，默认 "return"'),
        ),
        data_hint="标的和因子各用一个 asset 代码。只用各方收益都有效的共同 timestamp，无需持仓或初始现金。",
        arguments="asset, factor",
        result=tuple((field.example, field.title) for field in _FIT_FIELDS),
    ),
    _Feature(
        "research.rolling_factor_regression",
        "滚动回归（单因子与多因子）",
        "每个窗口用带截距的普通最小二乘法拟合标的收益，返回以时间为索引的 Pandas DataFrame。"
        "列为 alpha、beta 和 nobs，传入因子列表时分别列出 beta[MARKET]、beta[SMB] 等。"
        "有效样本不足或因子共线时系数为 NaN，保留有效样本数 nobs。",
        "import portalyze as pl\n\n"
        'p = pl.Portfolio("docs/examples/regression.csv")\n'
        "rolling = p.research.rolling_factor_regression(\n"
        '    asset="STOCK_A", factor="MARKET", window="3d", min_periods=3\n'
        ")\n"
        'p.plot(rolling["beta"])',
        (
            ("asset", "要解释收益的标的代码"),
            ("factor", "因子的标的代码或代码列表"),
            (
                "window",
                '含当前日或月，如 "3d" 取最近 3 个观测日，"36m" 取最近 36 个自然月',
            ),
            (
                "frequency",
                '默认 "1d"。从首个观测日或月起，每 N 个观测日或自然月输出一次',
            ),
            ("min_periods", "窗口内最少有效观测数，默认为因子数加 1"),
            ("returns", '收益列名，默认 "return"'),
        ),
        data_hint="按原始 timestamp 对齐标的和所有因子的收益。每期取所选标的或因子在该日或月的最后时点。"
        '每月用最近 36 个月的数据估计一次，可用 window="36m", frequency="1m"。',
        arguments="asset, factor, window=...",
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
_GROUP_CHART = (
    'groups = p.research.group_by_factor("score", groups=5, frequency="1m")\n'
    'result = groups.performance(price="adj_close")  # 用复权价计算各档收益和净值\n'
    "fig = p.plot(result)"
)
_FIGURE_HINT = "先用 fig = p.plot(...) 得到图表。"
_PATHS = {
    item.path: item
    for item in (
        *_FIT_FIELDS,
        _Feature(
            "pl.Portfolio",
            "创建分析对象 · 字段映射与懒加载",
            "传入 CSV、Parquet 路径或 PyArrow 表。创建和查询目录时不读文件，分析时按需读取数据。"
            "\n用标准字段名指定原表列名，其他列保留原名。",
            'p = pl.Portfolio("factors.csv")\n'
            'p = pl.Portfolio("行情.csv", timestamp="月份", asset="代码", price="收盘价")',
            (
                ("universe", "宇宙表或文件路径"),
                ("initial_cash", "账户绩效需要有限正数，预览和因子研究可省略"),
                ("timezone", "分析时区，默认 Asia/Shanghai"),
                ("timestamp, asset", "时间列和标的代码列的原名"),
                ("quantity, price", "持仓数量列和价格列的原名"),
                ("buy_amount, sell_amount, fees", "买入金额、卖出金额和费用列的原名"),
            ),
            data_hint=(
                '即使原表已有 timestamp，timestamp="月份" 也只用「月份」。分析时找不到「月份」会报错。\n'
                "p.head(n) 分批预览前 n 行，p.all() 读取整表，两者都保留原始列名。p.feature() 也读取整表。\n"
                "画单个标的、做回归或计算账户指标时只加载所需列。CSV 仍需扫描文本，Parquet 可跳过无关列。"
            ),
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
            "p.plot",
            "绘图 · 标的价格、账户总资产、特征、因子分层净值、单因子散点图与字体设置",
            "用 asset 指定对象，或直接传入计算结果。返回 Figure，"
            "可查看 fig.path、用 fig.show() 预览或 fig.save(path) 另存。\n"
            "在图表的「样式」中可分别选择中文字体和英文字体，中文默认「自动」。\n"
            "p.plot(fit) 用同一批有效观测画散点和拟合线，横轴为因子收益，纵轴为标的收益。"
            '散点图只支持单因子结果，factor="MARKET" 和 factor=["MARKET"] 都可以。',
            "import portalyze as pl\n\n"
            'p = pl.Portfolio("docs/exampla.csv", initial_cash=100_000)\n'
            'p.plot(asset="STOCK_A")\n'
            'p.plot(asset="account")\n'
            'ma = p.feature("STOCK_A", lambda df: df["price"].rolling(2).mean())\n'
            "p.plot(ma)  # 也可以传入单列数据表，如 p.plot(ma.to_frame())\n\n"
            'p = pl.Portfolio("docs/examples/factors.csv")\n' + _GROUP_CHART + "\n\n"
            'p = pl.Portfolio("docs/examples/regression.csv")\n'
            'fit = p.research.factor_regression("STOCK_A", "MARKET")\n'
            "fig = p.plot(fit)",
            (
                (
                    "data",
                    "特征 Series、时间索引的单列 DataFrame、分组业绩 result 或单因子结果 fit",
                ),
                ("asset", '标的代码或 "account"，与 data 二选一'),
                ("column", "单标的默认画 price，可改用其他数值列，如 adj_close"),
                ("path", "默认用临时 HTML 预览。指定路径时只保存，覆盖同名文件"),
            ),
            data_hint="直接传入已有结果时不重读宇宙表。账户图需要账户快照和 initial_cash，画日末现金加持仓市值。"
            "以下示例在仓库根目录运行。",
        ),
        _Feature(
            "fig.path",
            "查看图表路径",
            "图表 HTML 的绝对路径，类型为 Path。",
            "fig.path",
            data_hint=_FIGURE_HINT,
        ),
        _Feature(
            "fig.show",
            "预览图表",
            "用默认浏览器打开图表，返回是否成功启动。若返回 False，可自行打开 fig.path。",
            "fig.show()",
            data_hint=_FIGURE_HINT,
        ),
        _Feature(
            "fig.save",
            "另存原始图表",
            "将最初生成的图表另存为 HTML，返回绝对路径。浏览器中的修改请在画布里另存。",
            'fig.save("chart.html")',
            (("path", "HTML 保存路径，覆盖同名文件"),),
            data_hint=_FIGURE_HINT,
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
            "按分组成员和权重计算各档收益与净值，返回 FactorPerformance。用 p.plot(result) 画各档净值。"
            "使用文件时会补读价格或收益列，修改文件后需重新分组。",
            _GROUP_CHART,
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
        '  输入  pl.list("pl.Portfolio")    字段映射 · 懒加载',
        "  属性  p.universe · p.initial_cash",
        "  目录  pl.list() · p.list() · 各模块的 list()",
        "",
    ]
    for module, items in modules.items():
        lines.append(f'  {_MODULES[module]}    p.list("{module}")')
        if module == "plot":
            lines.append("    p.plot(asset=...) · p.plot(data)")
            lines.append("    → fig.path · fig.show() · fig.save(path)")
        names = [item.name + (" [DEMO]" if item.demo else "") for item in items]
        for start in range(0, len(names), 4):
            lines.append("    " + " · ".join(names[start : start + 4]))
        for item in items:
            for start in range(0, len(item.result), 3):
                results = item.result[start : start + 3]
                lines.append("    → " + " · ".join(name for name, _ in results))
            if item.path == "research.group_by_factor":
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
    if item.path == "research.group_by_factor":
        lines.extend(["", "  分组结果", _columns(item.result, 4)])
        lines.append('  下一步  p.list("groups.performance")')
    elif item.result:
        lines.extend(["", "  回归结果", _columns(item.result, 4)])
    lines.extend(["", "  示例", indent(item.example, "    ")])
    return "\n".join(lines)


def _listing(items: tuple[_Feature, ...], query: str) -> str:
    title = _MODULES.get(query, f"搜索「{query}」")
    rows = []
    if query == "plot":
        rows.extend(
            [
                ('p.plot(asset="account")', "账户总资产，需账户快照和初始现金"),
                ('p.plot(asset="STOCK_A")', "标的价格，默认 price"),
                ("p.plot(data)", "特征序列或时间索引的单列 DataFrame"),
                ("fig = p.plot(result)", "用 groups.performance() 的结果画各档净值"),
                ("fig = p.plot(fit)", "用单因子结果画散点图和拟合线"),
            ]
        )
        rows.extend(
            (obj.example, obj.title) for obj in _PATHS.values() if obj.module == "fig"
        )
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
        if query == "research" and item.path == "research.group_by_factor":
            rows.extend(
                ("  " + key, obj.title)
                for key, obj in _PATHS.items()
                if obj.module == "result"
            )
    detail = "p.plot" if query == "plot" else items[0].path
    return "\n".join(
        [_header(title), _columns(rows), "", f'  详情  p.list("{detail}")']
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
    # 研究结果的属性只在全局和因子研究目录下可见。
    owners = {scope, "groups", "result", "fit"} if scope == "research" else {scope}
    if scope == "plot":
        owners.add("fig")
    available = tuple(
        item
        for item in (*_FEATURES, *_PATHS.values())
        if scope is None
        or item.module in owners
        or (scope == "plot" and item.path == "p.plot")
    )
    if module in _MODULES:
        selected = tuple(item for item in available if item.module == module)
        if not selected:
            return _catalog_not_found_message(topic)
        if query == "p.plot":
            return _details(_PATHS[query])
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
            # 全局搜索同名入口时同时列出账户和研究结果，例如 summary。
            if not scope and any(obj.shortcut == f"p.{query}" for obj in available):
                break
            return _details(item)

    matches = [item for item in available if query and item.matches(query)]
    if not matches:
        return _catalog_not_found_message(topic)
    if len(matches) == 1 and matches[0].path in {"pl.Portfolio", "p.plot"}:
        return _details(matches[0])
    if all(item.path in _REGRESSION_PATHS for item in matches):
        exact = [item for item in matches if item.name == query]
        return "\n\n".join(_details(item) for item in exact or matches)
    # 优先显示标题命中项，例如“回撤”先推荐最大回撤，再列出相关指标。
    matches.sort(key=lambda item: query not in item.title.casefold())
    return _listing(tuple(matches), query)
