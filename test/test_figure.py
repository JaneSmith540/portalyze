"""验证预览和导出行为，不实际启动浏览器。"""

import tempfile
import webbrowser
from pathlib import Path

import pytest

from portalyze.tools.figure import Figure, _present


def test_preview_keeps_each_figure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    opened: list[str] = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    first = _present("账户")
    second = _present("标的")
    assert isinstance(first, Figure)
    assert first.path != second.path
    assert opened == [first.path.as_uri(), second.path.as_uri()]
    assert first.path.read_text(encoding="utf-8") == "账户"
    assert second.path.read_text(encoding="utf-8") == "标的"


def test_explicit_path_is_quiet_and_save_keeps_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(webbrowser, "open", opened.append)
    monkeypatch.chdir(tmp_path)
    fig = _present("第一张", "a b/原图.html")
    _present("第二张", fig.path)
    assert not opened
    assert fig.path.read_text(encoding="utf-8") == "第二张"
    copy = fig.save("副本.html")
    assert copy.read_text(encoding="utf-8") == "第一张"
    assert "第一张" not in repr(fig)


def test_show_uses_original_absolute_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    fig = _present("净值", "图 #1.html")
    monkeypatch.chdir(tmp_path.parent)
    monkeypatch.setattr(webbrowser, "open", lambda url: url == fig.path.as_uri())
    assert fig.show()
