"""Part 239 §307.8: the single install entry point, and what it refuses to do.

The checklist names `adverge/cli/install.py`. That path cannot exist beside
`adverge/cli.py`, so the capability lives in `adverge/install.py` and the register records
the checklist path as superseded with that reason.

Four behaviours, each one a way an installer becomes a data-loss bug:

* it **never overwrites** an existing config — a second run reports `unchanged`;
* it **never edits `PATH`** — it writes a launcher file the operator can delete;
* it **refuses by name** when the interpreter is too old, instead of failing three steps
  later inside a dependency;
* `--dry-run` exists, because the first thing anyone does with an installer is want to see
  what it will touch.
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



import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from adverge import install as I  # noqa: E402


def test_the_interpreter_check_names_its_requirement():
    assert I.interpreter_ok((3, 12))["ok"] is True
    old = I.interpreter_ok((3, None) if False else (3, 9))
    assert old["ok"] is False and old["reason"] == "python_too_old"


def test_a_fresh_tree_plans_everything_and_touches_nothing(tmp_path):
    block = I.plan(tmp_path)
    assert block["unchanged"] is False
    assert len(block["creates"]) == 5
    assert not (tmp_path / "config.json").exists(), "plan() must be pure"


def test_apply_creates_the_launcher_and_the_directories(tmp_path):
    result = I.apply(tmp_path, I.plan(tmp_path))
    assert result["status"] == "installed"
    assert json.loads((tmp_path / "config.json").read_text()) == {}
    for name in ("tasks", "ledger", "logs"):
        assert (tmp_path / name).is_dir()
    launcher = tmp_path / "bin" / "peerforge"
    assert launcher.is_file()
    assert launcher.stat().st_mode & 0o111, "the launcher must be executable"


def test_a_second_run_is_unchanged_and_leaves_the_config_alone(tmp_path):
    I.apply(tmp_path, I.plan(tmp_path))
    (tmp_path / "config.json").write_text('{"operator": "edited"}')
    before = (tmp_path / "config.json").read_bytes()
    second = I.plan(tmp_path)
    assert second["unchanged"] is True
    assert I.apply(tmp_path, second)["status"] == "unchanged"
    assert (tmp_path / "config.json").read_bytes() == before, "a config is never rewritten"


def test_dry_run_creates_nothing(tmp_path):
    result = I.apply(tmp_path, I.plan(tmp_path), dry_run=True)
    assert result["status"] == "dry_run" and result["would_create"]
    assert not (tmp_path / "config.json").exists()


def test_an_old_interpreter_is_refused_by_name(tmp_path):
    block = I.plan(tmp_path)
    block["python"] = {"ok": False, "reason": "python_too_old", "python": "3.8",
                       "required": "3.10"}
    result = I.apply(tmp_path, block)
    assert result == {"status": "refused", "reason": "python_too_old"}
    assert not (tmp_path / "config.json").exists()


def test_the_launcher_runs_this_tree_and_does_not_touch_path(tmp_path):
    I.apply(tmp_path, I.plan(tmp_path))
    body = (tmp_path / "bin" / "peerforge").read_text()
    assert "python" in body and "-m adverge.cli" in body
    # the launcher must not *set* PATH; naming it in a comment that says it does not is fine
    assert "export PATH" not in body and "PATH=" not in body


def test_no_launcher_is_respected(tmp_path):
    block = I.plan(tmp_path, want_launcher=False)
    assert not any("bin/peerforge" in item for item in block["creates"])


def test_the_report_names_what_it_did(tmp_path):
    merged = dict(I.plan(tmp_path), **I.apply(tmp_path, I.plan(tmp_path)))
    text = I.report(tmp_path, merged)
    assert "status: installed" in text and "config.json" in text
    assert "next:" in text


def test_the_cli_runs_and_reports_json(tmp_path):
    proc = subprocess.run([sys.executable, "-m", "adverge.install", "--root", str(tmp_path),
                           "--json"], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["status"] == "installed" and payload["created"]


def test_the_packaging_units_exist_and_point_at_the_tree():
    """§307.8's packaging items: a unit that cannot find its own tree is a unit that fails."""
    service = (ROOT / "packaging" / "systemd" / "peerforge.service").read_text()
    assert "WorkingDirectory=" in service
    assert "adverge.cli serve" in service
    assert "ReadWritePaths=" in service, "the service must write only inside its own tree"
    plist = (ROOT / "packaging" / "launchd" / "ai.peerforge.adverge.plist").read_text()
    assert "__PEERFORGE_ROOT__" in plist, "the plist's root is substituted, not relative"
    assert "adverge.cli" in plist


def test_the_installation_document_names_the_entry_point():
    text = (ROOT / "docs" / "installation.md").read_text(encoding="utf-8")
    assert "python3 -m adverge.install" in text
    assert "adverge/cli/install.py" in text, "the superseded path must be explained, not hidden"
