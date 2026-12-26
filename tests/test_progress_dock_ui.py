"""Lower-left progress dock and button activity contracts.

The dock's state derivation is pure (``PF.shell.dockView`` / ``dockModel``) so
it runs under node without a DOM; the DOM assertions pin the live-region and
progressbar grammar in ``pf-shell.js`` and the token-only CSS in ``shell.css``.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest


def _repo_root() -> Path:
    _file = Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]


ROOT = _repo_root()
SHELL_JS = ROOT / "gui/frontend/shell/pf-shell.js"
SHELL_CSS = ROOT / "gui/frontend/shell/shell.css"
KIT_JS = ROOT / "gui/frontend/surfaces/surface-kit.js"
NODE = shutil.which("node")

_DOCK_SCRIPT = r"""
const fs = require("fs");
const vm = require("vm");
const sandbox = { console };
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"),
  vm.createContext(sandbox), { filename: "pf-shell.js" });
const api = sandbox.PF.shell;
const payload = JSON.parse(process.argv[2]);
const value = api[payload.fn].apply(api, payload.args);
process.stdout.write(JSON.stringify(value));
"""

_KIT_SCRIPT = r"""
const fs = require("fs");
const vm = require("vm");
const sandbox = {
  console,
  dom: {
    h(doc, tag, attrs) { return { tag, attrs: attrs || {} }; },
    on() { return function () {}; }
  }
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
vm.runInContext(fs.readFileSync(process.argv[1], "utf8"),
  vm.createContext(sandbox), { filename: "surface-kit.js" });
const payload = JSON.parse(process.argv[2]);
const ctx = {
  doc: {},
  dom: sandbox.dom
};
const node = sandbox.PF.kit.button(ctx, "Go", function () {}, payload);
process.stdout.write(JSON.stringify(node));
"""


def _call_dock(fn: str, *args):
    assert NODE is not None, "node is required"
    proc = subprocess.run(
        [NODE, "-e", _DOCK_SCRIPT, str(SHELL_JS),
         json.dumps({"fn": fn, "args": list(args)})],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _call_kit(options):
    assert NODE is not None, "node is required"
    proc = subprocess.run(
        [NODE, "-e", _KIT_SCRIPT, str(KIT_JS), json.dumps(options)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_route_view_labels_distinguish_composer_run_detail_add_and_research():
    compose = _call_dock("dockView", {
        "surface": "work", "sub": "swarm_convergence", "query": {}
    })
    detail = _call_dock("dockView", {
        "surface": "work", "sub": "swarm_convergence",
        "query": {"run": "abcdef1234567890"}
    })
    runs_list = _call_dock("dockView", {"surface": "runs", "sub": "all"})
    runs_detail = _call_dock("dockView", {
        "surface": "runs", "sub": "all", "query": {"run": "t-42"}
    })
    add = _call_dock("dockView", {"surface": "sources", "sub": "add"})
    research = _call_dock("dockView", {"surface": "quality", "sub": "research"})

    assert compose["view"] == "composer"
    assert "work" in compose["label"] and "compose" in compose["label"]
    assert detail["view"] == "run"
    assert "run" in detail["label"] and "abcdef" in detail["label"]
    assert runs_list["view"] == "list"
    assert "runs" in runs_list["label"] and "list" in runs_list["label"]
    assert runs_detail["view"] == "detail"
    assert "run t-42" in runs_detail["label"]
    assert add["view"] == "add" and add["label"] == "sources · add"
    assert research["view"] == "research"
    assert research["label"] == "quality · research"


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_idle_dock_names_the_page_and_invents_no_progress():
    model = _call_dock("dockModel", {
        "route": {"surface": "overview", "sub": "home"},
        "now": 1000
    })
    assert model["context"] == "overview · home"
    assert model["stateWord"] == "No active task"
    assert model["live"] is False
    assert model["progress"] is None
    assert model["count"] == ""


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_active_run_without_phase_payload_has_no_fake_progress():
    model = _call_dock("dockModel", {
        "route": {"surface": "runs", "sub": "all"},
        "run": {
            "task_id": "t-live", "mode": "swarm_convergence",
            "status": "running", "live": True, "progress": [],
            "elapsed_ms": 125000
        },
        "now": 1000
    })
    assert model["stateWord"] == "Running"
    assert model["live"] is True
    assert model["runId"] == "t-live"
    assert model["progress"] is None
    assert model["count"] == ""
    assert model["elapsedText"] == "02:05"


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_real_phase_payload_produces_segmented_done_total_and_current_stage():
    model = _call_dock("dockModel", {
        "route": {"surface": "work", "sub": "swarm_convergence",
                  "query": {"run": "t-9"}},
        "run": {
            "task_id": "t-9", "mode": "swarm_convergence",
            "status": "running", "live": True,
            "progress": [
                {"node": "INGESTION", "status": "completed"},
                {"node": "ROUTE", "status": "completed"},
                {"node": "DEBATE", "status": "running"},
                {"node": "SYNTHESIS", "status": "pending"}
            ]
        }
    })
    progress = model["progress"]
    assert progress["total"] == 4
    assert progress["done"] == 2
    assert progress["text"] == "2/4"
    assert progress["running"] == 1
    assert [seg["kind"] for seg in progress["segments"]] == [
        "done", "done", "running", "pending"]
    assert model["stage"] == "DEBATE"
    assert "2 of 4 phases" in progress["valuetext"]


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_phase_kinds_cover_failed_and_stopped():
    model = _call_dock("dockModel", {
        "route": {"surface": "runs", "sub": "all"},
        "run": {
            "task_id": "t-fail", "mode": "swarm_solo",
            "status": "failed", "live": False,
            "progress": [
                {"node": "A", "status": "completed"},
                {"node": "B", "status": "error"},
                {"node": "C", "status": "cancelled"},
                {"node": "D", "status": "pending"}
            ]
        }
    })
    kinds = [seg["kind"] for seg in model["progress"]["segments"]]
    assert kinds == ["done", "failed", "stopped", "pending"]
    assert model["stateWord"] == "Failed"
    assert model["tone"] == "fail"
    assert model["live"] is False


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_sequential_payload_uses_steps_running_and_failed_step():
    model = _call_dock("dockModel", {
        "route": {"surface": "work", "sub": "swarm_sequential"},
        "run": {
            "task_id": "t-seq", "mode": "swarm_sequential",
            "status": "running", "live": True
        },
        "sequential": {
            "task_id": "t-seq", "mode": "swarm_sequential",
            "running": True, "failed_step": 2,
            "steps": [
                {"n": 1, "agent": "pi", "decision": "kept", "commit": "abc1234"},
                {"n": 2, "agent": "hermes", "decision": "failed",
                 "error": {"code": "E", "message": "boom"}}
            ]
        }
    })
    assert model["progress"]["total"] == 2
    assert model["progress"]["done"] == 1
    assert [seg["kind"] for seg in model["progress"]["segments"]] == [
        "done", "failed"]
    assert "failed step 2" in model["stage"]


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_starting_and_queued_are_immediate_and_ingest_uses_staged_rows():
    starting = _call_dock("dockModel", {
        "route": {"surface": "work", "sub": "swarm_convergence"},
        "activity": {"submitting": True, "starting": True}
    })
    assert starting["stateWord"] == "Starting"
    assert starting["live"] is True
    assert starting["progress"] is None

    queued = _call_dock("dockModel", {
        "route": {"surface": "work", "sub": "swarm_convergence"},
        "activity": {"queuedTaskId": "t-q", "queuedMode": "swarm_solo"}
    })
    assert queued["stateWord"] == "Queued"
    assert queued["live"] is True

    ingest = _call_dock("dockModel", {
        "route": {"surface": "sources", "sub": "add"},
        "ingest": {
            "active": True, "current": "paper.pdf",
            "rows": [
                {"name": "a.pdf", "status": "ready"},
                {"name": "paper.pdf", "status": "uploading"},
                {"name": "c.pdf", "status": "staged"}
            ]
        }
    })
    assert ingest["stateWord"] == "Ingesting"
    assert ingest["progress"]["total"] == 3
    assert ingest["progress"]["done"] == 1
    assert ingest["stage"] == "paper.pdf"


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the dock helpers")
def test_runtime_payload_is_reused_when_no_task_row_exists():
    model = _call_dock("dockModel", {
        "route": {"surface": "overview", "sub": "activity"},
        "runtime": {
            "task": "t-runtime",
            "runtime": {
                "live": 1,
                "units": [{"label": "debate 2", "state": "running"}]
            }
        }
    })
    assert model["stateWord"] == "Running"
    assert model["runId"] == "t-runtime"
    assert model["stage"] == "debate 2"
    assert model["progress"] is None


def test_dock_is_mounted_in_the_rail_with_live_region_and_conditional_progressbar():
    shell = SHELL_JS.read_text(encoding="utf-8")
    rail = shell.split('var rail = dom.h(doc, "aside"', 1)[1].split("]);", 1)[0]
    assert "pf-rail__scroll" in rail
    assert "dock," in rail
    assert "railFoot" in rail
    assert rail.index("pf-rail__scroll") < rail.index("dock,") < rail.index("railFoot")
    assert 'id: "pf-progress-dock"' in shell
    assert 'cls: "pf-progress-dock"' in shell
    assert 'role: "status"' in shell
    assert '"aria-live": "polite"' in shell
    assert shell.count('role: "progressbar"') == 1
    block = shell.split('role: "progressbar"', 1)[1].split("}", 1)[0]
    for attr in ('"aria-valuemin"', '"aria-valuemax"', '"aria-valuenow"',
                 '"aria-valuetext"'):
        assert attr in block, attr
    # The track is built only inside the `if (model.progress)` branch.
    track_guard = shell.rindex("if (model.progress) {")
    assert track_guard < shell.index('role: "progressbar"')
    assert "dockSpinner.hidden = !model.live;" in shell
    assert "/sequential/status" in shell
    assert "api.status(activeId)" in shell


def test_dock_prefers_route_labels_in_shell_and_workflow_in_work():
    shell = SHELL_JS.read_text(encoding="utf-8")
    assert "query: route.query || {}" in shell
    assert "setRouteChrome" in shell and "renderDock();" in shell
    work = (ROOT / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
    assert "ctx.dock.setActivity" in work
    assert "submitting: true" in work and "queuedTaskId: state.taskId" in work
    ingest = (ROOT / "gui/frontend/components/pf-ingest.js").read_text(encoding="utf-8")
    assert "ctx.dock.setIngest" in ingest


def test_dock_css_uses_tokens_only_and_respects_reduced_motion():
    css = SHELL_CSS.read_text(encoding="utf-8")
    assert ".pf-progress-dock {" in css
    assert ".pf-progress-dock__track" in css
    assert ".pf-progress-dock__segments" in css
    assert ".pf-progress-dock__segment" in css
    assert ".pf-progress-dock__fill" in css
    assert ".pf-progress-dock__spinner" in css
    assert "font-size: var(--pf-fs-control);" in css
    dock = css.split(".pf-progress-dock {", 1)[1].split(
        "/* Every control declares both halves", 1)[0]
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", dock)
    assert not re.search(r"\b(?:rgb|hsl)a?\(", dock)
    for line in dock.splitlines():
        if "font-size:" in line:
            assert re.search(r"font-size:\s*var\(--pf-(?:fs|c)-", line), line
    reduced = css[css.rindex("@media (prefers-reduced-motion: reduce)"):]
    assert ".pf-progress-dock__spinner" in reduced
    assert '.pf-progress-dock__segment[data-kind="running"]' in reduced
    assert '.pf-btn[aria-busy="true"]::before' in reduced
    in_app = css[css.rindex(':root[data-reduced-motion="true"]'):]
    assert ".pf-btn[aria-busy=\"true\"]::before" in in_app


def test_button_css_keeps_pins_and_adds_press_disabled_and_busy_polish():
    css = SHELL_CSS.read_text(encoding="utf-8")
    assert ".pf-btn {\n  appearance: none;\n  font: inherit;\n  font-size: var(--pf-fs-control);" in css
    assert "padding: 4px 8px;" in css.split(".pf-btn {", 1)[1][:300]
    assert ".pf-btn:hover:not([disabled]):not([aria-disabled=\"true\"])" in css
    assert ".pf-btn:active:not([disabled]):not([aria-disabled=\"true\"])" in css
    assert '.pf-btn[disabled],\n.pf-btn[aria-disabled="true"]' in css
    assert '.pf-btn[aria-busy="true"]' in css
    busy = css.split('.pf-btn[aria-busy="true"]::before {', 1)[1].split("}", 1)[0]
    assert "currentColor" in busy
    assert "border-radius: 50%;" in busy
    assert "@keyframes pf-spin" in css
    assert "cursor: progress;" in css
    for selector in (".pf-btn--primary:hover:not([disabled])",
                     ".pf-btn--danger:hover:not([disabled])",
                     ".pf-btn--ghost:hover:not([disabled])"):
        # No remaining unguarded hover selector for the base button classes.
        assert selector + " {" not in css


def test_user_guide_documents_progress_dock_buttons_and_provider_policy():
    guide = (ROOT / "docs" / "user-guide" / "index.html").read_text(encoding="utf-8")
    for needle in ("Progress dock", "aria-busy", "overview · home",
                   "Provider policy defaults", "packaged policy defaults"):
        assert needle in guide, needle


@pytest.mark.skipif(NODE is None, reason="node is needed to execute the kit helper")
def test_surface_kit_button_emits_busy_and_aria_disabled_without_breaking_defaults():
    busy = _call_kit({"busy": True})
    assert busy["tag"] == "button"
    assert busy["attrs"]["type"] == "button"
    assert busy["attrs"]["cls"] == "pf-btn"
    assert busy["attrs"]["aria-busy"] == "true"
    assert busy["attrs"]["aria-disabled"] is None
    assert busy["attrs"]["disabled"] is None

    disabled = _call_kit({"ariaDisabled": True, "ghost": True, "testId": "x",
                          "title": "Why it is unavailable"})
    assert disabled["attrs"]["aria-disabled"] == "true"
    assert disabled["attrs"]["cls"] == "pf-btn pf-btn--ghost"
    assert disabled["attrs"]["data-testid"] == "x"
    assert disabled["attrs"]["title"] == "Why it is unavailable"
    assert disabled["attrs"]["disabled"] is None

    native = _call_kit({"disabled": True})
    assert native["attrs"]["disabled"] is True
    assert native["attrs"]["aria-disabled"] is None
    assert native["attrs"]["aria-busy"] is None
