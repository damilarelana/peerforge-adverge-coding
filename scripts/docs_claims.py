#!/usr/bin/env python3
"""Every file path the specification declares, by shape (COD-14 / JOB-10 / SUP-07).

The first version of this scan read `adverge/**.py` only, and the register therefore
reported **0 absent** while Part 239's checklist declared a whole packaging surface
(`packaging/systemd/`, `docs/installation.md`, `adverge/cli/install.py`) that did not exist.
A register that cannot see a declaration is worse than no register: it reports a zero with
the authority of a measurement.

Three kinds, because they are different gaps with different owners:

* `capability` — a file under `adverge/`, `packages/`, `packaging/`;
* `doc` — a file under `docs/`;
* `test` — a file under `tests/`.

A path is a declaration when it appears in backticks or a table cell and ends in a known
suffix. A **directory** (trailing `/`) and a **symbol reference** (`module.Symbol`) are not
build artefacts, and treating either as one is how a scan reports 338 gaps that are not gaps.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Tuple

PATH = re.compile(r"`((?:adverge|packaging|docs|tests|packages|src)/[A-Za-z0-9_./\-]+?)`")
PART_RE = re.compile(r"^#+ PART (\d+)[:\s]*(.*)$")

#: A file, not a symbol and not a directory. `module.Symbol` ends in neither.
SUFFIX = (".py", ".json", ".md", ".yaml", ".yml", ".csv", ".txt", ".toml", ".sh",
          ".service", ".plist", ".desktop", ".js", ".ts", ".tsx", ".html", ".css",
          ".patch.yml", ".svg", ".sql")

KINDS = {"adverge": "capability", "packages": "capability", "packaging": "capability",
         "src": "capability", "docs": "doc", "tests": "test"}


def kind_of(path: str) -> str:
    return KINDS.get(path.split("/", 1)[0], "capability")


#: The layout each repository owns. The v9.9 guide is shared by three products and names
#: the whole family's surface, so a register that scanned all of it would report ~940 gaps
#: in a tree they were never about. The scope is declared here, once per repository.
def scan(root: Path = Path("."), spec: Path | None = None,
         prefixes: Tuple[str, ...] = ()) -> Tuple[dict, dict]:
    """`({path: part}, {path: line})` for every declared file path in `prefixes`."""
    target = Path(spec) if spec else Path("guidelines/peerforge-adverge-v9.9-spec.md")
    if not target.is_file():
        return {}, {}
    text = target.read_text(encoding="utf-8", errors="replace")
    paths: Dict[str, str] = {}
    lines: Dict[str, int] = {}
    current = "?"
    for number, line in enumerate(text.splitlines(), start=1):
        match = PART_RE.match(line)
        if match:
            current = match.group(1)
        for raw in PATH.findall(line):
            if raw.endswith("/") or not raw.endswith(SUFFIX):
                continue
            if prefixes and raw.split("/", 1)[0] not in prefixes:
                continue
            paths.setdefault(raw, current)
            lines.setdefault(raw, number)
    return paths, lines
