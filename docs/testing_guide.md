# 从第一个业务测试开始

测试可以理解为一个会自动核对结果的小程序：给分析函数一份已知数据，调用它，再检查返回值是否符合预期。以后修改代码时，重新运行这些检查，就能及时发现结果是否发生了意外变化。

本项目的第一批业务测试位于 [test_parquet_analysis.py](../test/test_parquet_analysis.py)。它们直接调用 `analyze_parquet`，读取真实的 [Parquet 样例](../test/universal_table_example.parquet)。样例内容、字段和计算口径见 [样例说明](../test/README.md#宇宙表样例)。

## 先运行一个测试

在项目根目录打开终端，先同步开发环境：

```powershell
uv sync --locked --group dev
```

然后只运行第一个测试：

```powershell
uv run --locked pytest test/test_parquet_analysis.py::test_analyze_example_parquet -v
```

这个命令可以分开读：

- `pytest`：负责找到并运行测试的工具。
- `test/test_parquet_analysis.py`：要运行的测试文件。
- `::test_analyze_example_parquet`：只选择这个测试函数。
- `-v`：显示每个用例的名称和结果。

成功时会看到该用例后面显示 `PASSED`。这表示函数成功读取了文件，并且测试中的预期结果全部得到满足。

## 按三个步骤读测试

第一个用例可以按“准备数据、调用函数、核对结果”来理解：

```python
from pathlib import Path

import pytest

from portalyze import analyze_parquet


def test_analyze_example_parquet() -> None:
    # 1. 准备：找到和测试文件放在一起的真实 Parquet 样例。
    sample_path = Path(__file__).with_name("universal_table_example.parquet")

    # 2. 调用：和实际使用库时一样，传入文件路径和账户初始资金。
    result = analyze_parquet(sample_path, initial_capital=100_000.0)

    # 3. 核对：样例应有三笔记录，已实现盈亏合计为 90 元。
    assert result.trade_count == 3
    assert result.total_pnl == pytest.approx(90.0)
    assert result.ending_capital == pytest.approx(100_090.0)
    assert result.total_return == pytest.approx(0.0009)
```

测试函数名以 `test_` 开头，pytest 才会把它作为一个用例来运行。`-> None` 表示测试本身不用返回结果，是否通过由里面的核对语句决定。

`assert` 的意思是“这里应该满足这个条件”。例如 `assert result.trade_count == 3` 要求记录数恰好为三笔；条件不满足时，这个测试会失败。

这里的 `90` 来自事先手算的 `120 - 30 + 0`，而不是在测试中再复制一份分析函数的计算过程。测试要核对的是已经确定的预期结果。

## 为什么数值使用 approx

样例里的价格和数量使用浮点数。浮点计算可能出现很小的表示误差，例如本来预期为 `90.0`，计算机里得到的值却可能略有差别。

`pytest.approx(90.0)` 表示“允许合理的浮点误差，但结果应该接近 90”。它用于金额计算结果和收益率；记录数这类整数仍使用普通的 `==`。

收益率在接口中使用小数：`0.0009` 表示 `0.09%`，这里的分母是账户初始资金 `100000`，不是买入股票所花的金额。

## 错误输入也需要测试

用户可能传入不存在的文件、缺少字段的数据或无效初始资金。测试需要确认函数会给出明确错误，而不是产生看似正常的分析结果。

例如，初始资金为零时应抛出 `ValueError`：

```python
with pytest.raises(ValueError, match="initial_capital"):
    analyze_parquet(sample_path, initial_capital=0.0)
```

这段代码的意思是：执行调用后，应当出现 `ValueError`，并且错误说明包含 `initial_capital`。正确报错时，这个测试反而是通过的；没有报错或报错种类不对时，测试才会失败。

同一种规则需要检查几个值时，测试会使用 `pytest.mark.parametrize`。它相当于把同一份检查分别运行几遍，例如依次检查零、负数和非有限数，不需要复制几乎相同的测试函数。

生成缺列或错误数据的用例会使用 `tmp_path`。它是 pytest 自动提供的临时文件夹，用来放当前用例的小样本；仓库里的正式 Parquet 样例不会被这些用例修改。

## 这些测试目前覆盖什么

| 使用场景 | 预期行为 |
| --- | --- |
| 分析仓库的真实样例 | 返回三笔记录，合计盈亏约 90 元 |
| 改变账户初始资金 | 记录盈亏不变，期末金额和总收益率随资金变化 |
| 分析有合法字段的空表 | 返回零笔、零盈亏，期末金额等于初始资金 |
| 空表的标的代码列类型错误 | 抛出 `ValueError`，空表也要满足字段约定 |
| 夏令时回拨导致本地钟面时间倒退 | 按实际时间先后判断，合法买卖仍可分析 |
| 文件不存在 | 抛出 `FileNotFoundError` |
| 初始资金无效 | 抛出 `ValueError`，指出初始资金问题 |
| 缺字段、价格或数量无效、时间顺序错误 | 抛出 `ValueError`，指出数据问题 |

这些用例针对已完成、数量匹配的多头买卖，价格和初始资金使用同一币种，并假设没有费用或外部资金变化。函数汇总已有成交记录，不重演成交和资金、保证金约束。它们验证已实现盈亏汇总；持有期间的净值、波动率和回撤仍需要期间估值数据。

## 运行全部测试并理解失败信息

运行全部 Python 业务测试：

```powershell
uv run --locked pytest -v
```

`PASSED` 表示预期得到满足；`FAILED` 表示至少一项预期没有满足。失败信息通常会指出失败的用例、对应的 `assert` 行，以及实际结果和预期结果。

遇到失败时，先看失败的是哪一种使用场景，再确认输入数据、函数行为和预期规则。预期值需要有数据和规则作为依据，不能只改成当前函数恰好返回的数字。

如果代码风格或类型检查失败，则分别按下面的命令检查。这些检查和业务测试负责的内容不同：

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
```

GitHub 会执行同样的 Python 检查和业务测试，并继续运行现有 Issue/PR 提交规范的 Node.js 测试。

## 平时如何直接使用分析函数

分析函数可以独立于 pytest 调用。在项目根目录执行：

```powershell
uv run --locked python -c "from portalyze import analyze_parquet; result = analyze_parquet('test/universal_table_example.parquet', initial_capital=100000.0); print(result)"
```

测试使用的也是同一个公共函数，返回的 `AnalysisResult` 提供记录数、每笔记录的盈亏、总盈亏、期末金额和总收益率。
