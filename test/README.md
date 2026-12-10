# 测试与数据样例

## 宇宙表样例

统一样例提供 [Parquet](../docs/exampla.parquet) 和 [CSV](../docs/exampla.csv) 两种内容相同的格式，包含 8 行、5 个交易日的虚构持仓快照，覆盖买入、持有不交易、卖出和平仓后全现金日期。CSV 便于直接查看和评审。

六个必需字段 `timestamp`、`asset`、`quantity`、`price`、`buy_amount`、`sell_amount` 的定义、单位、填写规则、样例预览、表外必填参数 `initial_cash`、北京时间规则和手算依据，统一见 [宇宙表输入约定](../docs/universe_table.md)。`price` 是所选时点价格，样例统一采用 `close`；也可按研究口径使用 `open` 等价格。后续业务测试共用这份字段定义和样例。

样例最后一行记录 12 月 7 日的全现金状态，用来把该日纳入分析。各字段为什么这样填写，以及连续空仓时如何记录，见 [空仓日用法](../docs/universe_table.md#空仓日怎样记录)。

## 已有自动化测试

`submission-policy.test.cjs` 验证 Issue/PR 提交规范的校验与自动关闭逻辑：

```powershell
node --test test/submission-policy.test.cjs
```

宇宙表样例作为后续账户业务测试的输入，预期结果按上述文档中的手算依据或独立结果核对。

Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。
