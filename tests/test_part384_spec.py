"""PART 384 gate: the language-aware verifier and the one type source."""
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



import hashlib
import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
LIVE = CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design/specs/archive/peerforge-adverge-v9.10-spec.md"
PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 384 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_384_is_terminal():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 384
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 384
    assert "--- END PART 384 ---" in text
    assert text.count("# PART 384 —") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 384; INV-5538..5550 (13)" in part
    assert "**Next free:** PART 385 · INV-5551 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5538, 5551)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_language_dispatcher_is_shipped():
    src = (ROOT / "adverge/phases/language_verify.py").read_text(encoding="utf-8")
    for token in ("SUPPORTED = (", "def select_language(",
                  "def verify_non_python(", "toolchain_missing:",
                  "unsupported_language:", "cargo clippy", "go test"):
        assert token in src, token
    verify = (ROOT / "adverge/phases/verify.py").read_text(encoding="utf-8")
    assert "select_language(manifest)" in verify
    assert "verify_non_python(" in verify
    assert 'if language != "python":' in verify


def test_the_non_python_layout_is_honoured():
    src = (ROOT / "adverge/phases/materialize.py").read_text(encoding="utf-8")
    assert "python_only" in src
    assert 'if language == "go":' in src
    assert "reexport-shim" in src


def test_the_gate_is_language_aware():
    src = (ROOT / "adverge/convergence.py").read_text(encoding="utf-8")
    assert "def verification_passed(" in src
    assert 'language = str(result.get("language") or "python")' in src
    assert 'if language != "python":' in src
    common = (ROOT / "adverge/modes/_common.py").read_text(encoding="utf-8")
    assert "if gate_pass(r, config)" in common
    orch = (ROOT / "adverge/orchestrator/__init__.py").read_text(encoding="utf-8")
    assert "verified=(gate_pass(row, config))" in orch


def test_the_type_block_has_one_source():
    source = ROOT / "gui/tokens/pf-tokens.css"
    assert source.exists()
    shell = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")
    assert "BEGIN CANONICAL-TYPE-SCALE v1" in shell
    assert "END CANONICAL-TYPE-SCALE v1" in shell
    assert hashlib.sha256(source.read_bytes()).hexdigest() == (
        "04d0a92aff9b88e5b5097fbb8e095bb15e5feac063c68e22410035a56fe7fef2")
    assert (ROOT / "scripts/sync_type_scale.py").exists()
    assert not (ROOT / "gui/frontend/shell/pf-tokens.css").exists()


def test_the_test_map_names_the_gate_file():
    assert "tests/test_language_verify.py" in _part()
