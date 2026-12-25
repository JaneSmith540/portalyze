# 发布到 PyPI

Python 包和 [VS Code 插件](vscode_release.md) 使用相同版本号，分别发布。例如 `0.2.1` 对应 `v0.2.1` 和 `ext-v0.2.1`。修改任一版本号的 PR 和两种发布标签都会检查版本是否一致。合并 PR 只会运行检查。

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

1. 在同一 PR 中更新 [pyproject.toml](../pyproject.toml) 的 `project.version` 和 `vscode/package.json` 的 `version`，同步更新 `uv.lock` 和 `vscode/package-lock.json`。核对 [PyPI 首页说明](pypi.md)和变更。合并到 `master` 后，确认要发布的提交通过了检查。
2. 在确认过的提交上创建并推送 Python 包标签。下面以 `origin/master` 正好是要发布的 `0.2.1` 提交为例。

   ```sh
   git fetch origin master
   git log -1 --oneline origin/master
   git tag -a v0.2.1 origin/master -m "Portalyze 0.2.1"
   git push origin refs/tags/v0.2.1
   ```

3. [发布工作流](../.github/workflows/release.yml) 会检查标签与版本一致、提交已进入 `master`，运行测试，从源码包构建 wheel 并独立安装验证。检查失败时不会发布。
4. 在 [GitHub Actions](https://github.com/JaneSmith540/portalyze/actions/workflows/release.yml) 核对标签、提交和 `portalyze-distributions` 中的两个文件。批准 `pypi` 部署后，工作流直接上传这份已验证的源码包和 wheel。
5. 到 [PyPI](https://pypi.org/project/portalyze/) 核对版本，在新环境安装该版本并运行[分组示例](pypi.md)。

## 只试打包

从仓库根目录运行 `uv build`。本地构建不会触发发布。分发包不含仓库中的 CSV、Parquet 行情或样例数据。
