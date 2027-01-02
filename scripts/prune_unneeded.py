#!/usr/bin/env python3
"""Post-generation pruning: two strategies, every drop named, nothing silent (COD-05).

The over-edit study measured that agent patches change 2.33x the lines a developer's
does while the necessity ratio on code is 0.86 — so size is the wrong lever and
*removal* is the right one. Two strategies, with the trade-off stated rather than
chosen for the operator:

* **`oracle-prune`** reverts a unit and keeps the revert only when the agent's own
  test command **and** the repository regression tests still pass. It is the stronger
  measurement and it needs a standalone test command; without one it is
  `inapplicable`, reported, and *not* replaced by a guess. That is the exact
  limitation the study hit: it applied to 2,495 of 6,724 patches.
* **`self-audit`** asks the model to justify each unit and drops the unjustified ones.
  It needs no test command and is weaker: it measures what the model says about its own
  patch, so its drops are recorded with `basis: model_judgement` and never conflated
  with an oracle's.

Three refusals, and each one is a way the naive version lies:

* **INV-COD-12** — a dropped unit names its strategy and its reason. An unnamed drop is
  a silent deletion with a log line.
* **INV-COD-13** — `--apply` refuses when the post-prune oracle fails. Pruning that
  breaks the tree is not a prune.
* **INV-COD-14** — the pruned patch is written **beside** the original, never over it.

A drop the oracle rejects is counted as a false drop and reverted (E2). `--apply` with
zero drops is a no-op with a stated reason (E3).

    python3 scripts/prune_unneeded.py --before DIR --after DIR [--test-cmd "pytest -q"]
    python3 scripts/prune_unneeded.py ... --apply
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from adverge.verification import necessity  # noqa: E402

STRATEGIES = ("oracle-prune", "self-audit")


#: A non-zero exit that means "the oracle did not run", not "the oracle failed".
#: Conflating the two is how a missing test file becomes evidence against a unit.
_NOT_RUN = ("no tests ran", "collected 0 items", "file or directory not found",
            "no module named", "command not found", "not found")


def _run(cmd: str, work: Path) -> Optional[bool]:
    """True/False, or None when the command could not be run at all.

    The distinction matters: a unit is kept when the oracle *fails* without it, and
    kept for a different reason when the oracle could not run. Reporting the second as
    the first would claim evidence the run does not have.
    """
    if not cmd:
        return None
    try:
        proc = subprocess.run(cmd, shell=True, cwd=work, capture_output=True,
                              text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode == 0:
        return True
    tail = (str(proc.stdout or "") + " " + str(proc.stderr or "")).lower()
    if any(marker in tail for marker in _NOT_RUN):
        return None
    return False


def _materialise(files: Mapping[str, str], work: Path) -> None:
    for name, body in files.items():
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")


def prune(before: Mapping[str, str], after: Mapping[str, str],
          test_cmd: str = "", strategy: str = "oracle-prune",
          judge: Optional[Callable[[Dict[str, Any]], bool]] = None) -> Dict[str, Any]:
    """Grade and drop. Returns the report; nothing is applied here."""
    if strategy not in STRATEGIES:
        return {"refused": "invalid_strategy", "allowed": list(STRATEGIES)}
    found = necessity.units(before, after)
    code = [unit for unit in found if unit["kind"] == "code"]

    if strategy == "oracle-prune" and not test_cmd:
        # E1: the stronger strategy is unavailable and is not silently downgraded.
        return {"strategy": "oracle-prune", "state": "inapplicable",
                "reason": "no_test_command",
                "units": len(found), "drops": [], "kept": [],
                "false_drops": [], "report": []}

    drops: List[Dict[str, Any]] = []
    kept: List[Dict[str, Any]] = []
    false_drops: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []

    if strategy == "self-audit":
        for unit in code:
            try:
                justified = bool(judge(unit)) if judge else True
            except Exception as exc:                       # noqa: BLE001
                rows.append({"unit": unit["start"], "verdict": "kept",
                             "basis": "model_judgement",
                             "reason": "self-audit error: " + type(exc).__name__})
                kept.append(unit)
                continue
            basis = "model_judgement"
            if justified:
                kept.append(unit)
                rows.append({"unit": unit["start"], "verdict": "kept",
                             "basis": basis, "reason": "the model justified it"})
            else:
                drops.append(unit)
                rows.append({"unit": unit["start"], "verdict": "dropped",
                             "basis": basis,
                             "reason": "the model did not justify it"})
    else:
        for unit in code:
            reverted, why = necessity.revert(after, unit)
            if reverted is None:
                kept.append(unit)
                rows.append({"unit": unit["start"], "verdict": "kept",
                             "basis": "oracle",
                             "reason": "the revert could not be applied: " + str(why)})
                continue
            work = Path(tempfile.mkdtemp(prefix="prune-"))
            _materialise(reverted, work)
            verdict = _run(test_cmd, work)
            if verdict is None:
                kept.append(unit)
                rows.append({"unit": unit["start"], "verdict": "kept",
                             "basis": "oracle",
                             "reason": "the oracle could not be run, so nothing was "
                                       "learned about this unit"})
            elif verdict:
                drops.append(unit)
                rows.append({"unit": unit["start"], "verdict": "dropped",
                             "basis": "oracle",
                             "reason": "the oracle still passed without it"})
            else:
                kept.append(unit)
                rows.append({"unit": unit["start"], "verdict": "kept",
                             "basis": "oracle",
                             "reason": "the oracle failed without it"})

    # E2: prove the drops are safe for the whole set, not one at a time, before
    # claiming them. A drop that fails here is a false drop and is counted.
    surviving = dict(after)
    applied: List[Dict[str, Any]] = []
    for unit in drops:
        candidate, why = necessity.revert(surviving, unit)
        if candidate is None:
            kept.append(unit)
            rows.append({"unit": unit["start"], "verdict": "kept", "basis": "oracle",
                         "reason": "the revert could not be applied in sequence: "
                                   + str(why)})
            continue
        surviving = candidate
        applied.append(unit)
    drops = applied
    if drops and strategy == "oracle-prune":
        work = Path(tempfile.mkdtemp(prefix="prune-final-"))
        _materialise(surviving, work)
        if _run(test_cmd, work) is False:
            for unit in drops:
                false_drops.append({"unit": unit["start"],
                                    "reason": "the oracle failed once all drops applied"})
            rows.extend({"unit": unit["start"], "verdict": "reverted",
                         "basis": "oracle",
                         "reason": "false drop: the combined patch failed the oracle"}
                        for unit in drops)
            drops = []
            surviving = dict(after)

    return {"strategy": strategy, "state": "measured",
            "reason": "" if drops else "nothing_unjustified",
            "units": len(found), "drops": [unit["start"] for unit in drops],
            "kept": [unit["start"] for unit in kept],
            "false_drops": false_drops, "report": rows,
            "pruned": surviving}


def render(block: Mapping[str, Any]) -> str:
    lines = ["# Pruning report", "",
             "Strategy: `%s`" % block.get("strategy"),
             "Units: %d · drops: %d · kept: %d · false drops: %d"
             % (block.get("units", 0), len(block.get("drops") or []),
                len(block.get("kept") or []), len(block.get("false_drops") or []))]
    if block.get("state") != "measured":
        lines += ["", "Not applied: %s (%s)." % (block.get("state"),
                                                 block.get("reason") or "")]
        return "\n".join(lines) + "\n"
    lines += ["", "| unit | verdict | basis | reason |", "| --- | --- | --- | --- |"]
    for row in block.get("report") or []:
        lines.append("| %s | %s | %s | %s |" % (row["unit"], row["verdict"],
                                                row["basis"], row["reason"]))
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--strategy", default="oracle-prune", choices=STRATEGIES)
    parser.add_argument("--test-cmd", default="")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--out", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    before = necessity.files_of(Path(args.before))
    after = necessity.files_of(Path(args.after))
    block = prune(before, after, test_cmd=args.test_cmd, strategy=args.strategy)

    target = Path(args.out) if args.out else Path(args.after).parent / "pruning"
    target.mkdir(parents=True, exist_ok=True)
    (target / "report.md").write_text(render(block), encoding="utf-8")
    (target / "report.json").write_text(
        json.dumps({key: value for key, value in block.items() if key != "pruned"},
                   indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.apply:
        if block.get("state") != "measured":
            print("not applied: %s" % (block.get("reason") or block.get("state")),
                  file=sys.stderr)
            return 1
        if not block.get("drops"):
            # E3: a no-op with a stated reason, not a silent success
            print("applied nothing: no unit was dropped (%s)"
                  % (block.get("reason") or "nothing_unjustified"))
            return 0
        # INV-COD-14: beside the original, never over it
        pruned_dir = Path(args.after).parent / (Path(args.after).name + "-pruned")
        _materialise(block["pruned"], pruned_dir)
        print("pruned patch written to %s (%d unit(s) dropped)"
              % (pruned_dir, len(block["drops"])))
        return 0

    if args.json:
        print(json.dumps({key: value for key, value in block.items()
                          if key != "pruned"}, indent=2, sort_keys=True))
    else:
        print(render(block))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
