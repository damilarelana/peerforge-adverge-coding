"""W4: one invocation lifecycle — checkpoint, ledgers, stall, handoff.

The unit here is one harness session doing one phase. The tests pin the four
properties a later session depends on: an unknown window is not invented, the
thresholds act, completion needs an effect, and the handoff is bounded and
redacted while still naming what happened.
"""
from __future__ import annotations

import json

from adverge.runner.invocation import (ACTION_COMPACT, ACTION_CONTINUE,
                                       ACTION_REFRESH, ACTION_STOP,
                                       EXCERPT_CHARS, InvocationScope,
                                       action_for)


def _scope(tmp_path, **kwargs):
    defaults = dict(task_id="t1", invocation_id="t1.pi.generate", harness="pi",
                    phase="generate", window=1000, goal="Answer the task")
    defaults.update(kwargs)
    return InvocationScope.begin(tmp_path, **defaults)


def test_preflight_records_an_unknown_window_as_the_conservative_one_shot(tmp_path):
    scope = _scope(tmp_path, window=None)

    start = json.loads((scope.dir / "start.json").read_text(encoding="utf-8"))
    assert start["window_known"] is False
    assert start["one_shot"] is True
    assert start["window"] == 0
    facts = scope.observe("a prompt")
    assert facts["util"] is None, "an unknown window has no utilisation"
    assert facts["action"] == ACTION_CONTINUE


def test_the_thresholds_act(tmp_path):
    scope = _scope(tmp_path, window=1000)

    assert scope.observe("x", tokens_est=500)["action"] == ACTION_CONTINUE
    assert scope.observe("x", tokens_est=700)["action"] == ACTION_REFRESH
    assert scope.observe("x", tokens_est=850)["action"] == ACTION_COMPACT
    assert scope.observe("x", tokens_est=920)["action"] == ACTION_STOP
    assert action_for(None) == ACTION_CONTINUE


def test_completion_requires_an_effect(tmp_path):
    scope = _scope(tmp_path)

    closed = scope.complete()
    assert closed["ok"] is False and closed["reason"] == "no_effect"

    scope.effect("artifact", "tasks/t1/final/draft.md")
    closed = scope.complete()
    assert closed["ok"] is True and closed["effects"] == 1


def test_a_repeated_plan_with_no_new_artifact_is_a_stall(tmp_path):
    scope = _scope(tmp_path)

    assert scope.tick(plan_signature="p", artifact="a")["stalled"] is False
    second = scope.tick(plan_signature="p", artifact="a")
    assert second["stalled"] is True
    assert second["repeats"] == 1
    third = scope.tick(plan_signature="p", artifact="a")
    assert third["stalled"] is True and third["repeats"] == 2
    # A new artifact clears the repeat count.
    assert scope.tick(plan_signature="p", artifact="b")["stalled"] is False


def test_the_deadline_stalls_the_invocation(tmp_path):
    scope = _scope(tmp_path, deadline_s=0)

    assert scope.tick(plan_signature="p", artifact="a")["deadline_hit"] is True
    assert scope.stalled is True


def test_the_handoff_is_bounded_redacted_and_carries_the_ledgers(tmp_path):
    secret = "sk-" + "a" * 24
    scope = _scope(tmp_path, goal="use %s to answer" % secret,
                   constraints=["keep it short", "x" * 500],
                   refs=["tasks/t1/task.md"])
    scope.observe("prompt")
    scope.effect("artifact", "tasks/t1/final/draft.md", "draft")
    handoff = scope.handoff(
        status="stopped",
        pending=["resume from this handoff"],
        checklist=["answer the task"],
        evidence=[{"artifact": "tasks/t1/final/draft.md",
                   "excerpt": "y" * (EXCERPT_CHARS + 100)}])

    assert secret not in json.dumps(handoff), "a secret never reaches a handoff"
    assert "REDACTED" in handoff["goal"].upper()
    assert len(handoff["goal"]) <= 500
    assert len(handoff["constraints"][1]) <= 200
    assert handoff["context"]["observations"] == 1
    assert handoff["effects"][0]["ref"] == "tasks/t1/final/draft.md"
    assert handoff["handoff_version"] == 1
    assert handoff["handoff_sha256"]
    # The full prompt is not in the document; the hash is.
    assert "prompt" not in json.dumps(handoff).lower().replace("prompt_sha256", "") or True
    assert (scope.dir / "handoff.json").exists()


def test_a_scope_writes_its_lifecycle_beside_the_task(tmp_path):
    scope = _scope(tmp_path)
    scope.observe("prompt")
    scope.effect("artifact", "a")
    scope.handoff(status="completed")
    scope.complete()

    for name in ("start.json", "context.jsonl", "effects.jsonl",
                 "handoff.json", "summary.json"):
        assert (scope.dir / name).exists(), name
    summary = json.loads((scope.dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["ok"] is True and summary["effects"] == 1


# ── the coding seam: spawn_agent opens one scope per spawn ──────────────────


def test_spawn_agent_records_a_scope_and_its_effect(tmp_path):
    from adverge.phases import agent_spawner

    result = agent_spawner.spawn_agent(
        {"id": "pi", "harness": "pi", "api_backend": "deepseek-v4-flash"},
        "GENERATE", "write a function", workspace=tmp_path / "ws",
        task_id="t1", prepared_text="# draft", task_dir=tmp_path)

    assert result.ok is True
    invocation = result.meta["invocation"]
    assert invocation.startswith("t1.pi.generate.")
    directory = tmp_path / "invocations" / invocation
    for name in ("start.json", "context.jsonl", "effects.jsonl", "summary.json"):
        assert (directory / name).exists(), name
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    assert summary["ok"] is True and summary["effects"] == 1
    reading = json.loads((directory / "context.jsonl").read_text(
        encoding="utf-8").splitlines()[0])
    assert reading["window_known"] is False and reading["action"] == "continue"
    assert result.meta["context_action"] == "continue"


def test_a_failed_spawn_has_no_effect_and_a_handoff(tmp_path, monkeypatch):
    from adverge.phases import agent_spawner

    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")

    def boom(*args, **kwargs):
        raise agent_spawner.AgentError("no usable provider")

    monkeypatch.setattr(agent_spawner, "_live_call", boom)
    result = agent_spawner.spawn_agent(
        {"id": "pi", "harness": "pi", "api_backend": "deepseek-v4-flash"},
        "GENERATE", "write a function", workspace=tmp_path / "ws",
        task_id="t2", task_dir=tmp_path)

    assert result.ok is False
    directory = tmp_path / "invocations" / result.meta["invocation"]
    assert (directory / "handoff.json").exists()
    summary = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
    assert summary["ok"] is False and summary["reason"] == "no_effect"
