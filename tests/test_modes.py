"""End-to-end mode tests: every registered mode runs a real task.

These are integration tests: the verification tools (pytest, coverage, mypy,
ruff, radon) really run. They are the slow part of the suite by design.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from adverge.config_loader import load_global_config
from adverge.orchestrator import MODES, run_pipeline

TASK = """Write a function mul(a, b) that returns the product of two integers, with tests.

```python
def mul(a: int, b: int) -> int:
    \"\"\"Return the product of two integers.\"\"\"
    return a * b
```

```python-tests
from src.main import mul


def test_mul_positive() -> None:
    assert mul(2, 3) == 6


def test_mul_zero() -> None:
    assert mul(0, 5) == 0


def test_mul_negative() -> None:
    assert mul(-2, 3) == -6
```
"""


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = load_global_config()
    # Shipped defaults are binding-neutral; offline mode tests use a declared
    # neutral route so pool/readiness validation exercises the run paths.
    for agent in config["agents"]:
        agent["api_backend"] = "offline-test-model"
        agent["api_base"] = "https://offline.test/v1"
        agent["key_required"] = False
    config["modes"]["swarm_convergence"]["max_agents"] = 2
    config["modes"]["swarm_convergence"]["convergence"]["max_rounds"] = 1
    config["meta"]["max_cost_per_run"] = 10.0
    return tmp_path, config


def _run(sandbox, task_id: str, session: dict) -> dict:
    base, config = sandbox
    return run_pipeline(task_id, TASK, session, config=config, base_dir=base / "tasks")


def test_registry_has_exactly_the_ported_modes():
    from adverge.modes.registry import PORTED_MODES

    # The ten historical ids plus the opt-in AMS phased structure (PART 488).
    assert len(MODES) == len(PORTED_MODES) == 12
    assert set(MODES) == set(PORTED_MODES)
    assert set(MODES) == {"swarm_solo", "swarm_relay", "swarm_sequential",
                          "swarm_convergence", "swarm_sidekick",
                          "swarm_verifier", "swarm_reviewer", "swarm_batch",
                          "swarm_rsi", "swarm_system", "swarm_phased",
                          "swarm_tasktree"}


def test_swarm_solo_runs_once_and_passes(sandbox):
    result = _run(sandbox, "noac", {"mode": "swarm_solo", "agents": ["opencode"]})
    assert result["status"] == "completed"
    assert result["stages"][0]["passed"] is True
    assert result["stages"][0]["rounds"] == 1


def test_swarm_convergence_converges_and_records_evidence(sandbox):
    result = _run(sandbox, "fullac", {"mode": "swarm_convergence",
                                      "agents": ["opencode", "pi"]})
    assert result["status"] == "completed"
    stage = result["stages"][0]
    assert stage["passed"] is True
    assert stage["winner"] in ("opencode", "pi")
    verification = result["verification"]["0"][stage["winner"]]
    assert verification["pytest"] == 0
    assert verification["coverage_line"] >= 0.8
    assert verification["canary_all_failed"] is True
    base = sandbox[0]
    graph = json.loads((base / "tasks" / "fullac" / "execugraph.json").read_text())
    assert "FINAL_OUTPUT" in graph["nodes"]
    assert (base / "tasks" / "fullac" / "cost.json").exists()
    ledger = base / "ledger" / "stages" / "fullac.jsonl"
    assert ledger.exists()
    memory = base / "tasks" / "fullac" / "memory_context.txt"
    assert memory.exists() and memory.read_text().strip()
    receipt = json.loads((base / "tasks" / "fullac" /
                          "config_receipt.json").read_text())
    assert receipt["config_sha256"] == result["config_sha256"]
    evidence = base / "tasks" / "fullac" / "evidence.jsonl"
    assert evidence.exists()
    from adverge.security.evidence_chain import EvidenceChain
    assert EvidenceChain(evidence).verify()["ok"] is True


def test_partial_ac_requires_three_roles(sandbox):
    result = _run(sandbox, "partial", {"mode": "swarm_relay"})
    assert result["status"] in ("completed", "failed")
    if result["status"] == "failed":
        assert "roles" in result.get("error", "")


def test_main_sidekick_ac(sandbox):
    result = _run(sandbox, "sidekick", {"mode": "swarm_sidekick",
                                        "agents": ["opencode", "pi"]})
    assert result["status"] in ("completed", "winner_selected")
    assert result["main_agent"] and result["sidekick_agent"]


def test_llm_verifier_ac_records_a_verdict(sandbox):
    result = _run(sandbox, "llmver", {"mode": "swarm_verifier",
                                      "agents": ["opencode", "pi", "omp",
                                                 "hermes", "dsh",
                                                 "prime-agent"]})
    assert result["status"] in ("completed", "winner_selected")
    assert result["verifier"]
    assert result["verdict"] in ("accepted", "accepted_below_gate", "rejected")


def test_reviewer_ac_is_gated(sandbox):
    result = _run(sandbox, "review", {"mode": "swarm_reviewer",
                                      "agents": ["opencode", "pi"]})
    assert "accepted" in result
    assert result["status"] in ("completed", "winner_selected")


def test_batch_ac_decomposes(sandbox):
    result = _run(sandbox, "batch", {"mode": "swarm_batch", "agents": ["opencode"]})
    assert result["subtasks"] >= 1
    assert result["status"] in ("completed", "failed")


def test_a_legacy_capability_mode_is_recorded_as_a_capability(sandbox):
    """W1: the old mode id runs, but the run is not reported as an AC choice."""
    result = _run(sandbox, "batch-legacy",
                  {"mode": "swarm_batch", "agents": ["opencode"]})
    assert result["capability"]["id"] == "batch"
    assert result["capability"]["integral"] is True
    events = (sandbox[0] / "tasks" / "batch-legacy" / "events.jsonl").read_text(
        encoding="utf-8")
    assert "capability_mode_legacy" in events
    session = json.loads((sandbox[0] / "tasks" / "batch-legacy"
                          / "session_config.json").read_text(encoding="utf-8"))
    assert session["capability"] == "batch"


def test_an_explicit_capability_session_keeps_its_declaration(sandbox):
    result = _run(sandbox, "batch-explicit",
                  {"mode": "swarm_batch", "capability": "batch",
                   "agents": ["opencode"]})
    assert result["capability"]["id"] == "batch"


def test_rsi_ac_writes_rsi_ledger(sandbox):
    result = _run(sandbox, "rsi", {"mode": "swarm_rsi", "agents": ["opencode", "pi"]})
    assert result["outer_rounds"] >= 1
    base = sandbox[0]
    assert (base / "ledger" / "rsi" / "rsi.jsonl").exists()


def test_system_ac_requires_five(sandbox):
    result = _run(sandbox, "system", {"mode": "swarm_system",
                                      "agents": ["opencode", "pi", "omp",
                                                 "hermes", "dsh"]})
    assert result["status"] in ("completed", "winner_selected")
    assert set(result["roles"]) == {"orchestrator", "critic", "executor",
                                    "verifier", "archivist"}


def test_unknown_mode_is_refused(sandbox):
    result = _run(sandbox, "badmode", {"mode": "does_not_exist"})
    assert result["status"] == "error"
    assert "Invalid mode" in result["error"]


def test_declared_foreign_backend_is_routed_without_a_canonical_gate(sandbox):
    base, config = sandbox
    config = json.loads(json.dumps(config))
    config["agents"][0]["api_backend"] = "gpt-4"
    result = run_pipeline("purge", TASK, {"mode": "swarm_solo",
                                          "agents": ["opencode"]},
                          config=config, base_dir=base / "tasks")
    assert result["status"] == "completed"


def test_agent_without_a_complete_route_is_refused(sandbox):
    base, config = sandbox
    config = json.loads(json.dumps(config))
    config["agents"][0]["api_backend"] = ""
    config["agents"][0]["api_base"] = ""
    result = run_pipeline("noroute", TASK, {"mode": "swarm_solo",
                                            "agents": ["opencode"]},
                          config=config, base_dir=base / "tasks")
    assert result["status"] in ("failed", "error", "blocked")
    assert "route" in json.dumps(result).lower()

def test_every_mode_run_writes_a_mode_handoff(sandbox):
    """W4 continuation: solo gets the same handoff lifecycle as the chain."""
    base, _config = sandbox
    result = _run(sandbox, "handoff-solo", {"mode": "swarm_solo",
                                             "agents": ["opencode"]})
    path = base / "tasks" / "handoff-solo" / "mode_handoff.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["mode"] == "swarm_solo"
    assert payload["status"] in ("completed", "failed", "stopped", "partial")
    assert payload["phases"], "a mode run records at least one phase checkpoint"
    assert result["mode_handoff"] == str(path)
