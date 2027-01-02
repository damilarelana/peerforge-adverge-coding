"""The run's final output has a reader, not just a path row.

Measured 2026-12-08: the Work surface named `final/stage_output.md` and the
checks, but no control opened the file; the manifest's document row carried no
text, so nothing in the payload could have rendered it. These cases pin the
contract the viewer uses: the text travels with the deliverable and the document
row, the surface offers the button, and the dialog is a real reader.
"""
from __future__ import annotations

from pathlib import Path


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "pytest.ini").is_file() and (parent / "tests").is_dir():
            return parent
    return here.parents[1]


ROOT = _repo_root()
WORK = (ROOT / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
KIT = (ROOT / "gui/frontend/surfaces/surface-kit.js").read_text(encoding="utf-8")
CSS = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")


def test_the_dock_and_the_run_header_offer_the_viewer():
    # The activity strip is one shared renderer; Work passes the final-output
    # action and the kit owns the button's test id.
    assert 'testId: "activity-final-view"' in KIT
    assert "onView: openFinalOutput" in WORK
    assert 'testId: "run-final-view"' in WORK
    assert 'testId: "deliverable-view"' in WORK
    assert "View final output" in WORK


def test_the_viewer_is_a_dialog_with_the_text_and_two_actions():
    assert 'dialog.className = "pf-final"' in WORK
    assert "pf-final__text" in WORK
    assert "Download .md" in WORK
    assert "Copy" in WORK
    assert "closeFinalOutput" in WORK


def test_a_finished_run_opens_the_viewer_once_per_task():
    assert "maybeAutoOpenFinal" in WORK
    assert "finalOpened[state.taskId]" in WORK
    assert "TERMINAL_EVENTS.test(kind)" in WORK


def test_the_viewer_uses_the_canonical_tokens_and_a_resize_handle():
    assert ".pf-final {" in CSS
    assert "resize: both" in CSS
    assert "font-size: var(--pf-fs-body)" in CSS
    assert "font-size: var(--pf-fs-title)" in CSS
    # No literal colour: the modal follows the theme.
    block = CSS.split(".pf-final {", 1)[1].split("}", 1)[0]
    assert "#" not in block
