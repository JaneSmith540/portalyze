# Portalyze：基于宇宙表的回测绩效分析库

Portalyze 面向量化研究，**以宇宙表作为分析输入**。创建一个对象后，就能查找功能、计算指标，减少每次回测后重复编写数据整理和分析代码的工作。

可以从持仓快照还原每日账户，计算收益、波动率、夏普和卡玛，也可以从股票池构建等权研究组合，比较各档收益。绘图与 HTML 报告提供带 `DEMO` 标识的演示入口。

## 快速使用

需要 Python 3.10 或更高版本。在项目根目录准备环境：

```powershell
uv sync --locked --group dev
```

```python
import portalyze as pl

p = pl.Portfolio("docs/exampla.parquet", initial_cash=100_000)
p.head()  # 预览原始宇宙表前 5 行
p.summary()  # 一次查看常用指标
```

预览和计算方法都可以直接在 `p` 上调用。原来的 `p.view.head()` 和 `p.calculate.summary()` 等写法仍然可用，参数和返回值相同。

```python
p.returns()  # 累计收益率，0.0009 表示 0.09%
p.volatility()  # 年化波动率
p.sharpe()  # 夏普比率
p.max_drawdown()  # 最大回撤
p.calmar()  # 卡玛比率
p.equity()  # 每日现金、持仓市值、总资产与收益率
p.feature("STOCK_A", lambda rows: rows["price"].diff())  # 计算单个标的的价格变化
```

完整示例见 [Notebook](docs/examples/account_analysis.ipynb)，计算参数与口径见 [账户指标](docs/account_metrics.md)。默认按每年 252 个交易日年化，无风险利率为 0，可通过参数调整。

## 查看原始宇宙表

创建 `Portfolio` 后，可以预览前几行，也可以取出整张表。CSV、Parquet 和内存中的 PyArrow Table 都用同一个入口。

```python
p.head()  # 默认返回前 5 行
p.head(2)  # 样例中同一天的 STOCK_A 和 STOCK_B 各占一行
p.head(0)  # 返回保留所有列的空表
df = p.all()  # 返回全部记录，样例共 8 行、6 列
```

`head(n)` 和 `all()` 都返回 Pandas DataFrame，保留原始行列顺序、额外字段和缺失值。行数 `n` 必须是非负整数，超过总行数时返回全部记录。

两个方法都不会修改输入或按天汇总。即使缺少账户计算所需的列，也可以查看。使用文件路径时，每次调用都会读取整个文件，再将选中的行转换为 DataFrame。

对于大表，Pandas 显示时可能省略部分行。可以用 `df.shape` 确认 `all()` 返回的总行数和列数。

## 查看功能与参数

先看模块，再看功能，最后看具体参数：

```python
p.list()
p.view.list("head")
p.calculate.list()
p.calculate.list("sharpe")
p.research.list("group_by_factor")
p.list("回撤")  # 也支持中文关键词
```

预览、计算和因子研究模块都提供分层目录。查询目录只展示功能说明和调用示例，不读取输入文件。

绘图与报告仍通过 `p.plot` 调用。`p.plot.equity()` 返回净值图说明，`p.plot.report("demo_report.html")` 创建或覆盖演示 HTML 报告，返回文件路径。

关于如何编辑、组合和复现研究图表，见[科研图表与报告设计草案](docs/plot.md)。

## 按因子构建等权研究组合

`p.calculate` 计算实际账户表现。`p.research.group_by_factor` 按当期股票池中的有效评分构建研究组合。所有有评分的标的都可参与，`quantity` 不再决定入选与否。要限定股票池，请在输入表中只给入选标的填写分组评分，保留后续行情。

升级时，请将旧代码里的 `p.holdings` 改为 `p.research`。函数名 `group_by_factor` 和分组参数保持不变。

```python
import portalyze as pl

p = pl.Portfolio(
    "docs/example2.parquet", initial_cash=100_000, timezone="America/New_York"
)
study = p.research.group_by_factor(
    factor="cnn_score_i20_r20", groups=5, frequency="signal", details=True
)
print(study.members.slice(0, 5).to_pandas())  # 每只股票的评分、档位、档内权重
print(study.schedule.to_pandas())  # 包括不分组的观测日
```

上例按实际评分日分组。2014 年 7 月 31 日有 5,648 只股票有评分，分成五档。只需要分组明细时，省略 `details=True` 即可直接获得 PyArrow 表。也可用 `5d` 每五个观测日分组，或用 `1m` 每个自然月末分组。

样例仅提供原始收盘价，适合核对分组。有日总收益列的宇宙表可以用 `study.performance(daily_return="ret")` 查看每日净值和各持有期高低档收益差。见[分组与收益规则](docs/universe_table.md#按因子分档)、[论文研究场景](docs/example2.md#月末按-cnn-评分分五档)和[可运行的收益示例](docs/examples/factor_portfolios.py)。

## 宇宙表与样例

账户计算的基础样例提供内容相同的 [Parquet](docs/exampla.parquet) 和 [CSV](docs/exampla.csv)，包含 8 行、5 个交易日的虚构持仓快照，使用以下六列：

| 字段 | 含义 |
| --- | --- |
| `timestamp` | 账户状态的观察时刻 |
| `asset` | 标的的唯一标识 |
| `quantity` | 截至该时刻、反映本期成交的持仓总数量 |
| `price` | 该标的在某一时刻采用的价格 |
| `buy_amount` | 本区间实际买入的总价款；费用单独记录 |
| `sell_amount` | 本区间实际卖出的总价款；费用单独记录 |

`price` 采用研究选定的取价口径，学术研究常用 `close`，也可使用 `open` 等价格；样例统一采用当日收盘价。可选 `fees` 单独记录费用，省略时按零计算。`initial_cash` 是表外必填参数，以对象参数单独传入。

`Portfolio` 接受 Parquet、CSV 文件路径或内存中的 PyArrow Table。两种文件格式使用相同的字段约定，调用时替换文件路径即可：

```python
p = pl.Portfolio("docs/exampla.csv", initial_cash=100_000)
p.summary()
```

Notebook 将收益、波动率和回撤显示为百分比，夏普和卡玛显示为比率。计算接口返回的数值可继续参与计算。例如 `f"{p.returns():.2%}"` 显示 `0.09%`。

默认使用北京时间，可通过 `timezone` 调整。输入可细到分钟级，每日账户取当日最后一个完整快照，现金累计所有时点交易；时间序列最小展示频率为 `1d`。

字段定义、单位、完整快照规则、手算结果和数据准备方法见 [宇宙表输入约定](docs/universe_table.md)。样例最后一行将 12 月 7 日的全现金状态纳入分析，填写方式见 [空仓日用法](docs/universe_table.md#空仓日怎样记录)。

单因子策略也可以先输出这种宇宙表再使用本库。行业映射和交叉分析属于后续扩展方向。

### 真实行情与因子样例

[example2.parquet](docs/example2.parquet) 用于展示组合资产分析的输入数据，提供 reproduction 实验使用的清洗后日表在 2014-07-01 至 2015-06-30 的全量记录，共 252 个交易日、1,449,322 行、6,130 个 CRSP 永久证券编号（PERMNO）。它保留没有有效 CNN 预测的股票记录，包含原六列，并增加美元市值 `market_cap` 和九组 CNN 因子列。字段、来源与缺失值口径见 [example2 说明](docs/example2.md)。

具体需要哪些字段，取决于调用哪个函数。例如，只分析市值与因子的横截面关系时，不需要 `quantity`、`buy_amount`、`sell_amount`；相应分析功能属于后续扩展。当前账户计算函数仍要求原六列。example2 将这三个账户字段全部填为 `0`，表达全现金状态，因此它的账户收益不能代表论文策略收益。

## 架构与开发

对外入口是 `Portfolio` 主类，内部辅助类由它创建：

```text
portalyze/
├── main.py          # 主类：保存共享输入，组装各模块
├── catalog.py       # 分层功能目录
├── view.py          # 原始宇宙表预览入口
├── calculate.py     # 账户计算入口
├── research.py      # 因子研究入口，按频率选择分组时点
├── plot.py          # 绘图与报告入口 demo
└── tools/
    ├── data.py      # 共用输入
    ├── account.py   # 快照校验与每日账户重建
    ├── research.py  # 股票池分档与档内初始权重
    ├── factor_returns.py  # 持有期收益、净值和高低档比较
    ├── metrics.py   # 收益与风险指标公式
    ├── time.py      # 时间工具
    ├── report.py    # 生成演示 HTML 报告
    └── formatting.py
```

业务测试直接读取样例并调用 `Portfolio`，运行与阅读方式见 [测试说明](test/README.md)。

提交前请阅读 [PR 规范](docs/pull_request_guidelines.md) 和 [开发与代码规范](docs/coding_standards.md)。

## 开源协议

本项目采用 [Apache-2.0](LICENSE) 协议。
