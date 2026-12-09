# 测试与数据样例

## 先运行一个真实例子

在项目根目录准备环境并运行测试：

```powershell
uv sync --locked --group dev
uv run --locked pytest test/test_account_analysis.py -v
```

[test_account_analysis.py](test_account_analysis.py) 会读取真正的 [docs/exampla.parquet](../docs/exampla.parquet)，调用 `Portfolio` 的公开功能，再把结果和手算结果比较。`PASSED` 表示该项符合预期，`FAILED` 会显示预期值和实际值。

## 怎么读测试

一项测试通常分三步，文件里都有中文注释：

1. 准备：给定宇宙表和初始资金。
2. 调用：执行用户平时会用的函数。
3. 核对：用 `assert` 说明什么结果才算正确。

例如，这份文件的初始资金为 100000，最后一天全现金 100090，因此收益率应为 0.0009：

```python
p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
assert p.calculate.returns() == pytest.approx(0.0009)
```

`pytest.approx` 允许浮点计算产生很小的误差。写 `with pytest.raises(ValueError)` 则表示这份错误输入应该被拒绝；报错是这项测试预期的行为。

## 核对哪些行为

- 实际 Parquet 的每日现金、持仓市值、总资产和最终收益。
- 用三天可手算数据核对波动率、夏普、卡玛及初始资金参与的最大回撤。
- 持有不交易、日内多次交易、成交金额与估值价不同、费用、清仓和全现金日期。
- 时区、缺列、缺失持仓、重复记录、空表和非有限值等输入问题。
- 零波动、没有回撤、只有一天等无法定义部分指标的情况。

快照字段和样例预览统一见 [宇宙表输入约定](../docs/universe_table.md)，公式见 [账户指标](../docs/account_metrics.md)。

## 其他检查

现有 `submission-policy.test.cjs` 验证 Issue/PR 提交规范：

```powershell
node --test test/submission-policy.test.cjs
```

Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。
