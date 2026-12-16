# 测试与数据样例

## 运行测试

在项目根目录准备环境并运行全部 pytest 测试。

```powershell
uv sync --locked --group dev
uv run --locked pytest -q
```

也可以单独运行下面的样例测试。`-v` 会列出每项测试的名称和结果。

## 因子研究

```powershell
uv run --locked pytest test/test_research_performance.py -v
```

[分组收益测试](test_research_performance.py) 读取 [factors.csv](../docs/examples/factors.csv)，按月用 `score` 分成五档，再用 `adj_close` 计算持有期收益。无需持仓、成交记录或 `initial_cash`。

样例中，等权时最高档与最低档的收益率相差 5 个百分点。指定 `weight_by="market_cap"` 后，各档成员不变，收益率相差 4 个百分点。

## 账户分析

```powershell
uv run --locked pytest test/test_account_analysis.py -v
```

[账户分析测试](test_account_analysis.py) 对照内容相同的 [Parquet](../docs/exampla.parquet) 和 [CSV](../docs/exampla.csv) 样例，覆盖 5 个交易日的买入、持有、卖出和清仓。六个账户字段和表外参数 `initial_cash` 的填写规则见[宇宙表输入约定](../docs/universe_table.md)。

样例最后一行记录 12 月 7 日的全现金状态，用来把该日纳入分析。各字段填写原因及连续空仓记录方法见 [空仓日用法](../docs/universe_table.md#空仓日怎样记录)。

### 怎么读账户测试

给定初始资金 100000，样例最后一天全现金 100090，因此账户收益率应为 0.0009。

```python
import pytest

from portalyze import Portfolio

p = Portfolio("docs/exampla.parquet", initial_cash=100_000)
assert p.calculate.returns() == pytest.approx(0.0009)
```

`pytest.approx` 允许浮点计算产生很小的误差。`with pytest.raises(ValueError)` 用来核对输入校验产生的预期异常。

### 核对哪些行为

- 实际 CSV 和 Parquet 的每日现金、持仓市值、总资产与最终收益，两种格式的计算结果逐项对照。
- 用三天可手算数据核对波动率、夏普、卡玛及初始资金参与的最大回撤。
- 持续持有、日内多次交易、实际成交金额、时点估值、费用、清仓和全现金日期。
- 时区、列完整性、持仓完整性、记录唯一性、空表和数值范围校验。
- CSV 的空价格、前导零标的代码、日期解析及纳秒时点。
- 零波动、回撤为零、单日样本等情况下的指标返回约定。

计算公式见 [账户指标](../docs/account_metrics.md)。

## 其他检查

现有 `submission-policy.test.cjs` 验证 Issue/PR 提交规范：

```powershell
node --test test/submission-policy.test.cjs
```

Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。
