"""PART 433 gate: task-tree coordination, monitor, reminders and Swarm Activity."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKOUT = ROOT.parent.parent
LIVE = CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design/specs/archive/peerforge-adverge-v9.10-spec.md"
DIAGRAMS = ROOT / "docs" / "diagrams"


def _part() -> str:
    text = LIVE.read_text(encoding="utf-8")
    return text[text.index("# PART 433 —"):]


def test_part_433_is_terminal_and_archive_matches():
    text = LIVE.read_text(encoding="utf-8")
    assert max(int(n) for n in re.findall(r"^# PART (\d+)\b", text, re.M)) >= 433
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()
    scope = re.search(r"Parts 0–(\d+)", "\n".join(text.splitlines()[:6]))
    assert scope and int(scope.group(1)) >= 402


def test_allocation_cursor_and_no_placeholders():
    part = _part()
    assert "PART 433; INV-5834..INV-5843 (10 declared); CHK-1154..CHK-1162 (9 minted)." in part
    assert "**Next free after PART 433:** PART 434; INV-5844; CHK-1163." in part
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part, token
    # Neutral wording: the study is referenced as a multi-agent team-scaling
    # study, with no study model/provider/harness name hardcoded.
    assert "multi-agent team-scaling study" in part


def test_part_433_docs_diagrams_scripts_and_tests_exist():
    for rel in (
        "adverge/swarm/task_tree.py",
        "adverge/integrity/action_monitor.py",
        "adverge/budget/limits.py",
        "adverge/orchestration/task_coordination.py",
        "adverge/modes/swarm_tasktree.py",
        "adverge/observability/run_record.py",
        "adverge/observability/swarm_map.py",
        "adverge/observability/swarm_activity.py",
        "docs/swarm_tasktree.md",
        "docs/learnings/swarm-team-scaling-learnings.md",
        "docs/diagrams/swarm-coordination-safety.mmd",
        "docs/diagrams/swarm-tasktree-role-routing.mmd",
        "scripts/spec/resync_complete.py",
        "tests/test_swarm_task_tree.py",
        "tests/test_action_monitor.py",
        "tests/test_budget_reminders.py",
        "tests/test_task_coordination.py",
        "tests/test_swarm_tasktree_mode.py",
        "tests/test_tasktree_roles_routing_ui.py",
        "tests/test_swarm_activity.py",
        "tests/test_visualization_robustness.py",
    ):
        assert (ROOT / rel).is_file(), rel
    for name in ("swarm-coordination-safety.mmd", "swarm-tasktree-role-routing.mmd"):
        text = (DIAGRAMS / name).read_text(encoding="utf-8")
        assert text.lstrip().startswith("flowchart "), name
    arch = (ROOT / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "swarm-coordination-safety.mmd" in arch
    assert "swarm-tasktree-role-routing.mmd" in arch
    assert "Mermaid `flowchart`" in arch
    for doc in ("docs/swarm_tasktree.md",
                "docs/learnings/swarm-team-scaling-learnings.md"):
        body = " ".join((ROOT / doc).read_text(encoding="utf-8").split())
        assert "multi-agent team-scaling study" in body, doc


def test_spec_gate_expected_part_matches_terminal_part():
    gate = json.loads((CHECKOUT / "design/specs/audits/spec_gate.json")
                      .read_text(encoding="utf-8"))
    assert gate["expected_max_part"] == 434
