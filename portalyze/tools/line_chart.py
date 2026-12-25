"""把折线图数据和画布资源一起写入离线 HTML。"""

import json
import re
from importlib.resources import files


def _chart_html(payload: dict[str, object]) -> str:
    """只嵌入作图所需的数据。标的和特征名作为纯文本，不能结束 script 标签。"""
    data = json.dumps(payload, allow_nan=False, separators=(",", ":"))
    assets = files("portalyze").joinpath("_charts")
    page = assets.joinpath("line_chart.html").read_text(encoding="utf-8")
    for name in re.findall(r"@@(\w+\.(?:js|css))@@", page):
        source = assets.joinpath(name).read_text(encoding="utf-8")
        page = page.replace(f"@@{name}@@", source)
    return page.replace("@@DATA@@", data.replace("<", r"\u003c"))
