"""Coding's memory loop: lesson → search → test (COD-09, SHR-05).

A lesson that cannot be searched for is a story. Coding's memory is
`adverge/memory/MEMORY_INDEX.yaml` — retrieval candidates with a title, a category,
a confidence and a text — and `adverge/ledger/` for what a run observed. Neither has
ever carried the search that would find the same mistake again, so a lesson recorded
there could not be checked and could not expire.

This module adds the two things that make a lesson checkable:

* `recurrence_spec(evidence)` — the deterministic grep that would find the mistake
  again. Code-shaped evidence becomes an escaped pattern; prose becomes
  `scope: none` with a reason, because a sentence from a review note is not a line in
  the tree and a replay that matches nothing has measured nothing.
* `replay(root, rows)` — run every spec over the tree. A match is reported **once per
  file** with every line (INV-SHR-12), because a file that matches ten times is one
  problem and the operator needs the lines to see it.

Three refusals, each because the alternative looks like success: no usable evidence is
`no_recurrence_spec`; an uncompilable spec fails the whole replay with no partial
result; "nothing searched" is `INFO`, never `PASS`.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

SEARCHES = Path("adverge/ledger/lesson_searches.jsonl")
INDEX = Path("adverge/memory/MEMORY_INDEX.yaml")

#: The tree a recurrence is looked for in. Product code, not the spec or the docs.
TREE = ("adverge", "scripts", "tests")

MIN_PATTERN_CHARS = 12
SKIP_SUFFIX = (".pyc", ".so", ".png", ".jpg", ".pdf", ".whl", ".zip", ".gz",
               ".db", ".sqlite", ".jsonl")

_CODE_MARKERS = re.compile(r"[(){}\[\]=:]|\bdef\b|\bclass\b|::|->|_[a-z]")


def content_sha(text: Any) -> str:
    joined = "|".join(str(item) for item in (text if isinstance(text, (list, tuple))
                                             else [text]))
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:16]


def recurrence_spec(evidence: Iterable[Any]) -> Optional[Dict[str, Any]]:
    lines = [str(line).strip() for line in evidence or [] if str(line).strip()]
    usable = [line for line in lines if len(line) >= MIN_PATTERN_CHARS]
    if not usable:
        return None
    code = [line for line in usable if _CODE_MARKERS.search(line)]
    if not code:
        return {"scope": "none", "reason": "lesson_is_prose", "pattern": "",
                "exclude": [], "evidence": usable[:3]}
    return {"scope": "tree", "reason": "",
            "pattern": "|".join(re.escape(line) for line in code[:3]),
            "exclude": [str(SEARCHES.parent) + "/", "docs/plans/"],
            "evidence": code[:3]}


def lesson_row(lesson_id: str, evidence: Iterable[Any],
               test: Optional[str] = None, category: str = "") -> Optional[Dict[str, Any]]:
    spec = recurrence_spec(evidence)
    if spec is None:
        return None
    return {"lesson_id": str(lesson_id), "category": str(category),
            "scope": spec["scope"], "pattern": spec["pattern"],
            "exclude": list(spec["exclude"]), "reason": spec["reason"],
            "test": test or None, "evidence": list(spec["evidence"]),
            "emitted_at": time.time()}


def rows_from_index(root: Path = Path(".")) -> List[Dict[str, Any]]:
    """Candidate lessons from the memory index.

    The index is YAML; this reads the two fields it needs from the block form rather
    than growing a YAML dependency, and skips anything it cannot read instead of
    guessing.
    """
    path = Path(root) / INDEX
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    current: Dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("- id:"):
            if current.get("id") and current.get("text"):
                rows.append(_from_entry(current))
            current = {"id": stripped.split(":", 1)[1].strip()}
            continue
        for field in ("title", "category", "text"):
            if stripped.startswith(field + ":"):
                current[field] = stripped.split(":", 1)[1].strip()
    if current.get("id") and current.get("text"):
        rows.append(_from_entry(current))
    return [row for row in rows if row]


def _from_entry(entry: Dict[str, str]) -> Optional[Dict[str, Any]]:
    return lesson_row(entry["id"], [entry.get("text") or ""],
                      category=entry.get("category") or "")


def read(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    target = Path(path or SEARCHES)
    if not target.is_file():
        return []
    out: List[Dict[str, Any]] = []
    for line in target.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("lesson_id"):
            out.append(row)
    return out


def emit(rows: Iterable[Dict[str, Any]], path: Optional[Path] = None) -> int:
    target = Path(path or SEARCHES)
    target.parent.mkdir(parents=True, exist_ok=True)
    seen = {str(row.get("lesson_id")) for row in read(target)}
    written = 0
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        for row in rows or []:
            if not isinstance(row, dict) or not row.get("lesson_id"):
                continue
            if str(row["lesson_id"]) in seen:
                continue
            handle.write(json.dumps(row, sort_keys=True) + "\n")
            seen.add(str(row["lesson_id"]))
            written += 1
    return written


def files_under(root: Path) -> List[Path]:
    found: List[Path] = []
    for name in TREE:
        base = Path(root) / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix not in SKIP_SUFFIX:
                found.append(path)
    return found


def replay(root: Path, rows: Iterable[Dict[str, Any]],
           retired: Iterable[str] = (),
           files: Optional[Sequence[Path]] = None) -> Dict[str, Any]:
    root = Path(root)
    retired = {str(item) for item in retired or []}
    tree = list(files) if files is not None else files_under(root)
    result: Dict[str, Any] = {"checked": 0, "skipped": [], "retired": [],
                              "matches": [], "invalid": [], "nodes": []}
    for row in rows or []:
        ident = str(row.get("lesson_id"))
        if ident in retired:
            result["retired"].append(ident)
            continue
        if str(row.get("scope") or "tree") == "none":
            result["skipped"].append({"lesson_id": ident,
                                      "reason": str(row.get("reason") or "no_scope")})
            continue
        pattern = str(row.get("pattern") or "")
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            result["invalid"].append({"lesson_id": ident, "error": str(exc)})
            continue
        result["checked"] += 1
        exclude = list(row.get("exclude") or [])
        hits: List[Dict[str, Any]] = []
        for path in tree:
            rel = str(path.relative_to(root)) if path.is_absolute() else str(path)
            if any(item and item in rel for item in exclude):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lines = [number for number, line in enumerate(text.splitlines(), 1)
                     if compiled.search(line)]
            if lines:
                hits.append({"file": rel, "lines": lines[:20], "count": len(lines)})
        if hits:
            result["matches"].append({"lesson_id": ident, "pattern": pattern,
                                      "files": hits})
        test = row.get("test")
        if test and not node_exists(root, str(test)):
            result["nodes"].append({"lesson_id": ident, "test": str(test)})
    return result


def node_exists(root: Path, node: str) -> bool:
    """INV-SHR-11: a stored node id must name a test that exists."""
    if "::" not in str(node):
        return False
    path = Path(root) / node.split("::", 1)[0]
    if not path.is_file():
        return False
    name = node.rsplit("::", 1)[-1].split("[", 1)[0]
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return re.search(r"^\s*def %s\(" % re.escape(name), text, re.MULTILINE) is not None


def verdict(result: Dict[str, Any]) -> Dict[str, str]:
    if result.get("invalid"):
        return {"status": "FAIL", "reason": "invalid_spec"}
    if result.get("matches"):
        return {"status": "FAIL", "reason": "recurrence"}
    if result.get("nodes"):
        return {"status": "FAIL", "reason": "test_missing"}
    if not result.get("checked"):
        return {"status": "INFO", "reason": "nothing_searchable"}
    return {"status": "PASS", "reason": ""}


def render(result: Dict[str, Any]) -> str:
    state = verdict(result)
    lines = ["Lesson recurrence: %s (%s)" % (state["status"],
                                             state["reason"] or "no recurrence found"),
             "checked: %d · skipped: %d · retired: %d · matched: %d"
             % (result.get("checked", 0), len(result.get("skipped") or []),
                len(result.get("retired") or []), len(result.get("matches") or []))]
    for row in result.get("invalid") or []:
        lines.append("  INVALID %s: %s" % (row["lesson_id"], row["error"]))
    for row in result.get("skipped") or []:
        lines.append("  SKIPPED %s: %s" % (row["lesson_id"], row["reason"]))
    for row in result.get("matches") or []:
        for hit in row["files"]:
            lines.append("  RECURRED %s in %s (%d line(s): %s)"
                         % (row["lesson_id"], hit["file"], hit["count"],
                            ", ".join(str(n) for n in hit["lines"][:5])))
    for row in result.get("nodes") or []:
        lines.append("  TEST MISSING %s: %s" % (row["lesson_id"], row["test"]))
    return "\n".join(lines)


__all__ = ["INDEX", "SEARCHES", "TREE", "content_sha", "emit", "files_under",
           "lesson_row", "node_exists", "read", "recurrence_spec", "render",
           "replay", "rows_from_index", "verdict"]
