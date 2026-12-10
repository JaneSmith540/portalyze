# Portalyze：基于宇宙表的回测绩效分析库

Portalyze 是一个面向量化研究的 Python 库项目，**仅以宇宙表作为分析输入**。目标是让使用者创建一个分析对象，就能查找功能、计算指标、绘图和生成汇报，减少每次回测后重复编写数据整理与画图代码的工作。

**当前处于架构 demo 阶段**：已接通对象入口、功能目录及演示模块；计算和绘图返回带 `DEMO` 标识的说明文本，HTML 报告也仅包含演示内容。真实数据读取、绩效计算和绘图功能仍待设计与实现。

## 架构与入口

对外只公开 `Portfolio` 主类。创建一个对象后，通过 `list()`、`calculate`、`plot`、`report` 使用功能；内部辅助类由主类自动创建。

```text
portalyze/
├── __init__.py       # 对外导出 Portfolio
├── main.py           # 主类：保存输入并组装功能入口
├── catalog.py        # list() 使用的中文目录和调用示例
├── calculate.py      # 计算入口 demo
├── plot.py           # 绘图入口 demo，复用计算入口
├── report.py         # 报告入口 demo，组合计算和绘图内容
└── tools/
    ├── data.py       # 共用输入与数据工具
    ├── time.py       # 共用时间工具
    └── formatting.py # 共用格式化工具
```

## 运行架构 demo

需要 Python 3.10 或更高版本，以及 uv。在项目根目录执行：

```powershell
uv sync --locked --group dev
uv run --locked python docs/examples/architecture_demo.py
```

[演示脚本](docs/examples/architecture_demo.py) 展示了对象初始化、目录查询和各模块入口。这里不需要准备真实的 Parquet 文件。

也可以在自己的脚本中调用：

```python
from portalyze import Portfolio

p = Portfolio("demo.parquet", initial_cash=100_000.0)

p.list()  # 查看全部 demo 入口
p.list("plot")  # 查看绘图分类
p.list("plot.equity")  # 查看具体功能的说明和示例
p.list("净值")  # 按中文关键词查找

print(p.calculate.summary())  # 指标汇总入口的演示文本
print(p.plot.equity())  # 净值图入口的演示文本

p.report.html("demo_report.html")  # 创建或覆盖指定的 HTML 演示报告
```

`universe` 和 `initial_cash` 分别保存宇宙表输入与初始现金；当前 demo 不读取 `demo.parquet`，也尚未实现 [宇宙表输入约定](docs/universe_table.md) 的读取与校验。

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

仓库提供内容相同的 [Parquet 样例](docs/exampla.parquet) 和 [CSV 样例](docs/exampla.csv)，包含 8 行、5 个交易日的虚构持仓快照，使用六个必需字段：`timestamp`、`asset`、`quantity`、`price`、`buy_amount`、`sell_amount`。`price` 是某一时刻采用的价格，学术研究常用 `close`，也可以按研究口径使用 `open` 等价格；样例统一采用收盘价。CSV 便于在 GitHub 直接查看表格和数据变更。可选 `fees` 单独记录费用，省略时按零处理。

账户初始资金 `initial_cash` 是表外必填参数，不放进 Parquet。字段类型、完整快照规则、样例预览和旧格式迁移统一见 [宇宙表输入约定](docs/universe_table.md)。当前架构 demo 尚未读取或分析该文件。

## 计划支持的功能

- 宇宙表的常用统计与绩效分析。
- 围绕宇宙表分析结果的可视化。
- 将统计结果和图表整理成便于查看、比较的报告。

按时间和自定义组别交叉分析、用户提供的行业分类映射等作为后续扩展，当前 demo 未包含这些功能。

## 参与贡献

提交 Pull Request 前，请阅读 [PR 提交规范](docs/pull_request_guidelines.md)。

Python 代码的类型声明、格式和检查方式见 [开发与代码规范](docs/coding_standards.md)。

## 开源协议

本项目采用 [Apache-2.0](LICENSE) 协议。
