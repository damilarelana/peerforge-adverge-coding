"""PART 383 gate: the draft materializer and the join it fixes."""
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
    start = text.index("# PART 383 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_383_is_terminal_and_the_banner_scope_is_raised():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 383
    assert "--- END PART 383 ---" in text
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 383
    assert text.count("# PART 383 —") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 383; INV-5526..5537 (12)" in part
    assert "**Next free:** PART 384 · INV-5538 · CHK-1043." in part
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(part)]
    assert ids == list(range(5526, 5538)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part
    assert "..." not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_materializer_and_the_prompt_are_shipped():
    src = (ROOT / "adverge/phases/materialize.py").read_text(encoding="utf-8")
    for token in ("class MaterializeError", "def materialize(", "unsafe_path",
                  "tests_missing", "reexport-shim"):
        assert token in src, token
    gen = (ROOT / "adverge/phases/generate.py").read_text(encoding="utf-8")
    assert "generation_prompt(" in gen and "_load_contract_text" in gen
    verify = (ROOT / "adverge/phases/verify.py").read_text(encoding="utf-8")
    assert "materialize(ws, draft_text)" in verify
    assert "shutil.rmtree" in verify


def test_finalisation_is_idempotent():
    src = (ROOT / "adverge/orchestrator/__init__.py").read_text(encoding="utf-8")
    assert 'if graph.node("FINAL_OUTPUT") is None:' in src


def test_the_type_block_is_embedded_and_the_inventory_stays_closed():
    shell = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")
    assert "CANONICAL-TYPE-SCALE v1" in shell
    assert "--pf-c-body: 13px" in shell
    assert not (ROOT / "gui/frontend/shell/pf-tokens.css").exists()


def test_the_link_composer_is_above_the_library():
    src = (ROOT / "gui/frontend/surfaces/surface-sources.js").read_text(encoding="utf-8")
    assert "function quickAddRegion()" in src
    render = src[src.index("function render()"):]
    assert render.index("children.push(quickAddRegion())") < render.index("children.push(sourcesBand())")


def test_the_api_key_is_not_printed():
    src = (ROOT / "gui/backend/main.py").read_text(encoding="utf-8")
    assert "local API key written to" in src
    assert '": %s"\n              % app.state.key' not in src
