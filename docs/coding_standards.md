# 开发与代码规范

本规范适用于 Portalyze 的 Python 源码和测试。账户分析（`calculate`）和因子研究（`research`）按各自的需要读取[宇宙表](universe_table.md)。

代码检查规则集中在 [pyproject.toml](../pyproject.toml)，开发工具版本由 `uv.lock` 固定。

## 检查分别负责什么

| 检查 | 负责的内容 |
| --- | --- |
| Ruff | 语法问题、未使用的导入、导入顺序、常见代码问题和函数注解完整性。 |
| Ruff Formatter | 统一缩进、引号和排版。 |
| Mypy strict | 检查函数类型声明，以及参数、赋值和返回值的类型是否匹配。 |
| 业务测试 | 用具体数据确认计算结果、边界行为和异常处理是否符合约定。 |

Python 的类型注解不会在运行时自动验证数据。通过类型检查，也不代表宇宙表字段、数据单位或计算结果已经正确；这些仍需要输入校验和业务测试。

## 类型声明

- 所有函数和方法都应声明参数类型和返回类型，包括内部函数、异步函数、`*args` 与 `**kwargs`。
- 没有返回值的函数写 `-> None`；构造方法也明确写 `__init__(...) -> None`。
- 实例方法的 `self` 和类方法的 `cls` 可以由工具推断，无需重复标注。
- 普通局部变量允许可靠的类型推断。空容器或含义不明确的变量，应主动补充类型。
- 类型声明必须与实际行为一致，避免用 `Any` 掩盖尚未明确的输入或输出约定。

例如，下面只展示类型声明的写法，并非 Portalyze 已提供的接口：

```python
def scale(value: float, factor: float = 1.0) -> float:
    result = value * factor
    return result
```

`result` 可以推断为 `float`，无需再写一次类型。空列表则应说明元素类型：

```python
values: list[float] = []
```

项目兼容 Python 3.10，使用 `list[float]`、`dict[str, float]`、`float | None` 等兼容写法。引入较新版本的类型功能时，应先确认最低 Python 版本是否支持。

普通函数缺少参数或返回类型时，Mypy 会报告错误。Ruff 的 `ANN` 规则补充检查构造方法等特殊签名，相关违规同样会使代码检查失败。

## 风格与文档

- 使用 4 个空格缩进、双引号、UTF-8 编码和 LF 换行；格式化行宽目标为 88。
- 模块、函数和变量使用 `snake_case`，类使用 `PascalCase`，常量使用 `UPPER_SNAKE_CASE`。
- 由 Ruff 整理导入，移除未使用的导入和变量。
- 对外接口应说明输入含义、单位、返回结果，以及必要的边界行为和异常。
- 注释优先解释计算口径、限制或选择原因，避免重复代码已经表达的操作。
- 新增依赖时说明用途，并同步维护 `pyproject.toml` 和 `uv.lock`。

格式化器负责统一排版，命名、文档是否清楚以及接口是否合理仍由代码评审确认。

## 分析代码约定

- 优先复用已有依赖，避免重复封装用户能直接完成的操作。例如，`feature()` 负责按标的分组，用户可以直接用 Pandas [处理缺失值](account_metrics.md#处理自定义特征中的缺失值)。
- 计算逻辑应返回明确的结果，便于后续统计、绘图、报告和测试复用。
- 输入不符合约定时，提供可理解的异常信息；不要静默吞掉异常或返回看似正常的结果。
- 明确数据单位、时间对齐、权重和缺失值等处理口径；改变口径时同步更新文档与验证依据。
- 尽量避免未经说明地修改调用者传入的数据，或依赖隐式的全局状态。
- 具体宇宙表字段、收益算法和边界行为需在实现前确定，本规范不预设这些业务规则。

## 本地开发与检查

安装 uv 后，在项目根目录创建开发环境并同步锁定版本：

```powershell
uv sync --locked --group dev
```

提交 Python 改动前，执行以下检查：

```powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -q
```

需要格式化时，执行 `uv run --locked ruff format .`。使用自动修复后仍需检查实际改动，并重新运行上面的检查。

要在本地复现 GitHub 的架构检查和规则测试，可执行以下命令。

```powershell
uv run --locked python .github/scripts/check_architecture.py dependencies
uv run --locked python .github/scripts/check_architecture.py error-handling
uv run --locked python -m unittest discover -s .github/scripts -p 'test_*.py' -v
```

Issue/PR 提交规范的测试使用 Node.js 运行：

```powershell
node --test test/submission-policy.test.cjs
```

账户分析和因子研究使用不同的样例。单独运行各项测试的命令和预期结果见[测试与数据样例](../test/README.md)。

`.venv/` 是本地环境，不提交到 Git；`uv.lock` 需要提交，以保持开发工具版本一致。调整依赖后应更新锁文件，再使用 `--locked` 检查。

## 编辑器提示

VS Code 使用项目内的 `.vscode/` 配置。首次开发时：

1. 安装项目推荐的 Python、Pylance、Ruff 和微软 Mypy 扩展。
2. 执行开发环境同步命令，选择项目 `.venv` 中的 Python 解释器。
3. 打开 Python 文件，确认 Mypy 与 Ruff 的检查正常运行。

### 解释器目录导致扩展启动失败

`python.defaultInterpreterPath` 使用 `.venv` 目录是受支持的跨平台配置，但部分扩展从已保存的解释器选择中拿到目录后，可能直接尝试执行目录并报告 `spawn .../.venv ENOENT`。

项目将 Mypy 的检查命令与服务器解释器显式交给 `uv run --locked` 启动，避免依赖错误的解释器选择。Ruff 从项目 `.venv` 中的 Windows 或 Linux/macOS 可执行路径中选择第一个存在的程序。用户已安装的 Black 扩展也通过同一方式启动其服务器；项目默认格式化器仍为 Ruff。

首次打开项目时，先确认终端可执行 `uv --version`，再执行 `uv sync --locked --group dev`。这样扩展能够使用项目环境及锁定的工具版本。

若 Python 扩展已经保存了目录形式的错误选择，在命令面板执行 `Python: Select Interpreter`，通过 `Enter interpreter path...` 选择实际程序：Windows 为 `.venv/Scripts/python.exe`，Linux/macOS 为 `.venv/bin/python`。修改默认路径不一定会覆盖之前保存的选择，重新选择后可以重载窗口。

本项目显式设置 `python.useEnvironmentsExtension=false`，使用 Python 扩展原有的环境管理方式，避免新版环境管理扩展在自动发现后把已选的 `python.exe` 覆盖成 `.venv` 目录。修改这项设置后，执行 `Developer: Reload Window` 使其生效。该设置只影响当前工作区的环境管理，Pylance、Mypy 和 Ruff 继续执行原有检查。

Mypy 的错误按错误级别显示；缺少普通函数的参数或返回类型、调用类型不匹配等问题会进入诊断列表。Ruff 补充注解与风格检查。其他编辑器也应读取项目配置，并以命令行检查结果作为提交依据。

确需局部忽略时，写明具体规则及原因，例如 `# type: ignore[具体错误码]` 或 `# noqa: 具体规则`。不要为通过检查而全局降低严格程度，也不要添加无理由的整文件忽略。

## GitHub 检查

[代码质量工作流](../.github/workflows/code_quality.yml) 对 PR 和 `master` 分支推送执行[本地检查](#本地开发与检查)。它还会在最低兼容直接依赖和最新兼容依赖下分别跑 pytest，检查源码包与 wheel，并在独立环境中安装 wheel，核对账户收益和因子分组收益。[发布到 PyPI](releasing.md) 时会复用这些检查。

代码质量检查失败时，需要修正代码或配置并重新验证。该检查不会自动关闭 PR。

提交 PR 时，同时遵循 [PR 提交规范](pull_request_guidelines.md)，在“验证”中记录实际执行的命令和结果。
