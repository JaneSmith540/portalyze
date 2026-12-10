# 测试与数据样例

## 宇宙表样例

统一样例提供 [Parquet](../docs/exampla.parquet) 和 [CSV](../docs/exampla.csv) 两种内容相同的格式，包含 8 行、5 个交易日的虚构持仓快照，覆盖买入、持有不交易、卖出和平仓后全现金日期。CSV 便于直接查看和评审。

六个必需字段 `timestamp`、`asset`、`quantity`、`price`、`buy_amount`、`sell_amount` 的定义、单位、填写规则、样例预览、表外必填参数 `initial_cash`、北京时间规则和手算依据，统一见 [宇宙表输入约定](../docs/universe_table.md)。`price` 是所选时点价格，样例统一采用 `close`；也可按研究口径使用 `open` 等价格。后续业务测试从这份样例出发，避免文档和测试各自维护一份数据定义。

样例最后一行记录 12 月 7 日的全现金状态，用来把该日纳入分析。各字段为什么这样填写，以及连续空仓时如何记录，见 [空仓日用法](../docs/universe_table.md#空仓日怎样记录)。

## 已有自动化测试

`submission-policy.test.cjs` 验证 Issue/PR 提交规范的校验与自动关闭逻辑：

```powershell
node --test test/submission-policy.test.cjs
```

当前 `Portfolio` 仍是架构 demo，尚未实现宇宙表读取和业务分析，因此本次没有添加绩效计算测试。相关函数明确后，再以手算或独立结果验证业务行为。

Python 代码和测试应遵循 [开发与代码规范](../docs/coding_standards.md)。
