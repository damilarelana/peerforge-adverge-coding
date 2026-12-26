"""Part 371 — a finished run says what it produced, and what that output is.

The console's header badge reports the state the run reached. ``winner_selected``
is a *stage* outcome: one draft beat the others. It says nothing about whether
the draft works, and the generate lane falls back to a fail-closed stub when it
cannot draft a task — so a run can end ``winner_selected`` with 0 of 4
deterministic checks passed and a file that raises ``NotImplementedError``.

``_deliverable`` reads the run's own ``final/`` directory and its verification
rows and reports both facts, so the page can put a sentence next to the badge
instead of leaving the operator to guess where the work went.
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


import asyncio
import json

import pytest

from gui.backend import main as service

STUB = '''# PeerForge result — t1

## Stage 0 — winner `opencode`

```python
def solve(*args: object, **kwargs: object) -> None:
    """Fail-closed stub: the deterministic harness could not draft this task."""
    raise NotImplementedError("offline harness cannot synthesize this task")
```
'''

REAL = '''# PeerForge result — t1

def bubble_sort(values):
    return sorted(values)
'''


@pytest.fixture()
def task_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path)
    root = tmp_path / "t1"
    (root / "final").mkdir(parents=True)
    (root / "verification").mkdir()
    return root


def _checks(root, rows):
    for index, (agent, pytest_exit) in enumerate(rows):
        name = "%s_s0_r%d.json" % (agent, index + 1)
        (root / "verification" / name).write_text(
            json.dumps({"agent_id": agent, "pytest": pytest_exit, "mypy_exit": 0}),
            encoding="utf-8")


def test_no_final_file_is_reported_as_absent(task_dir):
    payload = service._deliverable("t1", {"total": 0, "passed": 0, "failed": 0})

    assert payload["state"] == "absent"
    assert payload["path"] is None
    assert payload["bytes"] is None
    assert "no final output" in payload["note"]
    assert "tasks/t1/final" in payload["note"]


def test_a_placeholder_output_is_named_as_one(task_dir):
    (task_dir / "final" / "stage_output.md").write_text(STUB, encoding="utf-8")

    payload = service._deliverable("t1", {"total": 4, "passed": 0, "failed": 4})

    assert payload["state"] == "placeholder"
    assert payload["is_placeholder"] is True
    assert payload["path"] == "final/stage_output.md"
    assert payload["bytes"] == len(STUB.encode("utf-8"))
    assert payload["added_at"]
    assert "fail-closed placeholder" in payload["note"]
    assert "4 of 4" in payload["note"]
    assert payload["checks"] == {"total": 4, "passed": 0, "failed": 4}


def test_real_output_with_no_passing_check_is_not_a_success(task_dir):
    (task_dir / "final" / "stage_output.md").write_text(REAL, encoding="utf-8")

    payload = service._deliverable("t1", {"total": 3, "passed": 0, "failed": 3})

    assert payload["state"] == "no_passing_checks"
    assert payload["is_placeholder"] is False
    assert "none of the 3" in payload["note"]


def test_output_with_no_recorded_check_is_unverified_not_passing(task_dir):
    (task_dir / "final" / "stage_output.md").write_text(REAL, encoding="utf-8")

    payload = service._deliverable("t1", {"total": 0, "passed": 0, "failed": 0})

    assert payload["state"] == "unverified"
    assert "nothing here says it works" in payload["note"]


def test_a_passing_output_reads_as_ok(task_dir):
    (task_dir / "final" / "stage_output.md").write_text(REAL, encoding="utf-8")

    payload = service._deliverable("t1", {"total": 2, "passed": 2, "failed": 0})

    assert payload["state"] == "ok"
    assert "2 of 2" in payload["note"]


def test_the_newest_final_file_is_the_deliverable(task_dir):
    older = task_dir / "final" / "a.md"
    newer = task_dir / "final" / "b.md"
    older.write_text(REAL, encoding="utf-8")
    newer.write_text(REAL, encoding="utf-8")
    import os
    os.utime(older, (1_700_000_000, 1_700_000_000))

    payload = service._deliverable("t1", {"total": 1, "passed": 1, "failed": 0})

    assert payload["path"] == "final/b.md"
    assert payload["name"] == "b.md"


def test_a_newer_proof_does_not_replace_the_canonical_answer(task_dir):
    """A Lean artifact written after the answer is an artifact, not the answer."""
    answer = task_dir / "final" / "stage_output.md"
    proof = task_dir / "final" / "proof.lean"
    answer.write_text(REAL, encoding="utf-8")
    proof.write_text("theorem t : True := by trivial\n", encoding="utf-8")
    import os
    os.utime(answer, (1_700_000_000, 1_700_000_000))

    payload = service._deliverable("t1", {"total": 1, "passed": 1, "failed": 0})

    assert payload["path"] == "final/stage_output.md"
    assert payload["formal"] is None
    assert payload["text"] == REAL


def test_a_formal_only_deliverable_is_named_as_formal(task_dir):
    proof = task_dir / "final" / "proof.lean"
    proof.write_text("theorem t : True := by trivial\n", encoding="utf-8")

    payload = service._deliverable("t1", {"total": 0, "passed": 0, "failed": 0})

    assert payload["path"] == "final/proof.lean"
    assert payload["formal"] == {"lang": "lean", "label": "Lean 4"}


def test_formal_artifacts_are_read_beside_the_answer(task_dir):
    (task_dir / "final" / "stage_output.md").write_text(REAL, encoding="utf-8")
    (task_dir / "work" / "Proof.lean").parent.mkdir(parents=True)
    (task_dir / "work" / "Proof.lean").write_text(
        "theorem t : True := by trivial\n", encoding="utf-8")

    payload = asyncio.run(service.run_artefacts("t1"))

    rows = payload["files"]["formal"]
    assert [row["path"] for row in rows] == ["work/Proof.lean"]
    assert rows[0]["lang"] == "lean"
    assert rows[0]["label"] == "Lean 4"
    assert "theorem t" in rows[0]["text"]


def test_a_mapped_reading_becomes_a_gloss(task_dir, monkeypatch):
    (task_dir / "final" / "stage_output.md").write_text(REAL, encoding="utf-8")
    (task_dir / "work").mkdir()
    (task_dir / "work" / "Proof.lean").write_text(
        "theorem t : True := by trivial\n", encoding="utf-8")
    (task_dir / "lean_ir_map.json").write_text(
        '{"version":1,"artifacts":{"work/Proof.lean":"Outputs"}}', encoding="utf-8")
    from adverge import lean_ir_client
    monkeypatch.setattr(lean_ir_client, "page",
                        lambda name, timeout=2.0: "The proposition t is true.")

    payload = asyncio.run(service.run_artefacts("t1"))

    row = payload["files"]["formal"][0]
    assert row["gloss_page"] == "Outputs"
    assert row["gloss"] == "The proposition t is true."


def test_the_artefact_read_carries_the_deliverable(task_dir):
    """The tab payload is the one read; the verdict has to ride on it."""
    (task_dir / "final" / "stage_output.md").write_text(STUB, encoding="utf-8")
    _checks(task_dir, [("opencode", 1), ("pi", 1)])

    payload = asyncio.run(service.run_artefacts("t1"))

    assert set(payload) >= {"task_id", "deliverable", "files", "workflow",
                            "subagents", "verification"}
    deliverable = payload["deliverable"]
    assert deliverable["state"] == "placeholder"
    assert deliverable["checks"] == {"total": 2, "passed": 0, "failed": 2}
    assert deliverable["path"] in [row["path"] for row in payload["files"]["generated"]]


def test_the_read_names_the_engine_that_wrote_the_run(task_dir):
    """A stub draft and a model draft look the same in the files.

    The offline path never asks a model and (Part 370) records no route, so the
    only way a reader can tell "the harness could not draft this" from "nothing
    was ever asked to" is the engine's own mode.
    """
    payload = asyncio.run(service.run_artefacts("t1"))

    engine = payload["engine"]
    assert engine["source"] == "ADVERGE_AGENT_MODE"
    assert engine["default"] == "offline"
    assert engine["agent_mode"] in ("offline", "http"), engine["agent_mode"]


def test_unknown_task_still_refuses():
    """A task directory that does not exist is a 404, not an empty deliverable."""
    with pytest.raises(service.HTTPException) as excinfo:
        asyncio.run(service.run_artefacts("no-such-task"))
    assert excinfo.value.status_code == 404


WORK = "gui/frontend/surfaces/surface-work.js"


def _work_source():
    from pathlib import Path
    root = _repo_root()
    return (root / WORK).read_text(encoding="utf-8")


def test_the_summary_states_what_the_run_delivered():
    source = _work_source()

    assert "WHAT THIS RUN DELIVERED" in source
    assert "run-deliverable" in source
    assert "See every file" in source, "the region must lead to the files"
    assert "deliverableVerdict" in source
    assert "placeholder output" in source


def test_the_header_cannot_show_a_winner_without_its_verdict():
    source = _work_source()

    assert "verdict ? K.badge(ctx, verdict.label, verdict.tone) : null" in source


def test_a_run_that_is_still_writing_its_files_is_not_an_error():
    source = _work_source()

    assert "artefactsPending" in source
    assert "res.status === 404 && !runIsTerminal()" in source
    assert "has not written its files yet" in source


def test_a_finished_run_reloads_its_files_even_after_an_earlier_read():
    """A run can finish with a non-null artefact list captured mid-run."""
    source = _work_source()
    marker = "if (runIsTerminal()) {"
    assert marker in source
    block = source[source.index(marker):source.index(marker) + 500]
    assert "state.artefactsReloaded !== state.taskId" in block
    assert "outside `if (!state.artefacts)`" in source


def test_an_offline_console_says_so_where_the_stub_is_reported():
    source = _work_source()

    assert 'engine.agent_mode !== "http"' in source
    assert "runs agents offline" in source
    assert "ADVERGE_AGENT_MODE=http" in source


def test_the_band_renders_a_status_word_as_words():
    source = _work_source()

    assert 'replace(/_/g, " ")' in source, (
        "a state token has no break in it; the band must render it as words so it wraps")


def test_the_band_value_wraps_instead_of_painting_over_its_neighbour():
    from pathlib import Path
    css = (_repo_root() / "gui/frontend/shell/shell.css").read_text(
        encoding="utf-8")
    band = css[css.index("\n.pf-band__value {"):]
    rule = band[:band.index("}")]

    assert "overflow-wrap: anywhere" in rule
    assert "white-space: nowrap" not in rule

def test_both_list_routes_carry_the_checks(task_dir, monkeypatch):
    """The Runs table reads `/tasks`; the runs page reads `/runs`. One helper, both."""
    (task_dir / "final" / "stage_output.md").write_text(STUB, encoding="utf-8")
    _checks(task_dir, [("opencode", 1), ("pi", 1)])

    class Queue:
        def list_tasks(self):
            return [{"task_id": "t1", "status": "winner_selected"}]

        def workers(self):
            return {"slots": 2, "busy": 0}

    monkeypatch.setattr(service, "_queue", lambda: Queue())

    for route in (service.get_runs, service.list_tasks):
        payload = asyncio.run(route())
        rows = payload.get("runs") or payload.get("tasks") or []
        mine = [row for row in rows if row.get("task_id") == "t1"]
        assert mine, "the queued task is not in the list"
        assert mine[0]["checks"] == {"total": 2, "passed": 0, "failed": 2}
        # The summary is computed from the same rows, so it cannot disagree.
        assert payload["summary"]["runs"] == len(rows)


def test_the_runs_table_renders_the_check_count():
    from pathlib import Path
    runs = (_repo_root() / "gui/frontend/surfaces/surface-runs.js").read_text(
        encoding="utf-8")

    assert '{ key: "checks", label: "Checks"' in runs
    assert '"data-tone": !c.passed && c.failed ? "fail"' in runs

def test_the_checklist_names_the_engine_before_a_submission():
    source = _work_source()

    assert 'data-check", "engine"' in source
    assert "offline — no model is called" in source
    assert 'count: "4 facts"' in source


def test_the_console_uses_no_native_dialogs():
    """Browser chrome is not a confirmation primitive: it blocks, cannot carry
    a product label, cannot be tested as DOM, and the browser can suppress it."""
    import re
    root = _repo_root()
    pattern = re.compile(r"\b(?:global|window)\.(?:confirm|alert|prompt)\s*\(")
    offenders = []
    for path in sorted((root / "gui" / "frontend").rglob("*.js")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        if pattern.search(text):
            offenders.append(str(path.relative_to(root)))
    assert not offenders, "native dialogs returned: %s" % offenders


def test_the_dialog_primitive_is_loaded_before_the_surfaces():
    root = _repo_root()
    index = (root / "index.html").read_text(encoding="utf-8")
    assert "gui/frontend/shell/pf-dom.js" in index
    assert index.index("pf-dom.js") < index.index("surface-kit.js")
    dom = (root / "gui/frontend/shell/pf-dom.js").read_text(encoding="utf-8")
    assert "PF.dialog = {" in dom


def test_the_work_surface_uses_the_run_contract_when_present():
    source = _work_source()
    assert "typeof status.terminal" in source
    assert "typeof s.cancellable" in source


def test_the_deliverable_carries_its_text_for_the_viewer(task_dir):
    (task_dir / "final" / "stage_output.md").write_text(REAL, encoding="utf-8")

    payload = service._deliverable("t1", {"total": 2, "passed": 2, "failed": 0})

    assert payload["text"] == REAL
    assert payload["truncated"] is False


def test_a_large_deliverable_is_capped_and_says_so(task_dir):
    big = REAL + ("x" * (service.DELIVERABLE_TEXT_CAP + 200))
    (task_dir / "final" / "stage_output.md").write_text(big, encoding="utf-8")

    payload = service._deliverable("t1", {"total": 1, "passed": 1, "failed": 0})

    assert len(payload["text"]) <= service.DELIVERABLE_TEXT_CAP
    assert len(payload["text"]) >= service.DELIVERABLE_TEXT_CAP - 4
    assert payload["truncated"] is True
    assert payload["bytes"] == len(big.encode("utf-8"))
