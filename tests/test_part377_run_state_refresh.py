"""The run page must re-read the run's state when an event says it changed.

Measured on the installed service (2026-11-15): /api/v3/status/<id> returned
status "blocked" with a populated progress array, while the page still read
RUNNING / STATUS live and "PHASE TIMELINE . 0 nodes" an hour later. The event
stream carries work events (graph_transition, phase, run_blocked), never a
"status" event, so the surface kept the frame it fetched at load.

Part 377: a run-state event refreshes the status read.
"""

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


from pathlib import Path

JS = (_repo_root()
      / "gui" / "frontend" / "surfaces" / "surface-work.js").read_text(encoding="utf-8")


def test_a_run_state_event_refreshes_the_status():
    # The engine's terminal event is `run_finished` (solo measured 2026-12-08);
    # the old list named only the block/fail family, so the last re-read was the
    # FINAL_OUTPUT graph_transition — sent before the task row was written as
    # completed. The page then read RUNNING and "no output file" until a reload.
    assert "var RUN_STATE_EVENTS = /^(run_started|run_blocked|run_failed" in JS
    assert "run_finished" in JS
    assert "var TERMINAL_EVENTS" in JS
    start = JS.index("function startStream()")
    body = JS[start:JS.index("function submit(", start)]
    assert "TERMINAL_EVENTS.test(" in body
    assert "RUN_STATE_EVENTS.test(" in body
    assert "refreshStatus();" in body
    # The terminal event paints the word immediately and re-reads after the row
    # is written; one read at the event instant is the race this test pins.
    assert "setTimeout(function () { if (alive) refreshStatus(); }, 600)" in body
    assert "setTimeout(function () { if (alive) refreshStatus(); }, 2400)" in body


def test_the_blocked_state_is_terminal_for_the_poller():
    shell = (_repo_root()
             / "gui" / "frontend" / "shell" / "pf-shell.js").read_text(encoding="utf-8")
    line = [l for l in shell.splitlines() if "var TERMINAL" in l][0]
    for state in ("completed", "failed", "cancelled", "blocked"):
        assert state in line


def test_an_empty_agents_panel_says_why():
    """swarm_convergence with no members is not a pool of zero: a run that blocked at
    readiness never dispatched anyone, and the panel must say so."""
    runs = (_repo_root()
            / "gui" / "frontend" / "surfaces" / "surface-runs.js").read_text(encoding="utf-8")
    assert "stoppedEarly" in runs
    assert "before any member was dispatched" in runs
    assert "phase timeline names the blocker" in runs
