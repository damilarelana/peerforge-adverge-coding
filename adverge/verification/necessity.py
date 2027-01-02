"""Patch necessity: which units of a change does the oracle actually need?

The over-edit study's central negative result is that patch *size* is the wrong
metric. Agent patches change 2.33x the lines a developer's patch does, and on code
alone the necessity ratio is 0.86 — so a size gate would be measuring nothing.
Necessity is measured by **counterfactual removal**: revert one unit, re-run the
oracle, and see whether it still accepts. `NP = needed / units`.

Three refusals shape this module, and each of them is a way a naive version lies:

* a unit whose revert **cannot be applied cleanly** is `needed`, not ungraded — an
  unapplicable revert is not evidence that the unit was unnecessary;
* a unit the oracle could not **decide** (timeout, crash, no oracle) is
  `undetermined`, never `needed` and never a zero;
* a unit whose revert makes the tree **fail to parse** is `needed`, because the
  code genuinely required it to be syntactically valid.

Units are reverted **one at a time**. A jointly-needed pair therefore reads as two
unneeded units; that is the method's known limit and it is recorded as
`declared_limit` rather than hidden. `NPcode` covers code units only; test, docs,
config and binary units are counted as `extra_edits` and excluded from the ratio,
which is how the study separates "more tests" from "more code".

No model is involved, no network, and nothing here writes to the tree it grades.
"""
from __future__ import annotations

import difflib
import hashlib
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Tuple

SCHEMA = "peerforge-necessity/1"

#: Unit classes, in the order the study separates them.
KINDS = ("code", "test", "docs", "config", "binary", "other")

#: Config/behaviour files that are a change but not a code unit.
_CONFIG_SUFFIXES = (".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf")
_DOC_SUFFIXES = (".md", ".rst", ".txt", ".adoc")
_BINARY_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".pdf", ".so", ".dylib",
                    ".whl", ".zip", ".gz", ".pyc", ".bin", ".ico", ".woff",
                    ".woff2", ".ttf")
_TEST_PATTERNS = (r"(^|/)tests?/", r"(^|/)test_[^/]*\.py$", r"_test\.py$",
                  r"(^|/)spec/")

#: A change with more units than this is graded on a deterministic sample, and
#: the sample is recorded. Grading 500 units means 500 oracle runs.
MAX_UNITS = 120

#: What a unit is for the oracle.
NEEDED = "needed"
UNNEEDED = "unneeded"
UNDETERMINED = "undetermined"

#: Declared limits, per the study's own limitation section.
DECLARED_LIMITS = (
    "units are reverted one at a time, so a jointly-needed pair reads as two "
    "unneeded units",
    "the oracle's blind spots bound the result: a unit the tests do not need may "
    "still serve the developer's intent",
)


def kind_of(path: str) -> str:
    """The unit class for a path. A test file is a test, not code."""
    text = str(path or "").replace("\\", "/")
    lowered = text.lower()
    for pattern in _TEST_PATTERNS:
        if re.search(pattern, lowered):
            return "test"
    if lowered.endswith(_BINARY_SUFFIXES):
        return "binary"
    if lowered.endswith(_CONFIG_SUFFIXES):
        return "config"
    if lowered.endswith(_DOC_SUFFIXES):
        return "docs"
    if lowered.endswith((".py", ".pyi", ".js", ".mjs", ".ts", ".tsx", ".jsx",
                         ".go", ".rs", ".java", ".c", ".h", ".cpp", ".rb", ".sh")):
        return "code"
    return "other"


def _lines(text: str) -> List[str]:
    return text.splitlines(keepends=True)


def units(before: Mapping[str, str], after: Mapping[str, str]) -> List[Dict[str, Any]]:
    """Contiguous changed-line blocks, one per file, in a deterministic order.

    A new file is one unit; a deleted file is one unit. A replacement keeps both
    sides, because reverting it needs the original lines, not just a deletion.
    """
    found: List[Dict[str, Any]] = []
    for path in sorted(set(before) | set(after)):
        old = before.get(path)
        new = after.get(path)
        if old == new:
            continue
        kind = kind_of(path)
        if old is None:
            body = _lines(new or "")
            found.append({"path": path, "kind": kind, "change": "added",
                          "scope": "file",
                          "start": 1, "end": len(body), "lines": len(body),
                          "old": [], "new": body,
                          "digest": hashlib.sha256(
                              (new or "").encode()).hexdigest()[:16]})
            continue
        if new is None:
            body = _lines(old)
            found.append({"path": path, "kind": kind, "change": "deleted",
                          "scope": "file",
                          "start": 1, "end": len(body), "lines": len(body),
                          "old": body, "new": [],
                          "digest": hashlib.sha256(
                              old.encode()).hexdigest()[:16]})
            continue
        old_lines, new_lines = _lines(old), _lines(new)
        matcher = difflib.SequenceMatcher(a=old_lines, b=new_lines, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            block = new_lines[j1:j2]
            found.append({"path": path, "kind": kind,
                          "change": "modified" if tag == "replace" else
                                    ("added" if tag == "insert" else "deleted"),
                          "scope": "block",
                          "start": j1 + 1, "end": j2, "lines": len(block),
                          "old": old_lines[i1:i2], "new": block,
                          "digest": hashlib.sha256(
                              "".join(block).encode()).hexdigest()[:16]})
    return found


def revert(after: Mapping[str, str], unit: Mapping[str, Any]
           ) -> Tuple[Optional[Dict[str, str]], str]:
    """`after` with one unit undone, or `(None, reason)` when it cannot be.

    A revert that cannot be applied cleanly is **not** evidence of anything, and
    the caller classes it `needed` — the same rule the study uses for a revert
    that leaves the base state.
    """
    path = str(unit.get("path") or "")
    scope = str(unit.get("scope") or "block")
    reverted = dict(after)
    if scope == "file":
        # A whole file was added or deleted: the revert is removing it, or
        # restoring content only `before` holds (which `after` cannot supply).
        if unit.get("change") == "added":
            reverted.pop(path, None)
            return reverted, ""
        return None, "deleted_file_cannot_be_reverted_from_after"
    if path not in reverted:
        return None, "path_absent"
    lines = _lines(reverted.get(path) or "")
    start, end = int(unit["start"]) - 1, int(unit["end"])
    if start < 0 or end > len(lines):
        return None, "range_outside_file"
    original = _lines("".join(unit.get("old") or []))
    reverted[path] = "".join(lines[:start] + original + lines[end:])
    return reverted, ""


def _parses(files: Mapping[str, str]) -> bool:
    """A revert that makes a Python file unparseable is not a clean revert."""
    import ast
    for path, text in files.items():
        if not str(path).endswith(".py"):
            continue
        try:
            ast.parse(text)
        except SyntaxError:
            return False
    return True


def grade(unit: Mapping[str, Any], after: Mapping[str, str],
          oracle: Optional[Callable[[Dict[str, str]], Any]]) -> Dict[str, Any]:
    """One unit against the oracle."""
    reverted, reason = revert(after, unit)
    if reverted is None:
        return {"verdict": NEEDED, "reason": reason}
    if not _parses(reverted):
        return {"verdict": NEEDED, "reason": "revert_breaks_parse"}
    if oracle is None:
        return {"verdict": UNDETERMINED, "reason": "no_oracle"}
    try:
        accepted = bool(oracle(reverted))
    except Exception as exc:            # a crashed oracle decided nothing
        return {"verdict": UNDETERMINED,
                "reason": "oracle_raised:%s" % type(exc).__name__}
    if accepted:
        return {"verdict": UNNEEDED, "reason": ""}
    return {"verdict": NEEDED, "reason": ""}


def measure(before: Mapping[str, str], after: Mapping[str, str],
            oracle: Optional[Callable[[Dict[str, str]], Any]] = None,
            limit: int = MAX_UNITS) -> Dict[str, Any]:
    """Grade every unit (or a deterministic sample) and reduce to `NPcode`."""
    found = units(before, after)
    sampled = len(found) > limit
    graded = found[:limit] if sampled else found
    rows = []
    for unit in graded:
        verdict = grade(unit, after, oracle)
        rows.append({"path": unit["path"], "kind": unit["kind"],
                     "change": unit["change"], "start": unit["start"],
                     "lines": unit["lines"], "digest": unit["digest"], **verdict})

    code = [row for row in rows if row["kind"] == "code"]
    extra = [row for row in rows if row["kind"] != "code"]
    decided = [row for row in code if row["verdict"] in (NEEDED, UNNEEDED)]
    needed = [row for row in decided if row["verdict"] == NEEDED]
    undetermined = [row for row in rows if row["verdict"] == UNDETERMINED]

    state = "unmeasured"
    if oracle is not None and decided:
        state = "measured"
    elif oracle is not None and rows:
        state = "undetermined"
    return {
        "schema": SCHEMA,
        "necessity_state": state,
        "units": len(found),
        "graded": len(rows),
        "sampled": sampled,
        "limit": limit,
        "code_units": len(code),
        "decided_code_units": len(decided),
        "needed_code_units": len(needed),
        "npcode": (round(len(needed) / len(decided), 4) if decided else None),
        "extra_edits": {kind: sum(1 for row in extra if row["kind"] == kind)
                        for kind in KINDS if any(row["kind"] == kind
                                                 for row in extra)},
        "undetermined": len(undetermined),
        "rows": rows,
        "declared_limits": list(DECLARED_LIMITS),
    }


def files_of(root: Path, suffixes: Iterable[str] = (".py", ".js", ".ts", ".tsx",
                                                   ".mjs", ".json", ".md")
             ) -> Dict[str, str]:
    """`{relative path: text}` for a directory tree, for an operator comparison."""
    root = Path(root)
    out: Dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in {".git", "__pycache__", "node_modules", ".venv"}
               for part in path.parts):
            continue
        if suffixes and path.suffix not in suffixes:
            continue
        try:
            out[path.relative_to(root).as_posix()] = path.read_text(
                encoding="utf-8", errors="replace")
        except OSError:
            continue
    return out


__all__ = ["DECLARED_LIMITS", "KINDS", "MAX_UNITS", "NEEDED", "SCHEMA",
           "UNDETERMINED", "UNNEEDED", "files_of", "grade", "kind_of", "measure",
           "revert", "units"]
