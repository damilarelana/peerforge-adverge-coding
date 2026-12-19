"""Coding stage matrix: model stages only, and the request carries stage_modes."""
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



import re
from pathlib import Path

ROOT = _repo_root()
WORK = ROOT / "gui/frontend/surfaces/surface-work.js"


def _work() -> str:
    return WORK.read_text(encoding="utf-8")


def test_the_matrix_lists_only_the_two_model_layers():
    source = _work()
    match = re.search(r"var STAGE_MODE_STAGES = \[([^\]]+)\];", source)
    assert match, "the stage list is not declared"
    assert re.findall(r'"([^"]+)"', match.group(1)) == ["critique", "revise"]
    for deterministic in ("verify", "generate", "batch_decompose", "sequential"):
        assert '"%s"' % deterministic not in match.group(1)


def test_the_submit_payload_carries_stage_modes():
    source = _work()
    assert "var stage_modes = stageOverrides();" in source
    assert 'if (Object.keys(stage_modes).length) payload.session_config.stage_modes = stage_modes;' in source
    assert "session_config: { mode: mode }" in source
    assert "var utility_modes = utilityOverrides();" in source
    assert "session_config.utility_modes = utility_modes" in source
    assert 'var UTILITY_MODE_STAGES = ["query_understanding", "decision_model",' in source


def test_the_stage_preview_names_the_deterministic_fallback_and_the_gate():
    source = _work()
    assert 'data-testid": "stage-mode-preview"' in source
    assert "deterministic fallback, no model call" in source
    assert "deterministic AST/test/canary gates always run" in source
    assert "MODE_SHAPES" in source
