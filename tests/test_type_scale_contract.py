"""The cross-application type scale (CANONICAL-TYPE-SCALE v1).

Coding carries the canonical block inside `shell.css` rather than as a separate
file: PART 380 closes the frontend inventory at 33 shipped files and forbids a
34th. The block is still the shared one — the values are asserted here, and the
local roles are aliases of it.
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



import re
from pathlib import Path

ROOT = _repo_root()
GUI = ROOT / "gui/frontend/shell"
MAIN = GUI / "shell.css"
RAMP = {9, 10, 11, 12, 13, 14, 16, 18, 20, 21, 22}
EXPECTED = {
    "--pf-c-micro": "9px", "--pf-c-label": "10px", "--pf-c-control": "11px",
    "--pf-c-card-title": "11px", "--pf-c-small": "12px", "--pf-c-body": "13px",
    "--pf-c-title": "14px", "--pf-c-subhead": "16px",
    "--pf-c-page-title": "18px", "--pf-c-kpi": "20px", "--pf-c-hero": "21px",
    "--pf-c-display": "22px",
}


def test_the_canonical_block_is_present_and_complete():
    text = MAIN.read_text(encoding="utf-8")
    assert "CANONICAL-TYPE-SCALE v1" in text
    for name, value in EXPECTED.items():
        assert re.search(r"%s:\s*%s;" % (re.escape(name), re.escape(value)), text), name


def test_local_roles_are_aliases_not_literals():
    text = MAIN.read_text(encoding="utf-8")
    for role in ("--pf-fs-body", "--pf-fs-data", "--pf-fs-micro",
                 "--pf-fs-title", "--pf-fs-display"):
        assert re.search(r"%s:\s*var\(--pf-c-" % re.escape(role), text), role


def test_no_surface_invents_a_font_size():
    offenders = []
    for path in sorted(GUI.parent.rglob("*.css")):
        if "vendor" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in re.finditer(r"font-size:\s*([\d.]+)px", line):
                value = float(match.group(1))
                if value not in RAMP:
                    offenders.append("%s:%d %spx" % (path.name, number, match.group(1)))
    assert not offenders, offenders[:8]


def test_the_closed_inventory_is_not_grown():
    # A token file under gui/frontend would be a 34th shipped file.
    assert not (GUI / "pf-tokens.css").exists()


def test_every_font_size_is_a_ramp_role_without_a_fallback():
    """No literal sizes and no fallback value: a font-size names a role."""
    offender = re.compile(r"^var\(--pf-(?:fs|c)-[a-z-]+\)$")
    offenders = []
    for path in sorted(GUI.parent.rglob("*.css")):
        if "vendor" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in re.finditer(r"font-size\s*:\s*([^;}\n]+)", line):
                value = match.group(1).strip()
                if not offender.match(value):
                    offenders.append("%s:%d %s" % (path.name, number, value))
    assert not offenders, offenders[:8]


def test_the_block_is_generated_from_the_shared_source():
    import hashlib
    import subprocess
    import sys

    source = ROOT / "gui/tokens/pf-tokens.css"
    assert source.exists(), "the canonical token file lives outside the frontend inventory"
    block = source.read_text(encoding="utf-8")
    text = MAIN.read_text(encoding="utf-8")
    begin = "/* BEGIN CANONICAL-TYPE-SCALE v1"
    end = "/* END CANONICAL-TYPE-SCALE v1 */"
    start = text.index(begin)
    stop = text.index(end) + len(end)
    embedded = text[text.index("\n", start) + 1:text.index(end)]
    assert embedded == block
    # The four sibling applications ship this exact file; the hash is the
    # cross-repository contract, asserted even when the sibling tree is absent.
    assert hashlib.sha256(source.read_bytes()).hexdigest() == (
        "04d0a92aff9b88e5b5097fbb8e095bb15e5feac063c68e22410035a56fe7fef2")
    check = subprocess.run([sys.executable, str(ROOT / "scripts/sync_type_scale.py"),
                            "--check"], capture_output=True, text=True)
    assert check.returncode == 0, check.stdout + check.stderr
