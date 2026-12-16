# 发布到 PyPI

发布版本由 [pyproject.toml](../pyproject.toml) 的 `project.version` 决定。首次发布使用 `0.1.0`，对应 Git 标签 `v0.1.0`。合并 PR 只会运行检查。

## 首次配置

项目所有者登录 [PyPI 发布设置](https://pypi.org/manage/account/publishing/)，在 GitHub 选项卡添加一个[待生效的发布者](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)。

| 字段 | 值 |
| --- | --- |
| PyPI Project Name | `portalyze` |
| Owner | `JaneSmith540` |
| Repository name | `portalyze` |
| Workflow name | `release.yml` |
| Environment name | `pypi` |

首次成功上传后，PyPI 会自动创建项目。无需在仓库中保存 PyPI 密码或令牌。GitHub 的 `pypi` 环境只允许版本标签 `v*.*.*`，由维护者人工批准部署。

## 每次发布

1. 在 PR 中核对版本、[PyPI 首页说明](pypi.md)和变更。升级版本时同步更新 `uv.lock`。合并到 `master` 后，确认要发布的提交通过了检查。
2. 在确认过的提交上创建并推送单个标签。以下命令仅用于首次正式发布，执行前核对当前分支、工作区和提交。

   ```sh
   git status --short --branch
   git log -1 --oneline
   git tag -a v0.1.0 -m "Portalyze 0.1.0"
   git push origin refs/tags/v0.1.0
   ```

3. [发布工作流](../.github/workflows/release.yml) 会检查标签与版本一致、提交已进入 `master`，运行测试，从源码包构建 wheel 并独立安装验证。检查失败时不会发布。
4. 在 [GitHub Actions](https://github.com/JaneSmith540/portalyze/actions/workflows/release.yml) 核对标签、提交和 `portalyze-distributions` 中的两个文件。批准 `pypi` 部署后，工作流直接上传这份已验证的源码包和 wheel。
5. 到 [PyPI](https://pypi.org/project/portalyze/) 核对版本，在新环境安装该版本并运行[分组示例](pypi.md)。

## 只试打包

从仓库根目录运行 `uv build`。本地构建不会触发发布。分发包不含仓库中的 CSV、Parquet 行情或样例数据。
