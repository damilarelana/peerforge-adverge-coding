"""Coding phased mode: the AMS structure composes isolated coding passes.

The final pipeline call (`run_stage`) is replaced by a fake, so no provider is
contacted and no verification tool runs. The fake returns the shape the real
pipeline returns (`output`, `passed`, ...); everything above that seam — the
PhaseRunner, the phase prompts, the judge and the retry archive — is real.
"""
from __future__ import annotations

import json
from pathlib import Path

from adverge.modes import swarm_phased


def _fake_run_stage(tmp_path, verdict="ACCEPT"):
    """The coding pipeline's contract, without a provider or a verifier.

    The real ``run_stage`` returns a stage record whose winner draft is
    ``stage["output"]``; the prompts it is handed are the PhaseRunner's own.
    """
    calls = []

    def fake(sub_id, prompt, index, config, session, graph, tracker, *,
             base=None, task_dir=None, agents=None, rounds=None,
             do_critique=True):
        calls.append({"sub_id": sub_id, "prompt": prompt, "index": index,
                      "session": dict(session or {}), "graph": graph,
                      "task_dir": Path(task_dir) if task_dir else None,
                      "agents": list(agents or []), "rounds": rounds,
                      "do_critique": do_critique})
        assert graph is None, "a concurrent isolated pass must not write the run graph"
        if "Result under review" in prompt:
            body = "VERDICT: %s\nthe decisive step re-derives\n" % verdict
        elif ("Synthesize the team's work" in prompt
              or "Candidate answers to select from:" in prompt):
            body = "# team proof\n\nA proof of the claim.\n"
        else:
            body = "# candidate\n\nA candidate answer.\n"
        return {"output": body, "passed": True, "status": "completed",
                "winner": (list(agents or [""])[0])}

    return fake, calls


def _fake_judge(verdict="ACCEPT"):
    def judge(role, prompt, meta, scope):
        return {"text": "VERDICT: %s\nthe decisive step re-derives" % verdict}
    return judge


def test_the_coding_phased_mode_runs_the_three_phases(tmp_path):
    fake, calls = _fake_run_stage(tmp_path)
    result = swarm_phased.run_swarm_phased(
        "phased-mode", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 2, "team": 2, "rounds": 2,
                                    "workers": 1}}},
        {"category": "general"},
        task_dir=tmp_path / "task", run_stage_fn=fake,
        judge_fn=_fake_judge())

    assert result["mode"] == "swarm_phased"
    assert result["status"] == "completed"
    assert result["verdict"] == "ACCEPT"
    assert result["attempts"] == 1
    assert result["structure"] == "explore-apart/prove-together/judge-independently"
    assert result["agent_mode"] == "swarm_solo"
    final = Path(result["final_output"])
    assert final.is_file() and "A proof of the claim" in final.read_text()
    # The console serves stage_output.md for every mode, so the phased run
    # writes it too; the judge's own artifact stays the named final_output.
    console = tmp_path / "task" / "final" / "stage_output.md"
    assert console.is_file() and "A proof of the claim" in console.read_text()

    phases = result["phased"]["phase_calls"]
    assert len(phases["explore"]) == 2
    assert len(phases["prove"]) == 2 * 2 + 1  # team*rounds + synthesis
    assert len(phases["judge"]) == 1
    assert result["diversity"]["count"] == 2
    # The judge is a direct completion now, not another coding pass.
    assert len(result["stages"]) == 2 + 2 * 2 + 1

    # Every pass is one isolated coding pass: solo semantics, one round, no
    # critique, its own task directory and no shared ExecuGraph.
    assert all(call["session"].get("mode") == "swarm_solo" for call in calls)
    assert all(call["rounds"] == 1 and call["do_critique"] is False
               for call in calls)
    directories = [call["task_dir"] for call in calls]
    assert len(set(directories)) == len(directories)
    assert all(directory.is_dir() for directory in directories)


def test_a_rejection_is_recorded_as_a_gap_not_a_success(tmp_path):
    fake, _ = _fake_run_stage(tmp_path, verdict="REJECT")
    result = swarm_phased.run_swarm_phased(
        "phased-reject", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1, "max_retries": 0}}},
        {"category": "general"},
        task_dir=tmp_path / "task-reject", run_stage_fn=fake,
        judge_fn=_fake_judge("REJECT"))

    assert result["status"] == "exhausted"
    assert result["verdict"] == "REJECT"
    assert result["reason"]
    final = Path(result["final_output"])
    assert final.name == "gap_report.md"
    assert "Verdict: REJECT" in final.read_text()


def test_the_judge_sees_only_the_proof_and_the_first_team_round_is_blind(tmp_path):
    prompts = []

    def fake(sub_id, prompt, index, config, session, graph, tracker, *,
             base=None, task_dir=None, agents=None, rounds=None,
             do_critique=True):
        prompts.append(prompt)
        if "Synthesize the team's work" in prompt:
            body = "PROOF-BODY-ALPHA"
        elif "Candidate answers to select from:" in prompt:
            body = "MEMBER-NOTE-BETA"
        else:
            body = "CANDIDATE-SECRET-GAMMA"
        return {"output": body, "passed": True, "status": "completed"}

    judge_prompts = []

    def judge(role, prompt, meta, scope):
        judge_prompts.append(prompt)
        return {"text": "VERDICT: ACCEPT\nproof re-derived"}

    result = swarm_phased.run_swarm_phased(
        "phased-isolation", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 2, "team": 1, "rounds": 1,
                                    "workers": 1, "max_retries": 0}}},
        task_dir=tmp_path / "task-isolation", run_stage_fn=fake,
        judge_fn=judge)
    assert result["status"] == "completed"

    assert len(judge_prompts) == 1
    # The judge's prompt is the task plus the proof: no candidate list, no
    # member note, no explorer text can reach it.
    assert "PROOF-BODY-ALPHA" in judge_prompts[0]
    assert "CANDIDATE-SECRET-GAMMA" not in judge_prompts[0]
    assert "MEMBER-NOTE-BETA" not in judge_prompts[0]

    team = [prompt for prompt in prompts
            if "Candidate answers to select from:" in prompt]
    assert len(team) == 1
    assert "Peer note" not in team[0]  # round 1 is blind
    assert "MEMBER-NOTE-BETA" not in team[0]
    explorers = [prompt for prompt in prompts
                 if "Work on the problem independently" in prompt]
    assert len(explorers) == 2
    assert explorers[0] == explorers[1]  # independent, identical brief

    report = Path(result["phased"]["report_path"])
    assert report.is_file() and "phase_calls" in report.read_text()


def test_the_product_dispatcher_can_call_the_adapter():
    """The coding dispatcher calls six positional args plus base/task_dir."""
    import inspect
    from adverge.modes import swarm_phased as module
    entry = getattr(module, "run_swarm_phased", None) or getattr(module, "run")
    inspect.signature(entry).bind("t", "d", {}, {"category": "general"}, None, None, base=None, task_dir=None)


def test_the_judge_uses_a_direct_completion_and_fails_closed(tmp_path, monkeypatch):
    """The verdict is a direct completion over the provider store."""
    from adverge.inference import chat
    from adverge.routing import provider_store

    fake, _ = _fake_run_stage(tmp_path)
    prompts = []

    def fake_complete(record, prompt, **kwargs):
        prompts.append(prompt)
        return {"text": "VERDICT: ACCEPT\nre-derived"}

    monkeypatch.setattr(provider_store, "records",
                        lambda: [{"id": "p1", "base_url": "http://x",
                                  "model": "m"}])
    monkeypatch.setattr(provider_store, "resolve_agent_key", lambda record: "k")
    monkeypatch.setattr(chat, "complete", fake_complete)
    result = swarm_phased.run_swarm_phased(
        "phased-provider", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"category": "general"},
        task_dir=tmp_path / "task", run_stage_fn=fake)
    assert result["status"] == "completed", result.get("reason")
    assert prompts and "Result under review" in prompts[0]

    monkeypatch.setattr(provider_store, "records", lambda: [])
    failed = swarm_phased.run_swarm_phased(
        "phased-no-record", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"category": "general"},
        task_dir=tmp_path / "task2", run_stage_fn=fake)
    assert failed["status"] == "failed"


def test_the_judge_prefers_a_keyed_record_and_retries_a_transient_failure(
        tmp_path, monkeypatch):
    """A live run lost every record to one transient error."""
    from adverge.inference import chat
    from adverge.routing import provider_store
    from adverge.security import secrets_store

    fake, _ = _fake_run_stage(tmp_path)
    calls = []

    def fake_complete(record, prompt, **kwargs):
        calls.append(record["id"])
        if record["id"] == "dead":
            raise RuntimeError("HTTP 503 transient")
        return {"text": "VERDICT: ACCEPT\nre-derived"}

    monkeypatch.setattr(provider_store, "records", lambda: [
        {"id": "no-key", "base_url": "http://a", "model": "m"},
        {"id": "dead", "base_url": "http://b", "model": "m"},
        {"id": "keyed", "base_url": "http://c", "model": "m",
         "api_key_env": "KEYED_ENV"},
    ])
    monkeypatch.setattr(provider_store, "resolve_agent_key",
                        lambda record: "k" if record["id"] != "no-key" else "")
    monkeypatch.setattr(secrets_store, "load_env_file", lambda: None)
    monkeypatch.setattr(secrets_store, "secret",
                        lambda name: "k" if name else "")
    monkeypatch.setattr(chat, "complete", fake_complete)
    result = swarm_phased.run_swarm_phased(
        "phased-order", "task",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"category": "general"},
        task_dir=tmp_path / "task-order", run_stage_fn=fake)
    assert result["status"] == "completed", result.get("reason")
    # The keyed record is tried before the unauthenticated one.
    assert calls[0] == "dead"
    assert "keyed" in calls


# ── pattern selection (work kinds and the task-specific catalogue) ─────────

def _fake_pattern_pipeline():
    """The coding pipeline contract for the task-specific pattern steps.

    Critics answer with their angle, the synthesis answers with the review the
    outside check then verifies; every call goes through the same seam the
    measured PhaseRunner path uses.
    """
    calls = []

    def fake(sub_id, prompt, index, config, session, graph, tracker, *,
             base=None, task_dir=None, agents=None, rounds=None,
             do_critique=True):
        calls.append({"sub_id": sub_id, "prompt": prompt,
                      "task_dir": Path(task_dir) if task_dir else None,
                      "agents": list(agents or []), "rounds": rounds,
                      "do_critique": do_critique})
        assert graph is None, "a pattern step is also an isolated coding pass"
        if "Critique the draft strictly from your assigned angle" in prompt:
            body = "angle review for a critic"
        elif "Merge the angle critiques" in prompt:
            body = "THE-VERIFIED-REVIEW"
        else:
            body = "generic output"
        return {"output": body, "passed": True, "status": "completed"}

    return fake, calls


def test_a_pinned_task_specific_pattern_runs_its_own_steps(tmp_path):
    """`pattern: review_a_draft` runs 3 critics, a synthesis and a verify.

    The structure is the catalogue's, the calls are still the coding pipeline's
    own isolated passes, and the verdict is the judge seam's.
    """
    fake, calls = _fake_pattern_pipeline()
    result = swarm_phased.run_swarm_phased(
        "pinned-review", "please review this draft against its evidence",
        {"modes": {"swarm_phased": {"pattern": "review_a_draft",
                                    "workers": 1}}},
        {"category": "general"}, task_dir=tmp_path / "pinned",
        run_stage_fn=fake, judge_fn=_fake_judge())

    assert result["pattern"] == "review_a_draft"
    assert result["pattern_name"] == "Review a draft"
    assert result["status"] == "completed"
    assert result["verdict"] == "ACCEPT"
    assert result["work_kind"] == "review"
    assert result["work_kind_confidence"] > 0
    assert result["work_kind_low_confidence"] is False
    steps = [call["step"] for call in result["phased"]["calls"]]
    assert steps.count("critics") == 3
    assert "synthesize" in steps and "verify" in steps
    # 3 critics + synthesis ran through the coding pipeline; verify is the judge.
    assert len(calls) == 4
    final = Path(result["final_output"])
    assert final.is_file() and final.read_text(encoding="utf-8") == \
        "THE-VERIFIED-REVIEW"
    assert Path(result["pattern_report"]).is_file()


def test_auto_pattern_uses_the_classified_kind(tmp_path):
    """`pattern: auto` opts in to the catalogue; the classifier picks the one."""
    fake, _calls = _fake_pattern_pipeline()
    result = swarm_phased.run_swarm_phased(
        "auto-review",
        "Please review this draft: check the evidence and the argument.",
        {"modes": {"swarm_phased": {"pattern": "auto", "workers": 1}}},
        {"category": "general"}, task_dir=tmp_path / "auto",
        run_stage_fn=fake, judge_fn=_fake_judge())

    assert result["pattern"] == "review_a_draft"
    assert result["phased"]["pattern"] == "review_a_draft"
    assert result["status"] == "completed"


def test_the_default_general_pattern_still_uses_the_measured_runner(tmp_path):
    """No pattern setting means the unchanged PhaseRunner structure."""
    fake, _calls = _fake_run_stage(tmp_path)
    result = swarm_phased.run_swarm_phased(
        "general-default", "an open ended question",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"category": "general"}, task_dir=tmp_path / "general",
        run_stage_fn=fake, judge_fn=_fake_judge())

    assert result["pattern"] == "general"
    assert result["work_kind"] == "general"
    assert result["work_kind_low_confidence"] is True
    assert result["structure"] == \
        "explore-apart/prove-together/judge-independently"
    assert result["status"] == "completed"
    phases = result["phased"]["phase_calls"]
    assert len(phases["explore"]) == 1
    assert len(phases["prove"]) == 1 * 1 + 1
    assert len(phases["judge"]) == 1


def test_the_run_exposes_its_live_runtime_snapshot(tmp_path):
    """Every phase agent is a unit; the result carries the snapshot and events."""
    fake, _calls = _fake_run_stage(tmp_path)
    result = swarm_phased.run_swarm_phased(
        "runtime-snapshot", "an open ended question",
        {"modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"category": "general"}, task_dir=tmp_path / "task",
        run_stage_fn=fake, judge_fn=_fake_judge())
    runtime = result["runtime"]
    assert runtime["owner"] == "runtime-snapshot"
    # explore + prove + synthesis + judge = four settled subagent units
    assert runtime["counts"]["subagent"]["completed"] == 4
    assert runtime["live"] == 0
    events = tmp_path / "task" / "runtime" / "events.jsonl"
    assert events.is_file()
    assert "unit_settled" in events.read_text(encoding="utf-8")


def test_a_provider_failure_in_an_explorer_is_reported_concretely(
        tmp_path, monkeypatch):
    """No empty explorer output with a generic REJECT reason.

    The real run_stage pipeline is exercised with a failed provider spawn: the
    generation error record is read back and surfaced in the attempt row and
    the top-level reason, and the judge is never called.
    """
    from adverge.phases import agent_spawner

    def failed_spawn(agent, phase, prompt, **kwargs):
        return agent_spawner.AgentResult(
            agent_id=str(agent.get("id")), phase=phase, text="", ok=False,
            backend="http", error="all providers failed for agent pi after 3 attempt(s): HTTP 401",
            attempts=3, provider_id="", duration_ms=4)

    monkeypatch.setattr(agent_spawner, "spawn_agent", failed_spawn)
    judged = []

    def judge(role, prompt, meta, scope):
        judged.append(role)
        return {"text": "VERDICT: ACCEPT\nshould not run"}

    config = {
        "agents": [{"id": "pi", "harness": "pi", "api_backend": "m",
                    "api_base": "https://example.invalid/v1",
                    "key_required": False}],
        "modes": {"swarm_phased": {"explorers": 1, "team": 1, "rounds": 1,
                                   "workers": 1, "max_retries": 0}},
    }
    result = swarm_phased.run_swarm_phased(
        "phased-provider-fail", "prove the claim", config,
        {"category": "general"}, task_dir=tmp_path / "phased-provider-fail",
        judge_fn=judge)

    assert result["status"] == "failed"
    assert result["verdict"] == "REJECT"
    assert judged == [], "judge must not run when no explorer answered"
    assert result["attempts"] >= 1
    assert "HTTP 401" in result["reason"]
    assert "pi" in result["reason"]
    explore = result["phased"]["phase_calls"]["explore"]
    assert explore and explore[0]["status"] == "failed"
    assert "HTTP 401" in explore[0]["error"]
    assert result["phased"]["attempt_rows"][0]["failed_calls"]
    assert result["phased"]["attempt_rows"][0]["failed_calls"][0]["role"] == "explorer-01"


def test_a_pattern_step_failure_keeps_the_attempt_and_names_the_error(tmp_path):
    """The pattern path records an attempt row instead of `attempts: 0`."""

    def failing_stage(sub_id, prompt, index, config, session, graph, tracker, *,
                      base=None, task_dir=None, agents=None, rounds=None,
                      do_critique=True, **kwargs):
        return {"stage": 0, "status": "failed", "error": "no drafts generated",
                "detail": "pi: all providers failed: HTTP 503",
                "generation_errors": [{"agent": "pi",
                                       "error": "all providers failed: HTTP 503"}],
                "agents": list(agents or [])}

    result = swarm_phased.run_swarm_phased(
        "phased-pattern-fail", "please review this draft against its evidence",
        {"modes": {"swarm_phased": {"pattern": "review_a_draft",
                                    "workers": 1}}},
        {"category": "general"}, task_dir=tmp_path / "phased-pattern-fail",
        run_stage_fn=failing_stage, judge_fn=_fake_judge())

    assert result["status"] == "failed"
    assert result["verdict"] == "REJECT"
    assert result["attempts"] >= 1
    assert "HTTP 503" in result["reason"]
    assert result["phased"]["attempts"]
    assert result["phased"]["attempts"][0]["verdict"] == "REJECT"
    assert "HTTP 503" in result["phased"]["attempts"][0]["reason"]
