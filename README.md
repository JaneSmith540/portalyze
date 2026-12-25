# ![Portalyze](docs/assets/portalyze.png)

<p align="center">
  <a href="pyproject.toml"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB"></a>
  <a href="https://pypi.org/project/portalyze/"><img alt="PyPI" src="https://img.shields.io/pypi/v/portalyze?label=PyPI&amp;color=007ACC"></a>
  <a href="https://github.com/JaneSmith540/portalyze/actions/workflows/code_quality.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/JaneSmith540/portalyze/code_quality.yml?branch=master&amp;label=Tests"></a>
  <a href="LICENSE"><img alt="Apache-2.0" src="https://img.shields.io/github/license/JaneSmith540/portalyze?label=License&amp;color=087F8C"></a>
</p>

<p align="center"><strong>基于宇宙表的低代码量化研究与绩效分析库</strong></p>

<p align="center">
  <a href="#因子分组">因子分组</a> ·
  <a href="#账户绩效">账户绩效</a> ·
  <a href="#宇宙表">宇宙表</a> ·
  <a href="docs/examples/account_analysis.ipynb">Notebook</a> ·
  <a href="vscode/README.md">VS Code 中文补全</a>
</p>

## 快速上手

```sh
python -m pip install portalyze
```

任选一个示例，将对应的 CSV 保存到 Python 当前工作目录。也可以直接运行[无需数据文件的示例](docs/pypi.md)。

### 因子分组

[factors.csv](docs/examples/factors.csv) 有 10 只股票。每月按 `score` 从低到高分成五档，再用复权价 `adj_close` 计算收益。

```python
from portalyze import Portfolio

p = Portfolio("factors.csv")
groups = p.research.group_by_factor("score", groups=5, frequency="1m")
result = groups.performance(price="adj_close")  # 计算每档收益和净值
print(result)
p.plot.group_nav(result)  # 写入或覆盖 group_nav.html
```

> 最高分档 D5 上涨 **3%**，最低分档 D1 下跌 **2%**，收益相差 **5 个百分点**。

用浏览器打开 [分组净值图](docs/plot.md) `group_nav.html`，点「分组 → 只看首尾」比较 D1 和 D5。无需初始现金或额外安装绘图库。

<details>
<summary>查看五档收益和净值</summary>

`1m` 取每个自然月的最后一个观测日。本例的持有期为 2026 年 1 月 30 日至 2 月 27 日。

| 分组 | 当期收益率 | 期末净值 |
| --- | ---: | ---: |
| D1 | −2% | 0.98 |
| D2 | −1% | 0.99 |
| D3 | 0% | 1.00 |
| D4 | 1% | 1.01 |
| D5 | 3% | 1.03 |
| H-L | 5% | — |

`nav` 是从 1 开始累计的净值。`H-L` 是最高档与最低档的收益率之差。

默认档内等权。给 `group_by_factor()` 加上 `weight_by="market_cap"` 即可[按市值加权](docs/universe_table.md#档内权重)。

</details>

### 账户绩效

初始现金为 100,000 元。用 [exampla.csv](docs/exampla.csv) 中的持仓和成交金额计算收益率、夏普比率和最大回撤。

```python
from portalyze import Portfolio

p = Portfolio("exampla.csv", 100_000)
print(p.summary())
```

> 5 个交易日后，账户总资产为 **100,090 元**，累计收益率为 **0.09%**。

用 `p.equity()` 查看每日现金、持仓市值和总资产。完整示例见[账户分析 Notebook](docs/examples/account_analysis.ipynb)。

接着运行下面两行，打开生成的 HTML 即可[编辑两张走势图](docs/plot.md#标的价格与账户总资产走势)。

```python
p.plot.trend(asset="STOCK_A")  # asset.html，标的原始价格
p.plot.trend(asset="account")  # account.html，日末现金加持仓市值
```

## 宇宙表

`Portfolio` 接受 CSV 或 Parquet 文件路径，也可直接传入 `pyarrow.Table`。只预览时没有必填列。

分析时必填 `timestamp`（观测时间）和 `asset`（标的代码，非空字符串）。**同一时点的同一标的只能有一行。**

| 用途 | 还需要哪些列 |
| --- | --- |
| [因子分组](docs/universe_table.md#按因子分档) | 一列数值因子，如 `score`。加权时再提供 `weight_by` 指定的列 |
| [分组收益](docs/universe_table.md#计算研究组合收益) | 在分组基础上，另选一列复权价、日收益率或持有期收益率 |
| [特征计算](docs/account_metrics.md#自定义特征) | 特征函数用到的列 |
| [账户绩效](docs/universe_table.md#账户计算的必需字段) | `quantity`（期末持仓量）、`price`（估值价）<br>`buy_amount`（本期买入金额）、`sell_amount`（本期卖出金额）<br>`fees`（费用）可选 |

账户绩效、[账户总资产走势和账户报告演示](docs/plot.md)需另传初始现金 `initial_cash`。单个标的的价格图无需初始现金。详见[宇宙表输入约定](docs/universe_table.md)。

<details>
<summary>查看两种宇宙表的 CSV 样例</summary>

[因子分组](docs/examples/factors.csv)用 `score` 分档，`adj_close` 用于计算收益，`market_cap` 用于市值加权。

```csv
timestamp,asset,score,adj_close,market_cap
2026-01-30T15:00:00+08:00,A,10,100,100
2026-01-30T15:00:00+08:00,B,20,100,300
```

[账户快照](docs/exampla.csv)中，买入 600 股 STOCK_A 实付 6,000 元，快照时每股估值 10.10 元。

```csv
timestamp,asset,quantity,price,buy_amount,sell_amount
2026-12-01T15:00:00+08:00,STOCK_A,600,10.1,6000,0
2026-12-01T15:00:00+08:00,STOCK_B,150,19.8,3000,0
```

以上均节选自样例文件的前两条记录。

</details>

## 更多用法

无需准备数据或创建 `Portfolio` 就能查看功能目录。

```python
import portalyze as pl

pl.list()  # 查看所有模块
pl.list("回撤")  # 按关键词查指标
```

目录中的 `p` 代表 `Portfolio` 实例。创建后也可以用 `p.list()` 查功能，用 `p.head()` 预览前五行，`p.all()` 读取全表。

[账户指标](docs/account_metrics.md) · [分组示例](docs/examples/factor_portfolios.py) · [真实行情样例](docs/example2.md) · [绘图与报告](docs/plot.md)

<details>
<summary>参与开发</summary>

[架构示例](docs/examples/architecture_demo.py) · [开发规范](docs/coding_standards.md) · [测试说明](test/README.md) · [PR 规范](docs/pull_request_guidelines.md) · [发布到 PyPI](docs/releasing.md) · [发布 VS Code 插件](docs/vscode_release.md)

</details>
