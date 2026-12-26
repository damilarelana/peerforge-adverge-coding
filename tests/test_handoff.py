"""Blind handoff pilot: tier gate, sealed inputs, frozen-PRD audit."""
from __future__ import annotations

from pathlib import Path

import pytest

from adverge import handoff


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def _prd() -> str:
    return """# Handoff PRD — example

## Objective

Prove that the tool reports its package version. [prompt]

## Non-goals

It does not add a version endpoint. [prompt]

## Contracts

`GET /api/gui/version` returns the package version. [observed]

## Acceptance

Given a current checkout, when the endpoint is read, then it reports the version. [observed]

## Verification

`python3 scripts/handoff.py audit --task-dir <task>` [test]

## Known limits

None. [prompt]
"""


def test_tier_gate_is_conservative():
    assert handoff.decide_tier("none", "pre-code", intent_complete=True) == "none"
    assert handoff.decide_tier("current-user", "post-code", independent_evidence=True) == "none"
    assert handoff.decide_tier("next-agent", "pre-code", intent_complete=False) == "none"
    assert handoff.decide_tier("next-agent", "pre-code", intent_complete=True) == "strong"
    assert handoff.decide_tier("next-agent", "post-code", independent_evidence=False) == "none"
    assert handoff.decide_tier("next-agent", "post-code", independent_evidence=True) == "partial"
    assert handoff.decide_tier("maintainer", "pre-code", intent_complete=True) == "strong"


def test_init_strong_seals_only_non_code_inputs(tmp_path):
    prompt = _write(tmp_path / "intent.md", "Report the version.")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report the version.")
    task = tmp_path / "task"
    task.mkdir()
    manifest = handoff.init_bundle(
        task, consumer="next-agent", phase="pre-code", prompt=prompt,
        acceptance=acceptance, intent_complete=True,
        test_names=["tests.test_version.reports_version"],
    )
    assert manifest["tier"] == "strong"
    assert manifest["code_excluded"] is True
    assert {row["role"] for row in manifest["sources"]} == {"prompt", "acceptance"}
    assert (task / "handoff" / "inputs" / "prompt.md").is_file()
    prompt_text = (task / "handoff" / "BLIND_PRD_PROMPT.md").read_text(encoding="utf-8")
    assert "Do not open" in prompt_text
    assert "Do not generate a specification" in prompt_text


def test_init_refuses_no_consumer(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    task = tmp_path / "task"
    task.mkdir()
    with pytest.raises(handoff.HandoffError):
        handoff.init_bundle(task, consumer="current-user", phase="pre-code",
                            prompt=prompt, intent_complete=True)


def test_init_refuses_code_input(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    code = _write(tmp_path / "secret.py", "print('no')")
    task = tmp_path / "task"
    task.mkdir()
    with pytest.raises(handoff.HandoffError):
        handoff.init_bundle(task, consumer="next-agent", phase="pre-code",
                            prompt=prompt, acceptance=code, intent_complete=True)


def test_partial_needs_independent_evidence(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    task = tmp_path / "task"
    task.mkdir()
    with pytest.raises(handoff.HandoffError):
        handoff.init_bundle(task, consumer="next-agent", phase="post-code",
                            prompt=prompt, independent_evidence=True)


def test_seal_and_audit_valid_prd(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    _write(task / "handoff" / "HANDOFF_PRD.md", _prd())
    handoff.seal_bundle(task)
    report = handoff.audit_bundle(task)
    assert report["ok"] is True, report["problems"]
    assert report["checks"]["evidence_tag"] is True
    assert report["checks"]["gherkin"] is True


def test_audit_detects_prd_tamper(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    prd = _write(task / "handoff" / "HANDOFF_PRD.md", _prd())
    handoff.seal_bundle(task)
    prd.write_text(_prd() + "\nchanged\n", encoding="utf-8")
    report = handoff.audit_bundle(task)
    assert report["ok"] is False
    assert any("changed after sealing" in item for item in report["problems"])


def test_audit_rejects_unresolved_and_source_path(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    text = _prd().replace("[prompt]", "[inferred]") + "\nSee adverge/handoff.py.\n"
    _write(task / "handoff" / "HANDOFF_PRD.md", text)
    handoff.seal_bundle(task)
    report = handoff.audit_bundle(task)
    assert report["ok"] is False
    assert any("inferred" in item for item in report["problems"])
    assert any("source path" in item for item in report["problems"])


def test_audit_allows_backticked_rule_mentions(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    text = _prd().replace("None. [prompt]",
                          "No `[inferred]` or `[assumption]` tag may remain. [prompt]")
    _write(task / "handoff" / "HANDOFF_PRD.md", text)
    handoff.seal_bundle(task)
    report = handoff.audit_bundle(task)
    assert report["ok"] is True, report["problems"]


def test_init_attaches_a_pending_plan_step_and_events(tmp_path):
    from adverge import task_plan

    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    task_plan.write(task_plan.build("build a small app"), task)
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    plan = task_plan.load(task)
    step = next(row for row in plan["steps"] if row["id"] == "handoff")
    assert step["status"] == "pending"
    assert "tier=strong" in step["detail"]
    events = (task / "handoff" / "events.jsonl").read_text(encoding="utf-8").splitlines()
    assert any("handoff.decision" in line for line in events)


def test_audit_updates_the_plan_to_complete(tmp_path):
    from adverge import task_plan

    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    task_plan.write(task_plan.build("build a small app"), task)
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    _write(task / "handoff" / "HANDOFF_PRD.md", _prd())
    handoff.seal_bundle(task)
    assert handoff.audit_bundle(task)["ok"] is True
    plan = task_plan.load(task)
    step = next(row for row in plan["steps"] if row["id"] == "handoff")
    assert step["status"] == "complete"
    assert "audit=pass" in step["detail"]


def test_summary_none_for_a_task_without_a_bundle(tmp_path):
    task = tmp_path / "task"
    task.mkdir()
    assert handoff.summary(task) == {"state": "none", "tier": "none", "consumer": "", "events": []}


def test_summary_is_read_only_and_tracks_the_bundle(tmp_path):
    prompt = _write(tmp_path / "intent.md", "x")
    acceptance = _write(tmp_path / "acceptance.md", "Given a checkout, then report it.")
    task = tmp_path / "task"
    task.mkdir()
    handoff.init_bundle(task, consumer="next-agent", phase="pre-code", prompt=prompt,
                        acceptance=acceptance, intent_complete=True)
    assert handoff.summary(task)["state"] == "bundle"
    _write(task / "handoff" / "HANDOFF_PRD.md", _prd())
    handoff.seal_bundle(task)
    assert handoff.summary(task)["state"] == "frozen"
    assert handoff.audit_bundle(task)["ok"] is True
    summary = handoff.summary(task)
    assert summary["state"] == "audited"
    assert summary["tier"] == "strong"
    assert summary["prd_url"].startswith("/api/v3/handoff/")
    assert any(row["event"] == "handoff.audit" for row in summary["events"])


def test_cli_tier_and_refusal(tmp_path, capsys):
    assert handoff.decide_tier("release", "pre-code", intent_complete=True) == "strong"
    task = tmp_path / "task"
    task.mkdir()
    prompt = _write(tmp_path / "intent.md", "x")
    with pytest.raises(handoff.HandoffError):
        handoff.init_bundle(task, consumer="none", phase="pre-code", prompt=prompt,
                            intent_complete=True)
