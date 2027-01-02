"""Chart rendering to SVG (Part 216).

Renders a bar chart model as inline SVG with escaped labels and no scripts, no
external references, and no event attributes. The output is a string a test can
assert on.
"""
from __future__ import annotations

import html
from typing import Any, Dict, List

PALETTE = ("#4f8cff", "#2ea36b", "#d9822b", "#a45bd3")


def _num(value: float) -> str:
    return ("%.3f" % float(value)).rstrip("0").rstrip(".")


def bar_chart(chart: Dict[str, Any], *, width: int = 480, height: int = 240,
              gap: int = 8) -> str:
    values: List[float] = list(chart.get("values") or [])
    labels: List[str] = list(chart.get("labels") or [])
    if not values:
        raise ValueError("chart has no values")
    if len(labels) != len(values):
        raise ValueError("labels and values must have the same length")
    peak = max(1e-9, max(values))
    top = 20
    bottom = 30
    plot = height - top - bottom
    slot = (width - 2 * top) / len(values)
    bar_width = max(2.0, slot - gap)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
             'role="img" aria-label="%s">' % (width, height, html.escape(str(chart.get("name", "chart")), quote=True))]
    for index, value in enumerate(values):
        bar_height = max(0.0, (float(value) / peak) * plot)
        x = top + index * slot
        y = top + plot - bar_height
        parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s"/>'
                     % (_num(x), _num(y), _num(bar_width), _num(bar_height),
                        PALETTE[index % len(PALETTE)]))
        parts.append('<text x="%s" y="%d" font-size="10" text-anchor="middle">%s</text>'
                     % (_num(x + bar_width / 2), height - 10,
                        html.escape(str(labels[index]))))
    parts.append("</svg>")
    return "".join(parts)


def assert_safe(svg: str) -> bool:
    lowered = svg.lower()
    return not any(token in lowered for token in
                   ("<script", "onclick=", "onload=", "href=", "xlink:", "javascript:"))
