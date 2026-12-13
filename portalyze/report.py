"""将账户汇总和净值图说明保存为演示 HTML。"""

from pathlib import Path

from .calculate import _Calculate
from .tools.formatting import _format_demo_equity, _format_demo_html
from .tools.time import _demo_display_period


class _Report:
    """由 Portfolio 自动创建的内部报告入口。"""

    def __init__(self, calculate: _Calculate) -> None:
        self._calculate = calculate

    def html(self, path: str | Path) -> Path:
        """将带有 DEMO 标识的演示报告写入指定路径，并返回该路径。"""
        summary = str(self._calculate.summary())
        chart = _format_demo_equity(summary, _demo_display_period())
        destination = Path(path)
        destination.write_text(_format_demo_html(summary, chart), encoding="utf-8")
        return destination
