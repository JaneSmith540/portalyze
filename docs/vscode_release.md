# 发布 VS Code 插件

插件和 [Python 包](releasing.md) 分别发布。合并 PR 只测试和打包，只有推送 `ext-v` 开头的版本标签才会申请发布插件。

## 每次发布

1. 在同一 PR 中让插件和 Python 包使用相同版本。例如将 `pyproject.toml` 升到 `0.2.1` 后，在仓库根目录运行 `uv lock`，再到 `vscode/` 下运行 `npm version 0.2.1 --no-git-tag-version`。一并提交两份版本文件和两份锁文件。修改任一版本号的 PR 和两种发布标签都会检查版本是否一致。
2. 合并后确认目标提交在 `master` 上，并已通过检查。可在 [VS Code extension](https://github.com/JaneSmith540/portalyze/actions/workflows/vscode.yml) 下载对应提交的 `portalyze-completion`，解压后在 VS Code 中试装。
3. 在仓库根目录核对目标提交和插件版本。下面以 `origin/master` 正好是要发布的 `0.2.1` 提交为例。

   ```sh
   git fetch origin master
   git log -1 --oneline origin/master
   git show origin/master:vscode/package.json
   git tag -a ext-v0.2.1 origin/master -m "Portalyze VS Code 0.2.1"
   git push origin refs/tags/ext-v0.2.1
   ```

4. 打开 [Publish to VS Code Marketplace](https://github.com/JaneSmith540/portalyze/actions/workflows/vscode-release.yml)。检查通过后，核对标签和提交，点击 **Review deployments**，勾选 `vscode-marketplace`，再点 **Approve and deploy**。
5. 发布成功后，在 VS Code 中搜索 `@id:JaneSmith540.portalyze-completion`，核对版本、图标和截图，并按[使用说明](../vscode/README.md)试用 `p.`。

请使用 `ext-v0.2.1` 这样的标签。`vscode-v0.2.1` 会匹配 PyPI 的 `v*.*.*` 规则。发布失败后如需修改代码或资源，请同步更新两个版本并打新标签。重跑原任务仍会使用原提交。

插件图标 `vscode/icon.png` 使用 512×512 的透明 PNG。打包时会检查 VSIX 中的图标，宽和高都不能超过 Marketplace 的 1024 像素上限。

## 发布权限

[插件工作流](../.github/workflows/vscode.yml) 检查标签、提交、插件身份和安装包。[发布工作流](../.github/workflows/vscode-release.yml) 等待人工审批，再用 [Trusted Publishing](https://code.visualstudio.com/api/working-with-extensions/publishing-extension) 上传同一份 VSIX。无需保存个人访问令牌。

- GitHub 环境 `vscode-marketplace` 只允许标签 `ext-v*.*.*` 部署，要求维护者审批。
- Marketplace 发布者 `JaneSmith540` 的受信任策略绑定到仓库 `JaneSmith540/portalyze`、工作流 `vscode-release.yml` 和环境 `vscode-marketplace`。改名时同步更新策略。
