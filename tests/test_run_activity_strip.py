"""The run-activity strip: visible evidence in the frame that started a run.

The strip is one renderer in the shared kit. Work paints it under the composer
(and paints "Starting — waiting for the first event…" before the submit request
leaves the page); the run detail and the Runs detail mount the same renderer at
eye level, from the status route and event stream those surfaces already read.
The remaining assertions keep the metrics reduction honest: the default bands
carry at most four run-critical facts and the rest stay behind one collapsed
Diagnostics disclosure.
"""
from __future__ import annotations


def _repo_root():
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]


from pathlib import Path

ROOT = _repo_root()
KIT = (ROOT / "gui/frontend/surfaces/surface-kit.js").read_text(encoding="utf-8")
WORK = (ROOT / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
RUNS = (ROOT / "gui/frontend/surfaces/surface-runs.js").read_text(encoding="utf-8")
OVERVIEW = (ROOT / "gui/frontend/surfaces/surface-overview.js").read_text(encoding="utf-8")
COST = (ROOT / "gui/frontend/surfaces/surface-cost.js").read_text(encoding="utf-8")
CSS = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")


def test_the_kit_owns_one_run_activity_renderer():
    assert "function runActivity(ctx, options)" in KIT
    assert "function runActivityModel(options)" in KIT
    assert "function updateRunClocks(root, now)" in KIT
    assert "runActivity: runActivity" in KIT
    assert "updateRunClocks: updateRunClocks" in KIT
    assert "Starting — waiting for the first event…" in KIT
    assert "data-run-clock" in KIT
    assert 'model.done + "/" + model.total + " phases"' in KIT


def test_work_paints_the_starting_state_before_the_request_returns():
    start = WORK.index("function submit(description, mode)")
    body = WORK[start:WORK.index("function chipRow()", start)]
    prepared = body.index("state.starting = true;")
    request = body.index("ctx.api.submit(payload")
    assert prepared < request, "the strip must paint before the network call"
    assert "state.startingAt = Date.now();" in body
    assert "state.starting = false;" in body


def test_work_mounts_the_strip_under_the_composer_and_at_the_top_of_the_run():
    assert "function composerActivity()" in WORK
    assert "composerActivity()" in WORK
    assert "K.el(ctx, \"div\", { cls: \"pf-stack\" }, [composer(), composerActivity()])" in WORK
    assert 'testId: "composer-run-activity"' in WORK
    assert "function activityDock()" in WORK
    assert "K.runActivity(ctx, {" in WORK
    assert 'testId: "run-activity"' in WORK
    # The run detail renders the strip before the totals band.
    detail = WORK[WORK.index("function runDetail()"):]
    assert "activityDock(),\n        runCells(s)," in detail


def test_work_shows_a_run_that_was_already_active_when_the_page_loaded():
    assert "function activeRunFromRows(rows)" in WORK
    assert "function startActiveRun(row)" in WORK
    assert "ctx.api.streamEvents(state.activeRunId" in WORK
    assert "Run already active when this page loaded." in WORK


def test_runs_detail_mounts_the_same_strip_for_a_live_run():
    assert "function activityStripFor(runState)" in RUNS
    assert "K.runActivity(ctx, {" in RUNS
    assert 'testId: "runs-run-activity"' in RUNS
    assert "ctx.api.streamEvents(id" in RUNS
    assert "data-run-clock" in KIT  # the strip's clock node, rendered by the kit
    assert "activityStripFor(state.detail.status || {})," in RUNS


def test_the_strip_has_live_and_settled_visual_states_and_a_clock():
    assert ".pf-run-activity__state" in CSS
    assert ".pf-run-activity__clock" in CSS
    assert '.pf-run-activity__state[data-tone="live"]' in CSS
    assert '.pf-run-activity[data-tone="fail"]' in CSS
    assert '.pf-run-activity[data-tone="ok"]' in CSS
    assert "@keyframes pf-run-pulse" in CSS
    # The repo's global reduced-motion rules already neutralise the animation.
    assert "@media (prefers-reduced-motion: reduce)" in CSS


def test_overview_keeps_four_run_facts_and_collapses_the_diagnostics():
    situation = OVERVIEW[OVERVIEW.index("function situationBand()"):]
    situation = situation[:situation.index("/* ---- runs region")]
    assert "healthCell(), queueCell(), spendCell(), reviewsCell()" in situation
    assert "providersCell(), keysCell(), agentsCell(), storageCell()" in situation
    assert '.pf-diagnostics' not in situation  # class lives in the helper, not a second band
    assert 'text: "Diagnostics"' in OVERVIEW
    assert '"data-testid": "overview-diagnostics"' in OVERVIEW
    assert 'K.el(ctx, "div", { cls: "pf-band" }, cells)' in OVERVIEW


def test_cost_keeps_four_facts_and_moves_the_ledger_count_behind_diagnostics():
    summary = COST[COST.index("function summaryView()"):COST.index("function costInspector()")]
    critical = summary[summary.index("var critical = K.band"):summary.index("var diagnostics")]
    diagnostics = summary[summary.index("var diagnostics"):]
    assert 'cell("runs"' not in critical
    assert 'cell("runs"' in diagnostics
    for label in ('cell("tokens"', 'cell("spend"', 'cell("budget"', 'cell("remaining"'):
        assert label in critical
    assert 'text: "Diagnostics"' in diagnostics


def test_work_run_band_keeps_four_facts_and_the_rest_behind_diagnostics():
    band = WORK[WORK.index("function runCells(status)"):WORK.index("function stageOf(node)")]
    critical = band[band.index("var critical = K.band"):band.index("var diagnostics")]
    diagnostics = band[band.index("var diagnostics"):]
    for label in ('cell("status"', 'cell("phases"', 'cell("cost"', 'cell("checks"'):
        assert label in critical, label
    assert 'cell("tokens"' not in critical
    assert 'cell("files"' not in critical
    assert 'cell("tokens"' in diagnostics
    assert 'cell("files"' in diagnostics
    assert '"data-testid": "run-diagnostics"' in band
    assert 'text: "Diagnostics"' in band
