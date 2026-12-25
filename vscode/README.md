# Portalyze 中文补全

输入 `p.`，按中文用途挑选 [Portalyze](https://github.com/JaneSmith540/portalyze) 的因子研究、绘图和账户分析功能。每次只补全一个名称，括号和参数由你填写。

![在 VS Code 中输入 p. 后的分组候选列表，旧版界面](completion.png)

上图为旧版界面。Portalyze 0.2.0 已支持分组净值图，输入 `p.plot.` 时，只有演示方法会标记 `[DEMO]`。

## 第一次使用

在 VS Code 扩展面板搜索 `@id:JaneSmith540.portalyze-completion`。如果还搜不到，可以[下载构建产物](https://github.com/JaneSmith540/portalyze/actions/workflows/vscode.yml)，将 `portalyze-completion` 解压，在扩展面板的「…」菜单中选择「从 VSIX 安装」。

在 Python 文件或 Notebook 中写下这两行，然后在新的一行输入 `p.`。

```python
from portalyze import Portfolio

p = Portfolio("factors.csv")
```

用方向键和 Enter 选择。输入 `p.夏普` 也能找到 `p.sharpe`。选中 `p.research` 后再输入 `.`，可以继续选择分组方法。

| 输入 | 下拉框中的选项 | 用途 |
| --- | --- | --- |
| `p.` | `p.research` | 因子研究 |
| `p.` | `p.sharpe` | 夏普比率 |
| `p.research.` | `p.research.group_by_factor` | 按因子分组 |
| `groups.收益` | `groups.performance` | 计算每组收益和净值 |
| `p.plot.分层` | `p.plot.group_nav` | 生成分组净值图 |
| `p.plot.价格` 或 `p.plot.总资产` | `p.plot.trend` | 切换标的价格与账户总资产走势 |
| `p.特征` | `p.feature` | 按标的计算自定义特征 |
| `p.plot.特征` | `p.plot.feature` | 绘制已计算的特征曲线 |
| `p.plot.目录` | `p.plot.list` | 查看绘图用法 |
| `p.calculate.` | `p.calculate.max_drawdown` | 最大回撤 |

试用补全无需准备数据。运行分析时，在所选 Python 环境执行 `python -m pip install portalyze`，再按[快速上手](https://github.com/JaneSmith540/portalyze#快速上手)准备对应的宇宙表。计算账户指标还需要初始现金。

## 画因子分层净值图

输入 `p.plot.`，选中 `group_nav`，在建议详情里可以看到完整示例。把[样例数据](https://github.com/JaneSmith540/portalyze/blob/master/docs/examples/factors.csv)保存为当前目录的 `factors.csv`，接着上面的 `p` 运行。

```python
groups = p.research.group_by_factor("score", groups=5, frequency="1m")
result = groups.performance(price="adj_close")
p.plot.group_nav(result)
```

`groups` 记录每个月按评分分出的五组股票和权重。`performance` 用复权价 `adj_close` 算出各组收益和净值。用浏览器打开生成的 `group_nav.html`，勾选要比较的组。

## 画标的价格或账户总资产走势

输入 `p.plot.价格` 或 `p.plot.账户`，选择 `trend`。将[样例表](https://github.com/JaneSmith540/portalyze/blob/master/docs/exampla.csv)保存为当前目录的 `exampla.csv`，接着前面的导入运行。

```python
p = Portfolio("exampla.csv", initial_cash=100_000)
p.plot.trend(asset="STOCK_A")
p.plot.trend(asset="account")
```

打开 `asset.html` 查看原始 `price`，只画单个标的时可省略初始现金。将 `asset` 换成小写保留字 `"account"`，即可在 `account.html` 查看日末现金加持仓市值。账户图需要账户快照和初始现金。

## 画自定义特征曲线

输入 `p.plot.特征` 查看完整示例。沿用上面的 `exampla.csv`。

```python
p = Portfolio("exampla.csv")
result = p.feature("STOCK_A", lambda df: df["price"].rolling(2).mean()).rename("MA2")
p.plot.feature(result)
```

第一步用 `p.feature` 计算两期均价，再用 `p.plot.feature` 生成 `feature.html`。用浏览器打开文件即可编辑曲线。

## 补全范围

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
