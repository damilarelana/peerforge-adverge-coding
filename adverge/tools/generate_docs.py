"""Documentation generation (Part 63).

Renders a deterministic index from module docstrings. A module with no docstring
is listed as undocumented rather than given an invented summary.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any, Dict, Iterable


def generate(paths: Iterable[Path | str]) -> Dict[str, Any]:
    rows = []
    for raw in paths:
        path = Path(raw)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            rows.append({"path": str(path), "summary": "", "documented": False})
            continue
        doc = ast.get_docstring(tree) or ""
        rows.append({"path": str(path), "summary": doc.splitlines()[0] if doc else "",
                     "documented": bool(doc.strip())})
    rows.sort(key=lambda row: row["path"])
    return {"modules": rows, "undocumented": [row["path"] for row in rows
                                              if not row["documented"]]}
