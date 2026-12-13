"""绘图和报告共用的演示格式。"""

from html import escape


def _format_cash(value: float) -> str:
    """仅格式化用户传入的现金，不进行指标计算。"""
    return f"{value:,.2f}"


def _format_demo_equity(summary: str, period: str) -> str:
    """展示日级净值图的占位说明及账户汇总。"""
    return f"[DEMO] 净值图入口；演示展示周期：{period}。尚未绘图。\n{summary}"


def _format_demo_html(summary: str, chart: str) -> str:
    """将演示内容转义后放入 HTML，显式标注为架构 demo。"""
    return f"""<!doctype html>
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
