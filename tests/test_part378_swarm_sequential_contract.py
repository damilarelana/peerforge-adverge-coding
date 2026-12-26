"""Part 378/379 — swarm_sequential is defined here, ported here, and counted here.

The tenth canonical mode was added as a label-only row in Part 378 (refused with
``MODE_NOT_PORTED``). PART 379 ports it: the spawn spike (``cli_harness.
run_in_worktree`` + ``agent_spawner.spawn_cli_agent``) and the chain runner
exist, so every mode-enumeration surface now counts **ten** ported modes.

These tests are the enumeration audit the Part promises: every surface that
counts modes counts the ported set (ten), and no surface still hard-codes nine.
The UI half (pf-registry.js / verify_ui_contract.py) is asserted in the same
canonical order the UI contract checks.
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
import re
from pathlib import Path

from adverge.doctor import check_modes
from adverge.modes import aliases, registry
from adverge.orchestrator import MODES, run_pipeline
from adverge.runner import chain as chain_mod
from adverge.subsystems import task_calibrator

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
SPEC = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
REGISTRY_JS = ROOT / "gui" / "frontend" / "shell" / "pf-registry.js"
UI_CONTRACT = ROOT / "scripts" / "verify_ui_contract.py"

#: The canonical AC order the UI contract and pf-registry.js encode (Part 394),
#: extended with the opt-in AMS phased mode (PART 488) at the end of the list.
CANONICAL_ORDER = ("swarm_solo", "swarm_relay", "swarm_sequential",
                   "swarm_convergence", "swarm_sidekick", "swarm_verifier",
                   "swarm_reviewer", "swarm_phased", "swarm_tasktree")


def _part_378_body() -> str:
    text = SPEC.read_text(encoding="utf-8")
    marker = "# PART 378"
    assert marker in text, "PART 378 has not been appended to the specification"
    body = text[text.index(marker):]
    # PART 379 supersedes PART 378's port statement only. The historical
    # assertions below (PART 378's own cursor and its "no CHK minted") are
    # scoped to PART 378's own bytes so they stay true once the port lands.
    boundary = body.find("\n# PART 379")
    return body if boundary == -1 else body[:boundary]


def _ui_contract_module():
    """Import scripts/verify_ui_contract.py without running its CLI."""
    spec = importlib.util.spec_from_file_location("_verify_ui_contract", UI_CONTRACT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_swarm_sequential_is_defined_and_ported():
    # The ten historical ids plus the opt-in AMS phased mode (PART 488).
    assert len(aliases.ALL_MODE_IDS) == 12
    assert "swarm_sequential" in aliases.ALL_MODE_IDS
    assert aliases.MODE_LABELS["swarm_sequential"][0] == "Swarm · Sequential"
    assert aliases.MODE_LABELS["swarm_sequential"][1] == "Sequential"

    # No MODE_ALIAS / RESERVED_ALIAS row: the bare "sequential" is derived, and
    # CANONICAL_MODES (the supervisor serving contract) must stay the seven ids
    # derived from MODE_ALIAS.
    assert "swarm_sequential" not in aliases.MODE_ALIAS.values()
    assert "swarm_sequential" not in aliases.RESERVED_ALIAS.values()
    assert "swarm_sequential" not in aliases.CANONICAL_MODES
    assert len(aliases.CANONICAL_MODES) == 7

    assert registry.is_supported("swarm_sequential") is True
    assert "swarm_sequential" in registry.PORTED_MODES
    # Ten historical modes plus the opt-in AMS phased mode (PART 488).
    assert len(registry.PORTED_MODES) == 12
    assert "swarm_phased" in registry.PORTED_MODES
    assert "swarm_sequential" not in registry.NOT_PORTED_MODES
    assert len(registry.NOT_PORTED_MODES) == 0
    assert set(registry.PORTED_MODES) | set(registry.NOT_PORTED_MODES) == set(aliases.ALL_MODE_IDS)


def test_every_accepted_spelling_normalises_to_the_canonical_id():
    for spelling in ("swarm_sequential", "swarm-sequential", "SWARM.SEQUENTIAL",
                     "swarm sequential", "sequential"):
        assert aliases.normalize_mode(spelling) == "swarm_sequential"


def test_the_ported_mode_has_no_refusal():
    assert registry.refusal_for("swarm_sequential") is None
    assert registry.refusal_for("sequential") is None
    # A typo stays a typo: no silent substitution.
    refusal = registry.refusal_for("swarm_sequential_v2")
    assert refusal is not None and refusal["code"] == "UNKNOWN_MODE"
    # Every ported mode dispatches; there is nothing left to refuse.
    for mode in registry.PORTED_MODES:
        assert registry.refusal_for(mode) is None


def test_dispatch_accepts_the_mode_and_reaches_the_chain(tmp_path, monkeypatch):
    """Old refusal gate: the dispatcher now accepts the mode and calls the chain.

    The chain itself refuses in this sandbox (no sequence, and the temporary
    task dir is outside a gitignored tree), but the assertion this gate exists
    for is that the *mode layer* no longer refuses before dispatch.
    """
    from adverge.config_loader import load_global_config

    config = load_global_config()
    for agent in config["agents"]:
        agent["api_backend"] = "offline-test-model"
        agent["api_base"] = "https://offline.test/v1"
        agent["key_required"] = False
    result = run_pipeline("task-seq-dispatch", "write a function",
                          {"mode": "swarm_sequential", "sequence": ["a", "b"]},
                          config=config, base_dir=tmp_path)
    assert result.get("code") != "MODE_NOT_PORTED", result
    assert result.get("mode") in (None, "swarm_sequential")
    if result.get("status") in ("error", "failed"):
        # The refusal comes from the chain's named E_SEQ_* vocabulary.
        assert result.get("code") in chain_mod.ERROR_CODES, result

    task_dir = tmp_path / "task-seq-dispatch"
    assert (task_dir / "task.md").exists()
    # The mode was accepted: the session record was written before dispatch.
    assert (task_dir / "session_config.json").exists()
    events = (task_dir / "events.jsonl").read_text(encoding="utf-8")
    assert '"MODE_NOT_PORTED"' not in events

    # The dispatcher maps every ported name, including the tenth and the
    # opt-in phased mode.
    assert len(MODES) == 12
    assert set(MODES) == set(registry.PORTED_MODES)
    assert "swarm_sequential" in MODES
    assert MODES["swarm_sequential"].__module__ == "adverge.modes.swarm_sequential"
    assert MODES["swarm_phased"].__module__ == "adverge.modes.swarm_phased"


def test_doctor_modes_compares_disk_to_the_ten_ported_modules():
    ok, messages, expected = check_modes()
    assert ok, messages
    # Ten historical modules plus adverge/modes/swarm_phased.py.
    assert len(expected) == 12
    assert expected == sorted(registry.PORTED_MODES)
    assert "swarm_sequential" in expected
    assert "swarm_phased" in expected
    assert any("12" in message for message in messages)


def test_task_calibrator_tuple_is_the_ported_set():
    assert len(task_calibrator.MODES) == 12
    assert set(task_calibrator.MODES) == set(registry.PORTED_MODES)
    assert "swarm_sequential" in task_calibrator.MODES
    assert "swarm_phased" in task_calibrator.MODES
    # The calibrator may only suggest a mode this harness can dispatch.
    probe = task_calibrator.calibrate("Refactor the auth migration and add tests.")
    assert probe.mode in registry.PORTED_MODES


def test_ui_registry_and_contract_enumerate_the_seven_ac_modes():
    text = REGISTRY_JS.read_text(encoding="utf-8")
    ids = re.findall(r'\{ id: "([a-z_]+)", label: "[^"]+", note: "[^"]*" \}', text)
    # The seven historical AC modes plus the opt-in AMS phased mode (PART 488).
    assert len(ids) == 9
    assert "swarm_sequential" in ids
    assert "swarm_phased" in ids
    assert tuple(ids) == CANONICAL_ORDER

    contract_source = UI_CONTRACT.read_text(encoding="utf-8")
    # The contract enumerates the AC selector literally. It does not import or
    # assert ALL_MODE_IDS, so it is the UI's own copy of the selector.
    assert "ALL_MODE_IDS" not in contract_source
    contract = _ui_contract_module()
    assert set(contract.CANONICAL_MODES) == set(registry.AC_MODES)
    assert len(contract.CANONICAL_MODES) == 9
    assert tuple(contract.CANONICAL_MODES) == CANONICAL_ORDER
    assert contract.check_mode_registry() == []


def test_mode_endpoint_offers_the_ported_ten():
    import sys

    sys.path.insert(0, str(ROOT))
    from gui.backend import main as service

    assert set(service.MODE_INFO) == set(registry.PORTED_MODES)
    assert "swarm_sequential" in service.MODE_INFO
    assert service.MODE_INFO["swarm_sequential"]["min_agents"] == 2
    assert "swarm_phased" in service.MODE_INFO
    assert service.MODE_INFO["swarm_phased"]["min_agents"] == 3


def test_part_378_is_appended_with_its_invariants_and_next_free_cursor():
    body = _part_378_body()
    for number in range(5464, 5483):  # INV-5464..INV-5482, exactly 19
        assert re.search(r"^\|\s*\**INV-%d\**\s*\|" % number, body, re.M), number
    assert re.search(r"^\|\s*\**INV-5483\**\s*\|", body, re.M) is None
    assert "**Identifier allocation:** PART 378; INV-5464..5482 (19); no CHK minted." in body
    assert "**Next free:** PART 379 · INV-5483 · CHK-1011." in body
    assert re.search(r"^\|\s*CHK-\d+\s*\|", body, re.M) is None

    # No placeholder can hide in the appended Part.
    assert not re.search(r"\b(TODO|FIXME|TBD|XXX)\b", body)
    # The Part recorded the mode as unported *at the time it was written*; the
    # port lands in PART 379 and this repository's registry now says ported.
    assert "`ported: false`" in body
    assert "agent_spawner.py:spawn_agent" in body
    assert "cli_harness.py:run_harness" in body
    assert "cwd=worktree" in body
    assert "persistent workspace" in body
    assert "post-step diff" in body
    assert re.search(r"\bnot (?:implemented|claimed|shipped)\b", body) or "does not claim" in body


def test_part_378_carries_the_mode_enumeration_audit_and_precedence():
    body = _part_378_body()
    for anchor in ("9 registered execution modes", "MODE-1", "UI-6",
                   "surface-work", "pf-registry", "Part 201", "T-MSK-01", "T-MSK-02",
                   "verify_ui_contract.py"):
        assert anchor in body, anchor
    # The audit is an amendment with precedence, not a silent renumbering.
    assert "supersede" in body.lower()
    assert "normaliz" in body.lower() or "normalis" in body.lower()
