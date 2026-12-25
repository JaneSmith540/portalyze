"""把折线图数据和画布资源一起写入离线 HTML。"""

import json
from importlib.resources import files
from pathlib import Path


def _write_chart(payload: dict[str, object], path: str | Path) -> Path:
    """只嵌入作图所需的数据。标的和特征名作为纯文本，不能结束 script 标签。"""
    data = json.dumps(payload, allow_nan=False, separators=(",", ":"))
    assets = files("portalyze").joinpath("_charts")
    page = assets.joinpath("line_chart.html").read_text(encoding="utf-8")
    for name in ("canvas.css", "chart.js", "editor.js"):
        page = page.replace(
            f"@@{name}@@", assets.joinpath(name).read_text(encoding="utf-8")
        )
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        page.replace("@@DATA@@", data.replace("<", r"\u003c")), encoding="utf-8"
    )
    return destination
