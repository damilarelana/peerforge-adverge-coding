"""PART 394 gate: the seven-mode AC selector and the three capabilities."""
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
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
LIVE = CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design/specs/archive/peerforge-adverge-v9.10-spec.md"
PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)
CHK_DEF = re.compile(r"^\|\s*(CHK-\d+)\s*\|", re.M)


def _text() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part() -> str:
    text = _text()
    start = text.index("# PART 394 —")
    after = text.find("# PART ", start + 1)
    return text[start:] if after == -1 else text[start:after]


def test_part_394_is_present_and_the_banner_reaches_it():
    text = _text()
    assert max(int(n) for n in PART_HEADING.findall(text)) >= 394
    header = "\n".join(text.splitlines()[:6])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 394
    marker = text.index("# END-SPEC ADDENDUM — PART 394")
    heading = text.index("# PART 394 —")
    assert marker < heading
    assert text[:heading].count("# END-SPEC ADDENDUM — PART 394") == 1


def test_allocation_and_contiguous_ids():
    part = _part()
    assert "PART 394; INV-5681 (1); CHK-1043 (1)" in part
    assert "**Next free after PART 394:** PART 395; INV-5682; CHK-1044." in part
    invs = INV_DEF.findall(part)
    assert invs == ["INV-5681"], invs
    chks = CHK_DEF.findall(part)
    assert chks == ["CHK-1043"], chks


def test_no_placeholder_tokens():
    for token in ("TODO", "FIXME", "TBD", "STUB"):
        assert token not in _part(), token


def test_archive_is_byte_identical():
    assert LIVE.read_bytes() == ARCHIVE.read_bytes()


# ---------------------------------------------------------------- the claims

def test_the_registry_has_seven_ac_modes_and_three_capabilities():
    from adverge.modes import registry

    # The seven historical AC modes plus the opt-in AMS phased mode (PART 488).
    assert len(registry.AC_MODES) == 9
    assert "swarm_phased" in registry.AC_MODES
    assert registry.SELECTABLE_MODES == tuple(
        mode for mode in registry.PORTED_MODES if mode in registry.AC_MODES)
    rows = {row["id"]: row for row in registry.capabilities_payload()}
    assert set(rows) == {"batch", "rsi", "system"}
    for row in rows.values():
        # PART 395 supersedes the "false" sentence for batch: the flag is
        # measured from the declared integral module, not asserted here.
        assert isinstance(row["integral"], bool)
        assert row["legacy_mode"] in registry.PORTED_MODES


def test_the_ui_registry_has_seven_modes_and_three_capabilities():
    text = (ROOT / "gui/frontend/shell/pf-registry.js").read_text(encoding="utf-8")
    modes = re.findall(r'\{ id: "([a-z_]+)", label: "[^"]+", note: "[^"]*" \}', text)
    capabilities = re.findall(
        r'\{ id: "([a-z_]+)", capability: "([a-z_]+)", label: "([^"]+)",', text)
    # Seven historical AC modes plus the opt-in AMS phased mode (PART 488).
    assert len(modes) == 9
    assert set(modes) == set(
        __import__("adverge.modes.registry", fromlist=["AC_MODES"]).AC_MODES)
    assert [(row[0], row[1]) for row in capabilities] == [
        ("swarm_batch", "batch"), ("swarm_rsi", "rsi"), ("swarm_system", "system")]
    for mode_id, capability, _label in capabilities:
        assert "adverge run --capability " + capability in text


def test_the_ui_contract_holds_the_seven():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_part394_contract", ROOT / "scripts/verify_ui_contract.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    # Seven historical AC modes plus the opt-in AMS phased mode (PART 488).
    assert len(module.CANONICAL_MODES) == 9
    assert "swarm_phased" in module.CANONICAL_MODES
    assert [row[0] for row in module.CANONICAL_CAPABILITIES] == [
        "swarm_batch", "swarm_rsi", "swarm_system"]
    assert module.check_mode_registry() == []


def test_the_cli_has_the_capability_entry_point():
    from adverge import cli

    parser = cli.build_parser()
    args = parser.parse_args(["run", "task", "--capability", "batch"])
    assert args.capability == "batch"
    for mode in ("swarm_batch", "swarm_rsi", "swarm_system"):
        assert mode not in cli.MODE_CHOICES
