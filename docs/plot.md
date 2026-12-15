# 绘图与报告接口草案

希望用户一行就能画出净值曲线，改完标题、加上基准线后，还能把同一张图放进报告。

**当前版本仍为 DEMO。** `p.plot.equity()` 返回文字说明，`p.plot.report(path)` 写入演示 HTML。下表是计划中的接口。

| 调用 | 约定 |
| --- | --- |
| `ax = p.plot.equity()` | 返回 Matplotlib 的 `Axes`，可以在这个绘图区改标题、叠加曲线。 |
| `p.plot.report(path, figure=ax.figure)` | 把指定的整张 `Figure` 连同所有子图写入 HTML，返回文件路径 `Path`。 |
| `p.plot.report(path)` | 保留只传路径的用法，使用默认报告内容，返回 `Path`。 |

Portalyze 负责金融指标的口径、单位和默认样式。沿用 [Matplotlib 的图形对象](https://matplotlib.org/stable/users/explain/quick_start.html)，用户可以直接用熟悉的工具修改图表，也能把 Pandas 用 Matplotlib 画出的图交给报告。

- 用户决定何时显示或关闭图表。导出后，原图仍可继续编辑。
- `figure` 是可选参数，只能按名称传入。指定后，报告保存该图在导出时的样子，不根据账户数据重新画图，也不依赖当前激活的窗口。

## 用现有版本验证

在仓库根目录运行 `uv run --isolated --locked --with matplotlib python`，再执行下面的代码。这个例子用 Pandas 画价格曲线，再用 Matplotlib 把第一张图保存为 `stock-a.png`。如果已有同名文件，保存时会覆盖它。

```python
import matplotlib.pyplot as plt
import portalyze as pl

p = pl.Portfolio("docs/exampla.parquet", initial_cash=100_000)
price = p.feature("STOCK_A", lambda rows: rows["price"])
ax = price.plot()
ax.set_title("STOCK_A price")
ax.axhline(10, color="gray", linestyle="--")

other = plt.figure()  # 模拟用户又打开了一张空白图
ax.figure.savefig("stock-a.png")
```

打开 `stock-a.png` 应能看到标题、价格曲线和价格为 10 的水平虚线。将来把最后一行换成 `p.plot.report("report.html", figure=ax.figure)`，报告里的图也应保留这三项。
