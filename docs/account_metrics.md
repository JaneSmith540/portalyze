# 账户指标

所有指标使用同一条每日账户总资产序列。先根据 [宇宙表快照](universe_table.md) 重建现金和持仓市值，再计算收益，避免把成交盈亏直接当作每日收益。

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

查找用法：`p.list()` 看模块，`p.calculate.list()` 看计算功能，`p.calculate.list("sharpe")` 看具体参数。目录查询不会读取文件或执行计算。

## 计算口径

设 `V_t` 为当日末总资产，`V_0` 为初始现金，`A` 为每年观测数，默认 252，`n` 为输入中有效日末观测数：

| 指标 | 口径 |
| --- | --- |
| 每日收益 | `r_t = V_t / V_(t-1) - 1`；首日也计入，以初始现金为基线 |
| 累计收益 | `V_n / initial_cash - 1` |
| 复合年化收益 | `prod(1 + r_t) ** (A / n) - 1` |
| 年化波动率 | 每日收益的样本标准差（`ddof=1`）乘 `sqrt(A)` |
| 夏普 | 每日超额收益均值除以其样本标准差，再乘 `sqrt(A)` |
| 最大回撤 | 当日资产相对历史最高资产的最小变动比例；初始现金也参与峰值计算，返回负数或零 |
| 卡玛 | 复合年化收益除以最大回撤的绝对值 |

以上遵循 [Empyrical 的常用收益与风险统计口径](https://github.com/quantopian/empyrical/blob/master/empyrical/stats.py)。本库显式区分无定义结果和零：少于两日时波动率、夏普返回 `None`；零波动时夏普返回 `None`；没有回撤时卡玛返回 `None`。`None` 不是零风险或零收益的承诺。

无风险利率默认为 0。`risk_free_rate` 接受年化有效利率，例如 `0.02` 表示 2%，先按 `(1 + risk_free_rate) ** (1 / A) - 1` 换算为每个观测期利率，再计算超额收益。

```python
p.calculate.sharpe(risk_free_rate=0.02, annualization=252)
p.calculate.returns(annualized=True, annualization=252)
p.calculate.summary(annualization=365, risk_free_rate=0.02)
```

收益和波动率返回小数，例如 `0.0009` 表示 `0.09%`；夏普和卡玛没有百分比单位。

## 数据与边界

- 默认每年 252 个日收益适用于常见股票研究设定；按自然日连续观察的市场可改为 365。库不会根据几个日期猜测市场日历。
- 非交易日不自动补零；应提供希望纳入计算的全部交易日。短期样例的年化结果仅用于核对算法，不代表长期表现。
- 账户末日可以归零；若归零后仍有后续观测，收益率需要除以零，会明确报错。
- 年化溢出、非有限值、缺失持仓等输入问题会报错，不能用无穷大或无声填零掩盖。
- 对象首次计算时读取并校验数据，后续指标复用同一份结果；更换文件内容后应重新创建对象。
