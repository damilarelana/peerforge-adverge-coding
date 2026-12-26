"""Time-remaining reminders on RunBudget and in an existing mode path."""
from __future__ import annotations

from adverge.budget.limits import REMINDER_FRACTIONS, RunBudget


def test_budget_reminders_cross_each_threshold_once():
    now = [100.0]
    budget = RunBudget(max_wall_seconds=100, clock=lambda: now[0])
    assert budget.remaining_s() == 100.0
    assert budget.take_reminder() is None
    now[0] = 126.0
    first = budget.take_reminder()
    assert first["threshold"] == 0.25
    assert first["remaining_s"] == 74.0
    assert "TIME" not in first["text"] and "remaining" in first["text"]
    assert budget.take_reminder() is None
    now[0] = 191.0
    due = [budget.take_reminder()]
    while due[-1] is not None and len(due) < len(REMINDER_FRACTIONS):
        due.append(budget.take_reminder())
    thresholds = [row["threshold"] for row in due if row]
    assert thresholds == [0.5, 0.75, 0.9]
    assert budget.to_dict()["reminders_sent"] == 4
    now[0] = 500.0
    assert budget.to_dict()["remaining_s"] == 0.0


def test_unarmed_budget_never_invents_a_reminder():
    budget = RunBudget(max_agent_calls=2)
    assert budget.remaining_s() is None
    assert budget.take_reminder() is None
    assert budget.to_dict()["remaining_s"] is None
    assert budget.to_dict()["reminders_sent"] == 0


def test_invalid_budget_values_are_refused_not_clamped():
    import pytest

    for kwargs in ({"max_wall_seconds": 0}, {"max_agent_calls": 0},
                   {"max_cost_usd": -1}):
        with pytest.raises(ValueError):
            RunBudget(**kwargs)


def test_phased_mode_appends_time_remaining_and_records_budget(tmp_path):
    import time
    from adverge.modes import swarm_phased

    prompts = []

    def fake_stage(sub_id, prompt, index, config, session, graph, tracker, *,
                   base=None, task_dir=None, agents=None, rounds=None,
                   do_critique=True, **kwargs):
        prompts.append(prompt)
        if len(prompts) == 1:
            time.sleep(0.30)
        return {"output": "# proof\nanswer", "passed": True, "error": ""}

    def fake_judge(role, prompt, meta, scope):
        prompts.append(prompt)
        return {"text": "VERDICT: ACCEPT\nok"}

    result = swarm_phased.run_swarm_phased(
        "phased-budget", "prove the claim",
        {"modes": {"swarm_phased": {"explorers": 2, "team": 1, "rounds": 1,
                                    "workers": 1}}},
        {"max_wall_seconds": 1.0},
        task_dir=tmp_path / "phased-budget", run_stage_fn=fake_stage,
        judge_fn=fake_judge)
    assert result["status"] == "completed"
    assert result["budget"]["max_wall_seconds"] == 1.0
    assert result["budget"]["calls"] >= 2
    assert result["reminders"]
    assert result["reminders"][0]["remaining_s"] <= 1.0
    assert any("TIME REMAINING" in prompt for prompt in prompts)
