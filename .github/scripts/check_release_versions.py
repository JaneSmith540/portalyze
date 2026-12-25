"""升级版本或发布任一组件时，要求 Python 包和 VS Code 插件版本一致。"""

import json
import os
import subprocess
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


def versions(ref: str | None = None) -> tuple[str, str]:
    def read(path: str) -> str:
        if ref is None:
            return Path(path).read_text(encoding="utf-8")
        return subprocess.check_output(
            ["git", "show", f"{ref}:{path}"], encoding="utf-8"
        )

    package = tomllib.loads(read("pyproject.toml"))["project"]["version"]
    extension = json.loads(read("vscode/package.json"))["version"]
    return package, extension


def check(current: tuple[str, str], base: tuple[str, str] | None = None) -> None:
    # 只有 PR 传入目标分支的提交。打标签时必须检查，即使版本号没有变化。
    if current == base:
        return
    package, extension = current
    if package != extension:
        raise SystemExit(
            f"::error::版本不一致。pyproject.toml 为 {package}，"
            f"vscode/package.json 为 {extension}。请在同一个 PR 中同步版本。"
        )
    print(f"Portalyze 和 VS Code 插件版本一致，均为 {package}")


if __name__ == "__main__":
    base_sha = os.environ.get("PR_BASE_SHA")
    check(versions(), versions(base_sha) if base_sha else None)
