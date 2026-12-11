"""报告模块 demo：组合计算和绘图入口，保存演示 HTML。"""

from pathlib import Path

from .calculate import _Calculate
from .plot import _Plot
from .tools.formatting import _format_demo_html


class _Report:
    """由 Portfolio 自动创建的内部报告入口。"""

    def __init__(self, calculate: _Calculate, plot: _Plot) -> None:
        self._calculate = calculate
        self._plot = plot

    def html(self, path: str | Path) -> Path:
        """将带有 DEMO 标识的演示报告写入指定路径，并返回该路径。"""
        summary = self._calculate.summary()
        chart = self._plot.equity()
        destination = Path(path)
        destination.write_text(_format_demo_html(str(summary), chart), encoding="utf-8")
        return destination
