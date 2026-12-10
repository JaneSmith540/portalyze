"""将图表规格输出为独立 HTML 文件。"""

from datetime import date
from html import escape
from pathlib import Path


def _write_html(
    path: str | Path,
    *,
    title: str,
    dates: tuple[date, ...],
    values: tuple[float | None, ...],
    value_label: str,
) -> Path:
    """写入只含内嵌 SVG 的 HTML；缺失值会形成线段断点。"""
    if len(dates) != len(values):
        raise ValueError("图表日期和数值的长度必须一致。")
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    svg = _make_svg(title, dates, values, value_label)
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <style>
    body {{ margin: 0; padding: 2rem; color: #172033; font: 16px/1.5 system-ui, sans-serif; }}
    main {{ max-width: 1000px; margin: 0 auto; }}
    svg {{ display: block; width: 100%; height: auto; }}
  </style>
</head>
<body><main><h1>{escape(title)}</h1>{svg}</main></body>
</html>
"""
    destination.write_text(html, encoding="utf-8")
    return destination


def _make_svg(
    title: str,
    dates: tuple[date, ...],
    values: tuple[float | None, ...],
    value_label: str,
) -> str:
    """创建带日期、数值刻度的 SVG 折线图。"""
    width, height = 960, 520
    left, right, top, bottom = 92, 32, 36, 76
    plot_width = width - left - right
    plot_height = height - top - bottom
    present = [value for value in values if value is not None]
    if present:
        low, high = min(present), max(present)
        padding = (high - low) * 0.08 if high != low else max(abs(high) * 0.08, 1.0)
        low -= padding
        high += padding
    else:
        low, high = 0.0, 1.0

    def x_position(index: int) -> float:
        if len(values) < 2:
            return left + plot_width / 2
        return left + plot_width * index / (len(values) - 1)

    def y_position(value: float) -> float:
        return top + plot_height * (high - value) / (high - low)

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title, quote=True)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    for tick in range(5):
        tick_value = high - (high - low) * tick / 4
        y = y_position(tick_value)
        elements.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#e5eaf1"/>',
        )
        elements.append(
            f'<text x="{left - 12}" y="{y + 5:.1f}" text-anchor="end" fill="#536174" font-size="13">{tick_value:,.4g}</text>',
        )
    elements.append(
        f'<text x="20" y="{top + plot_height / 2:.1f}" transform="rotate(-90 20 {top + plot_height / 2:.1f})" text-anchor="middle" fill="#344258" font-size="14">{escape(value_label)}</text>',
    )
    elements.append(
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_height}" stroke="#8b96a8"/>',
    )
    elements.append(
        f'<line x1="{left}" y1="{top + plot_height}" x2="{width - right}" y2="{top + plot_height}" stroke="#8b96a8"/>',
    )
    if dates:
        if len(dates) > 1:
            tick_count = min(4, len(dates) - 1)
            tick_indexes = sorted(
                {
                    round(index * (len(dates) - 1) / tick_count)
                    for index in range(tick_count + 1)
                }
            )
        else:
            tick_indexes = [0]
        for index in tick_indexes:
            elements.append(
                f'<text x="{x_position(index):.1f}" y="{top + plot_height + 28}" text-anchor="middle" fill="#536174" font-size="13">{dates[index].isoformat()}</text>',
            )

    segments: list[list[tuple[float, float]]] = []
    current: list[tuple[float, float]] = []
    for index, datum in enumerate(values):
        if datum is None:
            if current:
                segments.append(current)
                current = []
        else:
            current.append((x_position(index), y_position(datum)))
    if current:
        segments.append(current)
    for segment in segments:
        if len(segment) > 1:
            points = " ".join(f"{x:.1f},{y:.1f}" for x, y in segment)
            elements.append(
                f'<polyline points="{points}" fill="none" stroke="#2563eb" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>',
            )
        for x, y in segment:
            elements.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="#2563eb"/>',
            )
    if not present:
        elements.append(
            f'<text x="{left + plot_width / 2:.1f}" y="{top + plot_height / 2:.1f}" text-anchor="middle" fill="#6b7280" font-size="16">当前区间没有有效数值</text>',
        )
    elements.append("</svg>")
    return "".join(elements)
