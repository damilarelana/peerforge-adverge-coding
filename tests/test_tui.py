"""Part 362 §362.15.3 — the read-only terminal console.

The TUI is a rendering of `/observability`; these tests use a fixed projection
so they fail if the three panes, the band, or the status words disappear.
"""
from __future__ import annotations

import time

from adverge import tui

FIXTURE = {
    "observability": {
        "measured_at": time.time(),
        "window_minutes": 1440,
        "bucket_minutes": 60,
        "totals": {"runs": 2, "running": 0, "failed": 0, "interrupted": 1,
                   "events": 2, "artefacts": 1, "artefact_bytes": 602,
                   "phases": 4},
        "flow": [
            {"key": "INGESTION", "label": "Ingest", "total": 1,
             "completed": 1, "tone": "ok"},
            {"key": "FINAL", "label": "Publish", "total": 1,
             "completed": 1, "tone": "ok"},
        ],
        "buckets": [{"total": 0}, {"total": 2, "warn": 1, "ok": 1}],
        "jobs": [{"task_id": "t-0001", "mode": "swarm_convergence", "status": "interrupted",
                  "phases": 2, "completed": 2, "duration_ms": 24000,
                  "cost_usd": 0.0001}],
        "events": [{"at": "2026-11-06T23:47:06Z", "severity": "warn",
                    "kind": "run_finished", "message": "status=interrupted",
                    "ref": "t-0001"}],
        "checks": [{"mark": "[warn]", "label": "Interrupted runs",
                    "meta": "1 recorded"}],
        "artefacts": [{"path": "final/stage_output.md", "kind": "final",
                       "bytes": 602, "added_at": "2026-11-06T23:47:06Z"}],
    },
    "health": {"status": "healthy"},
    "queue": {"depth": 0, "max_depth": 100},
    "agents": {"agents": [{"id": "opencode"}]},
    "providers": {"providers": [{
        "id": "qa-gateway", "display_name": "QA Gateway",
        "base_url": "http://127.0.0.1:8800/v1", "api_protocol": "openai-chat",
        "key_state": "present", "model_count": 3,
    }]},
    "routes": {"statuses": {"opencode": {
        "provider_id": "qa-gateway", "key_state": "present",
        "schedulable": True, "source": "workflow"}}},
    "error": None,
}


def test_frame_has_the_native_prompt_shell_and_the_projection():
    lines = tui.render_frame(FIXTURE, width=120, height=30)
    text = "\n".join(lines)
    assert "─ prompt" in text and "› " in text
    assert "SURFACES" not in text and "INSPECTOR" not in text
    assert "OBSERVABILITY" in text
    assert "RUNS 2" in text and "FAILED 0" in text and "INTERRUPTED 1" in text
    assert "DATA FLOW" in text and "Ingest 1/1" in text
    assert "EVENT TIMELINE" in text
    assert "RUN JOBS" in text and "EVENT LEDGER" in text
    assert "HEALTH CHECKS" in "\n".join(tui._surface_focus(
        FIXTURE, 100, 60, 0, 0, 0, {})[1])
    assert "\x1b" not in text


def test_frame_is_width_bounded_and_uses_words_for_status():
    lines = tui.render_frame(FIXTURE, width=120, height=30)
    assert max(len(line) for line in lines) <= 120
    text = "\n".join(lines)
    assert "interrupted" in text
    assert "─ prompt" in text
    assert "[warn]" in "\n".join(tui._surface_focus(
        FIXTURE, 100, 60, 0, 0, 0, {})[1])


def test_failed_and_interrupted_are_separate_words():
    lines = tui.render_frame(FIXTURE, width=120, height=30)
    band = next(line for line in lines if "RUNS 2" in line)
    assert "FAILED 0" in band
    assert "INTERRUPTED 1" in band


def test_once_renders_to_stdout(monkeypatch, capsys):
    monkeypatch.setattr(tui, "_fetch", lambda: FIXTURE)
    assert tui.main(["--once", "--width", "120", "--height", "30"]) == 0
    out = capsys.readouterr().out
    assert "OBSERVABILITY" in out
    assert "─ prompt" in out and "› " in out
    assert "INSPECTOR" not in out
    assert "RUN JOBS" in out


def test_clock_is_time_only():
    assert tui._clock("2026-11-06T23:47:06Z") == "23:47:06"
    assert tui._clock(None) == "—"


def test_provider_frame_is_writable_and_names_its_keys():
    lines = tui.render_frame(FIXTURE, width=120, height=30, view=1)
    text = "\n".join(lines)
    assert "PROVIDERS" in text and "qa-gateway" in text
    assert "HARNESS ROUTES" in text and "opencode" in text
    assert "a add" in text and "k key" in text and "d delete" in text
    assert "─ prompt" in text
    assert max(len(line) for line in lines) <= 120
    drawer = "\n".join(tui.render_frame(
        FIXTURE, width=120, height=50, view=1, ui={"drawer": True}))
    assert "write-only" in drawer


def test_once_can_render_the_provider_frame(monkeypatch, capsys):
    monkeypatch.setattr(tui, "_fetch", lambda: FIXTURE)
    assert tui.main(["--once", "--view", "providers",
                     "--width", "120", "--height", "30"]) == 0
    out = capsys.readouterr().out
    assert "PROVIDERS" in out and "qa-gateway" in out


# ------------------------------------------------- sanitation view (read-only)
SANITATION = {
    "ok": True,
    "policy": "keep_newest",
    "counts": {"items": 2, "groups": 1, "relations": 0, "dropped": 1},
    "reclaimable": 21,
    "groups": [{
        "task": "t1",
        "group": "exact",
        "keep": ["/in/new.md"],
        "drop": [{"id": "/in/old.md", "bytes": 21}],
        "notify": [],
        "reclaimable": 21,
        "automatic": True,
    }],
    "applied": None,
}


def _sanitize_data():
    data = dict(FIXTURE)
    data["sanitize"] = SANITATION
    return data


def test_sanitation_frame_shows_counts_reclaimable_and_group_ids():
    lines = tui.render_frame(_sanitize_data(), width=120, height=30, view=2)
    text = "\n".join(lines)
    assert "SANITATION CHECK" in text and "keep_newest" in text
    assert "ITEMS 2" in text and "GROUPS 1" in text and "RELATIONS 0" in text
    assert "DROPPED 1" in text and "RECLAIMABLE 21 B" in text
    assert "exact" in text and "/in/new.md" in text and "/in/old.md" in text
    assert max(len(line) for line in lines) <= 120


def test_sanitation_frame_is_read_only_and_says_nothing_was_deleted():
    lines = tui.render_frame(_sanitize_data(), width=120, height=30, view=2)
    text = "\n".join(lines)
    # The boundary pane states the read-only contract; no write control appears.
    assert "SANITATION CHECK" in text and "─ prompt" in text
    assert "nothing was deleted" in text
    assert "a add" not in text and "d delete" not in text
    assert max(len(line) for line in lines) <= 120
    drawer = "\n".join(tui.render_frame(
        _sanitize_data(), width=120, height=30, view=2,
        ui={"drawer": True}))
    assert "Writes nothing." in drawer


def test_sanitation_frame_says_the_corpus_is_empty():
    data = _sanitize_data()
    data["sanitize"] = {
        "ok": True, "policy": "keep_newest",
        "counts": {"items": 0, "groups": 0, "relations": 0, "dropped": 0},
        "reclaimable": 0, "groups": [], "applied": None,
    }
    text = "\n".join(tui.render_frame(data, width=120, height=30, view=2))
    assert "The corpus is empty" in text
    assert "nothing was deleted" in text


def test_sanitation_fetch_reads_the_read_only_route(monkeypatch):
    calls = []
    monkeypatch.setattr(tui.cli, "api_get", lambda path: calls.append(path) or SANITATION)
    assert tui._fetch_sanitize() == SANITATION
    assert calls == ["/system/sanitize?policy=keep_newest"]


def test_sanitation_fetch_reports_a_missing_service(monkeypatch):
    def refuse(path):
        raise SystemExit("ERROR: PeerForge service not running")
    monkeypatch.setattr(tui.cli, "api_get", refuse)
    report = tui._fetch_sanitize()
    assert report["policy"] == "keep_newest"
    assert "not running" in report["error"]


def test_once_can_render_the_sanitation_frame(monkeypatch, capsys):
    monkeypatch.setattr(tui, "_fetch", lambda: FIXTURE)
    monkeypatch.setattr(tui, "_fetch_sanitize", lambda: SANITATION)
    assert tui.main(["--once", "--view", "sanitize",
                     "--width", "120", "--height", "30"]) == 0
    out = capsys.readouterr().out
    assert "SANITATION CHECK" in out
    assert "RECLAIMABLE 21 B" in out
    assert "nothing was deleted" in out


def test_once_without_a_service_still_renders_the_sanitation_boundary(monkeypatch, capsys):
    def refuse():
        raise SystemExit("ERROR: PeerForge service not running")

    monkeypatch.setattr(tui, "_fetch", refuse)
    monkeypatch.setattr(tui, "_fetch_sanitize",
                        lambda: {"error": "service not running",
                                 "policy": "keep_newest"})
    assert tui.main(["--once", "--view", "sanitize",
                     "--width", "120", "--height", "30"]) == 0
    out = capsys.readouterr().out
    assert "SANITATION CHECK" in out
    assert "unavailable" in out
