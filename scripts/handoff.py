#!/usr/bin/env python3
"""CLI for the blind handoff pilot: tier, init, seal, audit.

This is an opt-in tool. It does not run coding tasks, does not generate a PRD
and is not wired into the orchestrator. The writer works from the sealed inputs;
this CLI only enforces the bundle and the frozen-PRD audit.

    python3 scripts/handoff.py tier --consumer next-agent --phase pre-code --intent-complete
    python3 scripts/handoff.py init --task-dir tasks/<id> \
        --consumer next-agent --phase pre-code --intent-complete \
        --prompt intent.md --acceptance acceptance.md
    python3 scripts/handoff.py seal --task-dir tasks/<id>
    python3 scripts/handoff.py audit --task-dir tasks/<id>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge import handoff  # noqa: E402


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--task-dir", required=True, type=Path)
    parser.add_argument("--json", action="store_true", help="print raw JSON")


def _print(value, as_json: bool) -> None:
    if as_json:
        print(json.dumps(value, indent=2, sort_keys=True))
    elif isinstance(value, dict):
        print(json.dumps(value, indent=2, sort_keys=True))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    tier = sub.add_parser("tier", help="show the settled tier for a consumer/phase")
    tier.add_argument("--consumer", required=True, choices=handoff.CONSUMERS)
    tier.add_argument("--phase", required=True, choices=handoff.PHASES)
    tier.add_argument("--intent-complete", action="store_true")
    tier.add_argument("--independent-evidence", action="store_true")
    tier.add_argument("--json", action="store_true")

    init = sub.add_parser("init", help="create a sealed handoff input bundle")
    _common(init)
    init.add_argument("--consumer", required=True, choices=handoff.CONSUMERS)
    init.add_argument("--phase", required=True, choices=handoff.PHASES)
    init.add_argument("--intent-complete", action="store_true")
    init.add_argument("--independent-evidence", action="store_true")
    init.add_argument("--prompt", required=True, type=Path)
    init.add_argument("--acceptance", type=Path)
    init.add_argument("--interface", action="append", default=[], type=Path)
    init.add_argument("--qa", action="append", default=[], type=Path)
    init.add_argument("--spec", action="append", default=[], type=Path)
    init.add_argument("--test-name", action="append", default=[])

    seal = sub.add_parser("seal", help="freeze the PRD hash")
    _common(seal)
    seal.add_argument("--prd", type=Path)

    audit = sub.add_parser("audit", help="check the frozen PRD and sealed inputs")
    _common(audit)

    args = parser.parse_args(argv)
    try:
        if args.command == "tier":
            result = {
                "consumer": args.consumer,
                "phase": args.phase,
                "tier": handoff.decide_tier(
                    args.consumer, args.phase,
                    intent_complete=args.intent_complete,
                    independent_evidence=args.independent_evidence,
                ),
            }
            _print(result, args.json)
            return 0
        if args.command == "init":
            result = handoff.init_bundle(
                args.task_dir, consumer=args.consumer, phase=args.phase,
                prompt=args.prompt, acceptance=args.acceptance,
                interface=args.interface, qa=args.qa, spec=args.spec,
                test_names=args.test_name,
                intent_complete=args.intent_complete,
                independent_evidence=args.independent_evidence,
            )
            _print(result, args.json)
            print("wrote %s" % (args.task_dir / "handoff" / "inputs.json"))
            print("next: write handoff/HANDOFF_PRD.md, then run seal")
            return 0
        if args.command == "seal":
            result = handoff.seal_bundle(args.task_dir, args.prd)
            _print(result, args.json)
            return 0
        if args.command == "audit":
            result = handoff.audit_bundle(args.task_dir)
            _print(result, args.json)
            return 0 if result.get("ok") else 1
    except (handoff.HandoffError, OSError, ValueError) as exc:
        print("handoff: %s" % exc, file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
