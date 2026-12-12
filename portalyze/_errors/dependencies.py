"""可选依赖的安装提示。"""

from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def _pandas_install_hint(*, feature: str) -> Iterator[None]:
    """为 Pandas 导入失败补充安装提示，并保留原始异常。"""
    try:
        yield
    except ImportError as error:
        raise ImportError(
            f"{feature}需要 Pandas；请安装 `portalyze[plot]`。"
        ) from error
