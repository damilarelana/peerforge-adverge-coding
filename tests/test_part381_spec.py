"""PART 381 specification integrity — the verified proof pipeline.

PART 381 records the correction of the old proof gate: a prover exit code and a
`done` checklist marker were trusted as proofs. These assertions read the
specification bytes and the shipped code, not a paraphrase:

* the highest Part is 381 and the header build scope includes it;
* the identifier allocation and the next-free cursor are the measured ones
  (PART 382 / INV-5514 / CHK-1043 from this Part's definitions);
* INV-5508..5513 (6) and CHK-1037..1042 (6) are each defined exactly once;
* PART 380 remains historical and is superseded only where PART 381 names it;
* the five explicit states, the `proved` conjunction, the declaration-aware
  scan, the receipt requirement and the statement freeze match the shipped
  adapter;
* the receipt's disallowed-axiom match is case-insensitive by name and last
  segment, and a non-ASCII axiom declaration is a finding;
* the wiring derives the verdict and the VERIFY gate requires the verified
  state, while the optional config keys stay optional and `enabled` stays false;
* the docs state the trust correction and the limits, and the tests run stub
  provers rather than a real Lean/Coq/Isabelle/Agda binary;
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



import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LIVE = CHECKOUT / "design" / "specs" / "peerforge-adverge-v9.10-spec.md"
ARCHIVE = CHECKOUT / "design" / "specs" / "archive" / "peerforge-adverge-v9.10-spec.md"
FIXTURES = ROOT / "tests" / "fixtures" / "proof"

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


def _max_part(scope: str) -> int:
    return max(int(number) for number in PART_HEADING.findall(scope))


def _max_definition(pattern: re.Pattern[str], scope: str) -> int:
    ids = pattern.findall(scope)
    return max(int(re.sub(r"\D", "", ident)) for ident in ids)


def _install_prover(tmp_path: Path, monkeypatch, name: str = "fakeprover",
                    body: str = "exit 0") -> str:
    """A shell stub on ``$PATH`` — no real prover binary is ever started."""
    script = tmp_path / name
    script.write_text("#!/bin/sh\nset -eu\n" + body + "\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep
                       + os.environ.get("PATH", ""))
    return name


def _config(*provers: str, rule: str = "all") -> dict:
    return {"formal_proof": {"enabled": True, "provers": list(provers),
                             "ensemble_rule": rule}}


def test_part_381_is_historical_and_the_header_scope_includes_it():
    assert _max_part(_spec()) >= 381
    header = "\n".join(_spec().splitlines()[:5])
    scope = re.search(r"Parts 0–(\d+)", header)
    assert scope and int(scope.group(1)) >= 381


def test_part_381_keeps_its_identifier_allocation():
    assert "--- END PART 381 ---" in _part_body(381)
    body = _part_body(381)
    assert ("**Identifier allocation:** PART 381; INV-5508..5513 (6); "
            "CHK-1037..1042 (6).") in body
    assert "**Next free:** PART 382 · INV-5514 · CHK-1043." in body


def test_the_cursor_moved_past_part_381():
    assert _max_part(_spec()) >= 382
    assert _max_definition(INV_DEF, _spec()) >= 5513
    assert _max_definition(CHK_DEF, _spec()) >= 1042


def test_inv_5508_5513_are_each_defined_exactly_once():
    body = _part_body(381)
    for number in range(5508, 5514):
        rows = re.findall(r"^\|\s*INV-%d\s*\|" % number, body, re.M)
        assert len(rows) == 1, (number, len(rows))


def test_chk_1037_1042_are_each_defined_exactly_once():
    body = _part_body(381)
    for number in range(1037, 1043):
        rows = re.findall(r"^\|\s*CHK-%d\s*\|" % number, body, re.M)
        assert len(rows) == 1, (number, len(rows))


def test_part_380_is_historical_and_superseded_only_where_named():
    body_380 = _part_body(380)
    body_381 = _part_body(381)
    # PART 380's own bytes keep its cursor; it was not rewritten in place.
    assert "**Next free:** PART 381 · INV-5508 · CHK-1037." in body_380
    assert "# PART 381" not in body_380
    # PART 381 names every trust statement it supersedes.
    for named in ("§51.2", "PROOF-2", "PROOF-3", "§23.1", "§23.3",
                  "T-PROOF-01", "T-PROOF-02", "§3.7"):
        assert named in body_381, named
    assert "SUPERSEDES" in body_381 and "nothing else" in body_381


def test_the_old_trust_defect_and_its_regression_tests_are_recorded(tmp_path):
    body = _part_body(381)
    for anchor in ("all_passed", "exit_all_passed", "done` checklist",
                   "verdict", "verdict_derived", "never upgrade",
                   "clean scan is not a correctness proof"):
        assert anchor in body, anchor
    regression = ROOT / "tests" / "test_proof_adapter_verification.py"
    assert regression.is_file()
    source = regression.read_text(encoding="utf-8")
    for name in ("test_exit_zero_with_sorry_is_failed",
                 "test_nonzero_exit_is_not_upgraded_by_clean_artifact",
                 "test_legacy_done_marker_with_sorry_artifact_is_not_proved",
                 "test_checklist_done_without_artifact_is_not_proved"):
        assert "def %s(" % name in source, name

    from adverge.subsystems.formal_proof import check as formal_proof_check

    claim = tmp_path / "claim.txt"
    claim.write_text("- T1: done\n- T2: done\n", encoding="utf-8")
    (tmp_path / "Proof.lean").write_text(
        (FIXTURES / "sorry_artifact.lean").read_text(encoding="utf-8"),
        encoding="utf-8")
    report = formal_proof_check(claim)
    assert report["checklist_verdict"] == "proved"
    assert report["verdict"] == "open" and report["verdict_derived"] is True
    assert report["proved"] is False
    assert report["verification"]["state"] == "failed"
    # The legacy compatibility field is retained for the no-artifact path; it
    # is marked derived and no new caller may read it as a proof.
    (tmp_path / "Proof.lean").unlink()
    legacy = formal_proof_check(claim)
    assert legacy["verdict"] == "proved" and legacy["verdict_derived"] is True
    assert legacy["proved"] is False and legacy["verification"] is None


def test_the_explicit_state_vocabulary_matches_the_shipped_adapter(tmp_path,
                                                                  monkeypatch):
    from adverge.proof import proof_adapter as adapter

    assert adapter._STATE_PRIORITY == ("spawn_error", "timeout", "failed",
                                       "unverifiable")
    # Non-proof states are reported as themselves.
    timed = adapter.prove("theorem x : True",
                          _config(_install_prover(tmp_path, monkeypatch,
                                                  body="sleep 3")),
                          workdir=tmp_path / "timeout", timeout=1)
    assert timed["state"] == "timeout" and timed["verified"] is False
    assert timed["provers"][0]["timed_out"] is True
    missing = adapter.prove("theorem x : True",
                            _config("definitely-not-a-prover"),
                            workdir=tmp_path / "missing")
    assert missing["state"] == "spawn_error" and missing["verified"] is False
    assert missing["provers"][0]["spawn_error"]


def test_proved_requires_exit_zero_receipt_and_clean_blockers(tmp_path,
                                                              monkeypatch):
    from adverge.proof.proof_adapter import prove, verify_artifacts

    clean = verify_artifacts([FIXTURES / "clean_with_receipt.lean"],
                             expected_statement="a + b = b + a")
    assert clean["state"] == "proved"
    assert clean["verified"] is True and clean["proved"] is True
    no_receipt = verify_artifacts([FIXTURES / "clean_no_receipt.lean"])
    assert no_receipt["state"] == "unverifiable"
    assert any("no receipt" in reason for reason in no_receipt["reasons"])

    name = _install_prover(tmp_path, monkeypatch, body="exit 1")
    failed = prove("theorem x : True", _config(name),
                   workdir=tmp_path / "work", timeout=5,
                   artifacts=[FIXTURES / "clean_with_receipt.lean"])
    assert failed["provers"][0]["exit"] == 1
    assert failed["provers"][0]["verification"]["state"] == "proved"
    assert failed["state"] == "failed" and failed["verified"] is False
    # A clean artifact never upgrades a non-zero prover exit, and the raw exit
    # measurement stays available separately from the derived `all_passed`.
    assert failed["exit_all_passed"] is False
    assert failed["all_passed"] is False


def test_the_artifact_scan_is_declaration_aware_and_strips_comments(tmp_path):
    from adverge.proof.proof_adapter import verify_artifacts

    comments = verify_artifacts([FIXTURES / "comment_artifact.lean"],
                                theorem="clean")
    assert comments["state"] == "proved" and comments["blockers"] == []
    section = verify_artifacts([FIXTURES / "section_axiom.lean"],
                               theorem="Axiom_sound")
    assert section["state"] == "proved" and section["blockers"] == []
    assert section["statement"]["theorem"] == "Axiom_sound"

    # A token inside a string literal is not code either.
    stringy = tmp_path / "Stringy.lean"
    stringy.write_text('theorem safe : True := by\n  exact foo "sorry"\n'
                       '#print axioms safe\n', encoding="utf-8")
    assert verify_artifacts([stringy])["blockers"] == []

    axiom = verify_artifacts([FIXTURES / "axiom_artifact.lean"],
                             theorem="uses_bogus")
    assert axiom["state"] == "failed"
    assert [finding["token"] for finding in axiom["blockers"]] == ["bogus"]
    qualified = tmp_path / "Qualified.lean"
    qualified.write_text("theorem t : 1 = 1 := by\n"
                         "  exact Lean.ofReduceBool rfl\n\n#print axioms t\n",
                         encoding="utf-8")
    assert verify_artifacts([qualified])["state"] == "failed"
    assert verify_artifacts([qualified])["blockers"][0]["token"] == "ofReduceBool"

    # Kernel-bypass markers are warnings, never blockers.
    warned = verify_artifacts([FIXTURES / "kernel_bypass_artifact.lean"],
                              theorem="warned")
    assert warned["state"] == "proved" and warned["blockers"] == []
    assert warned["warnings"][0]["kind"] == "kernel_bypass_marker"

    # The declaration regex accepts a non-ASCII name, so a unicode-named axiom
    # cannot slip past the scan (regression for the PART 381 correction).
    unicode_axiom = tmp_path / "UnicodeAxiom.lean"
    unicode_axiom.write_text("axiom \u03b1 : 1 = 1\n\ntheorem t : 1 = 1 := \u03b1\n"
                             "\n#print axioms t\n", encoding="utf-8")
    caught = verify_artifacts([unicode_axiom])
    assert caught["state"] == "failed"
    assert caught["blockers"][0]["kind"] == "axiom_declaration"
    assert caught["blockers"][0]["token"] == "\u03b1"


def test_the_receipt_blocks_sorryax_and_trust_axioms_by_name(tmp_path,
                                                             monkeypatch):
    from adverge.proof.proof_adapter import prove, verify_artifacts

    artifact = FIXTURES / "clean_no_receipt.lean"
    configured = verify_artifacts([artifact],
                                  receipt_file=FIXTURES / "receipt.txt")
    assert configured["state"] == "proved"
    assert configured["receipt"]["present"] is True
    assert configured["receipt"]["axioms"] == ["propext", "Classical.choice",
                                               "Quot.sound"]
    sorry = verify_artifacts([artifact],
                             receipt_file=FIXTURES / "sorry_receipt.txt")
    assert sorry["state"] == "failed"
    assert any(finding["kind"] == "disallowed_axiom"
               for finding in sorry["blockers"])

    for label, receipt in (
        ("ofReduceBool", "[ofReduceBool]"),
        ("Lean.ofReduceBool", "[Lean.ofReduceBool]"),
        ("MyAxiom", "[MyAxiom]"),
    ):
        path = tmp_path / ("receipt_%s.txt" % label.replace(".", "_"))
        path.write_text("'theorem' depends on axioms: %s" % receipt,
                        encoding="utf-8")
        result = verify_artifacts([artifact], receipt_file=path,
                                  disallowed_axioms=["MyAxiom"])
        assert result["state"] == "failed", label
        assert any(finding["kind"] == "disallowed_axiom"
                   for finding in result["blockers"]), label

    # The configured receipt file is operator-supplied evidence: when it carries
    # no printable axiom names the result is a proved state with a warning, and
    # the missing receipt alone is `unverifiable`.
    name = _install_prover(tmp_path, monkeypatch, body="exit 0")
    (tmp_path / "junk_receipt.txt").write_text("operator attestation\n",
                                               encoding="utf-8")
    proved_without_names = prove(
        "theorem x : True", _config(name), workdir=tmp_path / "w2",
        timeout=5, artifacts=[FIXTURES / "clean_no_receipt.lean"],
        receipt_file=tmp_path / "junk_receipt.txt")
    assert proved_without_names["state"] == "proved"
    assert any(warning["kind"] == "receipt_names_not_captured"
               for warning in proved_without_names["warnings"])
    assert proved_without_names["receipt"]["names_captured"] is False


def test_statement_fidelity_freezes_canonical_hashes_and_rejects_mismatch(
        tmp_path, monkeypatch):
    from adverge.proof.proof_adapter import prove, verify_artifacts

    pinned = verify_artifacts([FIXTURES / "clean_with_receipt.lean"],
                              expected_statement='  "a   +  b = b + a."  ')
    assert pinned["state"] == "proved"
    statement = pinned["statement"]
    assert statement["expected"] == "a + b = b + a"
    assert statement["declared"] == "a + b = b + a"
    assert statement["expected_sha256"] == statement["declared_sha256"]
    assert statement["checked"] is True and statement["matches"] is True
    assert statement["expected_sha256"] == hashlib.sha256(
        b"a + b = b + a").hexdigest()

    mismatch = verify_artifacts([FIXTURES / "clean_with_receipt.lean"],
                                expected_statement="a + b = b + c")
    assert mismatch["state"] == "failed"
    assert mismatch["statement"]["checked"] is True
    assert mismatch["statement"]["matches"] is False
    assert mismatch["statement"]["expected_sha256"] != \
        mismatch["statement"]["declared_sha256"]
    assert any(finding["kind"] == "statement_mismatch"
               for finding in mismatch["blockers"])
    assert any("mismatch" in reason for reason in mismatch["reasons"])

    unchecked = verify_artifacts([FIXTURES / "clean_with_receipt.lean"])
    assert unchecked["state"] == "proved"
    assert unchecked["statement"]["checked"] is False
    assert unchecked["statement"]["matches"] is None


def test_the_structured_result_is_recorded_or_explicitly_null(tmp_path,
                                                              monkeypatch):
    from adverge.proof.proof_adapter import prove

    payload = {"proved": True, "axioms": ["propext"]}
    noisy = _install_prover(tmp_path, monkeypatch, name="jsonprover",
                            body="echo '%s'" % json.dumps(payload))
    result = prove("theorem x : True", _config(noisy),
                   workdir=tmp_path / "json", timeout=5)
    assert result["structured_result"] == payload
    assert result["provers"][0]["structured_result"] == payload
    # A prover-emitted JSON claim is recorded, never trusted as the verdict.
    assert result["verified"] is False

    quiet = _install_prover(tmp_path, monkeypatch, name="quietprover",
                            body="exit 0")
    silent = prove("theorem x : True", _config(quiet),
                   workdir=tmp_path / "quiet", timeout=5)
    assert silent["structured_result"] is None
    assert silent["provers"][0]["structured_result"] is None


def test_the_ensemble_rule_aggregates_per_prover_states(tmp_path, monkeypatch):
    from adverge.proof import proof_adapter as adapter
    from adverge.proof.proof_adapter import prove

    assert adapter._ensemble_state([{"state": "proved"},
                                    {"state": "failed"}], "all") == "failed"
    assert adapter._ensemble_state([{"state": "proved"},
                                    {"state": "failed"}], "any") == "proved"
    assert adapter._ensemble_state([{"state": "proved"},
                                    {"state": "spawn_error"}], "all") == \
        "spawn_error"
    assert adapter._ensemble_state([{"state": "proved"},
                                    {"state": "timeout"}], "all") == "timeout"
    assert adapter._ensemble_state([], "all") == "failed"

    good = _install_prover(tmp_path, monkeypatch, name="goodprover")
    bad = _install_prover(tmp_path, monkeypatch, name="badprover",
                          body="exit 1")
    artifacts = [FIXTURES / "clean_with_receipt.lean"]
    all_rule = prove("theorem x : True", _config(good, bad, rule="all"),
                     workdir=tmp_path / "all", timeout=5, artifacts=artifacts)
    assert all_rule["state"] == "failed" and all_rule["verified"] is False
    any_rule = prove("theorem x : True", _config(good, bad, rule="any"),
                     workdir=tmp_path / "any", timeout=5, artifacts=artifacts)
    assert any_rule["state"] == "proved" and any_rule["verified"] is True


def test_the_verify_gate_requires_the_verified_state(tmp_path, monkeypatch):
    import adverge.proof.proof_adapter as adapter
    import adverge.phases.verify as verify_module

    claim = tmp_path / "claim.txt"
    claim.write_text("- T1: done\n", encoding="utf-8")
    config = {"formal_proof": {"enabled": True}}
    monkeypatch.setattr(adapter, "prove", lambda *a, **k: {
        "state": "proved", "verified": True, "all_passed": True})
    assert verify_module._proof(tmp_path, config, tmp_path) == (True, True)
    monkeypatch.setattr(adapter, "prove", lambda *a, **k: {
        "state": "proved", "verified": False, "all_passed": True})
    assert verify_module._proof(tmp_path, config, tmp_path) == (False, True)
    for state in ("failed", "unverifiable", "timeout", "spawn_error"):
        monkeypatch.setattr(adapter, "prove", lambda *a, _s=state, **k: {
            "state": _s, "verified": False, "all_passed": True})
        assert verify_module._proof(tmp_path, config, tmp_path) == (False, True)
    # Disabled (the default) means "not required", not "passed".
    assert verify_module._proof(tmp_path, {}, tmp_path) == (True, False)
    assert 'proof_all_passed' in verify_module.VER_KEYS
    source = (ROOT / "adverge" / "phases" / "verify.py").read_text(encoding="utf-8")
    assert 'outcome.get("state") == "proved"' in source
    assert 'outcome.get("verified") is True' in source


def test_proof_detail_names_what_was_checked_and_why_it_is_open(tmp_path, monkeypatch):
    """A boolean is not a checked-state; the record keeps the adapter's facts."""
    from adverge.proof import proof_adapter as adapter
    import adverge.phases.verify as verify_module

    claim = tmp_path / "claim.txt"
    claim.write_text("- T1: done\n", encoding="utf-8")
    config = {"formal_proof": {"enabled": True}}
    monkeypatch.setattr(adapter, "prove", lambda *a, **k: {
        "state": "unverifiable", "verified": False, "all_passed": False,
        "statement_checked": True, "statement_matches": True,
        "receipt": {"present": False}, "reasons": ["no receipt for main theorem"],
    })
    detail = {}
    assert verify_module._proof(tmp_path, config, tmp_path, detail=detail) == (False, True)
    assert detail["state"] == "unverifiable"
    assert detail["verified"] is False
    assert detail["statement_checked"] is True
    assert detail["receipt_present"] is False
    assert detail["reasons"] == ["no receipt for main theorem"]

    detail = {}
    assert verify_module._proof(tmp_path, {}, tmp_path, detail=detail) == (True, False)
    assert detail["state"] == "not_required"
    assert detail["required"] is False


def test_the_optional_config_keys_are_optional_and_disabled_by_default(tmp_path):
    from adverge.config_loader import DEFAULTS
    from adverge.proof.proof_adapter import prove

    assert DEFAULTS["formal_proof"]["enabled"] is False
    shipped = json.loads((ROOT / "adverge" / "config.json").read_text(
        encoding="utf-8"))
    formal = shipped["formal_proof"]
    assert formal["enabled"] is False
    assert formal["main_theorem"] == ""
    assert formal["expected_statement"] == ""
    assert formal["receipt_file"] == ""
    assert formal["artifacts"] == []
    assert formal["disallowed_axioms"] == ["sorryAx"]
    # A minimal config (only `enabled`) still runs: every extra key is optional.
    minimal = prove("theorem x : True", {"formal_proof": {"provers": []}},
                    workdir=tmp_path / "minimal")
    assert minimal["state"] == "failed"
    assert minimal["verified"] is False

    body = _part_body(381)
    for key in ("main_theorem", "expected_statement", "receipt_file",
                "artifacts", "disallowed_axioms"):
        assert key in body, key


def test_the_docs_state_the_trust_correction_and_its_limits():
    body = _part_body(381)
    for anchor in ("clean scan is not a correctness proof", "stub prover",
                   "non-recursive", "ensemble_rule", "heuristic",
                   "not a Lean front-end", "no real Lean"):
        assert anchor in body, anchor

    readme_path = CHECKOUT / "README.md"
    if readme_path.is_file():
        readme = readme_path.read_text(encoding="utf-8")
        if "A PROOF pass is not a prover exit code" in readme:
            assert "#print axioms" in readme
    capabilities = (ROOT / "docs" / "CAPABILITIES.md").read_text(
        encoding="utf-8")
    assert "A prover exit code 0 is not a pass" in capabilities
    assert "declaration-aware" in capabilities
    assert "receipt is what makes a PROOF pass" in capabilities
    overview = (ROOT / "docs" / "FEATURE_OVERVIEW_v98.md").read_text(
        encoding="utf-8")
    assert "A prover exit 0 is not a pass" in overview
    assert "clean token scan is not a correctness proof" in overview


def test_the_tests_run_stub_provers_only():
    fixtures = sorted(path.name for path in FIXTURES.iterdir() if path.is_file())
    assert fixtures == ["axiom_artifact.lean", "clean_no_receipt.lean",
                        "clean_with_receipt.lean", "comment_artifact.lean",
                        "kernel_bypass_artifact.lean", "receipt.txt",
                        "section_axiom.lean", "sorry_artifact.lean",
                        "sorry_receipt.txt"]
    regression = (ROOT / "tests" / "test_proof_adapter_verification.py").read_text(
        encoding="utf-8")
    assert "#!/bin/sh" in regression
    assert 'monkeypatch.setenv("PATH"' in regression
    assert '"provers": ["lean"' not in regression
    assert '"provers": ["coq"' not in regression
    assert '"provers": ["isabelle"' not in regression


def test_the_default_artifact_discovery_is_non_recursive(tmp_path):
    from adverge.proof import proof_adapter as adapter

    top = tmp_path / "top.lean"
    top.write_text("theorem top : True := trivial\n", encoding="utf-8")
    nested = tmp_path / "sub" / "deep.lean"
    nested.parent.mkdir()
    nested.write_text("theorem deep : True := trivial\n", encoding="utf-8")
    discovered = adapter._artifact_paths(tmp_path, None, None)
    names = {path.name for path in discovered}
    assert names == {"top.lean"}
    assert adapter._artifact_paths(tmp_path, [nested], None) == [nested]
    # The scan hashes what it reads, so the evidence is path plus SHA-256.
    hashed = adapter._hash_paths([top])
    assert hashed[0]["sha256"] == hashlib.sha256(top.read_bytes()).hexdigest()


def test_the_archive_copy_is_the_same_build_record():
    assert ARCHIVE.is_file(), "the frozen archive copy is missing"
    assert LIVE.read_bytes() == ARCHIVE.read_bytes(), (
        "the archive copy of the specification is not byte-identical to the live "
        "one; resync design/specs/archive/peerforge-adverge-v9.10-spec.md"
    )


def test_the_appended_part_contains_no_placeholder_token():
    body = _part_body(381)
    match = PLACEHOLDER.search(body)
    assert match is None, "placeholder token %r at %d" % (
        match.group(0) if match else "", match.start() if match else -1)
