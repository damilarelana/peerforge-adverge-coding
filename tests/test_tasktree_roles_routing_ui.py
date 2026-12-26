"""Task Tree harness roles, provider/model routes and Settings UI contracts."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from adverge.agent_plan import PlanError, resolve_plan, save_plan, tasktree_role_names

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "adverge" / "config.json"
SETTINGS_JS = ROOT / "gui/frontend/surfaces/surface-settings.js"
PROVIDERS_JS = ROOT / "gui/frontend/components/pf-providers.js"
REGISTRY_JS = ROOT / "gui/frontend/shell/pf-registry.js"
CSS = ROOT / "gui/frontend/shell/shell.css"
HARNESS = ROOT / "tests" / "tasktree_roles_dom_harness.mjs"
NODE = shutil.which("node")


def _cfg(extra=None):
    config = {
        "agents": [
            {"id": "opencode", "harness": "opencode",
             "api_backend": "m-a", "api_base": "https://offline.test/v1",
             "key_required": False},
            {"id": "pi", "harness": "pi",
             "api_backend": "m-b", "api_base": "https://offline.test/v1",
             "key_required": False},
            {"id": "hermes", "harness": "hermes",
             "api_backend": "m-a", "api_base": "https://offline.test/v1",
             "key_required": False},
        ],
        "modes": {"swarm_tasktree": {
            "pool": ["opencode", "pi", "hermes"], "min_agents": 3,
            "roles": {"lead": "pi", "helper-1": "opencode",
                      "helper-2": "hermes"},
        }},
    }
    if extra:
        config.update(extra)
    return config


def test_tasktree_default_roles_are_lead_plus_helper_slots():
    config = _cfg()
    config["modes"]["swarm_tasktree"].pop("roles", None)
    plan = resolve_plan(config, "swarm_tasktree")
    assert plan["selected"] == ["opencode", "pi", "hermes"]
    assert plan["roles"] == {"lead": "opencode", "helper-1": "pi",
                             "helper-2": "hermes"}
    assert tasktree_role_names(plan["selected"]) == [
        "lead", "helper-1", "helper-2"]
    default = resolve_plan({"agents": _cfg()["agents"], "modes": {}},
                           "swarm_tasktree")
    assert list(default["roles"]) == ["lead", "helper-1", "helper-2"]
    assert sorted(default["roles"].values()) == ["hermes", "opencode", "pi"]
    # Reassigning saved roles changes lead and helpers.
    reassigned = _cfg()
    reassigned["modes"]["swarm_tasktree"]["roles"] = {
        "lead": "hermes", "helper-1": "pi", "helper-2": "opencode"}
    plan2 = resolve_plan(reassigned, "swarm_tasktree")
    assert plan2["roles"]["lead"] == "hermes"
    assert plan2["roles"]["helper-1"] == "pi"


def test_tasktree_role_validation_refuses_invalid_slots_and_duplicates(tmp_path):
    target = tmp_path / "config.json"
    target.write_text(json.dumps(_cfg(), indent=2), encoding="utf-8")
    before = target.read_text(encoding="utf-8")
    bad = [
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"lead": "pi", "helper-1": "pi"}}, "E_ROLE_DUPLICATE"),
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"captain": "pi"}}, "E_TASK_TREE_ROLE"),
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"lead": "hermes"}}, "E_ROLE_OUTSIDE_POOL"),
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"helper-2": "pi"}}, "E_ROLE_OUTSIDE_SELECTION"),
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 1, "max_agents": 2, "roles": {}},
         "E_TASK_TREE_TEAM"),
    ]
    for body, code in bad:
        with pytest.raises(PlanError) as excinfo:
            save_plan(target, "swarm_tasktree", body)
        assert excinfo.value.code == code, (body, excinfo.value.code)
        assert target.read_text(encoding="utf-8") == before
    saved = save_plan(target, "swarm_tasktree", {
        "mode": "swarm_tasktree", "pool": ["opencode", "pi", "hermes"],
        "min_agents": 3, "max_agents": 3,
        "roles": {"lead": "hermes", "helper-1": "opencode",
                  "helper-2": "pi"}})
    assert saved["roles"] == {"lead": "hermes", "helper-1": "opencode",
                              "helper-2": "pi"}


fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402
from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def plan_client(monkeypatch, tmp_path):
    target = tmp_path / "config.json"
    target.write_text(json.dumps(_cfg(), indent=2), encoding="utf-8")
    monkeypatch.setenv("ADVERGE_CONFIG", str(target))
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as client:
        yield client, target


def test_agent_plan_and_routing_payloads_show_tasktree_roles(plan_client):
    client, _target = plan_client
    payload = client.get("/api/v3/agent-plan").json()
    plan = next(row for row in payload["modes"] if row["mode"] == "swarm_tasktree")
    assert plan["roles"] == {"lead": "pi", "helper-1": "opencode",
                             "helper-2": "hermes"}
    assert payload["routes"]["pi"]["task_tree_roles"] == ["lead"]
    assert payload["routes"]["opencode"]["task_tree_roles"] == ["helper-1"]
    assert payload["routes"]["pi"]["route_model"] == "m-b"
    assert payload["task_tree"]["roles"]["lead"] == "pi"

    status = client.get("/api/v3/settings/harness-status").json()
    assert status["statuses"]["pi"]["task_tree_roles"] == ["lead"]
    assert status["task_tree"]["roles"]["lead"] == "pi"
    routing = client.get("/api/v3/routing").json()
    row = next(item for item in routing["rows"] if item["agent"] == "hermes")
    assert row["task_tree_roles"] == ["helper-2"]
    assert routing["task_tree"]["roles"]["helper-2"] == "hermes"
    mappings = client.get("/api/v3/settings/mappings").json()
    assert mappings["task_tree"]["roles"]["lead"] == "pi"


def test_agent_plan_post_validates_tasktree_roles_atomically(plan_client):
    client, target = plan_client
    before = target.read_text(encoding="utf-8")
    bad = [
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"lead": "pi", "helper-1": "pi"}}, "E_ROLE_DUPLICATE"),
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"captain": "pi"}}, "E_TASK_TREE_ROLE"),
        ({"mode": "swarm_tasktree", "pool": ["opencode", "pi"],
          "min_agents": 2, "max_agents": 2,
          "roles": {"helper-2": "pi"}}, "E_ROLE_OUTSIDE_SELECTION"),
        ({"mode": "swarm_tasktree", "pool": ["hermes", "opencode", "pi"],
          "min_agents": 3, "max_agents": 3,
          "roles": {"lead": "runtime", "helper-1": "opencode"}},
         "E_UNKNOWN_AGENT"),
    ]
    for body, code in bad:
        response = client.post("/api/v3/agent-plan", json=body, headers=KEY)
        assert response.status_code == 422, (body, response.text)
        assert response.json()["detail"]["error"] == code, response.text
        assert target.read_text(encoding="utf-8") == before
    response = client.post("/api/v3/agent-plan", json={
        "mode": "swarm_tasktree", "pool": ["opencode", "pi", "hermes"],
        "min_agents": 3, "max_agents": 3,
        "roles": {"lead": "hermes", "helper-1": "opencode",
                  "helper-2": "pi"}}, headers=KEY)
    assert response.status_code == 200, response.text
    assert response.json()["plan"]["roles"]["lead"] == "hermes"


def test_tasktree_frontend_role_editor_and_routing_preview_contract():
    settings = SETTINGS_JS.read_text(encoding="utf-8")
    providers = PROVIDERS_JS.read_text(encoding="utf-8")
    css = CSS.read_text(encoding="utf-8")
    assert "tasktreeRoleNames" in settings
    assert "tasktreeRoleAssignment" in settings
    assert "Lead and helper roles" in settings
    assert "Each selected harness fills exactly one role" in settings
    assert "swaps the two slots" in settings
    assert "Harness for role " in settings
    assert '"data-role": "role-route"' in settings
    assert '"data-role": "role-select"' in settings
    assert "#/settings/providers" in settings
    assert "routeSummary" in settings
    assert "Settings › Providers & routing" in settings
    assert "innerHTML" not in settings
    assert "Task Tree role" in providers
    assert "task_tree_roles" in providers
    assert '"data-role": "tasktree-role"' in providers
    assert "#/settings/agents" in providers
    assert "innerHTML" not in providers
    assert "swarm_tasktree" in REGISTRY_JS.read_text(encoding="utf-8")
    assert ".pf-role-route" in css


@pytest.fixture(scope="module")
def dom_snapshot(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed; the DOM harness needs node")
    payload = {
        "roster": [
            {"id": "opencode", "harness": "opencode", "schedulable": True,
             "status": "routable"},
            {"id": "pi", "harness": "pi", "schedulable": True,
             "status": "routable"},
            {"id": "hermes", "harness": "hermes", "schedulable": True,
             "status": "routable"},
        ],
        "modes": [{
            "mode": "swarm_tasktree",
            "pool": ["opencode", "pi", "hermes"],
            "selected": ["opencode", "pi", "hermes"],
            "min_agents": 3, "max_agents": 3,
            "preferred": None, "fallback": [], "sequence": None,
            "roles": {"lead": "pi", "helper-1": "opencode",
                      "helper-2": "hermes"},
            "source": "mode-default", "warnings": [],
        }],
        "routes": {
            "opencode": {"provider_id": "llm-a", "route_model": "m-a",
                         "bound": True, "schedulable": True,
                         "task_tree_roles": ["helper-1"]},
            "pi": {"provider_id": "llm-b", "route_model": "m-b",
                   "bound": True, "schedulable": True,
                   "task_tree_roles": ["lead"]},
            "hermes": {"provider_id": "llm-a", "route_model": "m-a",
                       "bound": True, "schedulable": True,
                       "task_tree_roles": ["helper-2"]},
        },
        "task_tree": {"roles": {"lead": "pi", "helper-1": "opencode",
                                "helper-2": "hermes"},
                      "by_harness": {"pi": ["lead"],
                                     "opencode": ["helper-1"],
                                     "hermes": ["helper-2"]}},
        "last_run": None,
    }
    tmp = tmp_path_factory.mktemp("tasktree_ui")
    fixtures_path = tmp / "fixtures.json"
    fixtures_path.write_text(json.dumps(payload), encoding="utf-8")
    result = subprocess.run([NODE, str(HARNESS), str(fixtures_path)],
                            cwd=str(ROOT), capture_output=True, text=True,
                            timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


def test_tasktree_agent_editor_shows_roles_routes_and_swaps_slots(dom_snapshot):
    text = dom_snapshot["beforeText"]
    assert "Lead and helper roles" in text
    assert "Team size (lead + helpers)" in text
    assert "Settings › Providers & routing" in text
    assert "swaps the two slots" in text
    assert any(row["harness"] == "pi" and "llm-b · m-b · ready" in row["text"]
               for row in dom_snapshot["routeNodes"])
    assert dom_snapshot["saveExists"] is True
    assert dom_snapshot["selectValuesBefore"] == ["pi", "opencode", "hermes"]
    swapped_text = dom_snapshot["afterSwapText"]
    assert "lead=hermes" in swapped_text
    assert "helper-2=pi" in swapped_text
    assert dom_snapshot["posted"], "Save writes one plan"
    body = dom_snapshot["posted"][0]["body"]
    assert body["roles"] == {"lead": "hermes", "helper-1": "opencode",
                             "helper-2": "pi"}
    assert body["min_agents"] == 3
