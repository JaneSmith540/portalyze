# Portalyze：基于宇宙表的回测绩效分析库

Portalyze 面向量化研究，**以宇宙表作为分析输入**。创建一个对象后，就能查找功能、计算指标，减少每次回测后重复编写数据整理和分析代码的工作。

现已支持从持仓快照还原每日账户，计算收益、波动率、夏普和卡玛。绘图与 HTML 报告仍是带 `DEMO` 标识的演示入口。

## 快速使用

需要 Python 3.10 或更高版本。在项目根目录准备环境：

```powershell
uv sync --locked --group dev
```

```python
from portalyze import Portfolio

p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
p.calculate.summary()  # 一次查看常用指标
```

也可以只计算需要的结果：

```python
p.calculate.returns()  # 累计收益率，小数：0.0009 表示 0.09%
p.calculate.volatility()  # 年化波动率
p.calculate.sharpe()  # 夏普比率
p.calculate.calmar()  # 卡玛比率
p.calculate.equity()  # 每日现金、持仓市值、总资产与收益率
```

完整示例见 [Notebook](docs/examples/account_analysis.ipynb)，计算参数与口径见 [账户指标](docs/account_metrics.md)。默认按每年 252 个交易日年化，无风险利率为 0，可通过参数调整。

## 不记得怎么用时

先看模块，再看功能，最后看具体参数：

```python
p.list()
p.calculate.list()
p.calculate.list("sharpe")
p.list("回撤")  # 也支持中文关键词
```

目录查询不会读取数据或启动计算。后续模块和子模块继续沿用分层 `list()` 的方式；当前已实现计算模块目录。

## 宇宙表与样例

统一样例为 [docs/exampla.parquet](docs/exampla.parquet)，包含 8 行、5 个交易日的虚构持仓快照：

| 字段 | 含义 |
| --- | --- |
| `timestamp` | 估值时点 |
| `asset` | 标的代码 |
| `quantity` | 该时点完成交易后的持仓数量 |
| `price` | 该时点的估值价格 |
| `buy_amount` | 本区间实际买入金额，不含费用 |
| `sell_amount` | 本区间实际卖出金额，不含费用 |

可选 `fees` 单独记录费用；不提供则按零计算。`initial_cash` 是表外必填参数。默认北京时间，可通过 `timezone` 调整。输入可细到分钟级，每日账户取当日最后一个完整快照，现金累计所有时点交易；时间序列最小展示频率为 `1d`。

字段约束、清仓与空仓记录、手算结果及旧格式迁移见 [宇宙表输入约定](docs/universe_table.md)。单因子策略也可以先输出这种宇宙表再使用本库；因子分组、行业映射等标的分析后续再扩展。

## 架构与开发

对外只公开 `Portfolio` 主类，内部辅助类由它创建：

```text
portalyze/
├── main.py          # 主类：保存共享输入，组装各模块
├── catalog.py       # 分层功能目录
├── calculate.py     # 账户计算入口
├── plot.py          # 绘图入口 demo
├── report.py        # 报告入口 demo
└── tools/
    ├── data.py      # 共用输入
    ├── account.py   # 快照校验与每日账户重建
    ├── metrics.py   # 收益与风险指标公式
    ├── time.py      # 时间工具
    └── formatting.py
```

业务测试直接读取样例并调用 `Portfolio`，运行与阅读方式见 [测试说明](test/README.md)。

提交前请阅读 [PR 规范](docs/pull_request_guidelines.md) 和 [开发与代码规范](docs/coding_standards.md)。

## 开源协议

本项目采用 [Apache-2.0](LICENSE) 协议。
