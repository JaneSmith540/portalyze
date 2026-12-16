# example2：真实日行情与 CNN 因子样例

[example2.parquet](example2.parquet) 包含真实日行情、市值和九列因子评分。可用 `p.research.group_by_factor()` 检查评分分布、分组名单和档内权重。指定 `weight_by="market_cap"` 时，只有分组日入选股票需要有效市值，详见[档内权重](universe_table.md#档内权重)。

- `price` 是未经复权的收盘价，部分记录为空。表中没有复权价、总收益率或退市结算标记。要直接运行分组收益示例，请用[模拟数据](examples/factors.csv)和[配套脚本](examples/factor_portfolios.py)。
- `quantity`、`buy_amount`、`sell_amount` 全为 `0`，用账户接口计算会得到全现金账户。实际持仓和交易的填写方式见[账户样例](universe_table.md#parquet-与-csv-样例)。

## 数据范围

| 项目 | 内容 |
| --- | --- |
| 时间区间 | 2014-07-01 至 2015-06-30 |
| 记录日期数 | 252 |
| 证券数 | 6,130 个不同的 CRSP 永久证券编号（PERMNO） |
| 总行数 | 1,449,322 |
| 列数 | 16（六个账户字段、市值和九组 CNN 因子） |
| 文件大小 | 26,674,334 字节，约 25.4 MiB |
| 排序 | 记录日、PERMNO 数值升序 |

样例保留了提取时 reproduction 清洗日表在此区间内的全部记录。其日表主要保留 NYSE、AMEX、NASDAQ 记录，并保留覆盖证券的退市收益记录。本样例没有按预测是否存在、市值大小或是否持续上市筛选行，也没有要求每只证券覆盖全年。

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

在项目根目录运行，使用纽约时区让分组日期与源日表一致。预览和分组都可以省略初始现金。

```python
from portalyze import Portfolio

p = Portfolio("docs/example2.parquet", timezone="America/New_York")
print(p.head())
```

## 来源与核对

源服务器为 `zufe3302`，项目根目录为 `/home/busanbusi/Desktop/reproduction`。使用的文件为：

- 日表：`data/parquet/crsp_daily/2014.parquet`、`2015.parquet`。
- 样本索引：`data/image/iW_rH/2014/labels_H.csv`、`2015/labels_H.csv`。
- 五模型预测：`result/main/iW_rH/predictions/logits_2014.npy`、`logits_2015.npy`。
- 样本与预测元数据：对应的 `dataset.json`、`manifest.json`、`progress_年份.json`。

先按原评估代码相同的标签过滤规则恢复每个年度预测数组的行序，再计算概率，按 `(PERMNO, end_date)` 对齐日表。核对了全部 18 份样本索引的 SHA-256、年度预测数组形状与进度计数、预测有限性及连接主键。全部预测记录都能匹配区间内的源日表，连接保留所有日表行。最终文件重新读取后，全部主键、价格、市值及九列有效预测均与提取来源逐行一致，主键无重复。用纽约时区和正数初始资金调用 `p.calculate.equity()`，252 日的现金和总资产始终为初始资金，持仓市值与日收益均为零。

Parquet 的 schema metadata 中，`portalyze.example2` 保存各来源文件路径、大小和 SHA-256、九组模型的来源信息及本样例约定；各列 metadata 保存单位与定义。可读取这些信息追溯来源：

```python
import json
import pyarrow.parquet as pq

metadata = pq.read_schema("docs/example2.parquet").metadata
sources = json.loads(metadata[b"portalyze.example2"])
```
