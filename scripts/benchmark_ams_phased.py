#!/usr/bin/env python3
"""A deterministic A/B pilot: `swarm_phased` against `swarm_convergence` (coding).

The research-side harness grades with a model. This one does not: each task
carries hidden tests, the run's final artifact is searched for fenced python
blocks, they are executed in a fresh namespace and the hidden tests decide the
outcome. No grader model, no prose judgement.

What it measures:

* **correctness** — every hidden test passes, or the run is wrong;
* **extraction** — a run whose artifact contains no executable code block is
  named as such, not counted as a wrong answer by accident;
* **status and time** — the mode's own status, wall-clock seconds, and the stage
  count when the result carries one.

The pilot before this script established feasibility: a phased run completes in
~15 s and the judge accepts when the prompt does not demand a format the
product's stage record cannot satisfy. Prompts here are product-style for that
reason.

Usage (real run, spends provider tokens through the roster harnesses):

    python3 scripts/benchmark_ams_phased.py --repeat 3 --json-out \
        ../peerforge-adverge-research/docs/research/ams/<name>.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, List

ROOT = Path(__file__).resolve().parents[1]
BASE = Path("tasks")

#: The AC modes default to ``offline`` in this product: without the live mode the
#: spawner uses the deterministic fail-closed stub, so a run would measure the
#: stub, not the agents. A live measurement sets it here (an operator can still
#: override it in the environment).
os.environ.setdefault("ADVERGE_AGENT_MODE", "http")

CONVERGENCE_AGENTS = ["opencode", "hermes"]
PHASED_SESSION = {
    "phased_explorers": 2,
    "phased_team": 2,
    "phased_rounds": 2,
    "phased_max_retries": 0,
    "phased_workers": 2,
}

#: name -> (prompt tail, required callable, hidden tests). The hidden tests are
#: plain functions taking the module namespace and raising AssertionError.
TASKS: List[Dict[str, Any]] = [
    {
        "id": "add",
        "prompt": ("Implement a Python function add(a, b) that returns the sum of "
                   "two numbers. Provide a complete implementation; include tests "
                   "if useful."),
        "tests": [
            ("add(2,3)==5", lambda ns: ns["add"](2, 3) == 5),
            ("add(-2,-3)==-5", lambda ns: ns["add"](-2, -3) == -5),
            ("add(0,0)==0", lambda ns: ns["add"](0, 0) == 0),
        ],
    },
    {
        "id": "merge",
        "prompt": ("Implement a Python function merge_intervals(intervals) that "
                   "merges overlapping closed intervals. The input may be "
                   "unsorted; touching intervals ([1,2] and [2,3]) merge; an "
                   "empty list returns an empty list. Return a list of "
                   "[start, end] pairs sorted by start. Provide a complete "
                   "implementation; include tests if useful."),
        "tests": [
            ("overlap", lambda ns: ns["merge_intervals"](
                [[1, 3], [2, 6], [8, 10], [15, 18]]) == [[1, 6], [8, 10], [15, 18]]),
            ("touching", lambda ns: ns["merge_intervals"]([[1, 2], [2, 3]]) == [[1, 3]]),
            ("unsorted", lambda ns: ns["merge_intervals"]([[5, 6], [1, 2]]) == [[1, 2], [5, 6]]),
            ("empty", lambda ns: ns["merge_intervals"]([]) == []),
            ("single", lambda ns: ns["merge_intervals"]([[4, 9]]) == [[4, 9]]),
        ],
    },
    {
        "id": "semver",
        "prompt": ("Implement a Python function compare_versions(a, b) that "
                   "compares dotted numeric versions such as '1.2.3'. It returns "
                   "-1, 0 or 1. Segments are integers ('1.2.10' > '1.2.3'); a "
                   "missing segment counts as 0 ('2.0' == '2.0.0'). Provide a "
                   "complete implementation; include tests if useful."),
        "tests": [
            ("numeric", lambda ns: ns["compare_versions"]("1.2.3", "1.2.10") == -1),
            ("equal-pad", lambda ns: ns["compare_versions"]("2.0", "2.0.0") == 0),
            ("greater", lambda ns: ns["compare_versions"]("1.0.1", "1.0") == 1),
            ("reversed", lambda ns: ns["compare_versions"]("1.2.10", "1.2.3") == 1),
        ],
    },
]

_CODE = re.compile(r"```([a-zA-Z0-9_-]*)\s*\n(.*?)```", re.S)


def extract_code(text: str) -> str:
    """Every fenced ``python`` block, in order; test blocks are excluded."""
    blocks = []
    for language, body in _CODE.findall(text or ""):
        if language.lower().startswith("python") and "test" not in language.lower():
            blocks.append(body)
    return "\n\n".join(blocks)


def grade(task: Dict[str, Any], text: str) -> Dict[str, Any]:
    code = extract_code(text)
    facts: Dict[str, Any] = {"code_found": bool(code.strip()), "passed": 0,
                             "tests": len(task["tests"]), "errors": []}
    if not code.strip():
        facts["correct"] = False
        facts["errors"].append("no python code block in the artifact")
        return facts
    namespace: Dict[str, Any] = {}
    try:
        exec(compile(code, "<submission>", "exec"), namespace)  # noqa: S102 - benchmark
    except Exception as exc:  # noqa: BLE001 - a broken submission is a result
        facts["correct"] = False
        facts["errors"].append("module did not execute: %s: %s"
                               % (type(exc).__name__, exc))
        return facts
    for name, test in task["tests"]:
        try:
            ok = bool(test(namespace))
        except Exception as exc:  # noqa: BLE001
            ok = False
            facts["errors"].append("%s raised %s: %s" % (name, type(exc).__name__, exc))
        if ok:
            facts["passed"] += 1
        else:
            facts["errors"].append("%s failed" % name)
    facts["correct"] = facts["passed"] == facts["tests"]
    return facts


def _artifact(result: Dict[str, Any], task_id: str) -> str:
    for key in ("final_output", "output"):
        value = result.get(key)
        if isinstance(value, str) and value and Path(value).is_file():
            return Path(value).read_text(encoding="utf-8", errors="replace")
    for path in (BASE / task_id / "final" / "verified_result.md",
                 BASE / task_id / "final" / "stage_output.md"):
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="replace")
    return ""


def run_one(task: Dict[str, Any], mode: str) -> Dict[str, Any]:
    from adverge.orchestrator import run_pipeline

    session: Dict[str, Any] = {"mode": mode, "agents": list(CONVERGENCE_AGENTS)}
    if mode == "swarm_phased":
        session.update(PHASED_SESSION)
    task_id = "coding-%s-%s-%d" % (task["id"], mode, int(time.time()))
    started = time.time()
    error = ""
    result: Dict[str, Any] = {}
    try:
        result = run_pipeline(task_id, task["prompt"], session) or {}
    except Exception as exc:  # noqa: BLE001 - a failed run is a row
        error = "%s: %s" % (type(exc).__name__, exc)
        traceback.print_exc()
    elapsed = round(time.time() - started, 1)
    text = _artifact(result, task_id)
    row: Dict[str, Any] = {
        "task": task["id"],
        "mode": mode,
        "task_id": task_id,
        "status": result.get("status"),
        "verdict": result.get("verdict"),
        "elapsed_s": elapsed,
        "stages": len(result.get("stages") or []),
        "error": error,
        "grade": grade(task, text),
        "artifact_head": text[:800],
    }
    return row


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", default="", help="comma-separated task ids")
    parser.add_argument("--modes", default="swarm_convergence,swarm_phased")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()
    wanted = [name.strip() for name in args.tasks.split(",") if name.strip()]
    tasks = [task for task in TASKS if not wanted or task["id"] in wanted]
    modes = [mode.strip() for mode in args.modes.split(",") if mode.strip()]
    if not tasks:
        parser.error("no task matched: %s" % ", ".join(t["id"] for t in TASKS))
    out = Path(args.json_out) if args.json_out else None
    rows: List[Dict[str, Any]] = []
    for mode in modes:
        for task in tasks:
            for repeat in range(1, max(1, args.repeat) + 1):
                print("[coding pilot] %s / %s (repeat %d) ..."
                      % (mode, task["id"], repeat), flush=True)
                row = run_one(task, mode)
                row["repeat"] = repeat
                rows.append(row)
                print("[coding pilot] %s / %s -> status=%s correct=%s (%d/%d) %ss"
                      % (mode, task["id"], row["status"],
                         row["grade"]["correct"], row["grade"]["passed"],
                         row["grade"]["tests"], row["elapsed_s"]), flush=True)
                if out is not None:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(json.dumps({
                        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "convergence_agents": CONVERGENCE_AGENTS,
                        "phased_session": PHASED_SESSION,
                        "rows": rows,
                    }, indent=2) + "\n", encoding="utf-8")
    print("\n| task | mode | rep | status | code | tests | correct | time |")
    print("|---|---|---|---|---|---|---|---|")
    for row in rows:
        print("| %s | %s | %s | %s | %s | %d/%d | %s | %ss |" % (
            row["task"], row["mode"], row.get("repeat", 1), row["status"],
            row["grade"]["code_found"], row["grade"]["passed"],
            row["grade"]["tests"], row["grade"]["correct"], row["elapsed_s"]))
    print("\nAggregate by mode (hidden-test pass rate):")
    for mode in modes:
        mode_rows = [row for row in rows if row["mode"] == mode]
        correct = sum(1 for row in mode_rows if row["grade"]["correct"])
        elapsed = sum(float(row["elapsed_s"] or 0) for row in mode_rows)
        print("- %s: %d/%d runs correct; %d runs; %.0fs total"
              % (mode, correct, len(mode_rows), len(mode_rows), elapsed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
