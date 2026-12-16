# Portalyze：账户绩效分析与因子研究

用 `Portfolio` 读取一张宇宙表，就可以查看原始数据、分析账户表现，或按因子构建研究组合。

| 想做什么 | 入口 | 准备什么 |
| --- | --- | --- |
| 预览数据 | `p.view` | CSV、Parquet 或 PyArrow 表 |
| 计算账户收益、风险和每日资产 | `p.calculate` | [持仓快照与交易金额](docs/universe_table.md#账户计算的必需字段)及初始现金 |
| 计算单个或全部标的的自定义特征 | `p.calculate.feature()` | 时间、标的和[特征函数](docs/account_metrics.md#自定义特征)用到的列 |
| 按因子分档，比较各档收益和净值 | `p.research` | [股票池与评分](docs/universe_table.md#按因子分档)，计算收益时再提供价格或收益列 |
| 体验净值图说明和 HTML 报告 | `p.plot` | 账户数据与初始现金，目前仅有[演示](docs/plot.md) |

## 快速使用

需要 Python 3.10 或更高版本。首次发布到 PyPI 后，可用下面的命令安装。

```sh
python -m pip install portalyze
```

安装后可直接运行[不依赖样例文件的分组示例](docs/pypi.md)。下文使用 `docs/` 中的仓库样例，请下载或克隆仓库，在项目根目录安装开发依赖并运行示例。

```powershell
uv sync --locked --group dev
```

```python
import portalyze as pl

p = pl.Portfolio("docs/exampla.parquet", initial_cash=100_000)
print(p.head())  # 预览原始宇宙表前 5 行
print(p.summary())  # 一次查看常用指标
```

`p.head()` 和 `p.summary()` 分别是 `p.view.head()` 和 `p.calculate.summary()` 的简写。样例初始资金为 100,000，最后一天总资产为 100,090，累计收益率为 0.09%。

```python
p.returns()  # 累计收益率，0.0009 表示 0.09%
p.volatility()  # 年化波动率
p.sharpe()  # 夏普比率
p.max_drawdown()  # 最大回撤
p.calmar()  # 卡玛比率
p.equity()  # 返回每日账户明细（PyArrow 表）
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

`p.list()` 按模块列出所有方法。用 `p.list("research")` 或 `p.research.list()` 查看因子研究目录。查询参数和示例时无需读取数据文件。

```python
p.list()
p.view.list("head")
p.calculate.list()
p.calculate.list("sharpe")
p.research.list("group_by_factor")
p.plot.list()  # 等同于 p.list("plot")
p.list("回撤")  # 也支持中文关键词
```

`p.equity()` 返回实际账户数据。`p.plot.equity()` 只返回带 `DEMO` 标识的文字。演示报告的写入方式和图表开发计划见[绘图与报告](docs/plot.md)。

## 按因子分组

直接用股票池里的 `score` 分五档。无需提供持仓和初始现金。

```python
import portalyze as pl

p = pl.Portfolio("docs/examples/factors.csv")
groups = p.research.group_by_factor("score", groups=5, frequency="1m")
print(groups.performance(price="adj_close"))
```

`1m` 表示每个自然月的最后一个观测日。样例只有两个分组日，得到一个完整持有期。默认档内等权，最低档 D1 收益为 −2%，最高档 D5 为 3%，两档相差 5 个百分点（`H-L`）。

在 `group_by_factor()` 中加上 `weight_by="market_cap"` 即可按市值加权。样例中两档的收益差变为 4 个百分点。宇宙表必须有这列，且每只入选股票在分组日的市值都必须是有限正数。详见[分组、权重和收益规则](docs/universe_table.md#按因子分档)。

只看分组可用 `print(groups)`。从旧版升级时，将 `p.holdings` 改为 `p.research`，用 `groups.members` 取得明细表，用 `groups.schedule` 查看分组日历。

## 宇宙表与样例

| 样例 | 内容 | 用法 |
| --- | --- | --- |
| [exampla.parquet](docs/exampla.parquet) 或 [exampla.csv](docs/exampla.csv) | 5 个交易日、8 行持仓快照，含一个[空仓日](docs/universe_table.md#空仓日怎样记录) | [账户分析 Notebook](docs/examples/account_analysis.ipynb) |
| [factors.csv](docs/examples/factors.csv) | 10 只股票、两个月末的模拟评分、复权价和市值 | [运行分组收益示例](docs/examples/factor_portfolios.py) |
| [example2.parquet](docs/example2.parquet) | 真实日行情、市值和部分日期的评分，持仓和交易金额均为零 | [字段、时区和使用范围](docs/example2.md) |

默认按北京时间划分观测日，可通过 `timezone` 调整。各项功能的输入列、单位和缺失值处理见[宇宙表输入约定](docs/universe_table.md)。

## 架构与开发

`Portfolio` 负责组装各模块。[架构示例](docs/examples/architecture_demo.py)展示了如何调用它们。

```text
portalyze/
├── main.py          # 主类：保存共享输入，组装各模块
├── catalog.py       # 分层功能目录
├── view.py          # 原始宇宙表预览入口
├── calculate.py     # 账户计算与自定义特征
├── research.py      # 因子研究入口，按频率选择分组时点
├── plot.py          # 绘图与报告入口 demo
├── _errors/         # 输入校验与错误提示
└── tools/
    ├── data.py      # 共用输入
    ├── dataframe.py # 原始表转 DataFrame
    ├── series.py    # 单标的字段转 Series
    ├── features.py  # 逐标的计算自定义特征
    ├── account.py   # 快照校验与每日账户重建
    ├── research.py  # 股票池分档与档内初始权重
    ├── factor_returns.py  # 持有期收益、净值和高低档比较
    ├── metrics.py   # 收益与风险指标公式
    ├── time.py      # 时间工具
    ├── report.py    # 生成演示 HTML 报告
    └── formatting.py
```

测试命令与样例的预期结果见[测试说明](test/README.md)。

提交前请阅读 [PR 规范](docs/pull_request_guidelines.md) 和 [开发与代码规范](docs/coding_standards.md)。维护者发布新版本请看[发布到 PyPI](docs/releasing.md)。

## 开源协议

本项目采用 [Apache-2.0](LICENSE) 协议。
