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
