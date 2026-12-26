# 绘图与报告

画账户或单个标的，用 `p.plot(asset=...)`。已有计算结果时，用 `p.plot(data)`。两种输入选一种。运行 `p.list("plot")` 查用法，或用 `p.plot.list("因子分层")` 查分组示例。

以下示例均在仓库根目录运行。

## 标的价格与账户总资产

用同一份[账户快照](exampla.csv)画两张图，只换 `asset`。

```python
import portalyze as pl

p = pl.Portfolio("docs/exampla.csv", initial_cash=100_000)
p.plot(asset="STOCK_A")
fig = p.plot(asset="account")
```

- 单标的默认画 `price` 的原值。样例中 STOCK_A 的三次价格为 10.10、9.80、10.20。若表中已有复权价，可用 `column="adj_close"` 改选该列。单独画标的无需持仓或初始现金。
- 小写 `"account"` 是保留字。账户图按分析时区取每个观测日的日末总资产，与 `p.equity()` 的 `equity` 列一致。样例首日现金 91,000 元加持仓市值 9,030 元，图上显示 100,030 元。需要[账户快照](universe_table.md#账户计算的必需字段)和初始现金，不能指定 `column`。

## 自定义特征与 Pandas 数据

用[样例价格](exampla.csv)计算 STOCK_A 的两期移动平均，再直接画结果。

```python
import portalyze as pl

p = pl.Portfolio("docs/exampla.csv")
ma2 = p.feature("STOCK_A", lambda rows: rows["price"].rolling(2).mean()).rename("MA2")
p.plot(ma2)
```

第一条记录还没有两期价格，第二条均价为 9.95。曲线在缺失处断开。把 `"STOCK_A"` 换成 `"*"`，即可分别计算各标的的均价，在同一张图中比较多条线。

已用 Pandas 处理的数据也能直接画。传入时间索引的数值 Series 或单列 DataFrame，例如 `p.plot(ma2.to_frame())`。多列表先选列，如 `p.plot(df["price"])`。比较多个标的的同一指标时，用索引为 `(timestamp, asset)` 的数值 Series。

## 因子分层净值

改用[十只股票的评分和复权价](examples/factors.csv)。本例无需持仓或初始现金。

```python
import portalyze as pl

p = pl.Portfolio("docs/examples/factors.csv")
groups = p.research.group_by_factor("score", groups=5, frequency="1m")
result = groups.performance(price="adj_close")
fig = p.plot(result)
```

`groups` 记录成分和权重。`performance()` 用复权价计算各档收益和净值，`p.plot(result)` 直接画出这些净值。点「分组 → 只看首尾」，可见 D1 从 1 跌至 0.98，D5 从 1 涨至 1.03。`H-L` 是收益率之差，没有净值曲线。

横轴按观测日等距排列。用 `price` 或 `daily_return` 时，图中包含 `result.daily` 已有的每日净值。只有 `forward_return` 时，从初始净值 1 连接到各期末净值，期间不补日数据。详见[分组收益规则](universe_table.md#计算研究组合收益)。

## 单因子散点图与拟合线

用[五期模拟收益](examples/regression.csv)画证券特征线。样例中的股票和市场收益都已扣除同期无风险收益。

```python
import portalyze as pl

p = pl.Portfolio("docs/examples/regression.csv")
fit = p.research.factor_regression("STOCK_A", "MARKET")
fig = p.plot(fit)
```

本例横轴是市场超额收益率，纵轴是股票超额收益率。每个点代表一个实际参与回归的时点。两边时间戳对不上或任一收益缺失时，该期不参与回归，也不会画出来。画图直接使用 `fit` 保存的观测和系数，无需重读数据。

直线用 `α + β × 因子收益率` 计算，只画到样本中横轴的最小值和最大值。样例中，两期市场超额收益率都是 2%，股票的拟合值都是 **1% + 1.25 × 2% = 3.5%**。股票实际的超额收益率分别为 4.5% 和 2.5%，所以两个点一个在线上方，一个在线下方，各差 1 个百分点。

悬停在点上可查看时间和两项收益率。点「图层」可单独调整散点和拟合线。两轴按百分比显示，设置上限时填 `2` 代表 2%。CSV 保留原始小数，两个图层都选中时包含时间、因子收益、标的实际收益和拟合收益。

`factor=["MARKET"]` 也能画这张图。多因子回归中，其他因子的取值也会影响拟合值，无法用一条直线表示，直接传入时会提示使用单因子结果。

## 预览、编辑与保存

每次调用都返回一个 `Figure`。默认在系统临时目录为每张图生成独立的离线 HTML，并尝试用浏览器打开。

| 想做什么 | 操作 |
| --- | --- |
| 查找或重开文件 | `print(fig.path)` 查看位置，`fig.show()` 再次打开 |
| 只写文件，跳过预览 | `p.plot(result, path="figures/groups.html")`，同名文件会覆盖 |
| 另存最初生成的图表 | `fig.save("original.html")`，同名文件会覆盖 |
| 调大小、坐标轴或样式 | 拖图框控制点改尺寸，拖轴线移轴，拖刻度缩放，点曲线调样式 |
| 分别设置中英文字体 | 在「样式」中选英文字体和中文字体，例如 Times New Roman 搭配宋体。中文默认「自动」，沿用原有搭配。缺少所选字体时由浏览器替换 |
| 保留浏览器中的修改 | 按 Ctrl+S 另存可编辑的 HTML 副本，或点「导出」保存 SVG、PNG 或样式 |

刷新页面会丢失未保存的修改。分享前请注意，导出的 CSV 包含当前勾选图层的完整观测序列，HTML 还包含已隐藏的图层。

## 账户净值图和报告演示

以下两个演示需要[账户快照](universe_table.md#账户计算的必需字段)和初始现金。

```python
from portalyze import Portfolio

p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
print(p.plot.equity())
```

- `p.plot.equity()` 返回带 `DEMO` 标识的文字。需要每日账户明细时，用 `p.equity()` 取得 PyArrow 表。
- `p.plot.report("demo_report.html")` 在指定路径创建或覆盖演示 HTML 文件，返回 `pathlib.Path`。报告中含账户摘要和净值图占位说明。
- 用 `p.plot.list("report")` 查看演示报告的参数。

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
