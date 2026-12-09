# 测试与数据样例

## 因子分组样例

[factor_universe_example.parquet](factor_universe_example.parquet) 用于实际调用因子等权分组功能。每行是一只标的在一个分组时点的观测，不是一笔买卖。

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `date` | `date32` | 分组或形成日期 |
| `asset` | `string` | 标的代码 |
| `score` | `float64` | 用来排序分组的因子值 |

样例包含 `2026-12-01` 和 `2026-12-02` 两期，每期都是 `STOCK_01` 至 `STOCK_20` 共 20 个标的。第一期 `score` 为 1 至 20，第二期为 20 至 1，因此同一标的在两期所属的组会变化。

在项目根目录准备环境后，直接运行：

```powershell
uv sync --locked --group dev
uv run --locked python docs/examples/equal_weight_grouping.py
```

对应的最小调用是：

```python
from portalyze import Portfolio

p = Portfolio("test/factor_universe_example.parquet")
g = p.group_by_factor(factor="score", groups=10)
print(g.calculate.summary())
print(g.calculate.weights())
```

### 可手算的初始分配

各期独立排序，第 1 组是因子最低的组，第 10 组最高：

| 日期 | 组 | 组内标的 | 组的账户权重 | 每个标的的账户权重 |
| --- | ---: | --- | ---: | ---: |
| 2026-12-01 | 1 | STOCK_01、STOCK_02 | 0.1 | 0.05 |
| 2026-12-01 | 10 | STOCK_19、STOCK_20 | 0.1 | 0.05 |
| 2026-12-02 | 1 | STOCK_19、STOCK_20 | 0.1 | 0.05 |
| 2026-12-02 | 10 | STOCK_01、STOCK_02 | 0.1 | 0.05 |

省略 `initial_cash` 时，总账户归一化为 1。十组各分配 `1/10=0.1`，每组两个标的，所以组内权重为 `1/2=0.5`，占总账户的权重为 `0.1/2=0.05`。

传入 `initial_cash=100_000` 时，权重保持不变，每组初始分配 `10000`，每个标的分配 `5000`。

当前只支持 `weighting="equal"`，也是默认值。组数不能整除标的数时，多出的标的依次分给较低组；各组仍各占账户的相同比例。并列因子按标的代码稳定排序，不受原表行顺序影响。

### 返回表的字段

两个计算入口都返回 PyArrow Table：

| 入口 | 字段 |
| --- | --- |
| `g.calculate.summary()` | `date`、`group`、`asset_count`、`weight`、`allocation`、`factor_min`、`factor_max`、`mode` |
| `g.calculate.weights()` | `date`、`asset`、`factor_value`、`group`、`within_group_weight`、`weight`、`allocation`、`mode` |

`summary()` 的 `weight` 是整个组占账户的比例；`weights()` 的 `weight` 是某个标的占账户的比例。`allocation` 是对应的初始资金份额，`mode` 为 `normalized` 或 `cash`；返回的 `date` 使用 ISO 日期或时间字符串。

当前计算的是各形成时点的**初始分配**，不推断期间权重漂移、交易、跨批次资金安排或收益。日级净值、回撤及实际图表需要后续收益或估值数据与对应规则。

## 宇宙表样例

[universal_table_example.parquet](universal_table_example.parquet) 是一份可实际读取的 Parquet 数据样例，包含三条虚构记录，分别覆盖盈利、亏损和持平。

这是保留的历史讨论样例，尚未接入真实买卖盈亏分析，也不是当前因子分组的输入样例。本样例约定：一行是一笔数量匹配、已经完成的多头买卖。`period_start` 和 `period_end` 分别表示实际买入、卖出时间，`buy_price` 和 `sell_price` 是对应成交价格。

### 字段

| 字段 | Parquet 读回类型 | 样例中的含义 |
| --- | --- | --- |
| `period_start` | `timestamp[us, tz=Asia/Shanghai]` | 实际买入时间 |
| `period_end` | `timestamp[us, tz=Asia/Shanghai]` | 实际卖出时间，晚于买入时间 |
| `asset` | `string` | 虚构标的的唯一代码 |
| `buy_price` | `float64` | 买入成交价，单位为人民币元/股，正数 |
| `sell_price` | `float64` | 卖出成交价，单位为人民币元/股，正数 |
| `quantity` | `float64` | 与这组买卖价格对应的数量，单位为股，正数 |

六列均不包含空值。数量使用 `float64`，便于后续讨论小数数量的资产；本例中的数量均为整数股数。时间使用上海时区，不混用无时区时间。

### 样例记录

下表时间均为 `Asia/Shanghai`：

| period_start | period_end | asset | buy_price | sell_price | quantity |
| --- | --- | --- | ---: | ---: | ---: |
| 2026-12-01 09:30 | 2026-12-02 15:00 | STOCK_A | 10.00 | 10.20 | 600 |
| 2026-12-01 09:30 | 2026-12-02 15:00 | STOCK_B | 20.00 | 19.80 | 150 |
| 2026-12-03 09:30 | 2026-12-04 15:00 | STOCK_C | 30.00 | 30.00 | 100 |

### 账户初始资金

初始资金独立于表格。以下是这份历史样例手算账户金额所用的设定：

```python
initial_cash = 100_000.0  # 人民币元，与表中价格币种一致
```

这是金额计算的讨论示意；当前 `Portfolio` 省略初始现金时使用归一化总账户 1。初始现金不写入 Parquet 的列或元数据；文件也不包含 `cash`、`weight_start` 或 `asset_return` 列。

### 可手算的结果与适用范围

样例假设不计手续费、税费、滑点，没有入金、出金、借款或其他持仓。按 `(sell_price - buy_price) * quantity` 计算，三笔已实现盈亏分别为 `120`、`-30`、`0` 元，合计 `90` 元。初始资金 `100000` 元时，全部平仓后的账户金额为 `100090` 元。

价格按 `float64` 存储，后续数值测试应使用合适的浮点比较容差。

这三条记录可以作为已实现盈亏计算的样例。持有期间的净值曲线、波动率和最大回撤还需要期间估值数据，不能只用买卖端点价格还原。

### 查看文件

准备好开发环境后，在项目根目录执行以下命令，可以使用 PyArrow 查看样例：

```powershell
uv run --locked python -c "import pyarrow.parquet as pq; print(pq.read_table('test/universal_table_example.parquet'))"
```

PyArrow 是当前读取 Parquet 使用的运行依赖。Parquet 是二进制文件，在 GitHub 上查看具体内容时可以对照本页的字段和记录说明。

PyArrow 的文本预览使用带 `Z` 的 UTC 时间显示数值，字段类型仍保留 `Asia/Shanghai` 时区。例如 `01:30Z` 对应表中上海时间 `09:30`。

## 已有自动化测试

`test_equal_weight_grouping.py` 直接调用 `Portfolio`，读取真实分组样例，核对各期分组、初始资金分配及错误输入：

```powershell
uv run --locked pytest test/test_equal_weight_grouping.py -v
```

`submission-policy.test.cjs` 用于验证 Issue/PR 提交规范的校验与自动关闭逻辑：

```powershell
node --test test/submission-policy.test.cjs
```

旧买卖记录样例继续用于讨论后续数据约定。Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。
