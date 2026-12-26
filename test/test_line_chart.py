"""离线图表应原样保留数据，标签文字不可改变页面结构。"""

import json

from portalyze.tools.line_chart import _chart_html


def test_chart_embeds_data_as_text() -> None:
    data: dict[str, object] = {
        "kind": "feature",
        "title": "收益 </script><img src=x>",
        "seriesNames": ["@@chart.js@@"],
        "dates": ["2026-01-01", "2026-01-02"],
        "series": [[None, 1.2]],
    }
    html = _chart_html(data)
    payload = html.split('<script id="payload" type="application/json">', 1)[1]
    assert json.loads(payload.split("</script>", 1)[0]) == data
    assert "<img src=x>" not in html
    assert "function paint(" in html
    assert "<script src=" not in html
    assert "@@" not in _chart_html({})


def test_chart_includes_both_font_menus() -> None:
    html = _chart_html({})
    assert "英文字体" in html and "Times New Roman" in html
    assert "中文字体" in html and "宋体" in html
