"""将账户摘要和净值图说明保存为演示 HTML。"""

from html import escape
from pathlib import Path


def _write_html_report(path: str | Path, summary: str, chart: str) -> Path:
    """转义报告内容并写入指定文件，返回文件路径。"""
    html = f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>Portalyze 架构 DEMO</title></head>
<body>
<h1>Portalyze 架构演示 [DEMO]</h1>
<p>本报告仅展示模块连接，尚未读取宇宙表、计算绩效或绘制真实图表。</p>
<h2>计算入口</h2>
<pre>{escape(summary)}</pre>
<h2>绘图入口</h2>
<pre>{escape(chart)}</pre>
</body>
</html>
"""
    destination = Path(path)
    destination.write_text(html, encoding="utf-8")
    return destination
