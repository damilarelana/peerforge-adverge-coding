"""PART 382 integrity — local engine discovery and the shared selection (coding)."""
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
import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
LIVE = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design" / "specs" / "archive" / "peerforge-adverge-v9.10-spec.md"
PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 382 —")
    after = text.find("# PART 383 —", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_382_is_terminal_and_the_banner_scope_is_raised():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 382
    assert "--- END PART 382 ---" in text
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 382
    assert text.count("# PART 382 —") == 1


def test_the_allocation_and_next_free_cursor_are_the_measured_ones():
    part = _part()
    assert "PART 382; INV-5514..5525 (12)" in part
    assert "**Next free:** PART 383 · INV-5526 · CHK-1043." in part
    assert "no CHK minted" in part


def test_every_invariant_is_defined_once_and_contiguous():
    ids = [int(re.sub(r"\D", "", ident)) for ident in INV_DEF.findall(_part())]
    assert ids == list(range(5514, 5526)), ids


def test_no_placeholder_tokens():
    part = _part()
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in part
    assert "..." not in part


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


def test_the_three_probes_and_backend_routes_are_shipped():
    from adverge.routing import local_discovery

    assert [row["engine"] for row in local_discovery.ENGINE_TARGETS] == [
        "ollama", "llamacpp", "vllm", "magnitude", "strata"]
    source = (ROOT / "adverge/routing/local_discovery.py").read_text()
    assert "lmstudio" not in source
    backend = (ROOT / "gui/backend/main.py").read_text()
    assert "/api/v3/settings/providers/local-engines" in backend
    assert "/api/v3/settings/providers/local-engines/use" in backend
    assert "use_local_engine" in backend


def test_the_catalog_and_selection_script_are_shipped():
    from adverge.routing import provider_catalog

    rows = {row["id"]: row for row in provider_catalog.catalog_rows()}
    for ident, base in (("ollama", "http://127.0.0.1:11434/v1"),
                        ("llamacpp", "http://127.0.0.1:8081/v1"),
                        ("vllm", "http://127.0.0.1:8000/v1"),
                        ("strata", "http://127.0.0.1:8080/v1")):
        assert rows[ident]["base_url"] == base
        assert rows[ident]["local"] is True
        assert rows[ident]["key_required"] is False
    assert "lmstudio" not in rows
    assert (ROOT / "scripts/local_engine_selection.py").is_file()


def test_the_providers_surface_renders_the_selection_region():
    source = (ROOT / "gui/frontend/components/pf-providers.js").read_text()
    for token in ("localEnginesRegion", "LOCAL ENGINES", "Workflow uses",
                  "/settings/providers/local-engines",
                  "/settings/providers/local-engines/use"):
        assert token in source, token
    assert ".pf-provider-local" in (ROOT / "gui/frontend/shell/shell.css").read_text()
