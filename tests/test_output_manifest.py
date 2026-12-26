"""The final-output artifact contract is shared with research (handoff B1/D)."""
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



import sys
from pathlib import Path

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.output_manifest import Artifact, validate


def test_a_complete_manifest_is_valid():
    row = Artifact(
        id="run-1-output", kind="document", mime="text/markdown",
        title="Run output", caption="The run's final answer.",
        alt="Final answer text.", source={"run_id": "run-1"},
        provenance={"generator": "product"}, status="built",
        sha256="a" * 64)
    assert validate(row)["ok"] is True


def test_missing_self_description_is_refused():
    row = Artifact(id="x", kind="document", mime="text/markdown",
                   title="T", caption="", alt="",
                   source={}, provenance={}, status="built")
    check = validate(row)
    assert check["ok"] is False
    assert any("caption" in error for error in check["errors"])
    assert any("alt" in error for error in check["errors"])
    assert any("source" in error for error in check["errors"])
    assert any("sha256" in error for error in check["errors"])


def test_a_built_artifact_without_hash_is_refused():
    row = {"id": "x", "kind": "document", "mime": "text/markdown",
           "title": "T", "caption": "C", "alt": "A",
           "source": {"run_id": "r"}, "provenance": {"generator": "product"},
           "status": "built"}
    assert validate(row)["ok"] is False
