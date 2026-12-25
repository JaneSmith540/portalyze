# 绘图与报告

## 因子分层净值图

在仓库根目录运行以下示例。输入为[十只股票的评分和复权收盘价](examples/factors.csv)，无需账户持仓或初始现金。

```python
import portalyze as pl

p = pl.Portfolio("docs/examples/factors.csv")
groups = p.research.group_by_factor("score", groups=5, frequency="1m")
result = groups.performance(price="adj_close")
p.plot.group_nav(result)
```

`groups` 记录分组时的成分和权重。`performance()` 使用指定的复权价计算各档收益和净值。最后一行返回 `Path`，默认在当前目录创建或覆盖 `group_nav.html`。可用 `p.plot.group_nav(result, path="figures/score.html")` 另选文件。

用浏览器打开 HTML。点「分组 → 只看首尾」，可见最低分档 D1 从 1 跌至 0.98，最高分档 D5 从 1 涨至 1.03。`H-L` 是两档收益率之差，没有净值曲线。

| 想做什么 | 操作 |
| --- | --- |
| 比较任意几档 | 点「分组」勾选，或点「单独」只看一档。显示选择不改变权重或计算结果 |
| 调整图形 | 拖图框控制点改尺寸，垂直于轴线拖动移轴，拖刻度缩放，双击轴线复位 |
| 修改样式 | 点曲线、图例或轴。可从「导出」保存样式，在另一张图的「样式」面板套用 |
| 导出或继续编辑 | 导出 SVG、PNG 或打印为 PDF。按 Ctrl+S 保存可编辑的 HTML 副本，刷新会丢失未保存的修改 |

曲线按观测日等距排列。用 `price` 或 `daily_return` 时直接读取 `result.daily` 的净值，含尚未结束的持有期。用 `forward_return` 时从初始净值 1 连接到 `result.periods` 中的各期末净值，不填充日数据。[收益与调仓规则](universe_table.md#计算研究组合收益)沿用研究模块。

CSV 导出当前图勾选的组和完整日期序列。HTML 副本包含全部组的净值，即使有些曲线已隐藏。分享前请确认数据范围。

## 标的价格与账户总资产走势

在仓库根目录用同一份[样例表](exampla.csv)画两张图。只改 `asset` 就能切换标的和账户。

```python
from portalyze import Portfolio

p = Portfolio("docs/exampla.csv", initial_cash=100_000)
p.plot.trend(asset="STOCK_A")
p.plot.trend(asset="account")
```

| 打开的文件 | 图中可核对的值 | 数据要求 |
| --- | --- | --- |
| `asset.html` | STOCK_A 的三次价格为 10.10、9.80、10.20 | 只需 `timestamp`、`asset` 和所选列，无需初始现金 |
| `account.html` | 首日日末现金 91,000 加持仓市值 9,030，总资产为 100,030 | 需要[账户快照](universe_table.md#账户计算的必需字段)和 `initial_cash` |

小写 `"account"` 是保留字。账户图按分析时区取每个观测日的日末总资产，直接使用 `p.equity()` 的 `equity` 金额，不归一化。账户图不能指定 `column`。

单标的图默认读取 `price`，按原值绘制，缺失处断开。若表中已有复权价，传入 `column="adj_close"` 即可选用该列。两种图都会返回文件路径，可用 `path="figures/trend.html"` 另选文件，已有同名文件会覆盖。

## 自定义特征曲线

在仓库根目录运行下面的代码，用[样例价格](exampla.csv)计算 STOCK_A 的两期移动平均，再把结果交给画布。

```python
import portalyze as pl

p = pl.Portfolio("docs/exampla.csv")
result = p.feature("STOCK_A", lambda df: df["price"].rolling(2).mean()).rename("MA2")
p.plot.feature(result)
```

`p.feature()` 计算特征，`p.plot.feature()` 直接绘制返回的数值 Series。用浏览器打开 `feature.html`，第一条记录还没有两期价格，第二条的均价为 9.95。曲线在缺失处断开。可用 `path="figures/ma2.html"` 另选文件，已有同名文件会覆盖。

把 `"STOCK_A"` 换成 `"*"`，即可按标的独立计算并在同一图中比较多条曲线。单标的结果按 `timestamp` 索引，多标的结果按 `(timestamp, asset)` 索引。详见[自定义特征](account_metrics.md#自定义特征)。

## 账户净值图和报告演示

以下两个演示需要[账户快照](universe_table.md#账户计算的必需字段)和初始现金。

```python
from portalyze import Portfolio

p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
print(p.plot.equity())
```

- `p.plot.equity()` 返回带 `DEMO` 标识的文字。需要每日账户明细时，用 `p.equity()` 取得 PyArrow 表。
- `p.plot.report("demo_report.html")` 在指定路径创建或覆盖演示 HTML 文件，返回 `pathlib.Path`。报告中含账户摘要和净值图占位说明。
- 用 `p.plot.list()` 查看绘图入口。带有 `[DEMO]` 标记的是演示。用 `p.plot.list("group_nav")` 查看完整出图示例。

## 科研图表与报告设计草案

以下功能仍在[讨论中](https://github.com/JaneSmith540/portalyze/issues/57)。目标是让研究者能保存、编辑和重新生成净值、回撤和分组比较等图表。

### 一张图需要保留什么

| 内容 | 以按市值分组的评分图为例 |
| --- | --- |
| 数据与口径 | 宇宙表版本、日期范围、时区、字段、分组规则和缺失值处理 |
| 结果与含义 | 各组样本数、统计值和单位。例如，圆点表示评分中位数，竖线表示第 25 至 75 百分位区间 |
| 呈现方式 | 横纵轴、点和线、标题、图注及用户调整的样式 |

统计结果由底层分析工具提供。图表描述应独立于具体绘图库和窗口，用户无需操作绘图库对象。

### 报告怎样使用这些图

计划让报告负责排列图表、编排图号和图注，并保存布局与导出设置。以两张共用分组规则的图为例，一张展示各组评分分布，另一张展示评分覆盖率。缺失评分只计入覆盖率的分母。

| 用户操作 | 预期结果 |
| --- | --- |
| 拖动两图交换位置，或调整线条颜色 | 更新排版、编号或样式，保留统计值 |
| 把五组改为十组 | 按新分组更新两图的统计值、横轴和图注，保留布局 |
| 保存后用同一份数据和配置重新打开 | 可核对原有数值、单位、图注和布局 |
| 换一份字段兼容的宇宙表 | 复用分析设置与布局，重新计算并更新样本期和样本数 |

交互预览和论文插图共用同一份图表描述。导出时，即使读者无法悬停或点击，也能从图中和图注里读出指标含义、单位和样本范围。
