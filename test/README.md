# 测试与数据样例

## 先运行一个真实例子

在项目根目录准备带绘图依赖的环境并运行账户分析与绘图业务测试：

```powershell
uv sync --locked --group dev --extra plot
uv run --locked pytest -v
```

[test_account_analysis.py](test_account_analysis.py) 读取真正的 [Parquet 样例](../docs/exampla.parquet) 和 [CSV 样例](../docs/exampla.csv)，调用 `Portfolio` 的公开功能，再把结果和手算结果比较。`PASSED` 表示该项符合预期，`FAILED` 会显示预期值和实际值。

[test_plot.py](test_plot.py) 使用小型 PyArrow 表核对 Series 日期索引、同日取最后一条、缺失值保留，以及 Pandas 与 Matplotlib 的接口。

## 宇宙表样例

统一样例提供内容相同的 [Parquet](../docs/exampla.parquet) 和 [CSV](../docs/exampla.csv)，包含 8 行、5 个交易日的虚构持仓快照，覆盖买入、持续持有、卖出和平仓后全现金日期。CSV 便于直接查看和评审。

六个必需字段 `timestamp`、`asset`、`quantity`、`price`、`buy_amount`、`sell_amount` 的定义、单位、填写规则、表外必填参数 `initial_cash` 和手算依据，统一见 [宇宙表输入约定](../docs/universe_table.md)。`price` 是所选时点价格，样例统一采用 `close`；也可按研究口径使用 `open` 等价格。业务测试共用这份字段定义和样例。

样例最后一行记录 12 月 7 日的全现金状态，用来把该日纳入分析。各字段填写原因及连续空仓记录方法见 [空仓日用法](../docs/universe_table.md#空仓日怎样记录)。

## 怎么读测试

一项测试通常分三步，文件里都有中文注释：

1. 准备：给定宇宙表和初始资金。
2. 调用：执行用户平时会用的函数。
3. 核对：用 `assert` 说明什么结果才算正确。

例如，这份文件的初始资金为 100000，最后一天全现金 100090，因此收益率应为 0.0009：

```python
import pytest

from portalyze import Portfolio

p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
assert p.calculate.returns() == pytest.approx(0.0009)
```

`pytest.approx` 允许浮点计算产生很小的误差。`with pytest.raises(ValueError)` 用来核对输入校验产生的预期异常。

## 核对哪些行为

- 实际 CSV 和 Parquet 的每日现金、持仓市值、总资产与最终收益，两种格式的计算结果逐项对照。
- 用三天可手算数据核对波动率、夏普、卡玛及初始资金参与的最大回撤。
- 持续持有、日内多次交易、实际成交金额、时点估值、费用、清仓和全现金日期。
- 时区、列完整性、持仓完整性、记录唯一性、空表和数值范围校验。
- CSV 的空价格、前导零标的代码、日期解析及纳秒时点。
- 零波动、回撤为零、单日样本等情况下的指标返回约定。
- 绘图序列的日期、缺失值和 Pandas / Matplotlib 兼容性。

计算公式见 [账户指标](../docs/account_metrics.md)。

## 其他检查

现有 `submission-policy.test.cjs` 验证 Issue/PR 提交规范：

```powershell
node --test test/submission-policy.test.cjs
```

Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。
