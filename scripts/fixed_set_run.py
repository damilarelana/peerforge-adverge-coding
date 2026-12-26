#!/usr/bin/env python3
"""Run the declared fixed set and report resolve rate **and** NPcode (COD-10).

The over-edit study's warning is that resolve rate alone rewards a large patch: a
patch that changes 2.33x the lines passes the same tests. So this reports the pair,
and a run that can only produce one of them says which is missing rather than
printing the one it has.

Ground truth is **by construction**: each task ships a `test_task.py` that fails on
the shipped `task.py` and passes on `reference_solution.py`. The runner checks both
before it counts the task, so a task that already passes is `invalid_task` and is
excluded and counted — a free win would otherwise score as a solve (INV-COD-16).

    python3 scripts/fixed_set_run.py                     # validate the set
    python3 scripts/fixed_set_run.py --solve DIR         # a directory of patches
    python3 scripts/fixed_set_run.py --json
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SET = ROOT / "docs" / "fixed-set"
sys.path.insert(0, str(ROOT))

from adverge.verification import necessity  # noqa: E402


def _run(work: Path) -> bool:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "test_task.py"],
                          cwd=work, capture_output=True, text=True)
    return proc.returncode == 0


def _stage(task_dir: Path, task_py: Path | None = None) -> Path:
    work = Path(tempfile.mkdtemp(prefix="fixed-set-"))
    shutil.copy(task_dir / "test_task.py", work / "test_task.py")
    shutil.copy(task_py or (task_dir / "task.py"), work / "task.py")
    return work


def validate(task_dir: Path) -> dict:
    """INV-COD-16: the oracle fails before and passes after, or the task is invalid."""
    work = _stage(task_dir)
    before = _run(work)
    reference = _stage(task_dir, task_dir / "reference_solution.py")
    after = _run(reference)
    state = "valid" if (not before and after) else "invalid_task"
    return {"task": task_dir.name, "fails_before": not before,
            "passes_after": after, "state": state}


def resolve(task_dir: Path, patch: Path) -> dict:
    """Did the patch make the task's own test pass?"""
    work = _stage(task_dir, patch)
    return {"task": task_dir.name, "resolved": _run(work)}


def _changed_lines(before: str, after: str) -> int:
    """Lines that differ, counted as the edit distance of the line sequences."""
    import difflib
    return sum(1 for line in difflib.ndiff(before.splitlines(), after.splitlines())
               if line[:1] in "+-")


def dev_delta(task_dir: Path, patch: Path) -> dict:
    """E2: how far the solve is from the reference patch, in changed lines.

    `null` when the task ships no reference patch — a deviation from nothing is not a
    measurement, and `0` would claim the solve matched it exactly.
    """
    reference = task_dir / "reference_solution.py"
    if not reference.is_file():
        return {"delta_dev": None, "reason": "no_reference_patch"}
    before = (task_dir / "task.py").read_text(encoding="utf-8")
    solve = _changed_lines(before, patch.read_text(encoding="utf-8"))
    ref = _changed_lines(before, reference.read_text(encoding="utf-8"))
    return {"delta_dev": solve - ref, "solve_lines": solve, "reference_lines": ref}


def measure(task_dir: Path, patch: Path) -> dict:
    """NPcode for the patch: which units does the task's own test need?"""
    before = (task_dir / "task.py").read_text(encoding="utf-8")
    after = patch.read_text(encoding="utf-8")

    def oracle(files):
        work = Path(tempfile.mkdtemp(prefix="fixed-set-oracle-"))
        (work / "task.py").write_text(files.get("task.py", ""), encoding="utf-8")
        shutil.copy(task_dir / "test_task.py", work / "test_task.py")
        return _run(work)

    return necessity.measure({"task.py": before}, {"task.py": after}, oracle)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solve", default="", help="directory of <task>/task.py patches")
    parser.add_argument("--smoke", type=int, default=0,
                        help="run only N tasks and write a Markdown table beside the JSON")
    parser.add_argument("--out", default="", help="where the smoke table is written")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    tasks = sorted(p for p in SET.iterdir() if p.is_dir())
    # SHR-06: the first run over a small subset, with a human-readable artefact beside
    # the JSON. `0` means all; a positive N limits the set and says how many there were.
    available = len(tasks)
    if args.smoke:
        tasks = tasks[:max(0, args.smoke)]
    rows = [validate(task) for task in tasks]
    invalid = [row["task"] for row in rows if row["state"] != "valid"]

    report = {"tasks": len(rows), "available": available,  # E1: n = available
              "valid": len(rows) - len(invalid),
              "invalid_task": invalid, "resolved": None, "resolve_rate": None,
              "npcode": None, "necessity_state": "unmeasured", "rows": rows}
    if args.solve:
        patches = Path(args.solve)
        graded = [task for task in tasks if task.name not in invalid]
        solved = 0
        npcodes = []
        devs = []
        for task in graded:
            patch = patches / task.name / "task.py"
            if not patch.is_file():
                rows.append({"task": task.name, "resolved": None,
                             "state": "no_patch"})
                continue
            outcome = resolve(task, patch)
            solved += 1 if outcome["resolved"] else 0
            block = measure(task, patch)
            delta = dev_delta(task, patch)
            rows.append({"task": task.name, "resolved": outcome["resolved"],
                         "npcode": block.get("npcode"),
                         "necessity_state": block.get("necessity_state"),
                         **delta})
            if delta.get("delta_dev") is not None:
                devs.append(delta["delta_dev"])
            if block.get("npcode") is not None:
                npcodes.append(block["npcode"])
        graded_n = len(graded)
        report["resolved"] = solved
        report["resolve_rate"] = round(solved / graded_n, 4) if graded_n else None
        report["npcode"] = round(sum(npcodes) / len(npcodes), 4) if npcodes else None
        report["necessity_state"] = "measured" if npcodes else "unmeasured"
        # E2: median deviation from the reference patch, or null with a reason
        report["delta_dev"] = (sorted(devs)[len(devs) // 2] if devs else None)
        report["delta_dev_reason"] = "" if devs else "no_reference_patch"

    if args.smoke:
        # INV-SHR-13: the Markdown row count equals the JSON row count
        from adverge.verification.smoke import render_smoke
        out = Path(args.out) if args.out else SET.parent / "smoke"
        render_smoke(rows, len(rows), out / "report.md")

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 1 if invalid else 0
    print("fixed set: %d tasks · valid %d · invalid %d"
          % (report["tasks"], report["valid"], len(invalid)))
    for name in invalid:
        print("  INVALID %s: the shipped test already passes" % name)
    if args.solve:
        # INV-COD-17: never one without the other
        rate = report["resolve_rate"]
        code = report["npcode"]
        delta = report.get("delta_dev")
        print("resolve rate: %s · NPcode: %s · Δdev: %s"
              % ("not measured" if rate is None else "%.2f" % rate,
                 "not measured" if code is None else "%.2f" % code,
                 "not measured (no reference patch)" if delta is None
                 else "%+d line(s)" % delta))
        if rate is not None and code is None:
            print("  NPcode is missing because no patch produced a gradeable unit; "
                  "the resolve rate alone rewards size and is not reported as if it were")
    return 1 if invalid else 0




if __name__ == "__main__":
    raise SystemExit(main())
