"""CLI and doctor tests (Part 14, Part 88)."""
from __future__ import annotations

import pytest

from adverge import cli, doctor


def test_version_command(capsys):
    assert cli.main(["version"]) == 0
    assert "9.10" in capsys.readouterr().out


def test_parser_exposes_every_selectable_mode():
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["run", "task", "--mode", "not_a_mode"])
    for mode in cli.MODE_CHOICES:
        args = parser.parse_args(["run", "task", "--mode", mode])
        assert args.mode == mode
    assert set(cli.MODE_CHOICES) == set(cli.SELECTABLE_MODES)
    assert not set(cli.MODE_CHOICES) & {"swarm_batch", "swarm_rsi", "swarm_system"}


def test_parser_still_accepts_a_legacy_capability_mode():
    """One compatibility window: the old id runs, and says what it now is."""
    parser = cli.build_parser()
    for mode in ("swarm_batch", "swarm_rsi", "swarm_system"):
        args = parser.parse_args(["run", "task", "--mode", mode])
        assert args.mode == mode


def test_parser_has_an_explicit_capability_entry_point():
    parser = cli.build_parser()
    args = parser.parse_args(["run", "task", "--capability", "batch"])
    assert args.capability == "batch"
    with pytest.raises(SystemExit):
        parser.parse_args(["run", "task", "--capability", "swarm_solo"])


def test_doctor_modes_pass():
    assert doctor.main(["--modes"]) == 0


def test_doctor_tools_pass(monkeypatch):
    """The tools check passes when every required tool is on PATH.

    Reading the developer's own PATH made this pass or fail by machine (a shell
    without `~/.local/bin` failed it). What is under test is the check, not the host.
    """
    paths = {tool: "/usr/bin/" + tool for tool in doctor.REQUIRED_TOOLS}
    monkeypatch.setattr(doctor.shutil, "which", lambda name: paths.get(name))
    assert doctor.main(["--tools"]) == 0


def test_doctor_tools_report_a_missing_tool(monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    assert doctor.main(["--tools"]) == 1


def _seed_offline_binding():
    from adverge.routing import provider_store

    provider_store.save_record({
        "id": "offline-test", "provider": "example",
        "display_name": "Offline Test", "base_url": "https://offline.test/v1",
        "api_protocol": "openai-chat", "api_key_env": "OFFLINE_TEST_KEY",
        "key_required": False, "models": [{"id": "offline-model"}],
        "model": "offline-model",
    })
    provider_store.save_mappings({
        harness: {"provider_id": "offline-test", "model_id": "offline-model",
                  "enabled": True}
        for harness in ("opencode", "pi", "omp", "hermes", "dsh",
                        "prime-agent", "ante")
    })


def test_doctor_config_pass():
    _seed_offline_binding()
    assert doctor.main(["--check-config"]) == 0


def test_doctor_invariants_pass():
    _seed_offline_binding()
    assert doctor.main(["--invariants"]) == 0


def test_cli_reports_missing_service(monkeypatch, capsys):
    monkeypatch.setenv("ADVERGE_API_BASE", "http://127.0.0.1:9/api/v3")
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["info"])
    assert excinfo.value.code != 0
    assert "not running" in str(excinfo.value)


def test_cli_help_mentions_serve():
    help_text = cli.build_parser().format_help()
    assert "serve" in help_text and "doctor" in help_text


def test_cli_exposes_the_observability_commands():
    help_text = cli.build_parser().format_help()
    for command in ("watch", "providers", "provider", "preflight", "storage", "cost",
                    "quality", "sources", "review-queue", "review-decide",
                    "budget"):
        assert command in help_text, command


def test_runs_text_is_a_table_with_a_dash_for_unknown():
    text = cli._runs_text({"tasks": [{
        "task_id": "t1", "mode": "swarm_convergence", "status": "interrupted",
        "started_at": "2026-11-05T10:00:00Z", "duration_ms": 65000,
        "cost_usd": 0.5,
    }, {"task_id": "t2", "status": "queued"}]})
    assert "RUN" in text and "t1" in text and "1m 5s" in text and "$0.5000" in text
    assert "—" in text


def test_status_text_names_phases_and_missing_values():
    text = cli._status_text({
        "task_id": "t1", "status": "completed", "mode": "swarm_solo",
        "cost_usd": 0.5, "tokens": {"input": 2, "output": 3},
        "verification": {"passed": 1, "total": 2},
        "progress": [{"node": "START", "status": "completed"}],
    })
    assert "completed" in text and "Tokens" in text and "1/2" in text
    assert "START" in text


def test_cost_text_includes_tokens_and_modes():
    text = cli._cost_text({
        "window": "today", "total_usd": 0.5, "runs": 2,
        "tokens": {"input": 3, "output": 4, "total": 7},
        "budget": {"usd": None},
        "modes": [{"mode": "swarm_convergence", "runs": 2, "total_tokens": 7,
                   "cost_usd": 0.5}],
    })
    assert "today" in text and "7 total" in text and "swarm_convergence" in text


def test_quality_trend_text_uses_the_rate_field():
    text = cli._quality_text("trend", {
        "summary": {"runs": 1, "checks": 2, "rate": 0.5},
        "series": [{"date": "2026-11-05", "task_id": "t1", "passed": 1,
                    "total": 2, "rate": 0.5}],
    })
    assert "50.0%" in text and "t1" in text


def test_research_weights_and_augment_are_local_tables(capsys):
    assert cli.main(["research", "weights"]) == 0
    out = capsys.readouterr().out
    assert "SOURCE" in out and "europe_pmc" in out
    assert cli.main(["research", "augment"]) == 0
    out = capsys.readouterr().out
    assert "FAILURE MODE" in out and "refutation_empty" in out


def test_research_replay_exits_nonzero_on_mismatch(monkeypatch, capsys):
    monkeypatch.setattr(cli, "api_get", lambda endpoint: {
        "task_id": "t1", "rows": 1, "ok": False, "results": []})
    assert cli.main(["research", "replay", "t1"]) == 1
    assert "MISMATCH" in capsys.readouterr().out


def test_research_status_text_names_tier_atlas_and_disabled_target():
    text = cli._research_text({
        "task_id": "t1", "observed": True, "phase": "round-2",
        "stage": "scholarly", "records": 2,
        "budget": {"spent_usd": 0.2, "envelope_usd": 0.5, "calls": 3},
        "targets": [{"name": "disabled", "enabled": False, "current": None,
                     "value": None, "met": None}],
        "magero": {"phase": "observe", "sessions_since_rotate": 1,
                   "degraded": False},
        "blind_spots": {"count": 0},
        "observatory": {"patterns": 4},
        "eval": {"status": "disabled"},
    })
    assert "Tier      scholarly" in text
    assert "Atlas     0 regions" in text
    assert "Patterns  4" in text
    assert "Calls     3" in text
    assert "Target    disabled" in text
    assert "$0.2000 / $0.5000" in text


def test_research_eval_text_renders_per_slice_and_incomplete():
    text = cli._research_eval_text({
        "status": "complete", "enabled": True, "rows": 12,
        "ci_method": "binomial_standard_error",
        "report": {"per_slice": {"bench": {"n": 12, "hits": 7, "recall": 0.583,
                                           "recall_with_ci": "0.583 ± 0.142",
                                           "point_only": False}},
                   "usable_rows": 12, "incomplete": False},
    })
    assert "SLICE" in text and "bench" in text and "0.583" in text
    assert "Usable    12" in text
    assert "CI method binomial_standard_error" in text
    incomplete = cli._research_eval_text({
        "status": "incomplete", "enabled": True, "rows": 2,
        "report": {"per_slice": {}, "usable_rows": 0, "incomplete": True},
    })
    assert "incomplete" in incomplete

def test_providers_text_shows_records_and_routes_without_a_key():
    text = cli._providers_text({
        "providers": [{"id": "openrouter-inkling", "display_name": "OpenRouter Inkling",
                       "api_protocol": "openai-chat", "key_state": "present",
                       "model_count": 1}],
        "statuses": {"opencode": {"provider_id": "openrouter-inkling",
                                   "key_state": "present", "schedulable": True,
                                   "source": "workflow"}},
        "routable": 1, "total": 1, "agent_mode": "http",
    })
    assert "PROVIDER RECORDS" in text and "openrouter-inkling" in text
    assert "HARNESS ROUTES" in text and "opencode" in text
    assert "present" in text
