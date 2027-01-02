"""The package carries the program, never the operator's provider keys.

`ledger/credentials.json` is untracked and gitignored, and it holds five
providers' live key values. It was still copied into 9.10.35 and 9.10.36, because
`build_deb.sh` staged `ledger/` wholesale — so an installed package carried the
keys. This test pins both halves of the repair: the tar excludes, and the gate
that holds when someone edits the staging list back.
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
import subprocess
from pathlib import Path

ROOT = _repo_root()
BUILD = ROOT / "scripts" / "build_deb.sh"


def _script() -> str:
    return BUILD.read_text(encoding="utf-8")


def test_operator_state_is_excluded_from_the_staged_tree() -> None:
    text = _script()
    # Clean-up: the old wildcard staging loop is gone; ledger/design/FOUNDATIONS
    # and operator data are not staged at all. The empty state directories are
    # created explicitly, so a fresh install still has its write paths.
    assert "for d in ledger" not in text
    assert "for d in data" not in text
    assert 'mkdir -p "$APP/tasks" "$APP/ledger"' in text
    assert (ROOT / "tests" / "test_deb_payload_allowlist.py").is_file()


def test_the_payload_gate_refuses_operator_state_before_the_archive() -> None:
    text = _script()
    assert "REFUSING to package operator state" in text
    assert "REFUSING to package files that contain key material" in text
    gate = text.index("REFUSING to package operator state")
    archive = text.index("--build", gate)
    assert gate < archive, "the gate runs after the archive is written"


def test_a_clean_key_scan_does_not_abort_the_build() -> None:
    """grep exits 1 on no match; under `set -e` that ended the build silently."""
    text = _script()
    line = next(l for l in text.splitlines() if "PRIVATE KEY" in l and "grep" in l)
    assert "|| true" in text[text.index(line):text.index(line) + 700]


def test_the_scan_catches_a_key_in_data_and_ignores_program_source(tmp_path: Path) -> None:
    text = _script()
    includes = re.findall(r"--include='([^']+)'", text)
    assert "*.json" in includes and "*.md" in includes, includes
    assert "*.py" not in includes, "program source belongs to check_secrets.py"
    (tmp_path / "credentials.json").write_text('{"k": "sk-abcdefghijklmnopqrstuvwx"}\n')
    (tmp_path / "fixture.py").write_text('TOKEN = "sk-abcdefghijklmnopqrstuvwx"\n')
    command = ["grep", "-rIlE", "sk-[A-Za-z0-9]{16,}|BEGIN [A-Z ]*PRIVATE KEY",
               *sum((["--include", p] for p in includes), []), str(tmp_path)]
    hits = subprocess.run(command, capture_output=True, text=True).stdout
    assert "credentials.json" in hits
    assert "fixture.py" not in hits


# ── the staged manifest describes the staged payload (PART 420) ────────────
def test_the_package_manifest_is_sealed_from_the_staged_tree() -> None:
    """The payload writer is what keeps the installed gate from refusing itself."""
    text = _script()
    assert "--payload-root" in text, (
        "build_deb still copies the checkout manifest into the package")
    assert "control_plane_manifest.py" in text
    seal = text.index("--payload-root")
    archive = text.index("--build", text.index("REFUSING to package files that contain key material"))
    assert seal < archive, "the manifest is sealed after the archive is written"


def test_a_payload_manifest_declares_what_the_package_does_not_ship(tmp_path) -> None:
    """The .deb ships no tests: the manifest names them `excluded`, never missing."""
    import json
    import shutil
    import sys

    sys.path.insert(0, str(ROOT))
    from adverge.integrity import harness_trust as ht

    payload = tmp_path / "payload"
    for rel in ht.CONTROL_PLANE_CODE:
        if rel.startswith("tests/"):
            continue
        target = payload / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "control_plane_manifest.py"),
         "--write", "--payload-root", str(payload)],
        cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    document = json.loads((payload / ht.CONTROL_MANIFEST_PATH).read_text(encoding="utf-8"))
    held_out = sorted(rel for rel in ht.CONTROL_PLANE_CODE if rel.startswith("tests/"))
    assert document["scope"] == "payload"
    assert sorted(document["excluded"]) == held_out
    assert not [rel for rel in document["files"] if rel.startswith("tests/")]
    # The manifest describes this payload, so its own verifier passes.
    report = ht.verify_control_plane(payload)
    assert report["ok"] is True, report
    assert report["uncovered"] == []

    # Bytes that differ after the build scrub are sealed as they ship, not as
    # the checkout had them.
    rel = "adverge/subsystems/sandbox.py"
    checkout = ht.file_digest(ROOT / rel)
    with open(payload / rel, "a", encoding="utf-8") as stream:
        stream.write("\n# rewritten by the payload scrub\n")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "control_plane_manifest.py"),
         "--write", "--payload-root", str(payload)],
        cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    document = json.loads((payload / ht.CONTROL_MANIFEST_PATH).read_text(encoding="utf-8"))
    assert document["files"][rel] == ht.file_digest(payload / rel)
    assert document["files"][rel] != checkout


def test_the_gate_scrubs_every_pattern_the_staging_list_excludes() -> None:
    """Non-vacuous: the gate must name each operator-state pattern, not a subset.

    The tar excludes are one convention; the gate is what holds when the
    convention is edited back. A pattern present in one and absent from the
    other is exactly the gap this test refuses.
    """
    text = _script()
    gate = text[text.index('FORBIDDEN="$(find "$APP"'):text.index('if [ -n "$FORBIDDEN" ]')]
    for name in ("credentials*", "*.key", "*.pem", "*.relocated", "id_rsa*", ".env"):
        assert "-name '%s'" % name in gate, (
            "the payload gate does not scrub %s" % name)
    assert "-path \"$APP/tasks/*\"" in gate


def test_the_payload_gate_catches_a_marker_in_a_staged_tree(tmp_path: Path) -> None:
    """Run the build's own gate expression: the check is not a vacuous comment.

    The predicate is sliced out of `build_deb.sh` and executed against a tree
    holding one file per pattern it claims to scrub. A marker the gate does not
    name would survive into the archive; a gate that matched everything would be
    caught by the clean-tree half.
    """
    import os
    import shlex

    text = _script()
    predicate = text[text.index('FORBIDDEN="$(find "$APP"'):
                     text.index('if [ -n "$FORBIDDEN" ]')]

    def scan(root: Path) -> set:
        script = "APP=%s\n%s\nprintf '%%s\\n' \"$FORBIDDEN\"" % (
            shlex.quote(str(root)), predicate)
        done = subprocess.run(["bash", "-c", script], capture_output=True, text=True)
        return {os.path.relpath(line, str(root))
                for line in done.stdout.splitlines() if line}

    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "keep.py").write_text("print('program')\n", encoding="utf-8")
    assert scan(clean) == set(), "the gate fires on a clean payload"

    staged = tmp_path / "staged"
    markers = (".env", "id_rsa", "server.pem", "tls.key", "credentials.json",
               "state.json.relocated")
    for name in markers:
        target = staged / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x", encoding="utf-8")
    (staged / "tasks").mkdir()
    (staged / "tasks" / "run.json").write_text("{}\n", encoding="utf-8")
    assert scan(staged) == set(markers) | {"tasks/run.json"}
