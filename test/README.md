# 测试与数据样例

## 宇宙表样例

[universal_table_example.parquet](universal_table_example.parquet) 是一份可实际读取的 Parquet 数据样例，包含三条虚构记录，分别覆盖盈利、亏损和持平。

本样例约定：一行是一笔数量匹配、已经完成的多头买卖。`period_start` 和 `period_end` 分别表示实际买入、卖出时间，`buy_price` 和 `sell_price` 是对应成交价格。这里只说明样例含义，正式输入协议仍可根据实际宇宙表继续调整。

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

初始资金独立于表格，是 `analyze_parquet` 的必填参数。这个样例配套使用：

```python
initial_capital = 100_000.0  # 人民币元，与表中价格币种一致
```

初始资金必须是正的有限数，单位与表中价格币种一致。它不写入 Parquet 的列或元数据；文件也不包含 `cash`、`weight_start` 或 `asset_return` 列。

在项目根目录准备好开发环境后，可以直接调用分析函数：

```python
from portalyze import analyze_parquet

result = analyze_parquet(
    "test/universal_table_example.parquet",
    initial_capital=100_000.0,
)
```

### 可手算的结果与适用范围

样例假设不计手续费、税费、滑点，没有入金、出金、借款或其他持仓。按 `(sell_price - buy_price) * quantity` 计算，三笔已实现盈亏分别为 `120`、`-30`、`0` 元，合计 `90` 元。初始资金 `100000` 元时，全部平仓后的账户金额为 `100090` 元，总收益率为 `0.0009`，即 `0.09%`。

价格按 `float64` 存储，后续数值测试应使用合适的浮点比较容差。

分析函数汇总用户提供的已有成交记录，不重演成交，也不检查当时资金或保证金是否足够。价格和初始资金须由调用者保证使用同一币种。额外业务列可以保留，但不参与当前计算；记录不会自动去重。无法得到有限计算结果的输入会被明确拒绝。

这三条记录可以作为已实现盈亏计算的样例。持有期间的净值曲线、波动率和最大回撤还需要期间估值数据，不能只用买卖端点价格还原。

### 查看文件

先在项目根目录执行 `uv sync --locked --group dev`，然后可以使用以下命令查看原始样例：

```powershell
uv run --locked python -c "import pyarrow.parquet as pq; print(pq.read_table('test/universal_table_example.parquet'))"
```

PyArrow 是分析函数读取 Parquet 使用的运行依赖。Parquet 是二进制文件，在 GitHub 上查看具体内容时可以对照本页的字段和记录说明。

PyArrow 的文本预览使用带 `Z` 的 UTC 时间显示数值，字段类型仍保留 `Asia/Shanghai` 时区。例如 `01:30Z` 对应表中上海时间 `09:30`。

## 已有自动化测试

### Python 业务测试

[test_parquet_analysis.py](test_parquet_analysis.py) 直接调用公共函数 `analyze_parquet`，读取真实样例并核对结果，也检查空表和错误输入的处理：

```powershell
uv run --locked pytest -v
```

只运行第一个真实样例测试：

```powershell
uv run --locked pytest test/test_parquet_analysis.py::test_analyze_example_parquet -v
```

第一次接触测试时，可以从 [测试入门](../docs/testing_guide.md) 开始，按“准备、调用、核对”三个步骤阅读。

### 提交规范测试

`submission-policy.test.cjs` 用于验证 Issue/PR 提交规范的校验与自动关闭逻辑：

```powershell
node --test test/submission-policy.test.cjs
```

Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。业务测试使用的初始资金、时间和数据口径应与本页约定保持一致。
