# Portalyze：基于宇宙表的回测绩效分析库

Portalyze 是一个面向量化研究的 Python 库项目，**仅以宇宙表作为分析输入**。目标是让使用者创建一个分析对象，就能查找功能、计算指标、绘图和生成汇报，减少每次回测后重复编写数据整理与画图代码的工作。

**当前已支持按因子等权分组，以及初始权重和资金份额计算。** 使用者提供宇宙表中的因子列名和组数，就能查看各组及各标的的分配结果。收益、回撤、连续净值尚未实现；绘图和 HTML 报告仍是标有 `DEMO` 的占位演示。

## 快速开始

需要 Python 3.10 或更高版本，以及 uv。在项目根目录执行：

```powershell
uv sync --locked --group dev
uv run --locked python docs/examples/equal_weight_grouping.py
```

[等权分组示例](docs/examples/equal_weight_grouping.py) 会读取真实的 [Parquet 小样例](test/factor_universe_example.parquet)。在自己的脚本中，主要只需要：

```python
from portalyze import Portfolio

p = Portfolio("test/factor_universe_example.parquet")
g = p.group_by_factor(factor="score", groups=10)

print(g.calculate.summary())  # 每个时点、每个组的标的数与资金份额
print(g.calculate.weights())  # 每个标的所属组、初始权重与资金份额
```

`g` 是独立的分组分析对象，保留同样的 `list()`、`calculate`、`plot`、`report` 入口。原对象 `p` 保留原来的输入，可以继续创建其他分组方案。

### 等权具体怎么算

不传 `initial_cash` 时，**总账户归一化为 1**。分成十组后，每组初始分配 `0.1`；假设每组有两个标的，每个标的的组内权重为 `0.5`，占总账户的权重及初始份额都是 `0.05`。

如果需要查看金额分配，可以传入账户初始现金：

```python
p = Portfolio("test/factor_universe_example.parquet", initial_cash=100_000)
g = p.group_by_factor(factor="score", groups=10)
print(g.calculate.summary())  # 每组初始分配 10000
```

分组规则如下：

- 在每个 `date` 分别按因子值从低到高排列，分成标的数尽量接近的若干组；第 1 组因子最低，最后一组最高。
- 因子值相同时，按标的代码稳定排序。不能整除时，多出的标的依次分给较低组；各组仍均分账户资金，再在组内等分。
- 当前只支持等权，`weighting` 默认为 `"equal"`。其他权重方式会明确报错。
- 同一时点的标的记录不能重复，因子须为有效有限数；每个时点的有效标的数至少等于组数。

这里的 `date` 是**分组或形成时点**。每个时点分别计算初始分配；这些结果不代表持有期间的权重、调仓记录或连续账户净值。

### 输入与返回结果

分组入口支持 Parquet 文件路径、PyArrow Table，以及提供 `to_arrow()` 的表。默认需要 `date`、`asset` 和指定的因子列；已有数据使用其他列名时，可以在调用中映射：

```python
g = p.group_by_factor(
    factor="probability",
    groups=10,
    date_col="formation_date",
    asset_col="permno",
)
```

`summary()` 和 `weights()` 返回 PyArrow Table，既能直接查看，也可以交给后续程序或保存为 Parquet。字段及手算依据见 [分组样例说明](test/README.md#因子分组样例)。

## 架构与入口

对外只公开 `Portfolio` 主类。创建一个对象后，通过 `list()`、`calculate`、`plot`、`report` 使用功能；内部辅助类由主类自动创建。

```text
portalyze/
├── __init__.py       # 对外导出 Portfolio
├── main.py           # 主类：保存输入并组装功能入口
├── catalog.py        # list() 使用的中文目录和调用示例
├── calculate.py      # 分组汇总、标的权重等计算入口
├── plot.py           # 绘图入口 demo，复用计算入口
├── report.py         # 报告入口 demo，组合计算和绘图内容
└── tools/
    ├── data.py       # 共用输入与数据工具
    ├── grouping.py   # 因子排序、分组和初始等权分配
    ├── time.py       # 共用时间工具
    └── formatting.py # 共用格式化工具
```

## 查看功能与架构 demo

通过目录查看功能说明和最短调用示例：

```python
p.list()  # 全部入口及当前状态
p.list("group_by_factor")  # 分组方法的用法
g.list("calculate.weights")  # 标的权重表的用法
```

原有架构演示仍然保留，可在项目根目录执行：

```powershell
uv run --locked python docs/examples/architecture_demo.py
```

[架构演示脚本](docs/examples/architecture_demo.py) 展示模块连接，使用的 `demo.parquet` 是占位名称。绘图入口仍返回说明文本，HTML 也只保存演示内容。

### list() 的后续扩展

当前目录入口是 `p.list(...)`。后续模块和子模块也需提供自己的 `list()`，例如 `p.plot.list()`，支持逐层查看更细的功能及调用示例，并共用同一份目录定义。模块级入口目前尚未实现。

### 展示频率约定

时间序列图表和报告的**最小展示频率确定为 `1d`**，后续可向周、月、季度、年等周期汇总。输入数据粒度、指标计算频率与展示频率的具体处理仍需分别设计。

## 分析输入

已有宇宙表时，可以将其作为 Portalyze 的分析输入。

对于单因子策略，可以先从策略生成的投资组合中提取宇宙表，再交给 Portalyze 分析：

```text
单因子策略 → 投资组合 → 提取宇宙表 → Portalyze → 分析结果
```

单因子策略在这里是宇宙表的一种来源，Portalyze 的分析对象始终是宇宙表。

## 数据样例

仓库提供两类 Parquet 样例：

- [因子分组样例](test/factor_universe_example.parquet)：两期、每期 20 个标的，用于实际调用等权分组功能，见 [分组样例说明](test/README.md#因子分组样例)。
- [旧买卖记录样例](test/universal_table_example.parquet)：用于讨论买卖时间、价格和数量，见 [历史样例说明](test/README.md#宇宙表样例)。该文件没有当前分组所需的日期列和因子列。

## 计划支持的功能

- 宇宙表的常用统计与绩效分析。
- 围绕宇宙表分析结果的可视化。
- 将统计结果和图表整理成便于查看、比较的报告。

日级及以上的收益风险分析、按时间和自定义组别交叉分析、用户提供的行业分类映射等作为后续扩展。本次只实现因子等权分组及形成时点的初始分配。

## 参与贡献

提交 Pull Request 前，请阅读 [PR 提交规范](docs/pull_request_guidelines.md)。

Python 代码的类型声明、格式和检查方式见 [开发与代码规范](docs/coding_standards.md)。

## 开源协议

本项目采用 [Apache-2.0](LICENSE) 协议。
