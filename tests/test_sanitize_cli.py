"""Sanitation check — the read-only whole-corpus duplicate scan.

Part 350's report is exposed two ways: a read-only route
(``GET /api/v3/system/sanitize``) and the ``adverge sanitize`` subcommand.
These tests create a real corpus in a temporary ``TASKS_DIR`` (two byte-equal
inputs in one task) and assert the scan, the contract JSON shape, the refusal
of ``--apply``, and the empty-corpus answer.

There is no apply in this repository: a task input has no trash, and deleting
a task is its retention. ``--apply`` must refuse and delete nothing.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from adverge import cli  # noqa: E402
from adverge.ingest import identity as content_identity  # noqa: E402
from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}
#: 21 bytes, and under 40 normalised characters, so it carries no text_key and
#: the scan can only find one (exact) group.
BODY = b"two identical inputs\n"


@pytest.fixture()
def service_client(monkeypatch, tmp_path):
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as client:
        yield client, tasks


@pytest.fixture()
def boundary(monkeypatch, service_client):
    """Route ``adverge.cli.api_get`` at the real app, and record the calls."""
    client, _tasks = service_client
    calls = []

    def fake_get(endpoint):
        calls.append(endpoint)
        response = client.get("/api/v3" + endpoint, headers=KEY)
        assert response.status_code == 200, response.text
        return response.json()

    monkeypatch.setattr(cli, "api_get", fake_get)
    return calls


def _input(tasks: Path, task_id: str, name: str, data: bytes,
           added_at: float = 0.0) -> Path:
    """Write one saved task input and its ingestion index row."""
    folder = tasks / task_id / "inputs"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    row = {
        "kind": "file",
        "sha256": hashlib.sha256(data).hexdigest(),
        "path": str(path),
        "bytes": len(data),
        "added_at": added_at,
        "text_key": content_identity.text_key(data.decode("utf-8")),
    }
    index = tasks / task_id / ".ingestion" / "objects.jsonl"
    index.parent.mkdir(parents=True, exist_ok=True)
    with index.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
    return path


def _tree(tasks: Path):
    return sorted(str(path.relative_to(tasks)) for path in tasks.rglob("*")
                  if path.is_file())


def _two_identical_inputs(tasks: Path):
    newer = _input(tasks, "t1", "new.md", BODY, added_at=20.0)
    older = _input(tasks, "t1", "old.md", BODY, added_at=10.0)
    return newer, older


# ------------------------------------------------------------------- route

def test_route_groups_exact_bytes_and_reports_reclaimable(service_client):
    client, tasks = service_client
    newer, older = _two_identical_inputs(tasks)
    payload = client.get("/api/v3/system/sanitize",
                         params={"policy": "keep_newest"}, headers=KEY).json()
    assert payload["ok"] is True
    assert payload["policy"] == "keep_newest"
    assert payload["applied"] is None
    assert payload["counts"] == {"items": 2, "groups": 1, "relations": 0,
                                 "dropped": 1}
    assert payload["reclaimable"] == len(BODY)
    group = payload["groups"][0]
    assert group["task"] == "t1" and group["group"] == "exact"
    assert group["keep"] == [str(newer)]
    assert [row["id"] for row in group["drop"]] == [str(older)]
    assert [row["bytes"] for row in group["drop"]] == [len(BODY)]


def test_route_rejects_an_unknown_policy_and_an_unauthenticated_read(service_client):
    client, _tasks = service_client
    bad = client.get("/api/v3/system/sanitize", params={"policy": "nope"},
                     headers=KEY)
    assert bad.status_code == 400
    assert "unknown retention policy" in bad.text
    anonymous = client.get("/api/v3/system/sanitize")
    assert anonymous.status_code == 401


def test_notify_policy_flags_the_copy_without_dropping_it(service_client):
    client, tasks = service_client
    _two_identical_inputs(tasks)
    payload = client.get("/api/v3/system/sanitize",
                         params={"policy": "notify_only"}, headers=KEY).json()
    assert payload["counts"]["dropped"] == 0
    group = payload["groups"][0]
    assert group["drop"] == [] and len(group["notify"]) == 1
    # It still reports the bytes removing the copy would reclaim.
    assert payload["reclaimable"] == len(BODY)


# --------------------------------------------------------------- CLI + JSON

def test_cli_json_is_exactly_the_contract_shape(service_client, boundary, capsys):
    client, tasks = service_client
    _two_identical_inputs(tasks)
    assert cli.main(["sanitize", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert set(payload) == {"ok", "policy", "counts", "reclaimable",
                            "groups", "applied"}
    assert set(payload["counts"]) == {"items", "groups", "relations", "dropped"}
    assert payload["ok"] is True and payload["policy"] == "keep_newest"
    assert payload["counts"] == {"items": 2, "groups": 1, "relations": 0,
                                 "dropped": 1}
    assert payload["reclaimable"] == len(BODY)
    assert payload["applied"] is None
    assert boundary == ["/system/sanitize?policy=keep_newest"]


def test_cli_text_names_the_group_and_says_nothing_was_deleted(
        service_client, boundary, capsys):
    _client, tasks = service_client
    newer, older = _two_identical_inputs(tasks)
    assert cli.main(["sanitize"]) == 0
    out = capsys.readouterr().out
    assert "SANITATION CHECK" in out and "keep_newest" in out
    assert "GROUP 1" in out and "exact" in out
    assert str(newer) in out and str(older) in out
    assert "reclaimable" in out.lower()
    assert "nothing was deleted" in out.lower()


def test_apply_is_refused_before_any_scan_and_deletes_nothing(
        service_client, boundary, capsys):
    _client, tasks = service_client
    _two_identical_inputs(tasks)
    before = _tree(tasks)
    assert cli.main(["sanitize", "--apply"]) == 2
    out = capsys.readouterr().out
    assert "Refused" in out
    assert "no trash" in out
    assert "nothing was deleted" in out.lower()
    # Refused before the service was asked, and the corpus is byte-identical.
    assert boundary == []
    assert _tree(tasks) == before


def test_apply_refusal_wins_even_with_json(service_client, boundary, capsys):
    _client, tasks = service_client
    _two_identical_inputs(tasks)
    assert cli.main(["sanitize", "--json", "--apply"]) == 2
    assert capsys.readouterr().out.lstrip().startswith("Refused")
    assert boundary == []


# -------------------------------------------------------------- empty corpus

def test_empty_corpus_is_clean(service_client, boundary, capsys):
    client, tasks = service_client
    assert _tree(tasks) == []
    assert cli.main(["sanitize"]) == 0
    out = capsys.readouterr().out
    assert "The corpus is empty" in out
    assert "nothing was deleted" in out.lower()

    payload = client.get("/api/v3/system/sanitize", headers=KEY).json()
    assert payload["counts"] == {"items": 0, "groups": 0, "relations": 0,
                                 "dropped": 0}
    assert payload["reclaimable"] == 0
    assert payload["groups"] == []
    assert payload["applied"] is None


def test_route_counts_a_superset_relation(service_client):
    """A version that contains the older text is a relation, not a group."""
    client, tasks = service_client
    base = ("The limiter must never exceed five retries. " * 5).encode()
    _input(tasks, "t2", "draft.md", base, added_at=1.0)
    _input(tasks, "t2", "draft-2.md", base + b"It is measured on every run. ",
           added_at=2.0)
    payload = client.get("/api/v3/system/sanitize", headers=KEY).json()
    assert payload["counts"] == {"items": 2, "groups": 0, "relations": 1,
                                 "dropped": 0}
    assert payload["reclaimable"] == 0
