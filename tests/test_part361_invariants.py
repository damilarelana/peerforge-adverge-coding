"""Part 361 invariant conformance — one test per invariant (T-RS-01..T-RS-80).

Every test here is named after the invariant it proves. The mapping is
one-to-one, so `check_inv.py` can credit INV-5207..INV-5286 without a range
fiction: if a test disappears, the invariant is visibly untested.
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



import hashlib
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from adverge.eval import wavefunction_bench
from adverge.microarch import budget_meter, target_metrics
from adverge.retrieval import (augment, cascade, compounding, connectors,
                               eval_rigor, microarch_probe, source_registry,
                               verify_claim)
from adverge.retrieval import status as research_status

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
NEW_MODULES = (
    sorted((ROOT / "adverge" / "retrieval").glob("*.py"))
    + sorted((ROOT / "adverge" / "eval").glob("*.py"))
    + sorted((ROOT / "adverge" / "microarch").glob("*.py"))
    + [ROOT / "adverge" / "subsystems" / "harness_delta_attribution.py"]
)


def _record(rid="src-1", verdict="ok", text="x" * 200, **kwargs):
    base = dict(id=rid, title=rid, url="https://example.org/" + rid,
                retrieved_by="pubmed", retrieved_at=1.0, verdict=verdict,
                text=text)
    base.update(kwargs)
    return source_registry.SourceRecord(**base)


# ---------------------------------------------------------------- verification
def test_inv_5207_grounded_requires_resolved_citation():
    registry = source_registry.SourceRegistry()
    missing = verify_claim.propose("q", registry, "p", "claim", "absent")
    assert missing.verdict == "refuted"
    assert missing.unverified_reason
    registry.add(_record())
    bound = verify_claim.propose("q", registry, "p", "claim", "src-1")
    assert bound.claim.support == "entailed"


def test_inv_5208_no_placeholder_markers_in_new_modules():
    marker = ("TO" + "DO", "T" + "BD", "FIX" + "ME")
    for path in NEW_MODULES:
        text = path.read_text(encoding="utf-8")
        for token in marker:
            assert token not in text, "%s contains %s" % (path.name, token)


def test_inv_5209_existing_source_contract_is_unchanged():
    from adverge.knowledge.source_fetch import FetchDisabled, fetch, validate_url
    assert validate_url("https://example.org/a")["host"] == "example.org"
    with pytest.raises(FetchDisabled):
        fetch("https://example.org/a")


def test_inv_5210_research_ui_names_the_active_tier(tmp_path):
    surface = (ROOT / "gui" / "frontend" / "surfaces" / "surface-quality.js"
               ).read_text(encoding="utf-8")
    assert '"Source tier"' in surface
    assert "tier: unresolved" in surface
    # The page chip must distinguish four honest states, not always say Measured.
    for label in ('"Measured"', '"No session"', '"Reading"', '"Unavailable"'):
        assert label in surface
    absent = research_status.build_status(None, tmp_path)
    assert absent["stage"] == "none"


def test_inv_5211_credentials_are_arguments_not_persisted_state():
    text = (ROOT / "adverge" / "retrieval" / "connectors.py").read_text(
        encoding="utf-8")
    assert "api_key: str" in text
    for forbidden in ("write_text", "open(", "print(", "logging."):
        assert forbidden not in text


def test_inv_5212_each_connector_has_its_own_bucket():
    first = connectors.EuropePMCConnector()
    second = connectors.OpenAlexConnector()
    assert first.search is not second.search
    first.bucket.take(now=0.0)
    assert first.bucket.take(now=0.0) is False
    assert second.bucket.take(now=0.0) is True


def test_inv_5213_cascade_is_the_only_retrieval_entry_point():
    assert cascade.STAGES[0] == "memory"
    assert hasattr(cascade.ResearchCascade, "retrieve")
    # No connector can reach the network without the cascade injecting it.
    with pytest.raises(connectors.ConnectorError):
        connectors.PubMedConnector().search("x")


def test_inv_5214_every_diagram_has_a_non_empty_twin():
    diagrams = ROOT / "assets" / "diagrams"
    names = ("research_cascade", "research_verify", "research_eval_rigor",
             "research_microarch", "research_compounding",
             "research_lifecycle", "research_round3")
    for name in names:
        source = diagrams / (name + ".mmd")
        twin = diagrams / (name + ".txt")
        assert source.is_file() and source.stat().st_size > 0, name
        assert twin.is_file() and twin.stat().st_size > 0, name


def test_inv_5215_falsifier_cannot_see_the_judge_verdict():
    registry = source_registry.SourceRegistry()
    registry.add(_record())
    bound = verify_claim.propose("q", registry, "p", "claim", "src-1")
    verify_claim.falsify(bound, ["counter"], "falsifier")
    assert bound.verdict == "pending"
    assert bound.judge_agent == ""


def test_inv_5216_judge_must_differ_from_proposer():
    registry = source_registry.SourceRegistry()
    registry.add(_record())
    bound = verify_claim.propose("q", registry, "same", "claim", "src-1")
    with pytest.raises(ValueError):
        verify_claim.judge(bound, [], "same", "same")


def test_inv_5217_registry_is_session_scoped():
    first, second = source_registry.SourceRegistry(), source_registry.SourceRegistry()
    first.add(_record())
    assert second.get("src-1") is None


def test_inv_5218_non_ok_record_requires_a_reason():
    with pytest.raises(ValueError):
        _record(verdict="error")


def test_inv_5219_ok_record_requires_an_id():
    with pytest.raises(ValueError):
        _record(id="")


def test_inv_5220_authority_is_null_or_zero_to_four():
    assert _record(authority=4).authority == 4
    assert _record(authority=None).authority is None
    with pytest.raises(ValueError):
        _record(authority=5)


def test_inv_5221_rerank_is_null_or_zero_to_three():
    assert _record(rerank=3).rerank == 3
    with pytest.raises(ValueError):
        _record(rerank=-1)


def test_inv_5222_missing_citation_is_refuted():
    missing = verify_claim.propose("q", source_registry.SourceRegistry(),
                                   "p", "claim", "absent")
    assert missing.verdict == "refuted"
    assert missing.verdict != "survived"


def test_inv_5223_refutation_states_are_exact():
    assert verify_claim.REFUTATION_STATES == (
        "not_run", "running", "survived", "refuted", "done_no_contrary")


def test_inv_5224_contradiction_sets_refuted_twice():
    registry = source_registry.SourceRegistry()
    registry.add(_record())
    bound = verify_claim.propose("q", registry, "p", "claim", "src-1")
    verify_claim.judge(bound, [{"contradicts": True}], "judge", "p")
    assert bound.verdict == "refuted"
    assert bound.claim.refutation == "refuted"


def test_inv_5225_no_contradiction_survives():
    registry = source_registry.SourceRegistry()
    registry.add(_record())
    bound = verify_claim.propose("q", registry, "p", "claim", "src-1")
    verify_claim.judge(bound, [{"contradicts": False}], "judge", "p")
    assert bound.verdict == "survived"
    assert bound.claim.refutation == "done_no_contrary"


# ------------------------------------------------------------------ eval rigor
def _write_rows(tmp_path, rows, name="eval.jsonl"):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                    encoding="utf-8")
    return path


def test_inv_5226_missing_system_slice_fails_and_names_the_row(tmp_path):
    path = _write_rows(tmp_path, [{"id": "row-a"}])
    with pytest.raises(ValueError, match="row-a"):
        eval_rigor.load_eval_set(path)


def test_inv_5227_system_slice_is_its_own_field(tmp_path):
    with pytest.raises(ValueError):
        eval_rigor.load_eval_set(_write_rows(
            tmp_path, [{"id": "a", "category": "physics"}]))
    row = {"id": "a", "category": "physics", "system_slice": "physics"}
    eval_rigor.load_eval_set(_write_rows(tmp_path, [row], "ok.jsonl"))
    assert row["category"] == "physics"


def test_inv_5228_empty_known_answers_are_skipped():
    rows = [{"id": "a", "system_slice": "s", "known_answer_identifiers": []},
            {"id": "b", "system_slice": "s", "known_answer_identifiers": ["x"]}]
    report = eval_rigor.recall_by_slice(rows, ["x"])
    assert report["s"]["n"] == 1 and report["s"]["skipped"] == 1


def test_inv_5229_zero_denominator_is_null_not_zero():
    rows = [{"id": "a", "system_slice": "s", "known_answer_identifiers": []}]
    assert eval_rigor.recall_by_slice(rows, [])["s"]["recall"] is None


def test_inv_5230_ci_only_when_n_and_p_are_interior():
    rows = [{"id": str(i), "system_slice": "s",
             "known_answer_identifiers": ["x"] if i % 2 else ["y"]}
            for i in range(12)]
    row = eval_rigor.recall_by_slice(rows, ["x"], min_n_for_ci=10)["s"]
    assert row["recall_se"] is not None and row["point_only"] is False


def test_inv_5231_otherwise_point_only():
    rows = [{"id": str(i), "system_slice": "s",
             "known_answer_identifiers": ["x"]} for i in range(3)]
    row = eval_rigor.recall_by_slice(rows, ["x"], min_n_for_ci=10)["s"]
    assert row["recall_se"] is None and row["recall_with_ci"] is None
    assert row["point_only"] is True


def test_inv_5232_report_without_per_slice_is_incomplete():
    assert eval_rigor.report_complete({"slices": ["s"]}) is False


def test_inv_5233_per_slice_keys_equal_the_slice_set():
    rows = [{"id": "a", "system_slice": "alpha",
             "known_answer_identifiers": ["x"]},
            {"id": "b", "system_slice": "beta",
             "known_answer_identifiers": ["y"]}]
    report = eval_rigor.build_report(rows, ["x"])
    assert set(report["per_slice"]) == {"alpha", "beta"}
    assert report["slices"] == ["alpha", "beta"]


def test_inv_5234_disabled_target_is_null():
    assert eval_rigor.target_met({}, {"enabled": False}) is None


def test_inv_5235_enabled_target_needs_name_and_value():
    with pytest.raises(ValueError):
        eval_rigor.target_met({}, {"enabled": True, "name": "", "value": 1})
    with pytest.raises(ValueError):
        eval_rigor.target_met({}, {"enabled": True, "name": "score"})


def test_inv_5236_target_uses_absolute_distance():
    session = {"sub_questions": [{"rounds": [{"records": [{"score": 0.95}]}]}]}
    assert eval_rigor.target_met(
        session, {"enabled": True, "name": "score", "value": 1.0,
                  "tolerance": 0.1}) is True
    assert eval_rigor.target_met(
        session, {"enabled": True, "name": "score", "value": 0.5,
                  "tolerance": 0.1}) is False


def test_inv_5237_disabled_target_renders_no_number(tmp_path):
    state = target_metrics.get_state("t", {"target_metric": {"enabled": False}},
                                     root=tmp_path)[0].to_dict()
    assert state["enabled"] is False and state["met"] is None
    assert state["value"] is None
    surface = (ROOT / "gui" / "frontend" / "surfaces" / "surface-quality.js"
               ).read_text(encoding="utf-8")
    assert 'return "disabled";' in surface


def test_inv_5238_saturation_does_not_stop_an_unmet_run():
    session = {"sub_questions": [{"rounds": [{"records": [{"score": 0.4}]}]}]}
    target = {"enabled": True, "name": "score", "value": 0.9, "tolerance": 0.0}
    assert eval_rigor.continue_after_saturation(session, target) is True
    met = {"enabled": True, "name": "score", "value": 0.4, "tolerance": 0.0}
    assert eval_rigor.continue_after_saturation(session, met) is False
    assert eval_rigor.continue_after_saturation(session, {"enabled": False}) is False


def test_inv_5239_no_usable_rows_is_incomplete_not_zero():
    rows = [{"id": "a", "system_slice": "s", "known_answer_identifiers": []}]
    report = eval_rigor.build_report(rows, [])
    assert report["incomplete"] is True
    assert eval_rigor.report_complete(report) is False
    assert report["per_slice"]["s"]["recall"] is None


def test_inv_5240_load_preserves_row_order(tmp_path):
    path = _write_rows(tmp_path, [
        {"id": "z", "system_slice": "s", "known_answer_identifiers": ["1"]},
        {"id": "a", "system_slice": "s", "known_answer_identifiers": ["2"]}])
    assert [row["id"] for row in eval_rigor.load_eval_set(path)] == ["z", "a"]


def test_inv_5241_retrieved_ids_are_deduplicated():
    rows = [{"id": "a", "system_slice": "s",
             "known_answer_identifiers": ["x", "y"]}]
    once = eval_rigor.recall_by_slice(rows, ["x"])
    twice = eval_rigor.recall_by_slice(rows, ["x", "x"])
    assert once == twice


def test_inv_5242_min_recall_defaults_to_half():
    rows = [{"id": "a", "system_slice": "s",
             "known_answer_identifiers": ["x", "y"]}]
    assert eval_rigor.recall_by_slice(rows, ["x"])["s"]["hits"] == 1
    strict = [dict(rows[0], min_recall=0.6)]
    assert eval_rigor.recall_by_slice(strict, ["x"])["s"]["hits"] == 0


def test_inv_5243_non_numeric_min_recall_fails(tmp_path):
    with pytest.raises(ValueError, match="min_recall"):
        eval_rigor.load_eval_set(_write_rows(
            tmp_path, [{"id": "a", "system_slice": "s",
                        "known_answer_identifiers": ["x"],
                        "min_recall": "high"}]))


def test_inv_5244_non_list_known_identifiers_fails(tmp_path):
    with pytest.raises(ValueError, match="known_answer_identifiers"):
        eval_rigor.load_eval_set(_write_rows(
            tmp_path, [{"id": "a", "system_slice": "s",
                        "known_answer_identifiers": "x"}]))


def test_inv_5245_duplicate_identifiers_in_a_row_are_deduplicated():
    rows = [{"id": "a", "system_slice": "s",
             "known_answer_identifiers": ["x", "x"]}]
    row = eval_rigor.recall_by_slice(rows, ["x"])["s"]
    # One distinct identifier, matched once: a naive length count would give 0.5.
    assert row["hits"] == 1


def test_inv_5246_saturated_p_is_point_only_even_with_n():
    rows = [{"id": str(i), "system_slice": "s",
             "known_answer_identifiers": ["x"]} for i in range(20)]
    assert eval_rigor.recall_by_slice(rows, ["x"])["s"]["point_only"] is True


def test_inv_5247_below_threshold_is_point_only():
    rows = [{"id": str(i), "system_slice": "s",
             "known_answer_identifiers": ["x"] if i else ["y"]}
            for i in range(9)]
    assert eval_rigor.recall_by_slice(rows, ["x"], min_n_for_ci=10)["s"][
        "point_only"] is True


def test_inv_5248_target_compares_numerically():
    session = {"sub_questions": [{"rounds": [{"records": [{"score": "10"}]}]}]}
    # Lexicographically "10" < "9.5"; numerically 10 is within 0.6 of 9.5.
    assert eval_rigor.target_met(
        session, {"enabled": True, "name": "score", "value": 9.5,
                  "tolerance": 0.6}) is True


def test_inv_5249_non_numeric_measurements_are_skipped():
    bad = {"sub_questions": [{"rounds": [{"records": [{"score": "abc"}]}]}]}
    assert eval_rigor.target_met(
        bad, {"enabled": True, "name": "score", "value": 1.0}) is False
    mixed = {"sub_questions": [{"rounds": [{"records": [
        {"score": "abc"}, {"score": 1.0}]}]}]}
    assert eval_rigor.target_met(
        mixed, {"enabled": True, "name": "score", "value": 1.0}) is True


def test_inv_5250_missing_target_record_is_false():
    assert eval_rigor.target_met(
        {"sub_questions": []},
        {"enabled": True, "name": "score", "value": 1.0}) is False


# ------------------------------------------------------------------- microarch
def test_inv_5251_scope_is_the_retrieval_package():
    assert microarch_probe._SCOPE_ROOT.name == "retrieval"
    assert microarch_probe._SCOPE_ROOT.parent.name == "adverge"


def test_inv_5252_network_modules_are_out_of_scope():
    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setattr(microarch_probe, "_events_for_platform",
                            lambda: ["ld_blocks.store_forward"])
        result = microarch_probe.measure_hot_path(
            ROOT / "adverge" / "knowledge" / "source_fetch.py",
            runner=lambda cmd: None)
        assert result["skipped"] == "outside_scope"
    finally:
        monkeypatch.undo()


def test_inv_5253_arm_results_are_platform_relative(monkeypatch):
    monkeypatch.setattr(microarch_probe.platform, "machine", lambda: "aarch64")
    monkeypatch.setattr(microarch_probe, "_events_for_platform",
                        lambda: ["ld_blocks_partial"])
    inside = ROOT / "adverge" / "retrieval" / "__init__.py"
    result = microarch_probe.measure_hot_path(
        inside, runner=lambda cmd: SimpleNamespace(stderr=" 3  ld_blocks_partial"))
    assert result["platform_relative"] is True
    assert result["platform"] == "aarch64"


def test_inv_5254_missing_perf_is_a_named_skip(monkeypatch):
    monkeypatch.setattr(microarch_probe, "_perf_available", lambda: False)
    result = microarch_probe.measure_hot_path(
        ROOT / "adverge" / "retrieval" / "__init__.py")
    assert result["skipped"] == "perf_not_available"
    assert "failures_per_million_calls" not in result


def test_inv_5255_outside_scope_is_a_named_skip(monkeypatch, tmp_path):
    monkeypatch.setattr(microarch_probe, "_events_for_platform", lambda: ["x"])
    result = microarch_probe.measure_hot_path(tmp_path / "x.py",
                                              runner=lambda cmd: None)
    assert result["skipped"] == "outside_scope"


def test_inv_5256_few_calls_is_a_named_skip(monkeypatch):
    monkeypatch.setattr(microarch_probe, "_events_for_platform", lambda: ["x"])
    result = microarch_probe.measure_hot_path(
        ROOT / "adverge" / "retrieval" / "__init__.py", n_calls=999)
    assert result["skipped"] == "too_few_calls"


def test_inv_5257_timeout_is_a_named_skip(monkeypatch):
    monkeypatch.setattr(microarch_probe, "_events_for_platform", lambda: ["x"])

    def boom(cmd):
        raise subprocess.TimeoutExpired(cmd="perf", timeout=1)

    result = microarch_probe.measure_hot_path(
        ROOT / "adverge" / "retrieval" / "__init__.py", runner=boom)
    assert result["skipped"] == "timeout"


def test_inv_5258_parse_failure_is_null_not_zero(monkeypatch):
    monkeypatch.setattr(microarch_probe, "_events_for_platform",
                        lambda: ["ld_blocks.store_forward"])
    result = microarch_probe.measure_hot_path(
        ROOT / "adverge" / "retrieval" / "__init__.py",
        runner=lambda cmd: SimpleNamespace(stderr="nothing here"))
    assert result["failures"] is None and result["skipped"] == "parse_failed"


def test_inv_5259_probe_does_not_mutate_the_module(monkeypatch):
    target = ROOT / "adverge" / "retrieval" / "__init__.py"
    before = hashlib.sha256(target.read_bytes()).hexdigest()
    monkeypatch.setattr(microarch_probe, "_events_for_platform",
                        lambda: ["ld_blocks.store_forward"])
    microarch_probe.measure_hot_path(
        target, runner=lambda cmd: SimpleNamespace(
            stderr=" 1  ld_blocks.store_forward"))
    assert hashlib.sha256(target.read_bytes()).hexdigest() == before


# ------------------------------------------------------------------ compounding
def test_inv_5260_observatory_waits_for_min_samples(tmp_path):
    observatory = compounding.ResearchObservatory(tmp_path, min_samples=2)
    observatory.collect({"task_id": "t"})
    assert observatory.patterns_for() == []


def test_inv_5261_observatory_records_are_append_only_and_timestamped(tmp_path):
    observatory = compounding.ResearchObservatory(tmp_path, min_samples=1)
    first = Path(observatory.collect({"task_id": "a"}))
    second = Path(observatory.collect({"task_id": "b"}))
    assert first.exists() and second.exists() and first != second
    assert json.loads(first.read_text())["timestamp"] > 0


def test_inv_5262_observatory_write_failure_is_surfaced(tmp_path, monkeypatch):
    observatory = compounding.ResearchObservatory(tmp_path / "obs")
    atlas = compounding.BlindSpotAtlas(tmp_path / "atlas")
    cycle = compounding.MageroCycle(tmp_path / "state.json", cycle_length=9,
                                    observatory=observatory, atlas=atlas)
    cycle._save({"phase": "observe", "sessions_since_rotate": 0})

    def boom(session):
        raise OSError("disk full")

    monkeypatch.setattr(observatory, "collect", boom)
    result = cycle.record_session({"task_id": "t"})
    assert result["observatory"] == "failed:OSError"
    assert result["phase"] in cycle.PHASES


def test_inv_5263_embeddings_are_deterministic_and_local():
    first = compounding.BlindSpotAtlas._embed("question")
    second = compounding.BlindSpotAtlas._embed("question")
    assert first == second and len(first) == 128
    source = (ROOT / "adverge" / "retrieval" / "compounding.py").read_text()
    assert "numpy" not in source and "requests" not in source


def test_inv_5264_repeated_failures_collapse_to_one_region(tmp_path):
    atlas = compounding.BlindSpotAtlas(tmp_path)
    first = atlas.log_failure("same question", "refutation_empty", {})
    second = atlas.log_failure("same question", "refutation_empty", {})
    assert first == second
    assert json.loads((tmp_path / (first + ".json")).read_text())["count"] == 2


def test_inv_5265_query_uses_a_fixed_threshold_and_nearest_first(tmp_path):
    assert compounding.DISTANCE_THRESHOLD == 0.3
    atlas = compounding.BlindSpotAtlas(tmp_path)
    atlas.log_failure("same question", "refutation_empty", {})
    atlas.log_failure("same question", "timeout", {})
    distances = [row["distance"] for row in atlas.query("same question")]
    assert distances == sorted(distances)


def test_inv_5266_refusal_needs_all_three_conditions(tmp_path):
    off = compounding.BlindSpotAtlas(tmp_path / "off", warn_count=1,
                                     refuse_count=1, refuse_enabled=False)
    off.log_failure("q", "timeout", {})
    assert off.decision("q")["state"] == "warn"
    low = compounding.BlindSpotAtlas(tmp_path / "low", warn_count=1,
                                     refuse_count=99, refuse_enabled=True)
    low.log_failure("q", "timeout", {})
    assert low.decision("q")["state"] == "warn"


def test_inv_5267_warn_above_warn_count_below_refuse(tmp_path):
    atlas = compounding.BlindSpotAtlas(tmp_path, warn_count=2, refuse_count=5)
    atlas.log_failure("q", "timeout", {})
    assert atlas.decision("q")["state"] == "clear"
    atlas.log_failure("q", "timeout", {})
    assert atlas.decision("q")["state"] == "warn"


def test_inv_5268_clear_query_is_not_an_error(tmp_path):
    assert compounding.BlindSpotAtlas(tmp_path).decision("new")["state"] == "clear"


def test_inv_5269_magero_phases_are_exact():
    assert compounding.MageroCycle.PHASES == ("blind", "observe", "informed")


def test_inv_5270_magero_rotates_after_the_session_not_during_it(tmp_path):
    observatory = compounding.ResearchObservatory(tmp_path / "obs", min_samples=1)
    atlas = compounding.BlindSpotAtlas(tmp_path / "atlas")
    cycle = compounding.MageroCycle(tmp_path / "state.json", cycle_length=1,
                                    observatory=observatory, atlas=atlas)
    result = cycle.record_session({"task_id": "t", "status": "completed"})
    # The rotation this call triggered must not feed this session back into
    # the Observatory; the next session is the first one observed.
    assert result["phase"] == "observe"
    assert not list((tmp_path / "obs").glob("*.json"))


def test_inv_5271_degraded_magero_is_informed_and_non_gating(tmp_path):
    cycle = compounding.MageroCycle(tmp_path / "state.json")
    assert cycle.current_phase() == "informed"
    assert cycle.record_session({})["degraded"] is True


def test_inv_5272_state_writes_are_atomic_and_corrupt_falls_back(tmp_path):
    state = tmp_path / "state.json"
    observatory = compounding.ResearchObservatory(tmp_path / "obs")
    atlas = compounding.BlindSpotAtlas(tmp_path / "atlas")
    cycle = compounding.MageroCycle(state, observatory=observatory, atlas=atlas)
    cycle.record_session({"task_id": "t"})
    assert not list(tmp_path.glob(".magero-*"))
    state.write_text("{", encoding="utf-8")
    assert cycle.current_phase() == "blind"


def test_inv_5273_rotation_resets_sessions_at_cycle_length(tmp_path):
    observatory = compounding.ResearchObservatory(tmp_path / "obs")
    atlas = compounding.BlindSpotAtlas(tmp_path / "atlas")
    cycle = compounding.MageroCycle(tmp_path / "state.json", cycle_length=2,
                                    observatory=observatory, atlas=atlas)
    first = cycle.record_session({})
    second = cycle.record_session({})
    assert first["sessions_since_rotate"] == 1
    assert second["sessions_since_rotate"] == 0
    assert second["phase"] == "observe"


# --------------------------------------------------------------------- cascade
def test_inv_5274_stage_order_is_memory_first():
    calls = []

    def memory(query):
        calls.append("memory")
        return [_record("m")]

    result = cascade.ResearchCascade(
        memory=memory,
        identifier=lambda q, ids: calls.append("identifier") or [],
        scholarly={"pubmed": lambda q: calls.append("scholarly") or []},
        web=lambda q: calls.append("web") or []).retrieve(
            "q", identifiers=["doi:1"])
    assert result.stage == "memory"
    assert calls == ["memory"]


def test_inv_5275_memory_hit_requires_text_length():
    result = cascade.ResearchCascade(
        memory=lambda q: [_record("short", text="x")],
        identifier=lambda q, ids: [],
        scholarly={"pubmed": lambda q: [_record("pm")]},
        web=lambda q: []).retrieve("q")
    assert result.stage == "scholarly"


def test_inv_5276_stage_four_only_after_all_stage_three_fail():
    result = cascade.ResearchCascade(
        memory=lambda q: [],
        scholarly={"a": lambda q: [], "b": lambda q: (_ for _ in ()).throw(
            RuntimeError())},
        web=lambda q: [_record("w")]).retrieve("q")
    assert result.stage == "web_search"


def test_inv_5277_partial_success_is_recorded_with_names():
    result = cascade.ResearchCascade(
        memory=lambda q: [],
        scholarly={"a": lambda q: [_record("a")],
                   "b": lambda q: (_ for _ in ()).throw(RuntimeError())},
        web=lambda q: []).retrieve("q")
    assert result.partial is True and result.failing_adapters == ["b"]


def test_inv_5278_no_records_means_all_sources_failed():
    result = cascade.ResearchCascade(
        memory=lambda q: [], scholarly={"a": lambda q: []},
        web=lambda q: []).retrieve("q")
    assert result.stage == "all_sources_failed" and result.records == []
    assert result.ok is False


def test_inv_5279_connectors_never_open_network_at_import():
    source = (ROOT / "adverge" / "retrieval" / "connectors.py").read_text()
    for forbidden in ("urllib.request", "socket", "http.client", "requests"):
        assert forbidden not in source


def test_inv_5280_missing_transport_is_a_named_error():
    with pytest.raises(connectors.ConnectorError,
                       match="transport_not_configured"):
        connectors.OpenAlexConnector().search("x")


def test_inv_5281_rate_limit_is_per_connector_and_named():
    import time
    connector = connectors.CrossrefConnector()
    connector.bucket.rate = 0.0
    connector.bucket.tokens = 0.0
    connector.bucket.updated = time.monotonic()
    with pytest.raises(connectors.ConnectorError, match="crossref: rate_limited"):
        connector.search("x")


# ------------------------------------------------------------------- surfaces
def test_inv_5282_missing_status_values_are_null_not_zero(tmp_path):
    payload = research_status.build_status(None, tmp_path, {})
    assert payload["budget"] is None
    assert payload["task_id"] is None
    assert payload["observed"] is False


def test_inv_5283_budget_increments_per_call(tmp_path):
    meter = budget_meter.BudgetMeter("t", envelope_usd=1.0, root=tmp_path)
    meter.record(0.1, "pubmed")
    meter.record(0.1, "pubmed")
    assert meter.snapshot()["calls"] == 2


def test_inv_5284_unmet_targets_render_not_met():
    surface = (ROOT / "gui" / "frontend" / "surfaces" / "surface-quality.js"
               ).read_text(encoding="utf-8")
    assert '"not met"' in surface
    state = target_metrics.TargetMetricState(
        name="score", value=1.0, current=0.5).to_dict()
    assert state["met"] is False


def test_inv_5285_research_is_a_quality_sub_view_with_five_tabs():
    registry = (ROOT / "gui" / "frontend" / "shell" / "pf-registry.js"
                ).read_text(encoding="utf-8")
    surfaces = registry.split("var SURFACES = [", 1)[1].split("var NOT_FOUND", 1)[0]
    assert surfaces.count('id: "') == 8
    assert '"calibration", "research"' in registry
    surface = (ROOT / "gui" / "frontend" / "surfaces" / "surface-quality.js"
               ).read_text(encoding="utf-8")
    for tab in ('["run", "Run"]', '["observatory", "Observatory"]',
                '["blind-spots", "Blind-spot atlas"]', '["magero", "Magero"]',
                '["eval", "Eval"]'):
        assert tab in surface
    # Surface-local tab grammar, not a primary button: `.pf-tab` + underline,
    # with the full WAI-ARIA tablist contract used by the Settings control.
    assert '"pf-tab" + (active === pair[0] ? " pf-tab--active" : "")' in surface
    assert 'role: "tablist"' in surface
    assert 'role: "tab",' in surface
    assert '"aria-selected": active === pair[0] ? "true" : "false"' in surface
    assert 'role: "tabpanel"' in surface
    assert 'event.key === "ArrowRight"' in surface
    assert 'replace(/_/g, " ")' in surface
    assert "pf-subnav" not in surface.split("function researchTabs", 1)[1].split("function researchView", 1)[0]


def test_inv_5286_cursor_is_next_free_362():
    spec = (CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
            ).read_text(encoding="utf-8")
    assert "next free Part number **362** / INV-5287 / CHK-826 / E234" in spec
