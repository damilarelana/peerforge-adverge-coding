"""AC agent plan (AG1–AG3): resolver, API, solo fallback, and UI wiring."""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import json
import shutil
import subprocess
from pathlib import Path

import pytest

from adverge.modes import swarm_solo
from adverge.agent_plan import PlanError, resolve_plan, save_plan

ROOT = _repo_root()
ENGINE = ROOT / "adverge" / "config.json"
SETTINGS_JS = ROOT / "gui/frontend/surfaces/surface-settings.js"
WORK_JS = ROOT / "gui/frontend/surfaces/surface-work.js"
REGISTRY_JS = ROOT / "gui/frontend/shell/pf-registry.js"
HARNESS = ROOT / "tests" / "agent_plan_dom_harness.mjs"
NODE = shutil.which("node")

PLAN_KEYS = {"mode", "pool", "selected", "min_agents", "max_agents",
             "preferred", "fallback", "roles", "sequence", "source",
             "warnings"}


def cfg(extra=None):
    config = {
        "agents": [
            {"id": "a", "harness": "a"},
            {"id": "b", "harness": "b"},
            {"id": "c", "harness": "c"},
            {"id": "d", "harness": "d"},
        ],
        "modes": {
            "swarm_convergence": {"pool": ["d", "b", "a", "c"],
                                  "min_agents": 2, "max_agents": 2},
            "swarm_solo": {"pool": ["a", "b", "c", "d"],
                           "preferred_agent": "b", "fallback": ["c", "a"]},
            "swarm_sequential": {"pool": ["a", "b", "c"],
                                 "sequence": ["a", "c"]},
        },
    }
    if extra:
        for key, value in extra.items():
            config[key] = value
    return config


def test_plan_is_the_contract_shape_and_pool_keeps_roster_order():
    plan = resolve_plan(cfg(), "swarm_convergence")
    assert set(plan) == PLAN_KEYS
    assert plan["mode"] == "swarm_convergence"
    assert plan["pool"] == ["a", "b", "c", "d"], "roster order is the order"
    assert plan["selected"] == ["a", "b"], "max_agents bounds the exact selection"
    assert plan["min_agents"] == 2 and plan["max_agents"] == 2
    assert plan["fallback"] == ["b", "c", "d"]
    assert plan["source"] == "mode-default"
    assert plan["warnings"] == []


def test_selected_is_exact_and_never_expands_to_the_pool():
    plan = resolve_plan(cfg(), "swarm_convergence",
                        {"agents": ["d", "b"]})
    assert plan["selected"] == ["d", "b"]
    assert plan["source"] == "session-override"
    # A request above the ceiling is cut at the ceiling, never widened.
    over = resolve_plan(cfg(), "swarm_convergence",
                        {"agents": ["a", "b", "c"]})
    assert over["selected"] == ["a", "b"]


def test_solo_prefers_the_saved_default_and_falls_back_in_order():
    plan = resolve_plan(cfg(), "swarm_solo")
    assert plan["selected"] == ["b"], "preferred_agent is the solo default"
    assert plan["fallback"] == ["c", "a"]
    assert plan["selected"] != ["a"], "selection is not the first pool entry"


def test_sequential_uses_the_saved_sequence_exactly():
    plan = resolve_plan(cfg(), "swarm_sequential")
    assert plan["sequence"] == ["a", "c"]
    assert plan["selected"] == ["a", "c"]
    override = resolve_plan(cfg(), "swarm_sequential",
                            {"sequence": ["c", "b"]})
    assert override["selected"] == ["c", "b"]
    assert override["source"] == "session-override"


def test_invalid_plans_refuse_before_dispatch():
    with pytest.raises(PlanError) as unknown:
        resolve_plan(cfg({"modes": {"swarm_convergence": {
            "pool": ["a", "ghost"], "min_agents": 2, "max_agents": 2}}}),
            "swarm_convergence", strict=True)
    assert unknown.value.code == "E_UNKNOWN_AGENT"

    with pytest.raises(PlanError) as duplicate:
        resolve_plan(cfg({"modes": {"swarm_convergence": {
            "pool": ["a", "a"], "min_agents": 1, "max_agents": 2}}}),
            "swarm_convergence", strict=True)
    assert duplicate.value.code == "E_DUPLICATE_AGENT"

    disabled = cfg()
    disabled["agents"][1]["enabled"] = False
    with pytest.raises(PlanError) as off:
        resolve_plan(disabled, "swarm_convergence", strict=True)
    assert off.value.code == "E_AGENT_DISABLED"

    with pytest.raises(PlanError) as role:
        resolve_plan(cfg({"modes": {"swarm_convergence": {
            "pool": ["a", "b", "c"], "min_agents": 2, "max_agents": 2,
            "roles": {"generator": "c"}}}}), "swarm_convergence", strict=True)
    assert role.value.code == "E_ROLE_OUTSIDE_SELECTION"

    with pytest.raises(PlanError) as seq:
        resolve_plan(cfg({"modes": {"swarm_sequential": {
            "pool": ["a", "b"], "sequence": ["a", "d"]}}}),
            "swarm_sequential", strict=True)
    assert seq.value.code == "E_AGENT_OUTSIDE_POOL"


def test_solo_hard_failure_advances_and_names_the_actual_producer(monkeypatch, tmp_path):
    calls = []

    def fake_run_stage(task_id, text, stage, config, session, graph, tracker,
                       *, agents=None, **kwargs):
        calls.append(list(agents))
        if len(calls) == 1:
            return {"stage": 0, "status": "failed", "error": "no drafts generated",
                    "agents": list(agents)}
        return {"stage": 0, "status": "completed", "passed": True,
                "winner": agents[0], "verification": {}, "agents": list(agents)}

    monkeypatch.setattr(swarm_solo, "run_stage", fake_run_stage)
    result = swarm_solo.run(
        "t-fallback", "task", cfg(), {}, None, None,
        task_dir=tmp_path / "task")
    assert calls == [["b"], ["c"]], "preferred first, then the saved fallback"
    assert result["status"] == "completed"
    assert result["actual_agent"] == "c" and result["producer"] == "c"
    assert [row["status"] for row in result["agent_attempts"]] == (
        ["failed", "passed"])
    assert [row["agent"] for row in result["agent_attempts"]] == ["b", "c"]
    assert result["plan"]["preferred"] == "b"


# ------------------------------------------------------------------ HTTP API
fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def plan_client(monkeypatch, tmp_path):
    target = tmp_path / "config.json"
    doc = json.loads(ENGINE.read_text(encoding="utf-8"))
    doc["agents"][2]["enabled"] = False  # the disabled-agent refusal
    target.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    monkeypatch.setenv("ADVERGE_CONFIG", str(target))
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as client:
        yield client, target


def test_get_agent_plan_shape_and_no_model_call(plan_client, monkeypatch):
    client, _target = plan_client

    def forbidden(*args, **kwargs):
        raise AssertionError("plan read must not spawn an agent")

    monkeypatch.setattr("adverge.phases.agent_spawner.spawn_agent", forbidden)
    payload = client.get("/api/v3/agent-plan").json()
    assert set(payload) == {"roster", "modes", "last_run", "routes", "task_tree"}
    assert payload["last_run"] is None or isinstance(payload["last_run"], dict)
    assert payload["modes"] and payload["roster"]
    assert set(payload["roster"][0]) == {"id", "harness", "schedulable", "status"}
    assert set(payload["modes"][0]) == PLAN_KEYS
    assert all(row["status"] in ("routable", "blocked", "unknown", "disabled")
               for row in payload["roster"])


def test_post_saves_one_mode_atomically_and_get_reads_it(plan_client):
    client, target = plan_client
    ids = [row["id"] for row in json.loads(target.read_text())["agents"]]
    before = json.loads(target.read_text())
    body = {"mode": "swarm_convergence", "pool": ids[:2],
            "min_agents": 2, "max_agents": 2, "preferred_agent": ids[1],
            "fallback": [ids[1]], "sequence": [], "roles": {}}
    response = client.post("/api/v3/agent-plan", json=body, headers=KEY)
    assert response.status_code == 200, response.text
    plan = response.json()["plan"]
    assert plan["mode"] == "swarm_convergence"
    assert plan["selected"] == ids[:2]
    assert plan["preferred"] == ids[1]

    saved = json.loads(target.read_text())
    assert saved["modes"]["swarm_convergence"]["pool"] == ids[:2]
    assert saved["modes"]["swarm_convergence"]["preferred_agent"] == ids[1]
    # Every other mode is unchanged.
    for mode, spec in before["modes"].items():
        if mode != "swarm_convergence":
            assert saved["modes"][mode] == spec

    read = client.get("/api/v3/agent-plan").json()
    row = next(row for row in read["modes"] if row["mode"] == "swarm_convergence")
    assert row["selected"] == ids[:2]
    assert row["source"] == "mode-default"


def test_sequential_plan_saves_an_ordered_chain(plan_client):
    client, target = plan_client
    ids = [row["id"] for row in json.loads(target.read_text())["agents"]]
    response = client.post("/api/v3/agent-plan", json={
        "mode": "swarm_sequential", "pool": ids[:2],
        "min_agents": 2, "max_agents": 2,
        "sequence": [ids[1], ids[0]], "roles": {},
    }, headers=KEY)
    assert response.status_code == 200, response.text
    plan = response.json()["plan"]
    assert plan["sequence"] == [ids[1], ids[0]]
    assert plan["selected"] == [ids[1], ids[0]], "the saved chain order is exact"
    read = client.get("/api/v3/agent-plan").json()
    row = next(row for row in read["modes"] if row["mode"] == "swarm_sequential")
    assert row["selected"] == [ids[1], ids[0]]


def test_post_refusals_leave_the_config_byte_identical(plan_client):
    client, target = plan_client
    ids = [row["id"] for row in json.loads(target.read_text())["agents"]]
    before = target.read_text(encoding="utf-8")
    bad = [
        ({"mode": "swarm_convergence", "pool": [ids[0], ids[0]]},
         "E_DUPLICATE_AGENT"),
        ({"mode": "swarm_convergence", "pool": ["ghost"]}, "E_UNKNOWN_AGENT"),
        ({"mode": "swarm_convergence", "pool": [ids[2]]}, "E_AGENT_DISABLED"),
        ({"mode": "swarm_convergence", "pool": ids[:2], "max_agents": 3},
         "E_MAX_ABOVE_POOL"),
        ({"mode": "swarm_convergence", "pool": ids[:2],
          "roles": {"generator": ids[3]}}, "E_ROLE_OUTSIDE_POOL"),
        ({"mode": "swarm_convergence", "pool": [ids[0], ids[1], ids[3]],
          "min_agents": 2, "max_agents": 2,
          "roles": {"generator": ids[3]}}, "E_ROLE_OUTSIDE_SELECTION"),
        ({"mode": "swarm_sequential", "pool": ids[:2], "sequence": []},
         "E_SEQ_EMPTY"),
        ({"mode": "swarm_sequential", "pool": ids[:2],
          "sequence": [ids[0], ids[2]]}, "E_AGENT_DISABLED"),
    ]
    for body, code in bad:
        response = client.post("/api/v3/agent-plan", json=body, headers=KEY)
        assert response.status_code == 422, (body, response.text)
        assert response.json()["detail"]["error"] == code, response.text
        assert target.read_text(encoding="utf-8") == before, code


# -------------------------------------------------------------------- UI
FIXTURES = {
    "agents": {
        "roster": [
            {"id": "opencode", "harness": "opencode", "schedulable": True, "status": "routable"},
            {"id": "pi", "harness": "pi", "schedulable": True, "status": "routable"},
            {"id": "omp", "harness": "omp", "schedulable": False, "status": "blocked"},
            {"id": "hermes", "harness": "hermes", "schedulable": None, "status": "unknown"},
        ],
        "modes": [{
            "mode": "swarm_convergence",
            "pool": ["opencode", "pi", "omp", "hermes"],
            "selected": ["opencode", "pi"],
            "min_agents": 2, "max_agents": 2,
            "preferred": "opencode",
            "fallback": ["pi", "omp", "hermes"],
            "roles": {}, "sequence": None,
            "source": "mode-default", "warnings": []
        }, {
            "mode": "swarm_solo",
            "pool": ["opencode", "pi", "omp", "hermes"],
            "selected": ["opencode"],
            "min_agents": 1, "max_agents": 1,
            "preferred": "opencode", "fallback": ["pi", "omp", "hermes"],
            "roles": {}, "sequence": None,
            "source": "mode-default", "warnings": []
        }]
    }
}


@pytest.fixture(scope="module")
def dom_snapshot(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed; the DOM harness needs node")
    tmp = tmp_path_factory.mktemp("agent_plan_ui")
    fixtures_path = tmp / "fixtures.json"
    fixtures_path.write_text(json.dumps(FIXTURES), encoding="utf-8")
    result = subprocess.run([NODE, str(HARNESS), str(fixtures_path)],
                            cwd=str(ROOT), capture_output=True, text=True,
                            timeout=180)
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)["agents"]


def test_agents_page_shows_roster_pool_and_exact_preview(dom_snapshot):
    before = dom_snapshot["before"]
    assert before["page"] is True
    assert "/agent-plan" in before["requested"]
    for needle in ("Roster and eligibility", "Exact selection: opencode → pi",
                   "Fallback order: pi → omp → hermes", "Plan editor — swarm_convergence"):
        assert needle in before["text"], needle
    assert before["posted"] == [], "opening the page must not write a plan"


def test_draft_edits_do_not_persist_until_save(dom_snapshot):
    assert dom_snapshot["edited"]["posted"] == []
    assert dom_snapshot["after"]["posted"], "Save must write exactly one plan"
    assert len(dom_snapshot["after"]["posted"]) == 1
    call = dom_snapshot["after"]["posted"][0]
    assert call["path"] == "/agent-plan"
    assert call["body"]["mode"] == "swarm_convergence"
    assert "hermes" not in call["body"]["pool"]
    assert "Saved as mode default" in dom_snapshot["after"]["textAll"]


def test_work_mode_selector_links_the_agents_page():
    work = WORK_JS.read_text(encoding="utf-8")
    assert 'ctx.navigate("settings", "agents"' in work
    assert 'data-testid": "agent-plan-summary"' in work
    assert 'testId: "plan-agents"' in work
    registry = REGISTRY_JS.read_text(encoding="utf-8")
    assert '"agents"' in registry and '"/agent-plan"' in registry
