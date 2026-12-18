"""发布前核对 VSIX 内的插件身份、版本和 Marketplace 展示资源。"""

import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """检查最终上传的包，避免打包时遗漏文件或错误改写截图地址。"""
    source = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    with ZipFile(ROOT / "portalyze-completion.vsix") as package:
        manifest = json.loads(package.read("extension/package.json"))
        extension_id = f"{manifest['publisher']}.{manifest['name']}"
        if extension_id != "JaneSmith540.portalyze-completion":
            raise ValueError(f"插件标识不符，实际为 {extension_id}")
        if manifest["version"] != source["version"]:
            raise ValueError("VSIX 版本与 vscode/package.json 不一致")
        for name in ("extension.js", "members.js", "catalog.json", "icon.png"):
            if package.read(f"extension/{name}") != (ROOT / name).read_bytes():
                raise ValueError(f"安装包中的 {name} 与源码不一致")
        if manifest.get("icon") != "icon.png":
            raise ValueError("插件未使用 Portalyze 图标")
        readme = package.read("extension/readme.md").decode("utf-8")
        image = (
            "https://raw.githubusercontent.com/JaneSmith540/portalyze/"
            "master/vscode/completion.png"
        )
        if f"]({image})" not in readme:
            raise ValueError("请核对 Marketplace 介绍中的截图地址")
        print(f"{extension_id} {manifest['version']} 安装包检查通过")


if __name__ == "__main__":
    main()
