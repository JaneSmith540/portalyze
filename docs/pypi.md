# Portalyze

用一张表分析账户收益和风险，或按因子分组比较各档表现。支持 CSV、Parquet 和内存中的 PyArrow 表。可在浏览器中交互查看账户总资产、标的价格、自定义特征和各档净值。

## 安装

需要 Python 3.10 或更高版本。

```sh
python -m pip install portalyze
```

## 按因子分组

用两只股票的模拟数据，按每天的评分分成低分档和高分档。安装后可直接运行，无需下载数据。

```python
from datetime import datetime

import pyarrow as pa
from portalyze import Portfolio

table = pa.table(
    {
        "timestamp": [datetime(2026, 1, 5)] * 2 + [datetime(2026, 1, 6)] * 2,
        "asset": ["A", "B", "A", "B"],
        "score": [10, 20, 10, 20],
        "adj_close": [100, 100, 98, 103],
    }
)
p = Portfolio(table)
groups = p.research.group_by_factor("score", groups=2, frequency="1d")
result = groups.performance(price="adj_close")  # 计算各档收益和净值
print(result)
fig = p.plot(result)
```

第一天按评分分组，第二天用复权价计算收益。低分档 D1 的 A 跌了 2%，高分档 D2 的 B 涨了 3%，两档收益相差 5 个百分点（`H-L`）。

浏览器中两条曲线从 1 分别走到 0.98 和 1.03。若未自动打开，可查看 `fig.path`。批量出图时用 `p.plot(result, path="groups.html")` 只写文件，同名文件会覆盖。详见[绘图与保存](https://github.com/JaneSmith540/portalyze/blob/master/docs/plot.md)。

更多用法见 [GitHub 仓库](https://github.com/JaneSmith540/portalyze)、[账户指标](https://github.com/JaneSmith540/portalyze/blob/master/docs/account_metrics.md)和[分组规则](https://github.com/JaneSmith540/portalyze/blob/master/docs/universe_table.md#按因子分档)。
