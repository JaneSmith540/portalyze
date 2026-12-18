"""确保发布前能发现不符合 Marketplace 尺寸要求的插件图标。"""

import struct

import pytest

from vscode.test.check_vsix import ROOT, check_icon

ICON = (ROOT / "icon.png").read_bytes()


def _with_size(width: int, height: int) -> bytes:
    return ICON[:16] + struct.pack(">II", width, height) + ICON[24:]


def test_current_icon() -> None:
    check_icon(ICON)


def test_marketplace_limit() -> None:
    check_icon(_with_size(1024, 1024))


@pytest.mark.parametrize(
    "width,height", [(1025, 256), (256, 1025), (1254, 1254), (0, 256), (256, 0)]
)
def test_invalid_icon_size(width: int, height: int) -> None:
    with pytest.raises(ValueError):
        check_icon(_with_size(width, height))


@pytest.mark.parametrize("data", [b"not PNG!" + ICON[8:33], ICON[:32]])
def test_invalid_png_header(data: bytes) -> None:
    with pytest.raises(ValueError):
        check_icon(data)
