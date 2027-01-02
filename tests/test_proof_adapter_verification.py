"""Part 51 evidence: a prover exit code is not a proof.

These tests run the real adapter against small prover stubs on ``$PATH`` — no
network, no real Lean/Coq installation. They pin the verified-state contract:

* exit 0 plus ``sorry`` / a real ``axiom`` is ``failed``;
* a clean artifact without a ``#print axioms`` receipt is ``unverifiable``;
* a clean artifact with a receipt is ``proved`` only once the statement matches;
* ``section Axiom`` labels and names containing ``Axiom`` are not findings;
* timeout and spawn failure are reported as themselves;
* a prover-emitted JSON document is recorded as ``structured_result``;
* a legacy checklist ``done`` marker cannot rescue a ``sorry`` artifact.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

import adverge.proof.proof_adapter as proof_adapter
from adverge.proof.proof_adapter import prove, verify_artifacts
from adverge.subsystems.formal_proof import check as formal_proof_check

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "proof"


def _install_prover(tmp_path: Path, monkeypatch, name: str = "fakeprover",
                    body: str = "exit 0") -> str:
    script = tmp_path / name
    script.write_text("#!/bin/sh\nset -eu\n" + body + "\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep
                       + os.environ.get("PATH", ""))
    return name


def _config(name: str) -> dict:
    return {"formal_proof": {"enabled": True, "provers": [name],
                             "ensemble_rule": "all"}}


def _prove(tmp_path: Path, name: str, *, timeout: int = 5, **kwargs):
    return prove("theorem x : True", _config(name),
                 workdir=tmp_path / "work", timeout=timeout, **kwargs)


def test_exit_zero_with_sorry_is_failed(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch)
    result = _prove(tmp_path, name, artifacts=[FIXTURES / "sorry_artifact.lean"])
    assert result["provers"][0]["exit"] == 0          # the prover said 0 ...
    assert result["state"] == "failed"                # ... the artifact says no
    assert result["verified"] is False
    assert result["all_passed"] is False
    assert result["exit_all_passed"] is True
    assert any("sorry" in reason for reason in result["reasons"])
    assert any(finding["kind"] == "disallowed_token"
               for finding in result["blockers"])


def test_exit_zero_with_real_axiom_is_failed(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch)
    result = _prove(tmp_path, name, artifacts=[FIXTURES / "axiom_artifact.lean"])
    assert result["provers"][0]["exit"] == 0
    assert result["state"] == "failed"
    assert result["verified"] is False
    axiom_blockers = [finding for finding in result["blockers"]
                      if finding["kind"] == "axiom_declaration"]
    assert axiom_blockers and axiom_blockers[0]["token"] == "bogus"


def test_clean_artifact_without_receipt_is_unverifiable(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch)
    result = _prove(tmp_path, name,
                    artifacts=[FIXTURES / "clean_no_receipt.lean"])
    assert result["provers"][0]["exit"] == 0
    assert result["state"] == "unverifiable"
    assert result["verified"] is False
    assert result["all_passed"] is False
    assert result["receipt"]["present"] is False
    assert any("no receipt" in reason for reason in result["reasons"])


def test_clean_artifact_with_receipt_is_proved(tmp_path, monkeypatch):
    name = _install_prover(
        tmp_path, monkeypatch,
        body="echo \"'add_comm' depends on axioms: "
             "[propext, Classical.choice, Quot.sound]\" >&2")
    artifact = FIXTURES / "clean_with_receipt.lean"
    result = _prove(tmp_path, name, artifacts=[artifact],
                    expected_statement="a + b = b + a",
                    theorem="add_comm")
    assert result["state"] == "proved"
    assert result["verified"] is True
    assert result["all_passed"] is True
    assert result["reasons"] == []
    assert result["receipt"]["present"] is True
    assert result["receipt"]["axioms"] == ["propext", "Classical.choice",
                                           "Quot.sound"]
    assert result["statement_checked"] is True
    assert result["statement_matches"] is True
    # Artifact path + hash evidence is captured, not just the exit code.
    assert len(result["artifacts"]) == 1
    assert result["artifacts"][0]["sha256"] == hashlib.sha256(
        artifact.read_bytes()).hexdigest()
    assert result["provers"][0]["stdout"] == ""
    assert "add_comm" in result["provers"][0]["stderr"]


def test_configured_receipt_file_satisfies_receipt(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch)
    result = _prove(tmp_path, name,
                    artifacts=[FIXTURES / "clean_no_receipt.lean"],
                    receipt_file=FIXTURES / "receipt.txt",
                    expected_statement="a + b = b + a")
    assert result["state"] == "proved"
    assert result["receipt"]["present"] is True
    assert result["receipt"]["axioms"] == ["propext", "Classical.choice",
                                           "Quot.sound"]


def test_sorry_axiom_in_receipt_is_a_blocker(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch)
    result = _prove(tmp_path, name,
                    artifacts=[FIXTURES / "clean_no_receipt.lean"],
                    receipt_file=FIXTURES / "sorry_receipt.txt")
    assert result["state"] == "failed"
    assert any(finding["kind"] == "disallowed_axiom"
               for finding in result["blockers"])


def test_section_axiom_label_and_axiom_names_are_not_flagged():
    result = verify_artifacts([FIXTURES / "section_axiom.lean"],
                              theorem="Axiom_sound")
    assert result["blockers"] == []
    assert result["state"] == "proved"
    assert result["statement"]["theorem"] == "Axiom_sound"


def test_statement_mismatch_is_rejected(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch)
    result = _prove(tmp_path, name,
                    artifacts=[FIXTURES / "clean_with_receipt.lean"],
                    expected_statement="a + b = b + c")
    assert result["state"] == "failed"
    assert result["statement_checked"] is True
    assert result["statement_matches"] is False
    assert any(finding["kind"] == "statement_mismatch"
               for finding in result["blockers"])
    statement = result["statement"]
    assert statement["expected_sha256"] != statement["declared_sha256"]
    assert statement["declared"] == "a + b = b + a"


def test_timeout_is_reported(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch, body="sleep 3")
    result = _prove(tmp_path, name, timeout=1)
    assert result["state"] == "timeout"
    assert result["verified"] is False
    assert result["provers"][0]["timed_out"] is True
    assert result["provers"][0]["exit"] == 124


def test_spawn_error_is_reported(tmp_path, monkeypatch):
    script = tmp_path / "brokenprover"
    script.write_text("#!/nonexistent/proof-interpreter\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep
                       + os.environ.get("PATH", ""))
    result = _prove(tmp_path, "brokenprover")
    assert result["state"] == "spawn_error"
    assert result["verified"] is False
    assert result["provers"][0]["present"] is True
    assert result["provers"][0]["spawn_error"]


def test_json_prover_output_is_structured_result(tmp_path, monkeypatch):
    payload = {"proved": True, "axioms": ["propext"]}
    name = _install_prover(tmp_path, monkeypatch,
                           body="echo '%s'" % json.dumps(payload))
    result = _prove(tmp_path, name)
    assert result["structured_result"] == payload
    assert result["provers"][0]["structured_result"] == payload


def test_nonzero_exit_is_not_upgraded_by_clean_artifact(tmp_path, monkeypatch):
    name = _install_prover(tmp_path, monkeypatch, body="exit 1")
    result = _prove(tmp_path, name,
                    artifacts=[FIXTURES / "clean_with_receipt.lean"])
    assert result["provers"][0]["exit"] == 1
    # The artifact would verify on its own, but the prover failed.
    assert result["provers"][0]["verification"]["state"] == "proved"
    assert result["state"] == "failed"
    assert result["verified"] is False
    assert any("exited 1" in reason for reason in result["reasons"])


def test_legacy_done_marker_with_sorry_artifact_is_not_proved(tmp_path):
    claim = tmp_path / "claim.txt"
    claim.write_text("- T1: done\n- T2: done\n", encoding="utf-8")
    (tmp_path / "Proof.lean").write_text(
        (FIXTURES / "sorry_artifact.lean").read_text(encoding="utf-8"),
        encoding="utf-8")
    report = formal_proof_check(claim)
    assert report["checklist_verdict"] == "proved"
    assert report["proved"] is False
    assert report["verdict"] != "proved"
    assert report["verdict_derived"] is True
    assert report["verification"]["state"] == "failed"


def test_clean_checklist_with_receipt_derives_proved(tmp_path):
    claim = tmp_path / "claim.txt"
    claim.write_text("- T1: done\n- T2: done\n", encoding="utf-8")
    (tmp_path / "Proof.lean").write_text(
        (FIXTURES / "clean_with_receipt.lean").read_text(encoding="utf-8"),
        encoding="utf-8")
    report = formal_proof_check(claim)
    assert report["checklist_verdict"] == "proved"
    assert report["verification"]["state"] == "proved"
    assert report["proved"] is True
    assert report["verdict"] == "proved"
    assert report["verdict_source"] == "checklist+adapter-verification"


def test_checklist_done_without_artifact_is_not_proved(tmp_path):
    claim = tmp_path / "claim.txt"
    claim.write_text("- T1: done\n- T2: done\n", encoding="utf-8")
    report = formal_proof_check(claim)
    assert report["checklist_verdict"] == "proved"
    # Legacy compatibility field keeps the checklist verdict ...
    assert report["verdict"] == "proved"
    # ... but `proved` requires the adapter's verified state.
    assert report["verification"] is None
    assert report["proved"] is False
    assert "no proof artifact" in report["reason"]


def test_kernel_bypass_marker_is_warning_not_blocker():
    result = verify_artifacts([FIXTURES / "kernel_bypass_artifact.lean"])
    assert result["blockers"] == []
    assert any(finding["kind"] == "kernel_bypass_marker"
               for finding in result["warnings"])
    assert result["state"] == "proved"


def test_tokens_in_comments_are_not_findings():
    result = verify_artifacts([FIXTURES / "comment_artifact.lean"])
    assert result["blockers"] == []
    scan_kinds = {"disallowed_token", "axiom_declaration"}
    assert not [finding for finding in result["findings"]
                if finding["kind"] in scan_kinds]
    assert result["state"] == "proved"


def test_qualified_kernel_bypass_token_is_a_blocker(tmp_path):
    artifact = tmp_path / "Qualified.lean"
    artifact.write_text(
        "theorem t : 1 = 1 := by\n"
        "  exact Lean.ofReduceBool rfl\n"
        "\n#print axioms t\n", encoding="utf-8")
    result = verify_artifacts([artifact])
    assert result["state"] == "failed"
    assert any(finding["kind"] == "disallowed_token"
               and finding["token"] == "ofReduceBool"
               for finding in result["blockers"])


def test_adapter_has_no_network_dependency():
    source = Path(proof_adapter.__file__).read_text(encoding="utf-8")
    assert not re.search(
        r"^\s*(?:import|from)\s+(?:socket|urllib|http|requests|httpx)\b",
        source, flags=re.MULTILINE), "proof adapter must not make network calls"
