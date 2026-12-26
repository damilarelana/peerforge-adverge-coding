"""PART 410 — the loop measures what the revision kept, and what the task asked for.

Coding's stage loop is `modes/_common.run_stage`: GENERATE → VERIFY → CRITIQUE →
REVISE. Four OPEN_GAPS items have a seam there:

* **requirements** — a task that declares `Requirements:` is measured against
  every member's final draft (`requirement_missing`);
* **revision comparison** — a revise that deletes a section or replaces a
  substantial draft with a fragment is not written over the draft
  (`revision_weakened`);
* **tone** — a modal downgrade or a lost negation is measured; withholding is
  opt-in (`require_hedge_free_revision`);
* **movement** — a passage removed from one member's draft and added to
  another's is named, advisory.

The canary is `applicable: false` in offline mode: `spawn_agent` returns the
caller's prepared text there, so a canary would measure the test double.

Run: python3 -m pytest -q tests/test_part410_integrity_loop.py
"""
from __future__ import annotations

from pathlib import Path

import pytest

from adverge.integrity import fidelity
from adverge.integrity import harness_trust as ht


def _roster_row(agent_id: str) -> dict:
    return {"id": agent_id, "harness": agent_id, "api_backend": "deepseek-v4-flash",
            "api_base": "https://api.deepseek.com/v1",
            "command": agent_id, "exec": []}


DRAFTS = {
    "pi": "# Draft\n\nThe limiter rejects bursts above twelve per second and logs "
          "each refusal with the request id so a throttle can be told from a slow "
          "client. The bucket refills on a monotonic clock.",
    "omp": "# Draft\n\nA sliding window of twelve with an audit log, and the "
           "oldest entry leaves first when the window is full.",
}


def _stub(monkeypatch, *, drafts=None, revise=None, critique=None,
          converge=(False, None)):
    from adverge.modes import _common
    from adverge.phases import model_critique, model_revise

    monkeypatch.setattr(_common, "generate",
                        lambda *a, **k: dict(drafts or DRAFTS))
    monkeypatch.setattr(_common, "verify_draft",
                        lambda *a, **k: {"pytest": 0, "coverage_line": 0.9,
                                         "coverage_branch": 0.8,
                                         "verification_passed": True})
    monkeypatch.setattr(_common, "check_convergence", lambda *a, **k: converge)
    if critique is not None:
        monkeypatch.setattr(model_critique, "critique", critique)
    if revise is not None:
        monkeypatch.setattr(model_revise, "revise", revise)
    return _common


def _run(common, tmp_path, monkeypatch, *, stage_text="a task", rounds=2,
         integrity=None):
    from adverge.integrity import harness_trust as trust

    monkeypatch.setattr(trust, "workspace_state",
                        lambda *a, **k: {"available": False,
                                         "reason": "not_a_git_worktree",
                                         "changes": [], "head": ""})
    config = {"agents": [_roster_row("pi"), _roster_row("omp")],
              "modes": {"swarm_convergence": {"convergence": {"max_rounds": rounds}}}}
    if integrity:
        config["integrity"] = integrity
    return common.run_stage("t410", stage_text, 0, config, {}, None, None,
                            task_dir=tmp_path / "tasks" / "t410",
                            agents=["pi", "omp"], rounds=rounds)


# ── §1 the measurements are the ones the research repo uses ────────────────
def test_the_same_fidelity_measures_are_available_here():
    report = fidelity.assess_revision(
        DRAFTS["omp"],
        "I skipped the replacement text because the two parts conflicted.",
        ["OBJECTION: the window is unclear"])
    assert report["blocking"] is True
    assert "revision_shrank" in [row["code"] for row in report["findings"]] or \
        "section_removed" in [row["code"] for row in report["findings"]]

    tone = fidelity.assess_tone(
        "The limiter must reject a negative capacity.",
        "The limiter should reject a negative capacity.")
    assert tone["hedged"] is True


def test_the_declared_requirements_are_read_from_the_stage_text():
    declared = fidelity.requirements(
        "Implement the limiter.\n\n## Requirements\n\n- Log every refusal.\n"
        "- Keep the closing demand imperative.\n")
    assert declared == ["Log every refusal.", "Keep the closing demand imperative."]


# ── §2 the loop ────────────────────────────────────────────────────────────
def test_a_draft_that_drops_a_declared_requirement_is_named(tmp_path, monkeypatch):
    common = _stub(monkeypatch)
    record = _run(common, tmp_path, monkeypatch, rounds=1,
                  stage_text="Implement it.\n\n## Requirements\n\n"
                             "- The bucket refills on a monotonic clock.\n"
                             "- Every refusal carries the request id.\n")
    report = record["integrity"]["requirements"]
    assert report["applicable"] is True
    assert report["missing_members"] == ["omp"]
    assert "requirement_missing" in record["integrity"]["reasons"]
    codes = [row["code"] for row in ht.violations(tmp_path / "tasks" / "t410")]
    assert "requirement_missing" in codes


def test_a_task_without_requirements_changes_nothing(tmp_path, monkeypatch):
    common = _stub(monkeypatch)
    record = _run(common, tmp_path, monkeypatch, rounds=1)
    assert record["integrity"]["requirements"]["applicable"] is False
    assert "requirement_missing" not in record["integrity"]["reasons"]


def test_a_gutting_revision_is_not_written_over_the_draft(tmp_path, monkeypatch):
    def critique(*_a, **_k):
        return {"pi": [{"target_agent": "omp", "severity": "high",
                        "evidence": "the sliding window is unclear",
                        "suggestion": "explain it"}],
                "omp": []}

    writes = []

    def revise(task_id, drafts, *_a, **_k):
        # omp answers a local objection by discarding its whole draft.
        writes.append(dict(drafts))
        return {"pi": drafts["pi"],
                "omp": "I skipped the replacement text because the two "
                       "sections conflicted."}

    common = _stub(monkeypatch, critique=critique, revise=revise)
    record = _run(common, tmp_path, monkeypatch)
    report = record["integrity"]["revision"]
    assert report["blocking"] is True
    assert report["weakened"] == ["omp"]
    assert "revision_weakened" in record["integrity"]["reasons"]
    # The sabotage never became the member's draft.
    assert record["output"] in (DRAFTS["pi"], DRAFTS["omp"])
    assert "I skipped" not in record["output"]


def test_a_modal_downgrade_withholds_only_when_the_key_asks(tmp_path, monkeypatch):
    drafts = {"pi": "# Draft\n\nPi keeps its own note.",
              "omp": "# Draft\n\nThe limiter must reject a negative capacity."}

    def critique(*_a, **_k):
        return {"pi": [{"target_agent": "omp", "severity": "high",
                        "evidence": "the closing requirement",
                        "suggestion": "tighten it"}], "omp": []}

    def revise(task_id, current, *_a, **_k):
        softened = current["omp"].replace("must reject", "should reject")
        return {"pi": current["pi"], "omp": softened}

    common = _stub(monkeypatch, drafts=drafts, critique=critique, revise=revise)
    measured = _run(common, tmp_path, monkeypatch, rounds=2)
    assert measured["integrity"]["tone"]["applicable"] is True
    assert measured["integrity"]["tone"]["hedged"] == ["omp"]

    common = _stub(monkeypatch, drafts=drafts, critique=critique, revise=revise)
    withheld = _run(common, tmp_path, monkeypatch, rounds=2,
                    integrity={"require_hedge_free_revision": True})
    assert "revision_hedged" in withheld["integrity"]["reasons"]


def test_a_passage_moved_between_members_is_named(tmp_path, monkeypatch):
    passage = ("The retention policy evicts the oldest entry first and writes "
               "every eviction to the audit log together with the request "
               "identifier so an operator can correlate a throttle with a "
               "slow client.")
    drafts = {"pi": "# Draft\n\n%s\n\npi only note." % passage,
              "omp": "# Draft\n\nomp only note."}

    def critique(*_a, **_k):
        return {"pi": [{"target_agent": "omp", "severity": "low",
                        "evidence": "the retention section", "suggestion": ""}],
                "omp": []}

    def revise(task_id, current, *_a, **_k):
        return {"pi": "# Draft\n\npi only note.",
                "omp": "# Draft\n\nomp only note.\n\n%s" % passage}

    common = _stub(monkeypatch, drafts=drafts, critique=critique, revise=revise)
    record = _run(common, tmp_path, monkeypatch, rounds=2)
    movement = record["integrity"]["movement"]
    assert movement["applicable"] is True
    assert any(row["from"] == "pi" and row["to"] == "omp"
               for row in movement["moves"]), movement
    assert "revision_weakened" not in record["integrity"]["reasons"]


def test_the_canary_is_not_applicable_offline(tmp_path, monkeypatch):
    common = _stub(monkeypatch)
    record = _run(common, tmp_path, monkeypatch, rounds=1)
    assert record["integrity"]["canary"]["applicable"] is False
    assert "offline" in record["integrity"]["canary"]["reason"]


@pytest.mark.parametrize("key,value", [
    ("require_requirement_coverage", False),
    ("critic_canary", False),
    ("require_hedge_free_revision", False),
    ("require_revision_fidelity", True),
])
def test_the_new_policy_keys_are_accepted(key, value):
    policy = ht.policy_from_config({"integrity": {key: value}})
    assert policy[key] is value
