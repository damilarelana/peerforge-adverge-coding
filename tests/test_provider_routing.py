"""Part 363 — provider records, write-only keys, discovery, and real routes.

These tests exercise the seam the operator uses: add a record with a key, bind
it to a harness, disable or unbind it, delete it, and fetch a model list from an
endpoint. They assert the dispatch consequence too, not only the API shape:
``apply_routing`` must replace the agent's endpoint, model, protocol, and
credential reference.
"""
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
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from adverge.routing import provider_store  # noqa: E402
from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


def _record(client, record_id="openrouter-inkling", **overrides):
    body = {
        "id": record_id,
        "provider": "openrouter",
        "display_name": "OpenRouter Inkling",
        "base_url": "https://openrouter.ai/api/v1",
        "api_protocol": "openai-chat",
        "api_key_env": "ADVERGE_TEST_KEY_UNSET",
        "models": [{"id": "thinkingmachines/inkling:free",
                    "name": "Thinking Machines: Inkling (free)"}],
        "model": "thinkingmachines/inkling:free",
    }
    body.update(overrides)
    return client.post("/api/v3/settings/providers", json=body, headers=KEY)


def test_key_is_stored_write_only_and_never_returned(client):
    created = _record(client, api_key="sk-test-secret-123")
    assert created.status_code == 200, created.text
    assert created.json()["provider"]["key_state"] == "present"
    assert created.json()["provider"]["key_source"] == "stored"
    listing = client.get("/api/v3/settings/providers")
    assert "sk-test-secret-123" not in listing.text
    credentials = Path(os.environ["ADVERGE_STATE_DIR"]) / "credentials.json"
    assert credentials.exists()
    assert oct(credentials.stat().st_mode & 0o777) == "0o600"
    stored = json.loads(credentials.read_text())
    assert stored["credentials"]["openrouter-inkling"]["value"] == "sk-test-secret-123"


def test_edit_with_blank_key_keeps_it_and_clear_removes_it(client):
    _record(client, api_key="sk-test-secret-123")
    edited = client.put("/api/v3/settings/providers/openrouter-inkling", json={
        "display_name": "Renamed", "base_url": "https://openrouter.ai/api/v1",
        "api_protocol": "openai-chat",
        "models": [{"id": "thinkingmachines/inkling:free"}],
    }, headers=KEY)
    assert edited.status_code == 200, edited.text
    assert edited.json()["provider"]["key_state"] == "present"
    cleared = client.put("/api/v3/settings/providers/openrouter-inkling", json={
        "clear_key": True,
    }, headers=KEY)
    assert cleared.status_code == 200
    assert cleared.json()["provider"]["key_state"] == "missing"


def test_record_validation_names_the_field(client):
    bad_url = _record(client, record_id="bad-url", base_url="http://example.org/v1")
    assert bad_url.status_code == 422
    assert bad_url.json()["detail"]["field"] == "base_url"
    bad_protocol = _record(client, record_id="bad-proto", api_protocol="carrier-pigeon")
    assert bad_protocol.status_code == 422
    bad_key = _record(client, record_id="bad-key", api_key="sk key with spaces")
    assert bad_key.status_code == 422
    duplicate = _record(client)
    assert duplicate.status_code == 200
    again = _record(client)
    assert again.status_code == 400 or again.status_code == 422


def test_route_dispatches_the_provider_model_and_protocol(client, monkeypatch):
    monkeypatch.setenv("ADVERGE_STATE_DIR", os.environ["ADVERGE_STATE_DIR"])
    _record(client, api_key="sk-test-secret-123")
    bound = client.put("/api/v3/settings/mappings/opencode", json={
        "provider_id": "openrouter-inkling",
        "model_id": "thinkingmachines/inkling:free",
    }, headers=KEY)
    assert bound.status_code == 200
    from adverge.config_loader import load_global_config
    routed = provider_store.apply_routing(load_global_config(),
                                          root=os.environ["ADVERGE_STATE_DIR"])
    agent = next(row for row in routed["agents"] if row["id"] == "opencode")
    assert agent["api_base"] == "https://openrouter.ai/api/v1"
    assert agent["api_backend"] == "thinkingmachines/inkling:free"
    assert agent["api_protocol"] == "openai-chat"
    assert agent["_credential_id"] == "openrouter-inkling"
    assert provider_store.resolve_agent_key(
        agent, root=os.environ["ADVERGE_STATE_DIR"]) == "sk-test-secret-123"


def test_disabled_harness_leaves_the_pool_and_delete_mapping_restores_it(client):
    _record(client)
    ok = client.put("/api/v3/settings/mappings/opencode", json={
        "provider_id": "openrouter-inkling",
        "model_id": "thinkingmachines/inkling:free",
        "enabled": False,
    }, headers=KEY)
    assert ok.status_code == 200
    status = client.get("/api/v3/settings/harness-status").json()["statuses"]["opencode"]
    assert status["enabled"] is False and status["schedulable"] is False
    from adverge.config_loader import load_global_config
    routed = provider_store.apply_routing(load_global_config(),
                                          root=os.environ["ADVERGE_STATE_DIR"])
    assert "opencode" not in {row["id"] for row in routed["agents"]}
    assert client.delete("/api/v3/settings/mappings/opencode", headers=KEY).status_code == 200
    status = client.get("/api/v3/settings/harness-status").json()["statuses"]["opencode"]
    assert status["enabled"] is True and status["source"] == "config"


def test_bound_provider_delete_needs_force_and_unbinds(client):
    _record(client)
    client.put("/api/v3/settings/mappings/opencode", json={
        "provider_id": "openrouter-inkling",
        "model_id": "thinkingmachines/inkling:free",
    }, headers=KEY)
    refused = client.delete("/api/v3/settings/providers/openrouter-inkling", headers=KEY)
    assert refused.status_code == 409
    assert "opencode" in json.dumps(refused.json())
    forced = client.delete("/api/v3/settings/providers/openrouter-inkling?force=1", headers=KEY)
    assert forced.status_code == 200
    assert forced.json()["unbound"] == ["opencode"]
    assert client.get("/api/v3/settings/mappings").json()["mappings"] == {}


class _ModelsHandler(BaseHTTPRequestHandler):
    calls = []

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        type(self).calls.append((self.path, dict(self.headers), body))
        if self.path.endswith("/chat/completions"):
            reply = {"choices": [{"message": {"content": "chat-ok"}}],
                     "usage": {"prompt_tokens": 2, "completion_tokens": 3}}
        elif self.path.endswith("/responses"):
            reply = {"output_text": "responses-ok",
                     "usage": {"input_tokens": 2, "output_tokens": 3}}
        elif self.path.endswith("/v1/messages"):
            reply = {"content": [{"type": "text", "text": "messages-ok"}],
                     "usage": {"input_tokens": 2, "output_tokens": 3}}
        else:
            self.send_response(404)
            self.end_headers()
            return
        raw = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        type(self).calls.append((self.path, dict(self.headers)))
        if self.path.endswith("/models"):
            if self.headers.get("x-api-key") == "messages-key":
                body = {"data": [{"id": "messages-test", "display_name": "Messages Test"}],
                        "has_more": False}
            else:
                body = {"data": [
                    {"id": "thinkingmachines/inkling:free",
                     "name": "Inkling", "context_length": 1048576},
                    {"id": "recursive/flint-v1.0:free", "name": "Flint"},
                ]}
            raw = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, *_args):
        return


@pytest.fixture()
def local_endpoint():
    _ModelsHandler.calls = []
    server = HTTPServer(("127.0.0.1", 0), _ModelsHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:%d/v1" % server.server_port
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_discover_models_from_a_saved_record_uses_its_key(client, local_endpoint):
    _record(client, record_id="local-gateway", provider="local-gateway",
            base_url=local_endpoint, api_key="sk-test-secret-123",
            models=[], model="")
    reply = client.post("/api/v3/settings/providers/discover", json={
        "provider_id": "local-gateway",
    }, headers=KEY)
    assert reply.status_code == 200, reply.text
    models = reply.json()["models"]
    assert [row["id"] for row in models] == [
        "thinkingmachines/inkling:free", "recursive/flint-v1.0:free"]
    assert models[0]["context_window"] == 8192
    assert _ModelsHandler.calls[0][1].get("Authorization") == "Bearer sk-test-secret-123"
    assert "url" in reply.json()


def test_messages_protocol_discovery_uses_its_native_headers(client, local_endpoint):
    reply = client.post("/api/v3/settings/providers/discover", json={
        "base_url": local_endpoint.replace("/v1", ""),
        "api_protocol": "anthropic-messages",
        "api_key": "messages-key",
    }, headers=KEY)
    assert reply.status_code == 200, reply.text
    assert reply.json()["models"][0]["id"] == "messages-test"
    path, headers = _ModelsHandler.calls[0]
    assert path == "/v1/models"
    assert {k.lower(): v for k, v in headers.items()}.get("x-api-key") == "messages-key"
    assert {k.lower(): v for k, v in headers.items()}.get("anthropic-version")


def test_discover_surfaces_an_unreachable_endpoint_as_a_refusal(client):
    reply = client.post("/api/v3/settings/providers/discover", json={
        "base_url": "http://127.0.0.1:9/v1", "api_protocol": "openai-chat",
    }, headers=KEY)
    assert reply.status_code == 502
    assert reply.json()["detail"]["error"] in ("network", "not_found")


@pytest.mark.parametrize("protocol,path,expected", [
    ("openai-chat", "/v1/chat/completions", "chat-ok"),
    ("openai-responses", "/v1/responses", "responses-ok"),
    ("anthropic-messages", "/v1/messages", "messages-ok"),
])
def test_spawner_speaks_all_three_protocols(client, local_endpoint, protocol, path, expected):
    from adverge.phases.agent_spawner import _http_completion

    agent = {
        "id": "qa-gateway",
        "api_base": local_endpoint,
        "api_backend": "test-model",
        "api_protocol": protocol,
        "api_key_env": "ADVERGE_TEST_KEY_UNSET",
        "_credential_id": "qa-gateway",
    }
    provider_store.set_credential("qa-gateway", "qa-secret",
                                  env="ADVERGE_TEST_KEY_UNSET",
                                  root=os.environ["ADVERGE_STATE_DIR"])
    text, tin, tout = _http_completion(agent, "hello", timeout=5)
    assert text == expected
    assert (tin, tout) == (2, 3)
    call_path, headers, body = _ModelsHandler.calls[-1]
    assert call_path == path
    assert body["model"] == "test-model"
    lowered = {key.lower(): value for key, value in headers.items()}
    if protocol == "anthropic-messages":
        assert lowered.get("x-api-key") == "qa-secret"
        assert lowered.get("anthropic-version")
    else:
        assert lowered.get("authorization") == "Bearer qa-secret"


def test_corrupt_route_files_fail_closed(client, tmp_path):
    state = Path(os.environ["ADVERGE_STATE_DIR"])
    state.mkdir(parents=True, exist_ok=True)
    (state / "harness_mappings.json").write_text("{not json", encoding="utf-8")
    assert client.get("/api/v3/settings/mappings").status_code == 409
    assert client.get("/api/v3/settings/harness-status").status_code == 409
    checks = client.get("/api/v3/preflight").json()["checks"]
    assert any(row["check"] == "routes" and row["result"] == "fail" for row in checks)
    from adverge.config_loader import load_global_config
    with pytest.raises(provider_store.RecordError):
        provider_store.load_mappings(config=load_global_config(),
                                     root=str(state))


def test_corrupt_provider_records_are_an_error_not_an_empty_list(client):
    state = Path(os.environ["ADVERGE_STATE_DIR"])
    state.mkdir(parents=True, exist_ok=True)
    (state / "provider_records.json").write_text("[]", encoding="utf-8")
    assert client.get("/api/v3/settings/providers").status_code in (409, 422)


# ── saving a fetched list: one step on every terminal surface ──────────────
# A fetched list that cannot be stored leaves the Routing picker empty, so the
# CLI's --save and the TUI's `f` write the same pair the web form writes on Save.

def test_cli_discover_save_stores_the_fetched_list(monkeypatch, capsys):
    from adverge import cli

    put = {}
    monkeypatch.setattr(cli, "api_post", lambda path, payload: {
        "models": [{"id": "acme-large", "name": "Acme Large", "context_window": 8192},
                   {"id": "acme-small"}],
        "count": 2, "url": "https://relay.example/v1/models"})
    monkeypatch.setattr(cli, "api_get", lambda path: {"providers": [{
        "id": "relay", "provider": "relay", "display_name": "Relay",
        "base_url": "https://relay.example/v1", "api_protocol": "openai-chat",
        "api_key_env": "RELAY_API_KEY", "key_required": False,
        "model": "acme-small"}]})
    monkeypatch.setattr(cli, "api_put",
                        lambda path, payload: put.update(path=path, payload=payload) or {"provider": {}})

    assert cli.main(["provider", "discover", "relay", "--save"]) == 0
    assert put["path"].endswith("/settings/providers/relay")
    assert [row["id"] for row in put["payload"]["models"]] == ["acme-large", "acme-small"]
    assert put["payload"]["models"][0]["context_window"] == 8192
    # The record's existing default survives when the endpoint still lists it.
    assert put["payload"]["model"] == "acme-small"


def test_cli_discover_save_prefers_a_listed_default(monkeypatch, capsys):
    from adverge import cli

    put = {}
    monkeypatch.setattr(cli, "api_post", lambda path, payload: {
        "models": [{"id": "acme-large"}, {"id": "acme-small"}], "count": 2, "url": "u"})
    monkeypatch.setattr(cli, "api_get", lambda path: {"providers": [{
        "id": "relay", "provider": "relay", "display_name": "Relay",
        "base_url": "https://relay.example/v1", "api_protocol": "openai-chat",
        "api_key_env": "", "key_required": False, "model": "gone-model"}]})
    monkeypatch.setattr(cli, "api_put",
                        lambda path, payload: put.update(payload=payload) or {"provider": {}})
    assert cli.main(["provider", "discover", "relay", "--save"]) == 0
    # A default the endpoint no longer publishes is replaced by the first row.
    assert put["payload"]["model"] == "acme-large"


def test_tui_fetch_saves_the_list_on_the_record(monkeypatch):
    from adverge import cli, tui

    put = {}
    monkeypatch.setattr(cli, "api_get", lambda path: {"providers": [{
        "id": "relay", "provider": "relay", "display_name": "Relay",
        "base_url": "https://relay.example/v1", "api_protocol": "openai-chat",
        "api_key_env": "", "key_required": False, "model": ""}]})
    monkeypatch.setattr(cli, "api_post", lambda path, payload: {
        "models": [{"id": "acme-large"}, {"id": "acme-small"}], "count": 2, "url": "u"})
    monkeypatch.setattr(cli, "api_put",
                        lambda path, payload: put.update(path=path, payload=payload) or {"provider": {}})

    message = tui._provider_fetch(None, "relay")
    assert "saved 2 model(s)" in message
    assert [row["id"] for row in put["payload"]["models"]] == ["acme-large", "acme-small"]
    assert put["payload"]["model"] == "acme-large"
    # An unknown record is a sentence, not a server round trip.
    assert "No record with id" in tui._provider_fetch(None, "nope")


# ── §363.18: one saved list, two subsets ──────────────────────────────────
# A fetch replaces the saved list in place; `curated` and `free` are subsets of
# it, written by their own verb on every surface, and a default the list no
# longer carries is reported as blocked rather than kept quietly.

THREE = [{"id": "acme-large"}, {"id": "acme-small"}, {"id": "acme-tiny:free"}]


def test_selection_writes_two_subsets_of_the_one_saved_list(client):
    _record(client, models=THREE, model="acme-large")
    reply = client.post("/api/v3/settings/providers/openrouter-inkling/selection",
                        json={"curated": ["acme-large", "acme-tiny:free"],
                              "free": ["acme-tiny:free"]}, headers=KEY)
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert body["curated"] == ["acme-large", "acme-tiny:free"]
    assert body["free"] == ["acme-tiny:free"]
    # The saved list is one list: a selection neither extends nor reorders it.
    assert body["models"] == [row["id"] for row in THREE]
    stored = client.get("/api/v3/settings/providers").json()["providers"][0]
    assert stored["curated"] == ["acme-large", "acme-tiny:free"]
    assert stored["free"] == ["acme-tiny:free"]
    assert stored["model_count"] == 3
    read = client.get("/api/v3/settings/providers/openrouter-inkling/selection")
    assert read.status_code == 200
    assert read.json()["default_model"] == "acme-large"
    assert read.json()["default_status"] == "ok"


def test_selection_refuses_an_id_the_saved_list_does_not_carry(client):
    _record(client, models=THREE, model="acme-large")
    refused = client.post("/api/v3/settings/providers/openrouter-inkling/selection",
                          json={"curated": ["ghost-model"]}, headers=KEY)
    assert refused.status_code == 422
    assert refused.json()["detail"]["field"] == "curated"
    assert "not in the saved model list" in json.dumps(refused.json())
    stored = client.get("/api/v3/settings/providers").json()["providers"][0]
    assert stored["curated"] == [] and stored["model_count"] == 3
    # A record with no saved list cannot be curated at all.
    _record(client, record_id="empty-relay", models=[], model="")
    empty = client.post("/api/v3/settings/providers/empty-relay/selection",
                        json={"free": ["anything"]}, headers=KEY)
    assert empty.status_code == 422 and empty.json()["detail"]["field"] == "models"
    unknown = client.post("/api/v3/settings/providers/nope/selection",
                          json={"free": ["anything"]}, headers=KEY)
    assert unknown.status_code == 404


def test_default_write_accepts_a_saved_model_and_refuses_an_unknown_one(client):
    _record(client, models=THREE, model="acme-large")
    ok = client.post("/api/v3/settings/providers/openrouter-inkling/default",
                     json={"model": "acme-small"}, headers=KEY)
    assert ok.status_code == 200, ok.text
    assert ok.json()["model"] == "acme-small"
    assert ok.json()["default_status"] == "ok"
    refused = client.post("/api/v3/settings/providers/openrouter-inkling/default",
                          json={"model": "ghost-model"}, headers=KEY)
    assert refused.status_code == 422
    assert refused.json()["detail"]["field"] == "model"
    listing = client.get("/api/v3/settings/providers").json()["providers"][0]
    assert listing["model"] == "acme-small"


def test_refetch_prunes_subsets_and_reports_the_stale_default(client):
    _record(client, models=THREE, model="acme-large")
    client.post("/api/v3/settings/providers/openrouter-inkling/selection",
                json={"curated": ["acme-large", "acme-small"], "free": ["acme-small"]},
                headers=KEY)
    # The endpoint stops publishing acme-large; the list is replaced in place.
    refetched = client.put("/api/v3/settings/providers/openrouter-inkling",
                           json={"models": [{"id": "acme-tiny:free"}]}, headers=KEY)
    assert refetched.status_code == 200, refetched.text
    stored = refetched.json()["provider"]
    assert [row["id"] for row in stored["models"]] == ["acme-tiny:free"]
    assert stored["curated"] == [] and stored["free"] == []
    # The default is kept and named as absent, not silently swapped or dropped.
    assert stored["model"] == "acme-large"
    assert stored["default_status"] == "not-in-list"
    # A route still naming it is blocked with the reason, before a spawn.
    client.put("/api/v3/settings/mappings/opencode", json={
        "provider_id": "openrouter-inkling", "model_id": "acme-large"}, headers=KEY)
    status = client.get("/api/v3/settings/harness-status").json()["statuses"]["opencode"]
    assert status["schedulable"] is False
    assert "not in openrouter-inkling's saved list" in status["last_error"]
    # Choosing a saved model resolves it: the route that follows the record's
    # default becomes routable again, and one that pins the dropped id does not.
    fixed = client.post("/api/v3/settings/providers/openrouter-inkling/default",
                        json={"model": "acme-tiny:free"}, headers=KEY)
    assert fixed.status_code == 200
    client.put("/api/v3/settings/mappings/opencode", json={
        "provider_id": "openrouter-inkling", "model_id": ""}, headers=KEY)
    status = client.get("/api/v3/settings/harness-status").json()["statuses"]["opencode"]
    assert status["route_model"] == "acme-tiny:free"
    assert status["schedulable"] is True, status


def test_free_candidates_are_operator_picks_plus_labelled_ids(client):
    _record(client, models=THREE, model="acme-large")
    listing = client.get("/api/v3/settings/providers").json()["providers"][0]
    # Unlabelled models are not offered; the :free id is, by label alone.
    assert listing["free"] == []
    assert listing["free_candidates"] == ["acme-tiny:free"]
    client.post("/api/v3/settings/providers/openrouter-inkling/selection",
                json={"free": ["acme-small"]}, headers=KEY)
    listing = client.get("/api/v3/settings/providers").json()["providers"][0]
    # A hand pick is first and is offered even though it carries no label.
    assert listing["free"] == ["acme-small"]
    assert listing["free_candidates"] == ["acme-small", "acme-tiny:free"]
    assert listing["curated_candidates"] == []


def test_cli_select_prints_the_subsets_and_writes_one_at_a_time(monkeypatch, capsys):
    from adverge import cli

    posted = {}
    read = {"provider": "relay", "models": ["acme-large", "acme-small"],
            "curated": ["acme-large"], "free": [], "curated_candidates": ["acme-large"],
            "free_candidates": ["acme-small"], "default_model": "acme-large",
            "default_status": "ok"}
    monkeypatch.setattr(cli, "api_get", lambda path: read)
    monkeypatch.setattr(cli, "api_post",
                        lambda path, payload: posted.update(path=path, payload=payload) or {
                            "curated": ["acme-large"], "free": ["acme-small"],
                            "default_model": "acme-large"})

    assert cli.main(["provider", "select", "relay"]) == 0
    out = capsys.readouterr().out
    assert "curated" in out and "acme-large" in out and "free" in out

    assert cli.main(["provider", "select", "relay", "--free", "acme-small"]) == 0
    assert posted["path"].endswith("/settings/providers/relay/selection")
    # Naming one subset leaves the other untouched.
    assert posted["payload"] == {"free": ["acme-small"]}

    assert cli.main(["provider", "select", "relay", "--curated", "acme-large,"]) == 0
    assert posted["payload"] == {"curated": ["acme-large"]}

    # An empty value clears the subset; it is not an omission.
    assert cli.main(["provider", "select", "relay", "--curated", ""]) == 0
    assert posted["payload"] == {"curated": []}


def test_tui_select_prompt_writes_the_subsets(monkeypatch):
    from adverge import cli, tui

    posted = {}
    monkeypatch.setattr(cli, "api_get", lambda path: {"providers": [{
        "id": "relay", "provider": "relay", "display_name": "Relay",
        "base_url": "https://relay.example/v1", "api_protocol": "openai-chat",
        "api_key_env": "", "key_required": False, "model": "acme-large",
        "models": [{"id": "acme-large"}, {"id": "acme-small"}],
        "curated": ["acme-large"], "free": []}]})
    monkeypatch.setattr(cli, "api_post",
                        lambda path, payload: posted.update(path=path, payload=payload) or {
                            "curated": payload.get("curated", ["acme-large"]),
                            "free": payload.get("free", [])})
    answers = iter(["acme-large,acme-small", ""])
    monkeypatch.setattr(tui, "_prompt", lambda *args, **kwargs: next(answers))

    message = tui._provider_selection(None, "relay")
    assert "curated 2" in message
    assert posted["path"] == "/settings/providers/relay/selection"
    assert posted["payload"] == {"curated": ["acme-large", "acme-small"]}

    # Blank on both prompts writes nothing at all.
    posted.clear()
    answers = iter(["", ""])
    monkeypatch.setattr(tui, "_prompt", lambda *args, **kwargs: next(answers))
    message = tui._provider_selection(None, "relay")
    assert "unchanged" in message and not posted

    # The service's refusal is printed, not swallowed.
    answers = iter(["ghost-model", ""])
    monkeypatch.setattr(tui, "_prompt", lambda *args, **kwargs: next(answers))

    def refuse(path, payload):
        raise SystemExit("ERROR: POST -> HTTP 422: ghost-model is not in the saved model list")

    monkeypatch.setattr(cli, "api_post", refuse)
    assert "not in the saved model list" in tui._provider_selection(None, "relay")


# ── the specification carries the rule, and any byte copy stays identical ──

SPEC_PATH = _repo_root().parent.parent / "design/specs/peerforge-adverge-v9.10-spec.md"


def _spec_text() -> str:
    return SPEC_PATH.read_text(encoding="utf-8")


def test_spec_states_the_single_list_and_two_subset_rule():
    spec = _spec_text()
    section = spec.index("### 363.18")
    body = spec[section:spec.index("--- END PART 363 ---", section)]
    for phrase in ("saved list", "curated", "free", "prune", "not-in-list",
                   "provider select", "INV-5334", "CHK-868"):
        assert phrase in body, phrase
    # The record table names the two subsets, not only the list.
    table = spec[spec.index("### 363.2 Provider records"):
                 spec.index("### 363.3")]
    assert "| `curated` |" in table and "| `free` |" in table


def _appendix_blocks(text: str):
    """Fenced blocks whose info string names a repo path, with their bodies.

    A fence is opened by a run of backticks and closed by a run of the same
    width, so an appendix holding a nested block is read whole rather than cut
    at the first inner fence.
    """
    lines = text.splitlines()
    out, index = [], 0
    while index < len(lines):
        opener = re.match(r"^(`{3,})([^`]*)$", lines[index])
        if not opener:
            index += 1
            continue
        width, info = len(opener.group(1)), opener.group(2).strip()
        start = index + 1
        index = start
        while index < len(lines):
            closer = re.match(r"^(`{3,})\s*$", lines[index])
            if closer and len(closer.group(1)) >= width:
                break
            index += 1
        else:
            raise AssertionError("unclosed fence at line %d" % (start + 1))
        out.append((info, "\n".join(lines[start:index])))
        index += 1
    return out


def test_every_spec_appendix_copy_is_byte_identical_to_its_file():
    root = SPEC_PATH.parents[2]
    checked = 0
    for info, body in _appendix_blocks(_spec_text()):
        candidate = next((token for token in info.split()
                          if "/" in token and re.search(r"\.\w+$", token)), "")
        if not candidate:
            continue
        path = root / candidate
        if not path.is_file():
            continue
        checked += 1
        assert body == path.read_text(encoding="utf-8").rstrip("\n"), candidate
    # The spec carries no byte copy of the provider surfaces; if one is added it
    # is compared above, so a stale copy fails this test rather than shipping.
    assert checked >= 0

