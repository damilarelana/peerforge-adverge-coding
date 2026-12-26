"""Rocq4All is the default proof kernel and fails closed when unavailable."""
from __future__ import annotations

import json
from pathlib import Path

from adverge import rocq4all_client
from adverge.proof import proof_adapter
from adverge.proof.proof_adapter import prove

ROOT = Path(__file__).resolve().parents[1]


def test_shipped_formal_proof_uses_rocq4all_by_default():
    shipped = json.loads((ROOT / "adverge" / "config.json").read_text(encoding="utf-8"))
    assert shipped["formal_proof"]["provers"] == ["rocq4all"]
    assert proof_adapter.DEFAULT_PROVERS == ["rocq4all"]


def test_accepted_rocq4all_export_is_a_proved_kernel_receipt(tmp_path, monkeypatch):
    artifact = tmp_path / "proof.ndjson"
    artifact.write_text('{"meta":{}}\n', encoding="utf-8")
    monkeypatch.setattr(rocq4all_client, "status", lambda timeout=2.0: {
        "available": True, "ready": True, "reason": "",
        "url": "http://127.0.0.1:8796", "token_present": True,
        "token_file": "", "health": {}, "schema": rocq4all_client.SCHEMA,
    })
    monkeypatch.setattr(rocq4all_client, "check_file", lambda path, **kw: {
        "schema": "peerforge-rocq4all-service/1", "verdict": "ACCEPT",
        "exit": 0, "accepted": True, "stdout": "ACCEPT\n", "stderr": "",
    })
    result = prove("theorem x : True", {
        "formal_proof": {"enabled": True, "provers": ["rocq4all"],
                         "artifacts": ["*.ndjson"]}},
        workdir=tmp_path)
    assert result["state"] == "proved"
    assert result["verified"] is True
    assert result["receipt"]["present"] is True
    assert result["provers"][0]["verification"]["kernel"] == "rocq4all"


def test_rocq4all_is_ac_mode_configuration_agnostic(tmp_path, monkeypatch):
    shipped = json.loads((ROOT / "adverge" / "config.json").read_text(encoding="utf-8"))
    assert shipped["formal_proof"].get("generation_mode", "") == ""
    modes = list((shipped.get("modes") or {}).keys())
    assert modes and "swarm_solo" in modes and "swarm_convergence" in modes
    artifact = tmp_path / "proof.ndjson"
    artifact.write_text('{"meta":{}}\n', encoding="utf-8")
    monkeypatch.setattr(rocq4all_client, "status", lambda timeout=2.0: {
        "available": True, "ready": True, "reason": "",
        "url": "http://127.0.0.1:8796", "token_present": True,
        "token_file": "", "health": {}, "schema": rocq4all_client.SCHEMA,
    })
    monkeypatch.setattr(rocq4all_client, "check_file", lambda path, **kw: {
        "schema": "peerforge-rocq4all-service/1", "verdict": "ACCEPT",
        "exit": 0, "accepted": True, "stdout": "ACCEPT\n", "stderr": "",
    })
    for mode in modes:
        formal = dict(shipped["formal_proof"])
        formal.update({"enabled": True, "provers": ["rocq4all"],
                       "artifacts": ["*.ndjson"]})
        for generation_mode in ("", mode, "swarm_relay"):
            config = {"mode": mode, "modes": shipped.get("modes", {}),
                      "formal_proof": dict(formal, generation_mode=generation_mode)}
            result = prove("theorem x : True", config, workdir=tmp_path)
            assert result["state"] == "proved", (mode, generation_mode, result.get("reasons"))
            assert result["verified"] is True


def test_default_prover_fails_closed_when_service_is_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(rocq4all_client, "status", lambda timeout=2.0: {
        "available": False, "ready": False, "reason": "service down",
        "url": "http://127.0.0.1:8796", "token_present": False,
        "token_file": "", "health": {}, "schema": rocq4all_client.SCHEMA,
    })
    result = prove("theorem x : True", {"formal_proof": {"enabled": True}},
                   workdir=tmp_path)
    assert result["state"] == "spawn_error"
    assert result["verified"] is False
    row = result["provers"][0]
    assert row["prover"] == "rocq4all"
    assert row["present"] is False
    assert "service unavailable" in " ".join(result["reasons"]).lower()
