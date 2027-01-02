#!/usr/bin/env python3
"""scripts/continuity/resume.py — v1.1

Resume an interrupted continuity change from its last completed phase.

A FID (Foundations Improvement Descriptor) is
``FOUNDATIONS/changes/<change_id>.json``:

    {
      "change_id": "CHG-20260911-001",
      "plan": "design/specs/improvement-plans/foo.md",   # optional
      "phases_completed": ["READ", "PREFLIGHT", "DECLARE", "EDIT"],
      "phases_remaining": ["POSTFLIGHT", "COMMIT"],
      "status": "in_progress"                            # or "complete"
    }

Resume runs the next mechanical phase only when it has a runnable command:

  * POSTFLIGHT pending  -> ``postflight.py <change_id>`` (which itself runs
    regenerate -> recompute -> validate -> mark POSTFLIGHT complete)
  * PREFLIGHT pending   -> ``preflight.py <plan> --json`` (read-only touch-list)
  * anything else       -> print the state and exit 0

``--json`` emits a machine-readable plan without executing it. ``--dry-run``
records nothing and runs nothing, which is what CI uses.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FOUND = REPO / "FOUNDATIONS"
CHANGES = FOUND / "changes"
HERE = Path(__file__).resolve().parent


def _load(change_id: str) -> dict:
    path = CHANGES / f"{change_id}.json"
    if not path.exists():
        raise FileNotFoundError(
            f"no FID for {change_id!r} at {path.relative_to(REPO)}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} does not contain a JSON object")
    return data


def _save(change_id: str, data: dict) -> None:
    path = CHANGES / f"{change_id}.json"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _mark(data: dict, phase: str) -> None:
    completed = data.setdefault("phases_completed", [])
    remaining = data.setdefault("phases_remaining", [])
    if phase not in completed:
        completed.append(phase)
    data["phases_remaining"] = [p for p in remaining if p != phase]


def plan(change_id: str, data: dict) -> dict:
    remaining = data.get("phases_remaining") or []
    if data.get("status") == "complete" or not remaining:
        return {"change_id": change_id, "action": "none",
                "reason": "no phases remaining"}
    if "POSTFLIGHT" in remaining:
        return {"change_id": change_id, "action": "postflight",
                "argv": [sys.executable, str(HERE / "postflight.py"), change_id]}
    if "PREFLIGHT" in remaining:
        plan_path = data.get("plan")
        if not plan_path:
            return {"change_id": change_id, "action": "blocked",
                    "reason": "PREFLIGHT pending but FID has no 'plan' path"}
        return {"change_id": change_id, "action": "preflight",
                "argv": [sys.executable, str(HERE / "preflight.py"),
                         str(REPO / plan_path), "--json"]}
    return {"change_id": change_id, "action": "blocked",
            "reason": f"no runnable phase in {remaining}"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Resume an interrupted change")
    ap.add_argument("change_id")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        data = _load(args.change_id)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    step = plan(args.change_id, data)

    if args.json:
        print(json.dumps(step, indent=2))
        if args.dry_run:
            return 0
    else:
        print(f"Change {args.change_id}")
        print(f"Completed: {', '.join(data.get('phases_completed') or []) or 'none'}")
        print(f"Remaining: {', '.join(data.get('phases_remaining') or []) or 'none'}")

    if step["action"] in ("none", "blocked"):
        if not args.json:
            print(f"Nothing to resume ({step.get('reason', 'complete')}).")
        return 0 if step["action"] == "none" else 1
    if args.dry_run:
        return 0

    rc = subprocess.call(step["argv"], cwd=str(REPO))
    if rc == 0:
        _mark(data, "PREFLIGHT" if step["action"] == "preflight" else "POSTFLIGHT")
        if not data["phases_remaining"]:
            data["status"] = "complete"
        _save(args.change_id, data)
    return rc


if __name__ == "__main__":
    sys.exit(main())
