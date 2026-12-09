"""格式化工具 demo：被计算与报告模块复用。"""

from html import escape


def _format_cash(value: float) -> str:
    """仅格式化用户传入的现金，不进行指标计算。"""
    return f"{value:,.2f}"


def _format_demo_html(summary: str, chart: str) -> str:
    """将演示内容转义后放入 HTML，显式标注为架构 demo。"""
    return f"""<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>Portalyze 架构 DEMO</title></head>
<body>
<h1>Portalyze 架构演示 [DEMO]</h1>
<p>本报告仅演示模块组合；分组后的汇总为初始分配结果，尚未计算绩效或绘制真实图表。</p>
<h2>计算入口</h2>
<pre>{escape(summary)}</pre>
<h2>绘图入口</h2>
<pre>{escape(chart)}</pre>
</body>
</html>
"""
