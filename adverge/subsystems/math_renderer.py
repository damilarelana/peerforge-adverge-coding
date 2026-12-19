"""Formula rendering (Part 63, Part 216).

Renders a small, explicit formula language to plain text and HTML-escaped
markup. It does not accept raw HTML or arbitrary LaTeX, so a formula cannot
become an injection vector.
"""
from __future__ import annotations

import html
from dataclasses import dataclass
from typing import Any, Dict, List

SUPERSCRIPTS = {"2": "²", "3": "³", "n": "ⁿ"}


@dataclass(frozen=True)
class Formula:
    left: str
    operator: str
    right: str

    def __post_init__(self) -> None:
        if not self.left.strip() or not self.right.strip():
            raise ValueError("both sides are required")
        if self.operator not in ("=", "≈", "<", ">", "<=", ">="):
            raise ValueError("unsupported operator: %s" % self.operator)

    def as_dict(self) -> Dict[str, Any]:
        return {"left": self.left, "operator": self.operator, "right": self.right,
                "text": self.text(), "html": self.html()}

    def text(self) -> str:
        return "%s %s %s" % (self.left.strip(), self.operator, self.right.strip())

    def html(self) -> str:
        return html.escape(self.text(), quote=True)


def parse(line: str) -> Formula:
    for operator in ("<=", ">=", "=", "≈", "<", ">"):
        if operator in line:
            left, _, right = line.partition(operator)
            return Formula(left, operator, right)
    raise ValueError("no operator in formula: %r" % line)


def superscript(power: str) -> str:
    return "".join(SUPERSCRIPTS.get(character, "^" + character) for character in str(power))


def render(formulas: List[str], *, fmt: str = "text") -> str:
    if fmt not in ("text", "html"):
        raise ValueError("fmt must be text or html")
    rows = []
    for line in formulas:
        formula = parse(line)
        rows.append(formula.html() if fmt == "html" else formula.text())
    return "\n".join(rows)
