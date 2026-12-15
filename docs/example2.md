# example2：真实日行情与 CNN 因子样例

[example2.parquet](example2.parquet) **用于展示组合资产分析的输入数据**，包含 reproduction 实验在 **2014-07-01 至 2015-06-30（含首尾）**的全量日记录，以及对应的市值和 CNN 预测值。

**具体需要哪些字段，取决于研究问题。** 计算账户资产和收益时，`p.calculate` 使用 `timestamp`、`asset`、`quantity`、`price`、`buy_amount`、`sell_amount`。研究 CNN 评分与下期收益的关系时，先用分组时点的股票和评分形成各档，再用持有期收益评价各档表现。

本样例按约定将 `quantity`、`buy_amount`、`sell_amount` 全部填写为 `0`，保留这些列以兼容现有账户输入。它提供真实研究数据；三个账户列的零值是样例设定，不是论文策略的持仓或成交记录。用它调用当前账户函数时，账户保持全现金。

## 月末按 CNN 评分分五档

**月末评分越高的股票，下个月的平均收益是否越高？** [Jiang、Kelly 和 Xiu（2023）](https://doi.org/10.1111/jofi.13268) 在第 III.A 节按预测上涨概率分十档，比较各档下一期的表现。这里用五档说明同一个研究问题。

以纽约时间 2014 年 7 月末的 `cnn_score_i20_r20` 为例。

| 步骤 | 本样例中的做法 |
| --- | --- |
| 选分组日 | 7 月有 22 个观测日。第 20 个观测日是 7 月 29 日，这列没有评分。月末 7 月 31 日才有评分。 |
| 确定当期股票 | 7 月 31 日有 5,713 只股票，其中 5,648 只股票有评分。以有评分的股票为研究范围，按当期评分从低到高排列。 |
| 形成五档 | 按项目现有的分档规则，前三档各 1,130 只，后两档各 1,129 只。各档起始等权，分别记录成员和权重。 |
| 评价下一期 | 用 7 月末确定的名单和起始权重，比较各档到 8 月 29 日的收益，以及最高档与最低档的收益差。8 月末的新评分用于下一期。 |

分组频率只决定何时重新分档。8 月中途某个账户的买卖不影响 7 月末形成的研究组合。8 月 29 日有 30 只上月有评分的股票失去评分，它们仍属于 7 月末分出的各档，计算上期表现时不能把它们删掉。

直接使用原表即可分档。以纽约时间取日末，12 个评分日共得到 68,308 条分组明细，账户数量始终为零。

```python
from portalyze import Portfolio

p = Portfolio(
    "docs/example2.parquet", initial_cash=100_000, timezone="America/New_York"
)
study = p.holdings.group_by_factor(
    factor="cnn_score_i20_r20", groups=5, frequency="signal", details=True
)
print(study.schedule.to_pandas().query("status == 'formed'"))
print(study.members.to_pandas().groupby(["timestamp", "group"], sort=False).size())
```

**这份表能验证分组，不能复现论文的总收益。** 仅有原始收盘价，且入选股票中存在缺价记录。若有包含分红、退市结算的日总收益，可先按日期和标的把它并入原表，再用 `study.performance(daily_return="ret", delisted="exit")`。只有月末到下月末收益标签时，可用 `study.performance(forward_return="ret_month")`。两种口径均需先用补充后的表重新创建 `study`。见[研究组合的收益约定](universe_table.md#计算研究组合收益)。

### 分组日要和评分日对齐

[作者的数据示例](https://dachxiu.chicagobooth.edu/download/img_demo.html#Load-Labels) 区分了未来 20 个交易日的收益与本月末到下月末的收益。本样例的月度评分只在月末提供，按固定交易日数取样可能错过评分日。

季度也有类似问题。`cnn_score_i20_r60` 只在自然季末有值。若从 2014 年 8 月起每三个月取一次月末，第一次会取到 10 月 31 日，当天没有评分。使用 `frequency="signal"` 则取 9 月 30 日，当天有 5,594 只股票有评分。这个规则适用于原始的稀疏预测日期，请勿事先向前填充评分。

### 怎样理解退市和缺失记录

论文第 3199–3200 页说明，历史图像窗口内发生上市或退市时舍弃该图像。这个规则只涉及生成预测的历史数据。正文没有说明分组后股票在持有期内退市时如何结算。核算时应核对收益数据是否已经包含退市回报，不能仅凭下月末缺行就删除上月的成员或把收益填为零。

本样例有 12 个月末。按 `asset` 比较 11 对相邻月末，有 288 条记录在本月末存在、下月末缺行，这些记录的本月 `cnn_score_i20_r20` 均为空。预测缓存只覆盖有可评估标签的样本，研究时需要检查这项筛选对样本的影响。缺行本身不能证明发生了退市。

## 数据范围

| 项目 | 内容 |
| --- | --- |
| 时间区间 | 2014-07-01 至 2015-06-30 |
| 记录日期数 | 252 |
| 证券数 | 6,130 个不同的 CRSP 永久证券编号（PERMNO） |
| 总行数 | 1,449,322 |
| 列数 | 16：原六列、市值一列、九组 CNN 因子列 |
| 文件大小 | 26,674,334 字节，约 25.4 MiB |
| 排序 | 记录日、PERMNO 数值升序 |

“全量”指服务器 reproduction 当前清洗日表在此区间内的全部记录。其日表主要保留 NYSE、AMEX、NASDAQ 记录，并保留覆盖证券的退市收益记录。本样例没有按预测是否存在、市值大小或是否持续上市筛选行，也没有要求每只证券覆盖全年。

每行对应原日表已有的一个证券、一个记录日，不展开“所有证券 × 所有日期”。包括 322 条原交易所代码为 `X` 的退市收益记录；这些也按原记录日期保留。

## 字段

| 字段 | Parquet 类型 | 本样例中的定义 |
| --- | --- | --- |
| `timestamp` | `timestamp[us, America/New_York]` | 记录日纽约时间 `16:00` 的观察时刻，自动反映夏令时 |
| `asset` | `string` | CRSP 的 PERMNO 字符串，例如 `10001`，不是 ticker |
| `quantity` | `float64` | 全部为 `0`，没有持仓 |
| `price` | `float64` | 原始 CRSP `DlyClose`，单位为美元/股，未经复权 |
| `buy_amount` | `float64` | 全部为 `0`，没有买入金额 |
| `sell_amount` | `float64` | 全部为 `0`，没有卖出金额 |
| `market_cap` | `float64` | 对应记录日的证券市值，单位为美元 |
| `cnn_score_i{W}_r{H}` | `float64` | 对应 CNN 实验五个模型的平均上涨概率，范围为 `[0, 1]` |

`16:00` 是本表统一的观察时刻，价格在此时已知。提前收市的日期仍在 `16:00` 观察，不表示该日实际收市时间为 `16:00`。使用纽约时区分析，可以保持日期与源日表一致。

源日表的 `market_cap` 单位是千美元，本样例统一乘以 `1000` 转成美元。`price` 保留源 `close`，不以报价字段替代缺失收盘成交价；它与 CNN 构图时使用的总收益调整价格具有不同含义。

### 九组 CNN 因子

`I` 后的数字表示输入图像包含的历史交易日数；`R5`、`R20`、`R60` 对应复现项目的周、月、季预测目标。此项目使用下一自然周、月、季度期末的收益标签，不保证恰好是未来 5、20、60 个交易日。

每个分数先对五个模型各自的 logit 求 sigmoid，再对五个概率取算术平均，与 reproduction 已有回测的定义一致。

| 列名 | 历史图像长度 | 预测记录频率 | 有值行数 |
| --- | --- | --- | ---: |
| `cnn_score_i5_r5` | 5 个交易日 | 每周最后一个市场交易日 | 298,202 |
| `cnn_score_i5_r20` | 5 个交易日 | 月末市场交易日 | 68,589 |
| `cnn_score_i5_r60` | 5 个交易日 | 季末市场交易日 | 22,638 |
| `cnn_score_i20_r5` | 20 个交易日 | 每周最后一个市场交易日 | 296,857 |
| `cnn_score_i20_r20` | 20 个交易日 | 月末市场交易日 | 68,308 |
| `cnn_score_i20_r60` | 20 个交易日 | 季末市场交易日 | 22,559 |
| `cnn_score_i60_r5` | 60 个交易日 | 每周最后一个市场交易日 | 293,237 |
| `cnn_score_i60_r20` | 60 个交易日 | 月末市场交易日 | 67,482 |
| `cnn_score_i60_r60` | 60 个交易日 | 季末市场交易日 | 22,284 |

### 缺失值

- `price` 有 23,270 行缺失，`market_cap` 有 786 行缺失，均保留为 `NULL`。
- CNN 只在原实验保存预测的证券和日期上有值。其他日期、历史窗口不满足要求或未进入缓存的证券记录保留 `NULL`，不填零、不前向填充。
- 原预测缓存仅覆盖原项目筛选出的可评估标签样本。缺少缓存预测的证券日仍保留在本表，不据此缩小全量日记录范围。
- `quantity`、`buy_amount`、`sell_amount` 的零值是明确的样例设定，与行情和因子的缺失值含义不同。`fees` 未提供，现有账户计算按零费用处理。

## 读取示例

在项目根目录读取数据，并自行选择所需字段：

```python
import pyarrow.parquet as pq

table = pq.read_table("docs/example2.parquet")
factor_data = table.select(
    ["timestamp", "asset", "price", "market_cap", "cnn_score_i20_r20"]
)
```

验证当前账户接口能接收这份表时，明确使用纽约时区：

```python
from portalyze import Portfolio

p = Portfolio(
    "docs/example2.parquet",
    initial_cash=100_000,
    timezone="America/New_York",
)
p.calculate.equity()  # 252 日，持仓市值为 0，总资产始终为 100000
```

## 来源与核对

源服务器为 `zufe3302`，项目根目录为 `/home/busanbusi/Desktop/reproduction`。使用的文件为：

- 日表：`data/parquet/crsp_daily/2014.parquet`、`2015.parquet`。
- 样本索引：`data/image/iW_rH/2014/labels_H.csv`、`2015/labels_H.csv`。
- 五模型预测：`result/main/iW_rH/predictions/logits_2014.npy`、`logits_2015.npy`。
- 样本与预测元数据：对应的 `dataset.json`、`manifest.json`、`progress_年份.json`。

先按原评估代码相同的标签过滤规则恢复每个年度预测数组的行序，再计算概率，按 `(PERMNO, end_date)` 对齐日表。核对了全部 18 份样本索引的 SHA-256、年度预测数组形状与进度计数、预测有限性及连接主键。全部预测记录都能匹配区间内的源日表，连接保留所有日表行。最终文件重新读取后，全部主键、价格、市值及九列有效预测均与提取来源逐行一致，主键无重复。使用现有 `Portfolio.calculate.equity()` 完整读取也已通过：252 日的现金和总资产始终为初始资金，持仓市值与日收益均为零。

Parquet 的 schema metadata 中，`portalyze.example2` 保存各来源文件路径、大小和 SHA-256、九组模型的来源信息及本样例约定；各列 metadata 保存单位与定义。可读取这些信息追溯来源：

```python
import json
import pyarrow.parquet as pq

metadata = pq.read_schema("docs/example2.parquet").metadata
sources = json.loads(metadata[b"portalyze.example2"])
```
