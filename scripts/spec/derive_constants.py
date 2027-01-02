#!/usr/bin/env python3
"""Every threshold is declared four times. This proves they still agree.

One number — the assertion-strength minimum — is written down in four places in
this tree, and three of them claim to be authoritative:

| declaration | where | claims |
| --- | --- | --- |
| the gate literal | `adverge/convergence.py`, inside `verification_passed` | it *is* the enforced value |
| the contract prose | `adverge/subsystems/assertion_scorer.py` docstring | "The gate requires an average >= 2.5" |
| the policy view | `adverge/policy/gates.yaml`, `G-ASSERTIONS` | "the values the engine enforces ... `adverge/config.json` is the authority" |
| the configuration | `adverge/config.json`, `modes.<mode>.verification.assertion_strength.min_average` | it is the authority |

The same is true of the dead-code line limit and the cyclomatic ceiling. A change
that edits one and not the others is invisible: the gate keeps passing with the
old number while the document and the policy file advertise a new one. This
script makes the divergence loud.

It also reports **coverage**, which is a different question: the gate enforces one
literal for every mode, while `config.json` declares a `verification` block for
only some of them. That is reported as a WARN with the count, never as a pass and
never as a failure — the config is operator data, and editing it is a change
someone must choose.

Nothing here imports the product: the code literal is read with `ast`/regex from
the source, the YAML with a three-line scanner (no PyYAML), the JSON with `json`.
`--json` emits the rows.

    python3 scripts/spec/derive_constants.py
    python3 scripts/spec/derive_constants.py --json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]

#: Declarations this tree does not carry today, recorded so the gate can be green
#: while they are known and red the moment one grows. A row here is a *debt*, not
#: a pass: closing it requires deleting its line in the same change, because a
#: declaration that appears while its baseline row remains is also a failure
#: (`stale_baseline`). Measured 2026-11-27.
BASELINE = {
    # Both debts recorded on 2026-11-27 are **closed**: `adverge/config.json` now
    # declares `cyclomatic_complexity.complexity_max` and a `verification` block
    # for all ten modes, so the gate enforces what the config declares everywhere.
    # A future absence regresses and fails; the ledger starts empty on purpose.
    "absent": [],
    "coverage_without_verification_block": 0,
}

CONVERGENCE = "adverge/convergence.py"
SCORER = "adverge/subsystems/assertion_scorer.py"
GATES = "adverge/policy/gates.yaml"
CONFIG = "adverge/config.json"

#: One entry per threshold. `code` is a regex anchored on the metric name that
#: must capture the enforced literal; `prose` captures the value the contract
#: documents; `gate` names the policy row; `config` names the config key.
CHECKS: List[Dict[str, Any]] = [
    {
        "id": "assertion_strength",
        "code": (CONVERGENCE,
                 r'result\.get\(\s*"assertion_strength"[^)]*\)\s*\)\s*>=\s*'
                 r'([0-9]+(?:\.[0-9]+)?)'),
        "prose": (SCORER, r"average\s*>=\s*([0-9]+(?:\.[0-9]+)?)"),
        "gate": "G-ASSERTIONS",
        "config": "min_average",
    },
    {
        "id": "dead_code_lines",
        "code": (CONVERGENCE,
                 r'result\.get\(\s*"dead_code_lines"[^)]*\)\s*\)\s*<=\s*'
                 r'([0-9]+(?:\.[0-9]+)?)'),
        "prose": None,
        "gate": "G-DEAD-CODE",
        "config": "max_lines",
    },
    {
        "id": "cyclomatic_complexity",
        "code": (CONVERGENCE,
                 r'quality\.get\(\s*"complexity_max"\s*,\s*([0-9]+(?:\.[0-9]+)?)\s*\)'),
        "prose": None,
        "gate": "G-COMPLEXITY",
        "config": "complexity_max",
    },
]


def read(root: Path, relative: str) -> Optional[str]:
    try:
        return (root / relative).read_text(encoding="utf-8")
    except OSError:
        return None


def capture(text: Optional[str], pattern: str) -> Optional[str]:
    """The first capture group, or the whole match when the pattern has none."""
    if text is None:
        return None
    match = re.search(pattern, text, re.M)
    if not match:
        return None
    return match.group(1) if match.groups() else match.group(0)


def gate_rows(text: Optional[str]) -> Dict[str, Dict[str, str]]:
    """`id -> {metric, operator, value}` from the policy view, without PyYAML."""
    if text is None:
        return {}
    rows: Dict[str, Dict[str, str]] = {}
    current: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("- id:"):
            if current.get("id"):
                rows[current["id"]] = current
            current = {"id": line.split(":", 1)[1].strip()}
        elif current and ":" in line and not line.startswith("#"):
            key, _, value = line.partition(":")
            key = key.strip()
            if key in ("metric", "operator", "value"):
                current[key] = value.strip()
    if current.get("id"):
        rows[current["id"]] = current
    return rows


def config_values(node: Any, key: str, path: tuple = ()) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    if isinstance(node, dict):
        for name, value in node.items():
            if name == key and not isinstance(value, (dict, list)):
                found.append({"path": ".".join(path + (name,)), "value": value})
            found.extend(config_values(value, key, path + (name,)))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found.extend(config_values(value, key, path + (str(index),)))
    return found


def check(root: Path) -> List[Dict[str, Any]]:
    """Agreement (FAIL on divergence) plus the baselined debts (WARN)."""
    rows: List[Dict[str, Any]] = []
    gates = gate_rows(read(root, GATES))
    try:
        config = json.loads((root / CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = None

    # One ledger for the whole run: a row left over at the end means a debt was
    # paid and the baseline still claims it is owed.
    outstanding = list(BASELINE["absent"])

    for spec in CHECKS:
        counter = spec["id"]
        declared: Dict[str, Optional[str]] = {}
        failures: List[str] = []
        notes: List[str] = []

        def absent(source: str, detail: str, counter=counter) -> None:
            key = "%s:%s" % (counter, source)
            if key in outstanding:
                notes.append("known_absent: %s (%s)" % (key, detail))
                outstanding.remove(key)
            else:
                failures.append("new_gap: %s (%s)" % (key, detail))

        code_path, code_re = spec["code"]
        declared["code"] = capture(read(root, code_path), code_re)
        if declared["code"] is None:
            absent("code", "%s no longer carries the literal" % code_path)

        declared["prose"] = None
        if spec.get("prose"):
            prose_path, prose_re = spec["prose"]
            declared["prose"] = capture(read(root, prose_path), prose_re)

        row = gates.get(spec["gate"]) or {}
        declared["gate"] = row.get("value")
        if not row:
            absent("policy", "%s absent from %s" % (spec["gate"], GATES))

        found = config_values(config, spec["config"]) if config is not None else []
        values = {str(item["value"]) for item in found}
        if not found:
            absent("config", "no %r in %s" % (spec["config"], CONFIG))
        elif len(values) > 1:
            failures.append("config disagrees with itself: %s -> %s"
                            % (", ".join(item["path"] for item in found),
                               ", ".join(sorted(values))))
        declared["config"] = sorted(values)[0] if len(values) == 1 else None

        compared = {name: value for name, value in declared.items()
                    if value is not None}
        distinct = {str(value) for value in compared.values()}
        if len(distinct) > 1:
            failures.append("disagreement: %s"
                            % ", ".join("%s=%s" % (name, value)
                                        for name, value in sorted(compared.items())))

        status = "FAIL" if failures else ("WARN" if notes else "PASS")
        rows.append({
            "check": counter, "status": status,
            "enforced": declared["code"], "documented": declared["prose"],
            "policy": declared["gate"], "configured": declared["config"],
            "declarations": len(found) + 2,
            "detail": "; ".join(failures + notes),
        })

    for leftover in outstanding:
        rows.append({
            "check": leftover.replace(":", "."), "status": "FAIL",
            "enforced": "", "documented": "", "policy": "", "configured": "",
            "declarations": 0,
            "detail": "stale_baseline: the declaration now exists; delete its row "
                      "from BASELINE so the gate keeps meaning something",
        })

    # Coverage is a different question from agreement, and it is not a failure on
    # its own: changing operator config is a decision, not a defect.
    modes = config.get("modes") if isinstance(config, dict) else None
    with_block = sorted(
        name for name, block in (modes or {}).items()
        if isinstance(block, dict) and isinstance(block.get("verification"), dict))
    without = sorted(name for name in (modes or {}) if name not in with_block)
    baseline_without = int(BASELINE["coverage_without_verification_block"])
    coverage_detail = ("%d of %d modes declare a `verification` block; %d inherit "
                       "the gate literal (%s)"
                       % (len(with_block), len(modes or {}), len(without),
                          ", ".join(without)))
    if len(without) > baseline_without:
        coverage_status = "FAIL"
        coverage_detail = ("coverage_regressed: %s (baseline allows %d)"
                           % (coverage_detail, baseline_without))
    elif len(without) < baseline_without:
        coverage_status = "FAIL"
        coverage_detail = ("stale_baseline: only %d modes lack a block now; lower "
                           "BASELINE['coverage_without_verification_block'] from %d"
                           % (len(without), baseline_without))
    else:
        coverage_status = "WARN" if without else "PASS"
    rows.append({
        "check": "coverage.verification_block", "status": coverage_status,
        "enforced": str(len(modes or {})), "documented": "", "policy": "",
        "configured": str(len(with_block)), "declarations": 0,
        "detail": coverage_detail,
    })
    return rows


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    rows = check(args.root)
    failures = [row for row in rows if row["status"] == "FAIL"]
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print("[%-4s] %-32s enforced=%s documented=%s policy=%s configured=%s"
                  % (row["status"], row["check"], row["enforced"],
                     row["documented"], row["policy"], row["configured"]))
            if row["detail"]:
                print("        %s" % row["detail"])
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
