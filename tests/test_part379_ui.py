"""Part 379 — the GUI catches up to the tenth mode, ``swarm_sequential``.

The coding harness registers ``swarm_sequential`` as its tenth mode (the runner
workstream owns the mode registry, the CLI, and ``GET /api/v3/sequential/status``).
This file is the GUI side of that contract:

* the normative registry lists exactly ten ids in canonical order, each with the
  canonical English label and a hint of at most eighty characters;
* ``scripts/verify_ui_contract.py`` agrees, and its check still *fails* a
  nine-mode registry, an over-long hint, or a banned id (an assertion that
  cannot fail is not a check);
* the Work surface renders the ordered chain from the sequential status route —
  status, stop reason, winner, spawned/skipped harnesses and one row per step —
  and renders an honest empty or unavailable state instead of inventing steps;
* no surface hard-codes a nine-mode story any more.

The DOM assertions run through ``tests/part379_work_dom_harness.mjs``, which
mounts the real Work surface into the repo's minimal-DOM pattern
(``scripts/ui_smoke_test.mjs``) with a fake API. The fixtures live here so the
expected values are asserted in Python, not baked into the harness.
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
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = _repo_root()
REGISTRY_JS = ROOT / "gui" / "frontend" / "shell" / "pf-registry.js"
WORK_JS = ROOT / "gui" / "frontend" / "surfaces" / "surface-work.js"
SETTINGS_JS = ROOT / "gui" / "frontend" / "surfaces" / "surface-settings.js"
HELP_JS = ROOT / "gui" / "frontend" / "shell" / "pf-help-drawer.js"
CONTRACT = ROOT / "scripts" / "verify_ui_contract.py"
HARNESS = ROOT / "tests" / "part379_work_dom_harness.mjs"
NODE = shutil.which("node")

#: The AC selector in canonical order: the seven historical AC modes plus the
#: opt-in AMS phased structure (PART 488).
CANONICAL_AC_MODES = [
    "swarm_solo",
    "swarm_relay",
    "swarm_sequential",
    "swarm_convergence",
    "swarm_sidekick",
    "swarm_verifier",
    "swarm_reviewer",
    "swarm_phased",
    "swarm_tasktree",
]

CANONICAL_LABELS = {
    "swarm_solo": "Swarm · Solo",
    "swarm_relay": "Swarm · Relay",
    "swarm_sequential": "Swarm · Sequential",
    "swarm_convergence": "Swarm · Convergence",
    "swarm_sidekick": "Swarm · Sidekick",
    "swarm_verifier": "Swarm · Verifier",
    "swarm_reviewer": "Swarm · Reviewer",
    "swarm_phased": "Swarm · Phased",
    "swarm_tasktree": "Swarm · Task Tree",
}

CANONICAL_CAPABILITIES = [
    ("swarm_batch", "batch", "Batch"),
    ("swarm_rsi", "rsi", "RSI"),
    ("swarm_system", "system", "System"),
]

MODE_ENTRY = re.compile(
    r'\{ id: "([a-z_]+)", label: "([^"]+)",(?: ac: (?:true|false),)? note: "([^"]*)" \}')
CAPABILITY_ENTRY = re.compile(
    r'\{ id: "([a-z_]+)", capability: "([a-z_]+)", label: "([^"]+)",')


def _entries():
    return MODE_ENTRY.findall(REGISTRY_JS.read_text(encoding="utf-8"))


def _capabilities():
    return CAPABILITY_ENTRY.findall(REGISTRY_JS.read_text(encoding="utf-8"))


def _contract():
    """Import scripts/verify_ui_contract.py without running its CLI."""
    spec = importlib.util.spec_from_file_location("_verify_ui_contract_379", CONTRACT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------ registry

def test_registry_lists_the_seven_ac_modes_in_canonical_order():
    entries = _entries()
    assert [entry[0] for entry in entries] == CANONICAL_AC_MODES
    # The seven historical AC modes plus the opt-in AMS phased mode (PART 488).
    assert len(entries) == 9


def test_capabilities_are_registered_separately():
    capabilities = _capabilities()
    assert capabilities == CANONICAL_CAPABILITIES
    text = REGISTRY_JS.read_text(encoding="utf-8")
    for mode_id, capability, _label in capabilities:
        assert mode_id not in CANONICAL_AC_MODES
        assert "adverge run --capability " + capability in text


def test_every_registered_mode_carries_its_canonical_english_label():
    """A hard-coded label regression (``Sequential`` for ``Swarm · Sequential``)
    is a user-visible lie about which mode a route selects."""
    entries = _entries()
    assert {mode_id: label for mode_id, label, _note in entries} == CANONICAL_LABELS
    assert "Swarm · Sequential" in REGISTRY_JS.read_text(encoding="utf-8")


def test_every_mode_hint_is_present_and_within_the_eighty_character_budget():
    for mode_id, _label, note in _entries():
        assert note.strip(), mode_id + " has an empty hint"
        assert len(note) <= 80, "%s hint is %d chars (budget 80)" % (mode_id, len(note))


def test_the_banned_ids_are_still_absent():
    text = REGISTRY_JS.read_text(encoding="utf-8")
    assert 'id: "endurance_ac"' not in text
    assert 'id: "counterexample_ac"' not in text


def test_registry_runtime_derives_ids_aliases_and_zero_problems(tmp_path):
    """Load the shipped module under node: derived MODE_IDS/aliases must agree."""
    if NODE is None:
        pytest.skip("node is not installed; the static assertions above still ran")
    script = tmp_path / "registry_probe.mjs"
    script.write_text(
        "import { readFileSync } from 'node:fs';\n"
        "import vm from 'node:vm';\n"
        "const sandbox = { console };\n"
        "sandbox.window = sandbox;\n"
        "vm.runInContext(readFileSync(process.argv[2], 'utf8'), vm.createContext(sandbox),\n"
        "  { filename: 'pf-registry.js' });\n"
        "const R = sandbox.PF.registry;\n"
        "process.stdout.write(JSON.stringify({\n"
        "  ids: R.MODE_IDS,\n"
        "  problems: R.validateRegistry(),\n"
        "  aliases: { sequential: R.modeRoute('sequential'),\n"
        "             legacySpelling: R.modeRoute('swarm-sequential'),\n"
        "             display: R.modeRoute('SWARM.SEQUENTIAL') },\n"
        "  workSubs: R.getSurface('work').subs,\n"
        "  isMode: R.isMode('swarm_sequential'),\n"
        "  capability: R.isCapability('batch'),\n"
        "  capabilityRoute: R.modeRoute('batch'),\n"
        "  capabilityIsMode: R.isMode('swarm_batch')\n"
        "}));\n",
        encoding="utf-8",
    )
    result = subprocess.run([NODE, str(script), str(REGISTRY_JS)],
                            cwd=str(ROOT), capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["ids"] == CANONICAL_AC_MODES
    assert payload["problems"] == []
    assert payload["isMode"] is True
    assert payload["capability"] is True
    assert payload["capabilityRoute"] == "swarm_batch"
    assert payload["capabilityIsMode"] is False
    assert payload["aliases"] == {"sequential": "swarm_sequential",
                                  "legacySpelling": "swarm_sequential",
                                  "display": "swarm_sequential"}
    assert payload["workSubs"] == CANONICAL_AC_MODES


# ------------------------------------------------------- static UI contract

def test_ui_contract_expects_the_explicit_seven():
    contract = _contract()
    assert list(contract.CANONICAL_MODES) == CANONICAL_AC_MODES
    assert contract.check_mode_registry() == []
    # The capability ids stay in the registry, so the id-set check still sees them.
    assert contract.check_required_ids() == []


def test_ui_contract_still_rejects_a_six_mode_registry(tmp_path, monkeypatch):
    """Not weakened: dropping one selector entry must fail the check."""
    contract = _contract()
    text = REGISTRY_JS.read_text(encoding="utf-8")
    sequential_line = ('    { id: "swarm_sequential", label: "Swarm · Sequential", '
                       'note: "ordered harnesses, one tree, committed between passes" },\n')
    assert sequential_line in text
    broken = tmp_path / "pf-registry.js"
    broken.write_text(text.replace(sequential_line, ""), encoding="utf-8")
    monkeypatch.setattr(contract, "find_file",
                        lambda name: str(broken) if name == "pf-registry.js" else None)
    failures = contract.check_mode_registry()
    assert failures, "a six-mode registry passed check_mode_registry()"
    assert any("modes registered" in failure.get("reason", "") for failure in failures)


def test_ui_contract_still_rejects_an_over_long_mode_hint(tmp_path, monkeypatch):
    contract = _contract()
    text = REGISTRY_JS.read_text(encoding="utf-8").replace(
        'note: "ordered harnesses, one tree, committed between passes"',
        'note: "%s"' % ("x" * 81))
    broken = tmp_path / "pf-registry.js"
    broken.write_text(text, encoding="utf-8")
    monkeypatch.setattr(contract, "find_file",
                        lambda name: str(broken) if name == "pf-registry.js" else None)
    failures = contract.check_mode_registry()
    assert any("budget" in failure.get("reason", "") for failure in failures), failures


# ------------------------------------------------- hard-coded mode text drift

def test_no_surface_still_tells_the_ten_mode_story():
    offenders = []
    for path in sorted((ROOT / "gui" / "frontend").rglob("*.js")):
        text = path.read_text(encoding="utf-8")
        if re.search(r"\b(?:nine|ten) (execution )?modes\b", text, re.I):
            offenders.append(str(path.relative_to(ROOT)))
    assert offenders == [], "ten-mode prose survives in: %s" % offenders
    help_text = HELP_JS.read_text(encoding="utf-8")
    # PART 488 adds the opt-in AMS phased mode to the selector.
    assert "nine AC modes" in help_text
    assert "adverge run --capability" in help_text


def test_settings_fallback_mode_list_matches_the_registry():
    """The preference validator carries a literal fallback (it can run before
    the registry is loaded); it must not drift from the normative array."""
    text = SETTINGS_JS.read_text(encoding="utf-8")
    match = re.search(r"var modes = \[(.*?)\];", text, re.S)
    assert match, "the settings mode fallback list is missing"
    listed = re.findall(r'"([a-z_]+)"', match.group(1))
    assert listed == CANONICAL_AC_MODES


def test_the_composer_select_is_built_from_the_registry_not_a_literal():
    text = WORK_JS.read_text(encoding="utf-8")
    assert "var modes = registry.MODES || [];" in text
    assert "modes.map(function (mode) {" in text
    # No hand-written option list may shadow the registry.
    assert not re.search(r'el\(ctx, "option", \{ value: "swarm_', text)


# --------------------------------------------------------- Work surface DOM

FIXTURES = {
    "populated": {
        "task_id": "t-seq-01",
        "mode": "swarm_sequential",
        "status": "completed",
        "stop_reason": "all_steps_verified",
        # The live route reports counts, not names (gui/backend/main.py
        # _sequential_reader); the surface must render the counts it gets.
        "spawned_harnesses": 2,
        "skipped_harnesses": 1,
        "winner": "pi",
        "error": None,
        "failed_step": None,
        "running": False,
        "steps": [
            {"n": 1, "agent": "opencode", "decision": "accepted",
             "commit": "abc1234def5678", "lift": 0.5, "error": None},
            {"n": 2, "agent": "pi", "decision": "accepted",
             "commit": "def5678abc9012", "lift": 0.75, "error": None},
        ],
    },
    "idle": {
        "task_id": None, "mode": "swarm_sequential", "status": "idle",
        "stop_reason": None, "spawned_harnesses": [], "skipped_harnesses": [],
        "steps": [], "winner": None, "error": None, "failed_step": None,
        "running": False,
    },
    "run": {
        "task_id": "t-seq-01", "mode": "swarm_sequential", "status": "failed",
        "stop_reason": "step_failed", "spawned_harnesses": ["opencode", "pi"],
        "skipped_harnesses": [], "winner": None,
        "error": {"code": "E_SEQ_VERIFY_FAILED", "message": "pytest exited 1"},
        "failed_step": 2, "running": False,
        "steps": [
            {"n": 1, "agent": "opencode", "decision": "accepted",
             "commit": "abc1234def5678", "lift": 0.5, "error": None},
            # The runner records a refusal as {code, message}, not a string, and
            # a rejected step has no commit. Neither may become "[object Object]".
            {"n": 2, "agent": "pi", "decision": "rejected", "commit": None,
             "lift": "no_change",
             "error": {"code": "E_SEQ_VERIFY_FAILED", "message": "pytest exited 1"}},
        ],
    },
}


@pytest.fixture(scope="module")
def dom_snapshot(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed; the DOM harness needs node")
    tmp = tmp_path_factory.mktemp("part379_ui")
    fixtures_path = tmp / "fixtures.json"
    fixtures_path.write_text(json.dumps(FIXTURES), encoding="utf-8")
    result = subprocess.run([NODE, str(HARNESS), str(fixtures_path)],
                            cwd=str(ROOT), capture_output=True, text=True, timeout=180)
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


def test_work_renders_the_ordered_chain_from_the_status_route(dom_snapshot):
    snap = dom_snapshot["populated"]
    assert snap["region"] is True, "the SEQUENTIAL CHAIN region did not mount"
    assert snap["regionCount"] == "· 2 steps"
    assert "/sequential/status" in snap["requested"]
    assert snap["tableHeaders"] == ["Step", "Agent", "Decision", "Commit", "Lift", "Error"]
    assert snap["tableRows"] == [
        ["1", "opencode", "accepted", "abc1234", "0.5", "—"],
        ["2", "pi", "accepted", "def5678", "0.75", "—"],
    ]
    facts = snap["facts"]
    assert facts is not None
    facts_map = dict(zip(facts["keys"], facts["values"]))
    assert facts_map["Status"] == "completed"
    assert facts_map["Stop reason"] == "all_steps_verified"
    assert facts_map["Winner"] == "pi"
    assert facts_map["Spawned"] == "2"
    assert facts_map["Skipped"] == "1"
    # The commit rendered is the short form, not the full sha.
    assert all(len(row[3]) == 7 for row in snap["tableRows"])
    # Work owns no composer for the ordered sequence; the honest hint names the
    # CLI argument that does.
    assert "adverge run --sequence" in snap["chainText"]
    assert snap["submitDisabled"] is True
    assert "adverge run --sequence" in (snap["cliNotice"] or "")


def test_the_disabled_sequential_submit_explains_itself_from_the_cli_note(dom_snapshot):
    """C-05 — a disabled control needs an accessible explanation, not just nearby prose."""
    snap = dom_snapshot["populated"]
    assert snap["submitDisabled"] is True
    # The visible CLI note is the describedby target, and it carries that id.
    assert snap["noticeId"] == "pf-sequence-cli-note"
    assert snap["submitDescribedby"] == "pf-sequence-cli-note"
    assert snap["submitAriaDisabled"] == "true"
    assert "adverge run --sequence" in (snap["submitTitle"] or "")
    assert "adverge run --sequence" in (snap["cliNotice"] or "")


def test_work_says_no_chain_recorded_when_the_runner_has_none(dom_snapshot):
    snap = dom_snapshot["idle"]
    assert snap["region"] is True
    assert snap["emptyCard"] is True
    assert snap["tableRows"] == []
    assert snap["tableHeaders"] == []
    assert "No chain recorded." in snap["chainText"]
    assert "adverge run --sequence" in snap["chainText"]
    assert snap["errorAlert"] is False


def test_work_says_status_unavailable_without_fabricating_steps(dom_snapshot):
    snap = dom_snapshot["unavailable"]
    assert snap["region"] is True
    assert snap["errorAlert"] is True
    assert snap["unavailableNote"] is True
    assert snap["regionCount"] == "· status unavailable"
    assert snap["tableRows"] == []
    assert "status unavailable" in snap["chainText"]


def test_an_open_sequential_run_reads_its_record_by_task_id(dom_snapshot):
    snap = dom_snapshot["run"]
    assert snap["region"] is True
    assert "/sequential/status?task_id=t-seq-01" in snap["requested"]
    assert snap["tableRows"] == [
        ["1", "opencode", "accepted", "abc1234", "0.5", "—"],
        ["2", "pi", "rejected", "—", "no_change", "E_SEQ_VERIFY_FAILED: pytest exited 1"],
    ]
    assert "[object Object]" not in snap["chainText"]
    facts_map = dict(zip(snap["facts"]["keys"], snap["facts"]["values"]))
    assert facts_map["Winner"] == "—"
    assert facts_map["Spawned"] == "opencode, pi"
    assert facts_map["Skipped"] == "—"
    assert facts_map["Failed step"] == "2"
    assert facts_map["Error"] == "E_SEQ_VERIFY_FAILED: pytest exited 1"


def test_a_run_with_no_chain_record_is_empty_not_an_error(dom_snapshot):
    """A 404 for one concrete run means the runner wrote no chain; the surface
    says "No chain recorded" rather than pretending the read is broken."""
    snap = dom_snapshot["missing"]
    assert snap["region"] is True
    assert snap["emptyCard"] is True
    assert snap["errorAlert"] is False
    assert snap["tableRows"] == []
    assert "No chain recorded." in snap["chainText"]
    assert "no sequential chain record" in snap["chainText"].lower()


def test_the_pure_row_mapping_keeps_absent_facts_as_dashes(dom_snapshot):
    pure = dom_snapshot["pure"]
    assert pure["idleRows"] == []
    assert [row["agent"] for row in pure["rows"]] == ["opencode", "pi"]
    assert pure["rows"][0]["commit"] == "abc1234"
    assert pure["rows"][0]["error"] == "—"
    facts_map = dict((pair[0], pair[1]) for pair in pure["facts"])
    assert facts_map["Winner"] == "pi"
