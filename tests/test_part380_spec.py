"""PART 380 specification integrity — the shipped config can spawn, and six UI fixes.

PART 379 shipped the chain but its active-pool predicate accepted only a
non-empty `exec` argv, so the shipped `adverge/config.json` (six `command` shell
strings, no `exec`) produced an empty pool and the mode refused before a spawn.
PART 380 records the correction: a second CLI-harness path (`command` through
`/bin/sh -lc` with the prompt on stdin), the predicate and the records that name
which path ran, six QA console P2 fixes, and the closed-inventory correction for
`gui/frontend/shell/pf-theme-boot.js`.

These assertions read the specification bytes and the shipped code, not a
paraphrase:

* the highest Part is 380 and the header build scope includes it;
* the identifier allocation and the next-free cursor are the measured ones
  (PART 381 / INV-5508 / CHK-1037 from this Part's definitions);
* INV-5502..5507 (6) and CHK-1031..1036 (6) are each defined exactly once;
* PART 379 remains historical and is superseded only where PART 380 names it;
* the command-stdin path is recorded and matches the shipped code;
* the C-01..C-06 UI fixes and their measured contrast ratios are recorded;
* the frontend inventory is 33 entries including the theme boot and green;
* the frozen archive copy under `design/specs/archive/` is byte-identical to live;
* the appended Part contains no placeholder token.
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



import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LIVE = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design" / "specs" / "archive" / "peerforge-adverge-v9.10-spec.md"
UI_CONTRACT = ROOT / "scripts" / "verify_ui_contract.py"

PART_HEADING = re.compile(r"^# PART (\d+)\b", re.M)
INV_DEF = re.compile(r"^\|\s*(INV-\d+)\s*\|", re.M)
CHK_DEF = re.compile(r"^\|\s*(CHK-\d+)\s*\|", re.M)
PLACEHOLDER = re.compile(r"\b(TODO|FIXME|TBD|XXX)\b")


def _spec() -> str:
    return LIVE.read_text(encoding="utf-8")


def _part_body(number: int) -> str:
    """The body of one Part: after its heading, up to the next heading or EOF."""
    text = _spec()
    start = text.index("\n# PART %d " % number) + 1
    after_heading_line = text.find("\n", start) + 1
    rest = text[after_heading_line:]
    match = re.search(r"^# PART \d+\b", rest, re.M)
    return rest if match is None else rest[:match.start()]


def _historical_spec() -> str:
    """The specification bytes as PART 380 left them (before PART 381's append).

    PART 381 supersedes only the statements it names. The assertions below are
    about the highest Part and the cursor PART 380 landed, so they are scoped to
    PART 380's own region the same way PART 379 scoped its cursor assertions.
    """
    text = _spec()
    cut = text.find("\n# PART 381 ")
    return text if cut == -1 else text[:cut]


def _max_part(scope: str) -> int:
    return max(int(number) for number in PART_HEADING.findall(scope))


def _max_definition(pattern: re.Pattern[str], scope: str) -> int:
    ids = pattern.findall(scope)
    return max(int(re.sub(r"\D", "", ident)) for ident in ids)


def _ui_contract_module():
    """Import scripts/verify_ui_contract.py without running its CLI."""
    spec = importlib.util.spec_from_file_location("_verify_ui_contract_380",
                                                  UI_CONTRACT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_the_highest_part_is_380_and_the_header_scope_includes_it():
    assert _max_part(_historical_spec()) == 380
    header = "\n".join(_spec().splitlines()[:5])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 380


def test_part_380_is_appended_last_with_its_identifier_allocation():
    assert _historical_spec().rstrip("\n").endswith("--- END PART 380 ---")
    body = _part_body(380)
    assert ("**Identifier allocation:** PART 380; INV-5502..5507 (6); "
            "CHK-1031..1036 (6).") in body
    assert "**Next free:** PART 381 · INV-5508 · CHK-1037." in body


def test_the_next_free_cursor_matches_the_measured_definitions():
    historical = _historical_spec()
    assert _max_part(historical) + 1 == 381
    assert _max_definition(INV_DEF, historical) + 1 == 5508
    assert _max_definition(CHK_DEF, historical) + 1 == 1037


def test_inv_5502_5507_are_each_defined_exactly_once():
    body = _part_body(380)
    for number in range(5502, 5508):
        rows = re.findall(r"^\|\s*INV-%d\s*\|" % number, body, re.M)
        assert len(rows) == 1, (number, len(rows))


def test_chk_1031_1036_are_each_defined_exactly_once():
    body = _part_body(380)
    for number in range(1031, 1037):
        rows = re.findall(r"^\|\s*CHK-%d\s*\|" % number, body, re.M)
        assert len(rows) == 1, (number, len(rows))


def test_part_379_is_historical_and_superseded_only_where_named():
    body_379 = _part_body(379)
    body_380 = _part_body(380)
    # PART 379's own bytes are unchanged; the residual it recorded is still
    # there, so the correction reads as history rather than a rewrite.
    assert "Production agents declare no `exec`" in body_379
    assert "the active pool is empty" in body_379
    assert "`reason: \"no_exec\"`" in body_379
    assert "# PART 380" not in body_379
    # PART 380 names every statement it supersedes.
    for named in ("§379.2", "§379.4", "§379.13", "INV-5483", "INV-5485",
                  "CHK-1018", "§379.11"):
        assert named in body_380, named
    assert "SUPERSEDES" in body_380 and "nothing else" in body_380


def test_the_command_stdin_path_is_recorded_and_matches_the_shipped_code():
    body = _part_body(380)
    for anchor in ("agent_spawn_mode", "_python_run_stdin", "/bin/sh -lc",
                   "stdin", "spawn_mode", "diff_stat", "0700", "process group",
                   "interactive CLI", "bounded by the step timeout",
                   "no_exec_or_command", "6-member"):
        assert anchor in body, anchor

    from adverge.phases.cli_harness import agent_spawn_mode, _python_run_stdin
    from adverge.runner import chain as chain_mod

    assert agent_spawn_mode({"exec": ["/bin/sh", "x"]}) == "exec"
    assert agent_spawn_mode({"command": "x"}) == "command"
    assert agent_spawn_mode({"exec": [], "command": "  "}) is None
    # `exec` wins when a row declares both paths.
    assert agent_spawn_mode({"exec": ["/bin/sh", "x"], "command": "y"}) == "exec"
    assert _python_run_stdin.__module__ == "adverge.phases.cli_harness"
    harness = (ROOT / "adverge" / "phases" / "agent_spawner.py").read_text(
        encoding="utf-8")
    assert '"/bin/sh", "-lc"' in harness
    chain_source = (ROOT / "adverge" / "runner" / "chain.py").read_text(
        encoding="utf-8")
    assert '"spawn_mode"' in chain_source
    assert "no_exec_or_command" in chain_source


def test_the_shipped_config_is_a_seven_member_command_pool():
    """The evidence this Part records: the shipped roster can actually spawn."""
    shipped = json.loads((ROOT / "adverge" / "config.json").read_text(
        encoding="utf-8"))
    agents = shipped.get("agents") or []
    assert len(agents) == 7
    assert all(not row.get("exec") for row in agents)
    assert all(str(row.get("command") or "").strip() for row in agents)

    from adverge.runner import chain as chain_mod

    chain = chain_mod.Chain("t-part380", "task", config=shipped)
    chain._load_roster()
    chain._compute_pool()
    assert len(chain.pool) == 7
    assert [entry.to_dict()["spawn_mode"] for entry in chain.pool] == \
        ["command"] * 7


def test_the_ui_conformance_fixes_and_measured_ratios_are_recorded():
    body = _part_body(380)
    for anchor in ("C-01", "C-02", "C-03", "C-04", "C-05", "C-06",
                   "tablist", "aria-selected", "aria-label",
                   "aria-describedby", "Open run", "title",
                   "--pf-dim", "5.03:1", "5.49:1", "5.72:1", "7.53:1"):
        assert anchor in body, anchor

    shell_css = (ROOT / "gui" / "frontend" / "shell" / "shell.css").read_text(
        encoding="utf-8")
    assert "#62627A" in shell_css
    kit = (ROOT / "gui" / "frontend" / "surfaces" / "surface-kit.js").read_text(
        encoding="utf-8")
    assert 'role: "tablist"' in kit and 'role: "tab"' in kit
    work = (ROOT / "gui" / "frontend" / "surfaces" / "surface-work.js").read_text(
        encoding="utf-8")
    assert 'setAttribute("aria-describedby", SEQUENCE_NOTE_ID)' in work
    qa_rc = ROOT / "tests" / "test_qa_rc_p2.py"
    assert qa_rc.is_file(), "the C-01..C-06 gate test is missing"
    qa_text = qa_rc.read_text(encoding="utf-8")
    for item in ("C-01", "C-02", "C-03", "C-04", "C-05", "C-06"):
        assert item in qa_text, item


def test_the_frontend_inventory_correction_is_recorded_and_green():
    body = _part_body(380)
    for anchor in ("pf-theme-boot.js", "33", "11 + 10 + 10 + 2",
                   "INV-5198", "§354.2", "verify_ui_contract.py"):
        assert anchor in body, anchor

    module = _ui_contract_module()
    rel = "gui/frontend/shell/pf-theme-boot.js"
    assert rel in module.INVENTORY
    assert len(module.INVENTORY) == 33
    assert module.check_frontend_inventory() == []
    tree = {str(path.relative_to(ROOT)).replace("\\", "/")
            for path in (ROOT / "gui" / "frontend").rglob("*")
            if path.is_file()}
    assert tree == {entry for entry in module.INVENTORY
                    if entry.startswith("gui/frontend/")}
    assert "index.html" in module.INVENTORY


def test_the_archive_copy_is_the_same_build_record():
    assert ARCHIVE.is_file(), "the frozen archive copy is missing"
    assert LIVE.read_bytes() == ARCHIVE.read_bytes(), (
        "the archive copy of the specification is not byte-identical to the live "
        "one; resync design/specs/archive/peerforge-adverge-v9.10-spec.md"
    )


def test_the_appended_part_contains_no_placeholder_token():
    body = _part_body(380)
    match = PLACEHOLDER.search(body)
    assert match is None, "placeholder token %r at %d" % (
        match.group(0) if match else "", match.start() if match else -1)
