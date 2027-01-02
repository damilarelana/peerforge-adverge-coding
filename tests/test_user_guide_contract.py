"""The generated user-guide reference must match the product source."""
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

ROOT = _repo_root()
FEATURES = ROOT / "docs" / "user-guide" / "features.json"
GUIDE = ROOT / "docs" / "user-guide" / "index.html"


def test_the_generated_reference_is_current():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "user_guide_contract.py"),
                           "--check"], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_every_feature_names_an_existing_source_and_test():
    payload = json.loads(FEATURES.read_text(encoding="utf-8"))
    assert payload["features"], "the reference has no features"
    for row in payload["features"]:
        source = row["source"].split(":", 1)[0]
        assert (ROOT / source).is_file(), row
        for test in row["tests"]:
            assert (ROOT / test).is_file(), row


def test_the_download_editions_are_current():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "user_guide_pdf.py"),
                           "--check"], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_narrative_guide_links_every_edition():
    text = GUIDE.read_text(encoding="utf-8")
    for target in ("reference.html", "REFERENCE.md", "USER-GUIDE.md", "user-guide.pdf"):
        assert 'href="%s"' % target in text, target


def test_the_guide_is_served_and_linked_from_the_app():
    config = json.loads((ROOT / "docs" / "user-guide" / "sources.json").read_text(encoding="utf-8"))
    access = config.get("access") or {}
    assert access.get("server"), "sources.json must name the server file"
    assert access.get("navigation"), "sources.json must name the navigation file"
    for role in ("server", "navigation"):
        for name in access[role]:
            text = (ROOT / name).read_text(encoding="utf-8")
            assert "/docs/user-guide" in text, (role, name)
            if role == "navigation":
                assert "/docs/user-guide/" in text, (role, name)


def test_the_man_page_is_current():
    proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "user_guide_man.py"),
                           "--check"], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
