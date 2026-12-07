# Portalyze：基于宇宙表的回测绩效分析库

Portalyze 是一个面向量化研究的 Python 库项目，**仅以宇宙表作为分析输入**，目标是将围绕宇宙表的常用分析整理成可复用的功能，减少每次回测后重复编写分析代码的工作。


## 分析输入

已有宇宙表时，可以将其作为 Portalyze 的分析输入。

对于单因子策略，可以先从策略生成的投资组合中提取宇宙表，再交给 Portalyze 分析：

```text
单因子策略 → 投资组合 → 提取宇宙表 → Portalyze → 分析结果
```

单因子策略在这里是宇宙表的一种来源，Portalyze 的分析对象始终是宇宙表

## 数据样例

仓库提供 [宇宙表 Parquet 样例](test/universal_table_example.parquet)，包含买卖时间、标的、买入价格、卖出价格和数量。字段定义、虚构记录及独立的账户初始资金参数见 [样例说明](test/README.md#宇宙表样例)。

目前可以使用 `analyze_parquet` 直接读取样例，汇总已完成买卖的已实现盈亏：

```python
from portalyze import analyze_parquet

result = analyze_parquet(
    "test/universal_table_example.parquet",
    initial_capital=100_000.0,
)

print(result.total_pnl)  # 约 90 元
print(result.ending_capital)  # 约 100090 元
print(result.total_return)  # 约 0.0009，即 0.09%
```

在项目根目录执行 `uv sync --locked --group dev` 准备开发环境。第一批业务测试会读取同一份真实样例，运行和阅读方法见 [测试入门](docs/testing_guide.md)。

当前分析针对同一币种、已匹配且全部平仓的多头买卖，假设没有费用或外部资金变化。该入口汇总已有成交记录，不重演资金或保证金约束；期间净值和回撤需要额外的估值数据。

## 计划支持的功能

- 宇宙表的常用统计与绩效分析。
- 围绕宇宙表分析结果的可视化。
- 将统计结果和图表整理成便于查看、比较的报告。


## 参与贡献

提交 Pull Request 前，请阅读 [PR 提交规范](docs/pull_request_guidelines.md)。

Python 代码的类型声明、格式和检查方式见 [开发与代码规范](docs/coding_standards.md)。

## 开源协议

本项目采用 [Apache-2.0](LICENSE) 协议。
