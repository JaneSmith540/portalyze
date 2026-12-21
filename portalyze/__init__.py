"""使用宇宙表分析账户绩效和研究因子组合。"""

from .catalog import _render_catalog
from .main import Portfolio

# 避免 from portalyze import * 覆盖 Python 内置的 list。
__all__ = ["Portfolio"]


def list(topic: str | None = None) -> None:
    """无需创建 Portfolio 即可打印功能总览，或按模块、完整方法名、关键词查询。"""
    print(_render_catalog(topic))
