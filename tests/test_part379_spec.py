"""PART 379 specification integrity — the shipped runner, its cursors, and its twin.

The runtime Part supersedes PART 378's port statement only: ten modes are defined
and ten are ported, the spawn path and the chain runner exist, and the mode
dispatches. These assertions read the specification bytes, not a paraphrase:

* PART 379 was the highest Part when it landed and the header build scope
  included it (the assertions are scoped to PART 379's own bytes, because
  PART 380 appends after it);
* the identifier allocation and the next-free cursor are the measured ones
  (PART 380 / INV-5502 / CHK-1031 from this Part's definitions);
* INV-5483..5501 (19) and CHK-1011..1030 (20) are each defined exactly once;
* PART 378 remains historical (its `ported: false` body is not rewritten);
* the frozen archive copy under `design/specs/archive/` is byte-identical to live;
* the residual ("not wired") list is present, and the appended Part contains no
  placeholder token.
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
import sys
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LIVE = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design" / "specs" / "archive" / "peerforge-adverge-v9.10-spec.md"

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
    """The specification bytes as PART 379 left them (before PART 380's append).

    PART 380 supersedes only the statements it names. The assertions below are
    about the cursor and banner PART 379 landed, so they are scoped to PART 379's
    own region the same way PART 379 scoped PART 378's cursor to PART 378's body.
    """
    text = _spec()
    cut = text.find("\n# PART 380 ")
    return text if cut == -1 else text[:cut]


def _max_part(scope: str) -> int:
    return max(int(number) for number in PART_HEADING.findall(scope))


def _max_definition(pattern: re.Pattern[str], scope: str) -> int:
    ids = pattern.findall(scope)
    return max(int(re.sub(r"\D", "", ident)) for ident in ids)


def test_part_379_was_the_highest_at_its_append_and_the_header_scope_included_it():
    historical = _historical_spec()
    assert _max_part(historical) == 379
    # The banner was "Parts 0–379" when this Part landed; PARTS appended after it
    # raise the range, so either form is evidence the scope included 379.
    header = "\n".join(_spec().splitlines()[:5])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 379


def test_part_379_keeps_its_own_allocation_and_next_free_cursor():
    body = _part_body(379)
    assert ("**Identifier allocation:** PART 379; INV-5483..5501 (19); "
            "CHK-1011..1030 (20).") in body
    assert "**Next free:** PART 380 · INV-5502 · CHK-1031." in body
    # It was the last Part when it landed; PART 380 now follows it.
    assert "**Next free:** PART 380 · INV-5502 · CHK-1031." in _historical_spec()


def test_the_next_free_cursor_from_part_379_matches_its_measured_definitions():
    historical = _historical_spec()
    assert _max_part(historical) + 1 == 380
    assert _max_definition(INV_DEF, historical) + 1 == 5502
    assert _max_definition(CHK_DEF, historical) + 1 == 1031


def test_inv_5483_5501_are_each_defined_exactly_once():
    body = _part_body(379)
    for number in range(5483, 5502):
        rows = re.findall(r"^\|\s*INV-%d\s*\|" % number, body, re.M)
        assert len(rows) == 1, (number, len(rows))


def test_chk_1011_1030_are_each_defined_exactly_once():
    body = _part_body(379)
    for number in range(1011, 1031):
        rows = re.findall(r"^\|\s*CHK-%d\s*\|" % number, body, re.M)
        assert len(rows) == 1, (number, len(rows))


def test_part_378_superseded_on_the_port_statement_only():
    body_379 = _part_body(379)
    body_378 = _part_body(378)
    assert "SUPERSEDES PART 378's port statement and nothing else" in body_379
    assert "PART 378 remains historical" in body_379
    # PART 378's own bytes keep its `ported: false` status; they were not edited
    # to say "ported" after the fact.
    assert "`ported: false`" in body_378
    assert "# PART 379" not in body_378


def test_the_ten_mode_statement_is_shipped_not_specified():
    body = _part_body(379)
    assert "Ten canonical modes are defined and **ten are ported**" in body
    assert "mode dispatches" in body or "the mode dispatches" in body
    from adverge.modes import registry
    from adverge.modes.aliases import ALL_MODE_IDS
    from adverge.orchestrator import MODES

    # PART 379's frozen spec text says ten; the runtime grew by the opt-in AMS
    # phased mode (PART 488), so the shipped dispatcher now carries eleven.
    assert len(ALL_MODE_IDS) == 12
    assert len(registry.PORTED_MODES) == 12
    assert registry.NOT_PORTED_MODES == ()
    assert len(MODES) == 12
    assert "swarm_tasktree" in registry.PORTED_MODES
    assert MODES["swarm_tasktree"].__module__ == "adverge.modes.swarm_tasktree"
    assert "swarm_phased" in registry.PORTED_MODES
    assert MODES["swarm_phased"].__module__ == "adverge.modes.swarm_phased"
    assert MODES["swarm_sequential"].__module__ == "adverge.modes.swarm_sequential"
    assert registry.refusal_for("swarm_sequential") is None


def test_the_spawn_path_and_the_runner_are_recorded():
    body = _part_body(379)
    for anchor in ("run_in_worktree", "spawn_cli_agent", "cwd=worktree",
                   "persistent", "process group", "diff_stat", "T-SEQ-48",
                   "chain_lock", "handoff", "baseline", "apply"):
        assert anchor in body, anchor


def test_the_residual_not_wired_list_is_present():
    body = _part_body(379)
    for phrase in (
        "No pytest-report verifier parser",
        "No baseline-suite tamper re-run",
        "health predicate is coding-local",
        "Budget exists only when the operator declares one",
        "native crate tier is not used by the chain",
        "Production agents declare no `exec`",
        "E_SEQ_POOL_TOO_SMALL",
    ):
        assert phrase in body, phrase


def test_the_archive_copy_is_the_same_build_record():
    assert ARCHIVE.is_file(), "the frozen archive copy is missing"
    assert LIVE.read_bytes() == ARCHIVE.read_bytes(), (
        "the archive copy of the specification is not byte-identical to the live "
        "one; resync design/specs/archive/peerforge-adverge-v9.10-spec.md"
    )


def test_the_appended_part_contains_no_placeholder_token():
    body = _part_body(379)
    match = PLACEHOLDER.search(body)
    assert match is None, "placeholder token %r at %d" % (
        match.group(0) if match else "", match.start() if match else -1)
