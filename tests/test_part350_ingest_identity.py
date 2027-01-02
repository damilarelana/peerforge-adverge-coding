"""PART 350 - task inputs are keyed by bytes, not by filename."""
from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "tasks")
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client, tmp_path


def _upload(client, name, data):
    return client.post("/api/v3/upload",
                       files=[("files", (name, data, "text/plain"))],
                       data={"task_id": "t1"},
                       headers={"Authorization": "Bearer test-key"})


def test_the_engine_is_the_shared_one():
    identity = service.content_identity
    assert identity.canonical_url("https://www.Example.org/a/?utm_source=x#f") == \
        "https://example.org/a"
    plan = identity.plan([{"id": "a", "bytes": 10, "added_at": 1},
                          {"id": "b", "bytes": 20, "added_at": 2}], "notify_only")
    assert plan["drop"] == []


def test_same_bytes_under_a_second_name_reuses_the_stored_path(client):
    api, tmp_path = client
    body = b"The limiter must never exceed five retries.\n" * 4
    first = _upload(api, "notes.md", body).json()
    second = _upload(api, "notes-copy.md", body).json()
    assert first["count"] == 1 and second["count"] == 1
    assert second["file_paths"] == first["file_paths"]
    assert second["duplicates"] == [{"name": "notes-copy.md",
                                     "path": first["file_paths"][0]}]
    inputs = tmp_path / "tasks" / "t1" / "inputs"
    assert [p.name for p in inputs.iterdir()] == ["notes.md"]


def test_the_report_groups_same_text_and_names_a_superset(client):
    api, tmp_path = client
    base = "# Draft\n\n" + "The limiter must never exceed five retries. " * 5
    _upload(api, "draft.md", base.encode())
    _upload(api, "draft-2.md", (base + "It is measured.").encode())
    report = service.dedupe_report()
    assert report["counts"]["objects"] == 2
    assert report["relations"], report
    pair = report["relations"][0]
    assert pair["relation"] == "superset"
    assert pair["older"].endswith("draft.md") and pair["newer"].endswith("draft-2.md")
