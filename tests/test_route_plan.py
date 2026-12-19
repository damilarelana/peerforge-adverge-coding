"""The route plan: what kind of task, which sources, which stages.

The defect these tests pin: a product applied its whole source catalogue to
every prompt. An out-of-domain prompt must record that no declared source
applies, and an in-domain prompt must route only the sources declared for its
intent. The record is advisory; it never refuses a run.
"""
from pathlib import Path


def _repo_root(fallback_depth: int):
    _file = Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "design").is_dir() and (_candidate / "development").is_dir():
            return _candidate
    return _file.parents[fallback_depth]


ROOT = _repo_root(1)

from adverge.phases import route_plan, task_kind  # noqa: E402


def test_an_out_of_domain_prompt_gets_no_product_sources():
    route = route_plan.plan("write a haiku about the weather")
    assert route["out_of_domain"] is True
    assert route["in_domain"] is False
    assert route["sources"] == []
    assert "outside" in route["note"]


def test_an_in_domain_prompt_routes_only_declared_sources():
    route = route_plan.plan("fix the failing unit test in the repository")
    assert route["in_domain"] is True
    declared = {row["id"] for row in route_plan.SOURCES}
    assert route["sources"], "an in-domain prompt must route at least one source"
    assert set(route["sources"]) <= declared
    assert route["stages"], "the work pattern must name its stages"
    assert route["intent"] in route_plan.INTENTS


def test_the_route_is_recorded_by_the_existing_preflight():
    config = route_plan.load_config()
    advisory = task_kind.preflight("write a haiku about the weather", config)
    assert advisory["route"]["out_of_domain"] is True
    assert advisory["route"]["sources"] == []


def test_the_record_carries_the_route_without_changing_the_gate_shape():
    recorded = task_kind.record({"status": "ok"}, {
        "task_kind": {"kind": "out_of_domain"},
        "task_kind_mismatch": True,
        "task_kind_reason": "mismatch",
        "route": {"domain": "x", "sources": []},
    })
    assert recorded["task_route"]["sources"] == []
    assert recorded["task_kind_mismatch"] is True
    assert recorded["status"] == "ok"


def test_the_common_preflight_records_every_run_and_refuses_only_on_config(tmp_path):
    """The preflight is mode-independent: it sits before the dispatcher.

    The default policy is advisory, so the same out-of-domain prompt that is
    recorded here does not block a run. Only an explicit `refuse` config does.
    """
    from adverge import orchestrator

    config = route_plan.load_config()
    advisory, refusal = orchestrator.prepare_task_kind(
        "write a haiku about the weather", config, tmp_path)
    assert advisory["route"]["out_of_domain"] is True
    assert refusal is None
    assert (tmp_path / "task_kind.json").is_file()

    strict = dict(config, task_kind_preflight="refuse")
    _, refusal = orchestrator.prepare_task_kind(
        "write a haiku about the weather", strict, tmp_path)
    assert refusal is not None
    assert refusal["code"] == "TASK_KIND_REFUSED"

    recorded = orchestrator.record_task_kind({"status": "ok"}, advisory)
    assert recorded["status"] == "ok"
    assert recorded["task_route"]["out_of_domain"] is True
    assert recorded["task_kind_mismatch"] is True


def test_run_pipeline_calls_the_common_preflight_before_the_dispatcher():
    """A source guard for the wiring, not for the logic (tested above)."""
    import inspect
    from adverge import orchestrator

    source = inspect.getsource(orchestrator.run_pipeline)
    assert "prepare_task_kind(task_description, config, task_dir)" in source
    assert "record_task_kind(result, task_advisory)" in source
