"""离线图表的预览与保存。"""

import webbrowser
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile


@dataclass(frozen=True)
class Figure:
    """一次绘图的原始页面。浏览器内的编辑请在画布中另存。"""

    path: Path
    _html: str = field(repr=False)

    def save(self, path: str | Path) -> Path:
        """将原始图表另存为离线 HTML，返回写入的路径。"""
        return _save_html(self._html, path)

    def show(self) -> bool:
        """用默认浏览器打开图表，未能启动浏览器时可自行打开 path。"""
        return webbrowser.open(self.path.as_uri())


def _save_html(html: str, path: str | Path) -> Path:
    destination = Path(path).absolute()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
    return destination


def _present(html: str, path: str | Path | None = None) -> Figure:
    """指定路径时只写文件。默认在独立的临时文件中预览，避免多图互相覆盖。"""
    if path is not None:
        return Figure(_save_html(html, path), html)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", prefix="portalyze-", suffix=".html", delete=False
    ) as preview:
        preview.write(html)
    figure = Figure(Path(preview.name), html)
    figure.show()
    return figure
