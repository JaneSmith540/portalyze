# Portalyze 中文补全

输入 `p.`，按中文用途挑选 [Portalyze](https://github.com/JaneSmith540/portalyze) 的因子研究和账户分析功能。每次只补全一个名称，括号和参数由你填写。

![输入 p. 后的分组补全示例，选中 p.plot 可查看支持的图表](completion.png)

## 第一次使用

在 VS Code 扩展面板搜索 `@id:JaneSmith540.portalyze-completion`。如果还搜不到，可以[下载构建产物](https://github.com/JaneSmith540/portalyze/actions/workflows/vscode.yml)，将 `portalyze-completion` 解压，在扩展面板的「…」菜单中选择「从 VSIX 安装」。

在 Python 文件或 Notebook 中写下 `import portalyze as pl`，输入 `pl.` 可选择 `Portfolio` 创建对象，或选 `list` 先查用法。也可以按下面的写法直接导入 `Portfolio`，然后在新的一行输入 `p.`。

```python
from portalyze import Portfolio

p = Portfolio("factors.csv")
```

用方向键和 Enter 选择。输入 `p.夏普` 也能找到 `p.sharpe`。选中 `p.research` 后再输入 `.`，可以继续选择分组或回归方法。

| 输入 | 下拉框中的选项 | 用途 |
| --- | --- | --- |
| `p.` | `p.research` | 因子研究 |
| `p.` | `p.sharpe` | 夏普比率 |
| `p.research.` | `p.research.group_by_factor` | 按因子分组 |
| `p.research.回归` | `p.research.factor_regression` | 单因子或多因子回归 |
| `p.research.滚动` | `p.research.rolling_factor_regression` | 跟踪 α、β 和每期有效样本数 |
| `p.calculate.` | `p.calculate.max_drawdown` | 最大回撤 |

写下 `fit = p.research.factor_regression("STOCK_A", ["MARKET", "SMB"])` 后输入 `fit.`，可选择截距 `alpha`、因子系数 `beta`、有效样本数 `nobs`、决定系数 `r_squared` 或调整后的 `adj_r_squared`。用 `fit.summary()` 查看各项系数、标准误、t 统计量和双侧 p 值。

### 绘图参数提示

输入 `p.plot(` 可在两种写法之间切换。输入 `asset=` 后会显示标的和账户的用法。写下 `fig = p.plot(result)` 后输入 `fig.`，可以选择 `path`、`show` 和 `save`。

| 写法 | 绘图内容 |
| --- | --- |
| `p.plot(asset="account")` | 日末现金加持仓市值，需要账户快照和初始现金 |
| `p.plot(asset="STOCK_A")` | 标的价格，可用 `column="adj_close"` 指定复权价列 |
| `p.plot(result)` | 特征序列、时间索引的单列 DataFrame 或 `groups.performance()` 算出的各档净值 |
| `p.plot(fit)` | 用 `p.research.factor_regression("STOCK_A", "MARKET")` 返回的单因子结果画散点图和拟合线 |

试用补全无需准备数据。运行分析时，在所选 Python 环境执行 `python -m pip install portalyze`，再按[快速上手](https://github.com/JaneSmith540/portalyze#快速上手)准备对应的宇宙表。计算账户指标还需要初始现金。

## 补全范围

打开建议详情看示例和下一步。比如 `p.sharpe` 与 `p.calculate.sharpe` 是同一方法，`p.equity()` 返回账户明细，`p.plot(asset="account")` 绘制账户总资产曲线。输入 `pl.list("p.sharpe")` 可以查参数。分组后可沿着 `groups.performance` 继续查看 `result.daily` 和 `result.periods`。

在点号后按 Ctrl+Space 可手动触发建议。VS Code 会合并其他扩展的结果。要单独查看本插件的选项，在点号后用命令面板运行 **Portalyze: 选择下一个名称**。

插件在本地解析光标前的 Python 代码，支持 `import portalyze as pl`、`from portalyze import Portfolio`、直接赋值和分组结果。Notebook 按上方 Python 单元格的排列顺序识别变量。跨文件的变量、动态工厂和复杂分支可能无法识别。

补全不使用 AI，不运行用户代码，不读取宇宙表，也不联网。目录与仓库的公开接口同步，使用旧版 Portalyze 时可能缺少部分入口。

## 开发

在仓库根目录运行 `uv run --locked python -m vscode.export_catalog`，从公开接口和 `p.list()` 的清单生成目录。改动接口后，用 `uv run --locked pytest test/test_vscode_catalog.py` 核对。

使用 Node.js 24，在 `vscode/` 目录运行以下命令。

```sh
npm ci --ignore-scripts
npm test
npm run vsix
```

生成的安装包为 `portalyze-completion.vsix`。运行 `python test/check_vsix.py` 核对安装包。发布步骤见[发布 VS Code 插件](https://github.com/JaneSmith540/portalyze/blob/master/docs/vscode_release.md)。
