"""Canonicalize a markdown draft into executable Python (CI-2, Part 3.7.0).

The verification suite never sees a markdown draft. ``canonicalize_draft``
returns ``(ok, text_or_reason)``; a non-code result is a verification failure
(``ERR-CANON``), not an exception.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Tuple

ERR_CANON = "ERR-CANON"
_FENCE = re.compile(r"^```([A-Za-z0-9_+.-]*)\s*$")


def _fenced_blocks_python(text: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    info = None
    body: list[str] = []
    for line in text.splitlines():
        if line.startswith("```"):
            if info is None:
                info = line[3:].strip().lower()
                body = []
            else:
                blocks.append((info, "\n".join(body)))
                info = None
                body = []
        elif info is not None:
            body.append(line)
    if info is not None:  # unterminated fence
        blocks.append((info, "\n".join(body)))
    return blocks


def canonicalize_draft(draft_path: Path) -> Tuple[bool, str]:
    """Extract Python from a draft file.

    Rule 1: concatenate ``python``/``py`` fences (and bare fences that parse).
    Rule 2: a file that is already Python is used verbatim.
    Rule 3: otherwise ``(False, ERR_CANON + ": not-extractable")``.
    """
    try:
        text = Path(draft_path).read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return False, "%s: unreadable-draft" % ERR_CANON
    blocks = _fenced_blocks(text)
    selected: list[str] = []
    for info, body in blocks:
        if info in ("python", "py", "python3"):
            selected.append(body)
        elif info == "":
            try:
                ast.parse(body)
            except SyntaxError:
                continue
            selected.append(body)
    if selected:
        code = "\n\n".join(part.strip("\n") for part in selected if part.strip())
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return False, "%s: syntax-error line %s" % (ERR_CANON, exc.lineno)
        return True, code
    stripped = text.strip()
    if stripped and any(marker in stripped for marker in
                        ("def ", "class ", "import ", "from ")):
        try:
            ast.parse(stripped)
        except SyntaxError:
            pass
        else:
            return True, stripped
    return False, "%s: not-extractable" % ERR_CANON


def canonicalize_draft_to_main(draft_path: Path, dest_py: Path) -> Tuple[bool, str]:
    """Write the extracted Python to ``dest_py`` atomically.

    On failure a deterministic failing stub is written so downstream tools fail
    for the documented reason instead of crashing on a missing file.
    """
    ok, payload = canonicalize_draft(draft_path)
    dest_py = Path(dest_py)
    dest_py.parent.mkdir(parents=True, exist_ok=True)
    if ok:
        tmp = dest_py.with_suffix(dest_py.suffix + ".tmp")
        tmp.write_text(payload + "\n", encoding="utf-8")
        tmp.replace(dest_py)
        return True, str(dest_py)
    dest_py.write_text(
        "# %s\nraise RuntimeError(%r)\n" % (ERR_CANON, payload),
        encoding="utf-8")
    return False, payload


try:  # the native kernel is optional; the scan above stays the authority
    from adverge.native import canon as _native_canon
except Exception:  # pragma: no cover - the normal host without a build
    _native_canon = None


def _fenced_blocks(text: str) -> list[tuple[str, str]]:
    """Every fenced block as `(info, body)`. Selection stays here (PART 366 §366.4)."""
    if _native_canon is not None:
        native = _native_canon.fenced_blocks(text)
        if native is not None:
            return native
    return _fenced_blocks_python(text)
