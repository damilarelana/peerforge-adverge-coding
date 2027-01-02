"""Part 368 — provider failover: classification, patience, substitution, refusal.

Every test here is offline: the HTTP call is replaced by a scripted sequence, and
the provider records live in a temporary root. What is asserted is the contract a
free-tier pool needs — a 429 is retried, a dead key moves on, a bad payload moves
nowhere, a dead provider's circuit costs no request, and the substitution is a
record rather than a log line.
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
import random
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.phases import agent_spawner  # noqa: E402
from adverge.routing import failover as fo  # noqa: E402
from adverge.routing import provider_store as ps  # noqa: E402
from adverge.routing.health import HealthBoard  # noqa: E402


# ---------------------------------------------------------------- fixtures

@pytest.fixture(autouse=True)
def fresh_health(monkeypatch):
    """Each test gets its own board: the module one is per-process by design."""
    board = HealthBoard()
    monkeypatch.setattr(agent_spawner, "_HEALTH", board)
    return board


@pytest.fixture(autouse=True)
def live_mode(monkeypatch):
    """Every test here exercises the live branch unless it says otherwise."""
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Record the waits instead of taking them."""
    waits: list[float] = []
    monkeypatch.setattr(agent_spawner, "delay_for",
                        lambda policy, attempt, failure, **kw: waits.append(
                            fo.delay_for(policy, attempt, failure, rand=random.Random(0))) or 0.0)
    return waits


def make_agent(**over):
    agent = {"id": "opencode", "_route_id": "deepseek",
             "api_protocol": "openai-chat",
             "api_base": "https://api.deepseek.com/v1",
             "api_backend": "deepseek-v4-flash", "api_key_env": "DEEPSEEK_API_KEY",
             "retry_behavior": "basic-backoff"}
    agent.update(over)
    return agent


def scripted(monkeypatch, outcomes):
    """Replace the live call with a sequence of results/errors.

    An item is either ``("ok", text)`` or an exception to raise. A call past the
    end of the script fails the test rather than silently succeeding.
    """
    calls = []

    def fake(agent, prompt, *, timeout):
        calls.append(agent.get("_route_id") or agent.get("id"))
        if not outcomes:
            raise AssertionError("the loop made more calls than the script allows")
        item = outcomes.pop(0)
        if isinstance(item, Exception):
            raise item
        return item[1], 7, 11

    monkeypatch.setattr(agent_spawner, "_http_completion", fake)
    return calls


def http_error(status, detail="", retry_after=None):
    failure = fo.Failure(fo.KIND_HTTP, detail or "HTTP %s" % status, status=status,
                         retry_after_s=retry_after or 0.0)
    return agent_spawner.HarnessCallError(failure)


def fake_candidates(monkeypatch, rows):
    """Failover candidates without touching the real record store."""
    def fake(agent, *, root=None, health=None, exclude=()):
        return [(pid, dict(agent, _route_id=pid, api_backend=model,
                           api_base="https://%s.example/v1" % pid))
                for pid, model in rows]
    monkeypatch.setattr(agent_spawner, "candidate_agents", fake)


def spawn(agent, tmp_path, **kw):
    ws = tmp_path / "ws"
    return agent_spawner.spawn_agent(agent, "GENERATE", "do the thing",
                                     workspace=ws, task_id="t-1", **kw)


# ------------------------------------------------------- failure taxonomy

@pytest.mark.parametrize("failure,transient,provider_fault", [
    (fo.Failure(fo.KIND_HTTP, status=429), True, False),
    (fo.Failure(fo.KIND_HTTP, status=500), True, False),
    (fo.Failure(fo.KIND_HTTP, status=503), True, False),
    (fo.Failure(fo.KIND_NETWORK, "connection reset"), True, False),
    (fo.Failure(fo.KIND_TIMEOUT, "timed out"), True, False),
    (fo.Failure(fo.KIND_HTTP, status=401), False, True),
    (fo.Failure(fo.KIND_HTTP, status=402), False, True),
    (fo.Failure(fo.KIND_HTTP, status=403), False, True),
    (fo.Failure(fo.KIND_HTTP, status=400), False, False),
    (fo.Failure(fo.KIND_HTTP, status=404), False, False),
    (fo.Failure(fo.KIND_PROTOCOL, "not json"), False, False),
])
def test_each_failure_is_classified_by_where_it_happened(failure, transient,
                                                        provider_fault):
    assert failure.transient is transient
    assert failure.provider_fault is provider_fault
    assert failure.retryable is (transient or provider_fault)


def test_a_429_states_its_own_wait_and_the_policy_caps_it():
    policy = fo.policy_for("basic-backoff")
    assert fo.delay_for(policy, 5, fo.Failure(fo.KIND_HTTP, status=429,
                                              retry_after_s=7.0)) == 7.0
    assert fo.delay_for(policy, 5, fo.Failure(fo.KIND_HTTP, status=429,
                                              retry_after_s=10_000.0)
                        ) == policy.max_delay_s


def test_backoff_is_jittered_below_the_exponential_ceiling():
    policy = fo.policy_for("pattern-healing")
    failure = fo.Failure(fo.KIND_HTTP, status=500)
    ceiling = min(policy.max_delay_s, policy.base_delay_s * policy.factor ** 3)
    samples = {fo.delay_for(policy, 3, failure, rand=random.Random(seed))
               for seed in range(24)}
    assert all(0.0 <= value <= ceiling for value in samples)
    assert len(samples) > 1, "full jitter must spread the herd"


@pytest.mark.parametrize("label,attempts", [
    ("basic-retry", 2), ("basic-backoff", 3), ("pattern-healing", 3),
    ("recovery-context-rollback", 3), ("BASIC-BACKOFF", 3),
])
def test_each_declared_patience_is_honoured(label, attempts):
    assert fo.policy_for(label).attempts == attempts


def test_an_unknown_label_keeps_the_default_shape_instead_of_disabling_retry():
    policy = fo.policy_for("pattern-healng")  # a typo in an operator file
    assert policy.label == "basic-backoff"
    assert policy.attempts > 1


# ------------------------------------------------------------ retry loop

def test_a_transient_failure_is_retried_on_the_same_provider(tmp_path, monkeypatch,
                                                             no_sleep):
    calls = scripted(monkeypatch, [http_error(429), http_error(503), ("ok", "hello")])
    result = spawn(make_agent(), tmp_path)
    assert result.ok and result.text == "hello"
    assert calls == ["deepseek"] * 3
    assert result.attempts == 3 and result.provider_id == "deepseek"
    assert len(no_sleep) == 2, "two waits between three attempts"


def test_a_dead_key_moves_to_the_next_provider_without_retrying_the_first(
        tmp_path, monkeypatch, no_sleep):
    fake_candidates(monkeypatch, [("openrouter", "free-model")])
    calls = scripted(monkeypatch, [http_error(401), ("ok", "answered elsewhere")])
    result = spawn(make_agent(), tmp_path)
    assert result.ok
    assert calls == ["deepseek", "openrouter"]
    assert result.provider_id == "openrouter"
    assert result.meta["route"]["substituted"] is True
    assert no_sleep == [], "an auth failure is not waited on"


def test_a_bad_payload_moves_nowhere(tmp_path, monkeypatch, no_sleep):
    def forbidden(*args, **kwargs):
        raise AssertionError("a 400 must not consult the fallback list")

    monkeypatch.setattr(agent_spawner, "candidate_agents", forbidden)
    calls = scripted(monkeypatch, [http_error(400, "max_tokens too large")])
    result = spawn(make_agent(), tmp_path)
    assert not result.ok
    assert calls == ["deepseek"]
    assert "HTTP 400" in result.error


def test_every_provider_failing_reports_what_was_tried(tmp_path, monkeypatch,
                                                       no_sleep):
    fake_candidates(monkeypatch, [("openrouter", "free-model")])
    scripted(monkeypatch, [http_error(500)] * 3 + [http_error(503)] * 3)
    result = spawn(make_agent(), tmp_path)
    assert not result.ok
    assert result.attempts == 6
    assert "after 6 attempt" in result.error
    assert result.meta["route"]["answered_by"] == ""


def test_a_route_that_cannot_dispatch_fails_before_any_request(tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("a refused route must not send a request")

    result = agent_spawner.spawn_agent(
        make_agent(_route_error="provider deepseek does not exist"), "GENERATE",
        "x", workspace=tmp_path / "ws", task_id="t-1")
    assert not result.ok
    assert "route cannot dispatch" in result.error
    assert result.attempts == 0


def test_an_open_circuit_costs_no_request_and_the_fallback_answers(
        tmp_path, monkeypatch, fresh_health):
    for _ in range(3):
        fresh_health.record("deepseek", False)
    fake_candidates(monkeypatch, [("openrouter", "free-model")])
    calls = scripted(monkeypatch, [("ok", "from the fallback")])
    result = spawn(make_agent(), tmp_path)
    assert result.ok
    assert calls == ["openrouter"], "the open provider was never called"
    assert result.provider_id == "openrouter"


def test_offline_mode_is_untouched(tmp_path, monkeypatch):
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "offline")
    result = spawn(make_agent(), tmp_path, prepared_text="a prepared draft")
    assert result.ok and result.text == "a prepared draft"
    assert result.backend == "offline" and result.attempts == 0
    assert result.provider_id == ""


# ------------------------------------------------------------- telemetry

def test_the_substitution_is_an_event_in_the_task_the_run_owns(tmp_path, monkeypatch):
    fake_candidates(monkeypatch, [("openrouter", "free-model")])
    scripted(monkeypatch, [http_error(402), ("ok", "paid by someone else")])
    task_dir = tmp_path / "task"
    task_dir.mkdir()
    spawn(make_agent(), tmp_path, task_dir=task_dir)
    events = [json.loads(line) for line in
              (task_dir / "events.jsonl").read_text().splitlines()]
    kinds = [event["type"] for event in events]
    assert "route.substituted" in kinds
    payload = next(e for e in events if e["type"] == "route.substituted")
    assert payload["answered_by"] == "openrouter"
    assert payload["providers"][0]["status"] == 402


def test_telemetry_never_creates_the_directory_it_reports_into(tmp_path, monkeypatch):
    fake_candidates(monkeypatch, [("openrouter", "free-model")])
    scripted(monkeypatch, [http_error(402), ("ok", "fine")])
    missing = tmp_path / "not-a-task"
    result = spawn(make_agent(), tmp_path, task_dir=missing)
    assert result.ok
    assert not missing.exists(), "a hook must not manufacture a task directory"


# ------------------------------------------------- candidate selection

def test_candidates_follow_record_order_and_skip_absent_keys(tmp_path):
    root = tmp_path / "state"
    ps.save_record({"id": "alpha", "label": "Alpha",
                    "base_url": "https://alpha.example/v1",
                    "api_protocol": "openai-chat", "models": ["alpha-1"],
                    "model": "alpha-1", "api_key_env": "ALPHA_KEY"}, root=root)
    ps.set_credential("alpha", "sk-test", env="ALPHA_KEY", root=root)
    ps.save_record({"id": "beta", "label": "Beta",
                    "base_url": "https://beta.example/v1",
                    "api_protocol": "openai-chat", "models": ["beta-1"],
                    "model": "beta-1", "api_key_env": "BETA_KEY"}, root=root)
    ps.save_record({"id": "gamma", "label": "Gamma",
                    "base_url": "https://gamma.example/v1",
                    "api_protocol": "openai-chat", "models": ["gamma-1"],
                    "model": "gamma-1", "api_key_env": "GAMMA_KEY"}, root=root)
    ps.set_credential("gamma", "sk-test", env="GAMMA_KEY", root=root)
    rows = fo.candidate_agents(make_agent(), root=root)
    assert [pid for pid, _ in rows] == ["alpha", "gamma"], "beta has no key"
    assert rows[1][1]["api_backend"] == "gamma-1"
    assert rows[1][1]["_credential_id"] == "gamma"


def test_a_candidate_with_an_open_circuit_is_not_offered(tmp_path, fresh_health):
    root = tmp_path / "state"
    ps.save_record({"id": "alpha", "label": "Alpha",
                    "base_url": "https://alpha.example/v1",
                    "api_protocol": "openai-chat", "models": ["alpha-1"],
                    "model": "alpha-1"}, root=root)
    for _ in range(3):
        fresh_health.record("alpha", False)
    assert fo.candidate_agents(make_agent(), root=root, health=fresh_health) == []


# ------------------------------------------------- the timeline those events reach

@pytest.mark.parametrize("kind,tone", [
    ("route.substituted", "warn"),
    ("route.exhausted", "fail"),
])
def test_the_event_stream_tones_a_route_event_without_a_new_renderer(kind, tone):
    """The console derives tone from the type; a new type must land in that list."""
    pytest.importorskip("fastapi")
    sys.path.insert(0, str(ROOT / "gui" / "backend"))
    import main as router  # noqa: WPS433
    assert router._event_severity(kind) == tone


# ------------------------------------------------------------ route receipt

def test_a_served_turn_records_which_provider_answered(monkeypatch, tmp_path):
    """The receipt names the provider, so a run can be read back after the fact."""
    scripted(monkeypatch, [("ok", "draft")])
    task = tmp_path / "task"
    task.mkdir()
    spawn(make_agent(), tmp_path, task_dir=task)

    row = json.loads((task / "route.jsonl").read_text().splitlines()[0])
    assert row["agent"] == "opencode"
    assert row["answered_by"] == "deepseek"
    assert row["ok"] is True and row["attempts"] == 1
    assert row["substituted"] is False
    assert row["providers"][0]["provider"] == "deepseek"


def test_a_substitution_names_both_providers(monkeypatch, tmp_path):
    fake_candidates(monkeypatch, [("backup", "model-b")])
    scripted(monkeypatch, [http_error(401), ("ok", "draft")])
    task = tmp_path / "task"
    task.mkdir()
    spawn(make_agent(), tmp_path, task_dir=task)

    row = json.loads((task / "route.jsonl").read_text().splitlines()[0])
    assert row["answered_by"] == "backup"
    assert row["substituted"] is True
    assert [p["provider"] for p in row["providers"]] == ["deepseek", "backup"]


def test_an_exhausted_turn_records_no_answered_by(monkeypatch, tmp_path):
    scripted(monkeypatch, [http_error(400)])
    task = tmp_path / "task"
    task.mkdir()
    # A failed turn is a result, not an exception: the round continues without it.
    result = spawn(make_agent(), tmp_path, task_dir=task)
    assert result.ok is False

    row = json.loads((task / "route.jsonl").read_text().splitlines()[0])
    assert row["answered_by"] == "" and row["ok"] is False
    assert row["attempts"] == 1


def test_a_turn_with_no_task_directory_creates_no_receipt(monkeypatch, tmp_path):
    scripted(monkeypatch, [("ok", "draft")])
    spawn(make_agent(), tmp_path)
    assert not list(tmp_path.rglob("route.jsonl"))
