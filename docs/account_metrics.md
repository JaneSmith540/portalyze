# 账户指标

所有指标使用同一条每日账户总资产序列。先根据 [宇宙表快照](universe_table.md) 重建现金和持仓市值，再计算每日收益和绩效指标。

## 低代码调用

```python
from portalyze import Portfolio

p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
p.calculate.summary()
```

汇总是一个普通 Python 字典，也可以分别取需要的指标：

```python
p.calculate.returns()  # 累计收益率
p.calculate.volatility()  # 年化波动率
p.calculate.sharpe()  # 夏普比率
p.calculate.calmar()  # 卡玛比率
p.calculate.equity()  # 每日账户明细，PyArrow Table
```

查找用法：`p.list()` 看模块，`p.calculate.list()` 看计算功能，`p.calculate.list("sharpe")` 看具体参数。目录提供功能说明和调用示例，计算由对应的方法执行。

## 自定义特征

`feature(asset, transform)` 按标的计算自定义特征。这里用 `STOCK_A` 最近两条价格记录计算移动平均。

```python
ma2 = p.calculate.feature("STOCK_A", lambda rows: rows["price"].rolling(2).mean())
```

`transform` 接收一个标的的 Pandas DataFrame，索引为按时间升序排列的 `timestamp`。它返回一个与输入索引相同的 Pandas Series。宇宙表需提供 `timestamp`、`asset` 和函数读取的字段，例如 `price`。

传入 `"*"` 时，库对每个标的分别执行同一个函数。可以直接传入 `lambda`。

```python
ma5 = p.calculate.feature("*", lambda rows: rows["price"].rolling(5).mean())
```

也可以先定义函数，再传入函数名 `t`，结果相同。

```python
def t(rows):
    return rows["price"].rolling(5).mean()


ma5 = p.calculate.feature("*", t)
```

单个标的的结果以 `timestamp` 为索引，所有标的的结果以 `(timestamp, asset)` 为索引。两种结果都是 Pandas Series，可继续参与计算。`rolling(5)` 取每个标的最近五条观测，库保留输入和结果中的缺失值。

### 处理自定义特征中的缺失值

`p.feature()` 是 `p.calculate.feature()` 的简写。假设标的 A 连续三天的评分为 `[2, 空值, 4]`，可以直接用 Pandas 选择补值方式。

```python
from datetime import datetime

import pyarrow as pa

from portalyze import Portfolio

table = pa.table(
    {
        "timestamp": [datetime(2026, 1, day) for day in (5, 6, 7)],
        "asset": ["A"] * 3,
        "score": [2.0, None, 4.0],
    }
)
demo = Portfolio(table, initial_cash=100_000)

score = demo.feature("*", lambda rows: rows["score"])  # [2, 空值, 4]
zero = score.fillna(0)  # [2, 0, 4]
past = demo.feature("*", lambda rows: rows["score"].ffill())  # [2, 2, 4]
linear = demo.feature(
    "*", lambda rows: rows["score"].interpolate(method="time", limit_area="inside")
)  # [2, 3, 4]
```

使用 `"*"` 时，把前向填充和插值写在传给 `feature()` 的函数里，让每个标的只用自己的数据补值。以上操作不会改写原始宇宙表。

`ffill()` 沿用上一次有效评分。`interpolate(method="time", limit_area="inside")` 按时间间隔填补两个有效评分之间的空值，保留首尾的空值。这个例子用第三天的评分推算第二天的值，因此不能用它生成第二天的回测信号。

**补值的时机会影响计算结果。** 以两天的移动平均为例，先补输入时，第二天的平均分为 `(2 + 0) / 2 = 1`。先算平均时，每个窗口都凑不齐两个有效评分，所以三个结果都为空。

```python
# 先补输入，再求平均，得到 [空值, 1, 2]
before = demo.feature("A", lambda rows: rows["score"].fillna(0).rolling(2).mean())

# 先求平均，再补结果，得到 [0, 0, 0]
after = demo.feature("A", lambda rows: rows["score"].rolling(2).mean()).fillna(0)
```

## 频率与各期收益

`frequency` 默认 `1d`。按 `Portfolio` 的时区划分日期，同一天多只股票或多个时点只计一天。没有记录的日期不补数据。

| 频率 | 如何选择期末 |
| --- | --- |
| `Nd`，N 为正整数 | 从首个观测日连续计数。`5d` 取第 5、10、15 天，`20d` 取第 20、40、60 天 |
| `1m` | 按年份和自然月取当月最后一个观测日。月末休市时取表中当月最后一条记录对应的日期。整月无记录则跳过 |

在[真实行情样例](example2.md)中，按纽约时间计算，2014 年 7 月有 22 个观测日。`20d` 第一期止于 7 月 29 日，`1m` 第一期止于 7 月 31 日，与 `cnn_score_i20_r20` 首次出现评分的日期一致。做因子分析时只能使用当时已经发布的评分。

下面使用[账户样例](universe_table.md#parquet-与-csv-样例)。

```python
p.dates(frequency="2d")  # 样例返回 12 月 2、4、7 日
p.dates(frequency="2d", include_partial=False)  # 只返回 12 月 2、4 日
p.equity(frequency="2d")  # 每两日的期末账户和本期收益率
```

`p.dates()` 是 `p.view.dates()` 的简写，返回按日期升序排列的 `date` 元组。只要求有 `timestamp` 列，因子为空的日期也参与计数。默认保留末日，即使数据在月中结束。

传入 `include_partial=False` 时，固定间隔只保留满 N 日的周期。按自然月时，看到后续月份的记录或当月最后一个自然日的记录才确认该月结束。库不推断交易所休市日。比如数据停在 3 月 29 日，默认保留这一天。选择只看已确认的月末时，需要看到 4 月的记录才能确认 3 月 29 日是表中的 3 月末。

`p.equity()` 先用全部快照还原每日账户，再按频率取期末数据。现金、持仓市值、总资产取期末值，`return` 用本期末总资产除以上期末总资产再减 1。首期以初始现金为基准，最后不足一期也计算到末日。

账户样例共 5 个观测日，`frequency="2d"` 会得到以下结果。

| 期末日期 | 期末总资产 | 本期收益率的计算 |
| --- | ---: | --- |
| 2026-12-02 | 99,895 | `99895 / 100000 - 1` |
| 2026-12-04 | 100,090 | `100090 / 99895 - 1` |
| 2026-12-07 | 100,090 | `100090 / 100090 - 1` |

12 月 3 日卖出的款项仍计入第二期。切换频率不会修改原表或每日账户。收益、波动率、夏普、回撤、卡玛及汇总仍按原来的每日账户计算，`annualization` 单独控制年化。演示入口 `p.plot.equity()` 和 `p.plot.report()` 的 `frequency` 仅改变展示周期和点数。

## 按日期统计

`returns()`、`volatility()`、`sharpe()`、`max_drawdown()`、`calmar()` 和 `summary()` 都支持 `start_time` 和 `end_time`。可以传入 `YYYY-MM-DD` 字符串或 Python 的 `date` 对象。起止日都包含在内，日期按 Portfolio 设置的时区判断。只传一端时，只限制对应的边界。两端都省略时，统计全区间。

```python
from datetime import date

p.calculate.summary(start_time=date(2026, 12, 2), end_time="2026-12-04")
p.calculate.sharpe(end_time="2026-12-04")
```

库先用完整的宇宙表重建账户，再选择区间内的日末资产。区间前最后一个日末资产是计算起点，如果没有更早的观测，则以初始现金为起点。例如，区间前最后一次日末资产为 100，区间首日为 110，首日收益就是 10%。最大回撤从同一个起点开始记录峰值。

日期无效、开始日期晚于结束日期、区间内没有观测，或起点资产不为正时，计算会抛出 `ValueError`。

## 计算口径

设 `V_t` 为当日末总资产，`V_0` 为统计区间的起点资产，`A` 为每年观测数，默认 252，`n` 为区间内有效日末观测数：

| 指标 | 口径 |
| --- | --- |
| 每日收益 | `r_t = V_t / V_(t-1) - 1`，首日使用 `V_0` 作为前一日资产 |
| 累计收益 | `V_n / V_0 - 1` |
| 复合年化收益 | `prod(1 + r_t) ** (A / n) - 1` |
| 年化波动率 | 每日收益的样本标准差（`ddof=1`）乘 `sqrt(A)` |
| 夏普 | 每日超额收益均值除以其样本标准差，再乘 `sqrt(A)` |
| 最大回撤 | 当日资产相对区间内截至当天最高资产的最小变动比例，`V_0` 也参与峰值计算，返回负数或零 |
| 卡玛 | 复合年化收益除以最大回撤的绝对值 |

以上遵循 [Empyrical 的常用收益与风险统计口径](https://github.com/quantopian/empyrical/blob/master/empyrical/stats.py)。指标计算需要相应的样本数量和分母条件：少于两日时波动率、夏普返回 `None`；零波动时夏普返回 `None`；最大回撤为零时卡玛返回 `None`。

无风险利率默认为 0。`risk_free_rate` 接受年化有效利率，例如 `0.02` 表示 2%，先按 `(1 + risk_free_rate) ** (1 / A) - 1` 换算为每个观测期利率，再计算超额收益。

```python
p.calculate.sharpe(risk_free_rate=0.02, annualization=252)
p.calculate.returns(annualized=True, annualization=252)
p.calculate.summary(annualization=365, risk_free_rate=0.02)
```

收益和波动率返回小数，例如 `0.0009` 表示 `0.09%`；夏普和卡玛为无量纲比率。

汇报时可以使用 Python 的百分比格式：

```python
print(f"累计收益率：{p.calculate.returns():.2%}")  # 样例显示 0.09%
```

Notebook 中的收益、年化收益、波动率和回撤采用百分比展示，夏普和卡玛采用比率展示。每日账户明细的 `return` 列使用小数，便于继续计算。

## 数据与边界

- 默认每年 252 个日收益适用于常见股票研究设定；按自然日连续观察的市场可改为 365。交易日历和年化参数由用户按研究口径提供。
- 观测序列由用户提供的交易日快照组成，空仓日通过零持仓快照计入。短期样例的年化结果用于核对算法。
- 账户末日可以归零，收益率序列截止于归零日；继续计算后续日收益时，校验会提示分母为零。
- 输入校验覆盖有限数值、持仓完整性和年化计算范围，异常信息说明需要核对的字段或参数。
- 对象首次计算时读取并校验数据，后续指标复用同一份结果；更换文件内容后应重新创建对象。
