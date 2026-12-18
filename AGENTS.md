# Portalyze 协作指南

先读与任务相关的实现、测试和文档。只改本次需求涉及的内容，保留用户已有的改动。

## 写 Issue

先搜索已有 Issue，再按[提交指南](docs/pull_request_guidelines.md#如何提-issue)选择模板。通过命令行或 API 提交时也要保留以下三级标题并填写实际内容。

- **功能建议**用 `[Feature] 简短说明`。在 `### 使用场景与问题` 下只写用户想做到什么，一句话说清就够了。保留用户明确提出的限制。不要自行添加接口、参数、实现步骤或验收标准，也不要把讨论中的例子写成硬性要求。
- **问题反馈**用 `[Bug] 简短说明`。填写 `### Portalyze 版本或提交`、`### 运行环境` 和 `### 问题描述`。尽量附上复现步骤、脱敏的最小样本、实际和预期结果。缺少的信息先核实，不要编造。

## 分支、提交与 PR

- 从最新默认分支开始，每个独立任务用一个分支，PR 也以默认分支为目标。分支前缀用 `feature/`、`fix/`、`docs/`、`test/`、`refactor/` 或 `chore/`，后接具体名称。
- 一个 PR 解决一个问题。只暂存相关文件，不提交本地配置、凭证、私人研究数据、缓存或构建产物。评审修改继续推送到原分支。
- PR 标题用 `<type>(<scope>): <简短说明>`，可省略 `(scope)`。类型用 `feat`、`fix`、`docs`、`test`、`refactor` 或 `chore`。提交信息建议沿用此格式。不兼容改动可在冒号前加 `!`，并在正文说明影响和迁移方法。
- 所有 PR（含草稿）都按 [PR 模板](.github/PULL_REQUEST_TEMPLATE.md) 填写 `## 背景`、`## 变更`、`## 验证`。写清问题、变化和实际验证结果，尽量附上命令与关键输出或 CI 日志链接。未执行的检查说明原因。
- 只完成关联 Issue 的一部分时用 `Related #123`。解决整个问题时再用 `Closes #123` 或 `Fixes #123`。详见 [Issue 与 PR 规范](docs/pull_request_guidelines.md)。

## 开发与文档

- 先核对[宇宙表要求](docs/universe_table.md)。`calculate` 分析已有账户，`research` 按因子构建研究组合，无需先建仓。文档和示例区分可用功能、演示和计划。
- 包内只向下层依赖。同层模块需要复用的逻辑放到下层工具。错误检查、异常转换和提示集中在 `portalyze/_errors/`。
- 兼容 Python 3.10，补全函数参数和返回值的类型注解。不要为了通过检查降低 Ruff 或 Mypy 的严格程度。
- 变更输入、接口或计算口径时，同步更新测试、文档和最小示例。增改公开功能时核对 `portalyze/catalog.py`、`p.list()` 和 [Notebook](docs/examples/account_analysis.ipynb)。
- 数值改动要说明涉及的单位、时间对齐、权重和缺失值处理。用[小样本](test/README.md)对照手算或独立结果，覆盖相关边界情况。

## 按改动验证

在仓库根目录用 `uv sync --locked --group dev` 准备开发环境。提交 Python 改动前运行以下检查。

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest -q
```

- 仅修改文档时核对相关路径、链接和示例。修改 Issue 或 PR 规范时运行 `node --test test/submission-policy.test.cjs`，对照表单和校验脚本检查必填项。
- 改动模块依赖或错误处理时，按[开发与代码规范](docs/coding_standards.md#本地开发与检查)复现对应的架构检查。
- 调整依赖时更新 `pyproject.toml`，运行 `uv lock` 并一起提交 `uv.lock`。在干净环境验证相关功能。
- 本地试打包用 `uv build`，检查分发包不含 CSV 或 Parquet 数据。推送版本标签会触发[发布流程](docs/releasing.md)，仅在用户明确要求发布时执行。
