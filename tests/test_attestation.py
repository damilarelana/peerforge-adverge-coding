"""Row 8: only an operator-verifiable statement is attested; none is invented."""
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



import base64
import json
import sys
import time
from pathlib import Path

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.integrity import attestation  # noqa: E402

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: E402
    Ed25519PrivateKey,
)


def _signed(private, **overrides):
    statement = {
        "provider": "example-tee",
        "model_digest": "sha256:" + "a" * 64,
        "tee_measurement": "mrenclave:1234",
        "issued_at": time.time(),
        "nonce": "nonce-1",
    }
    statement.update(overrides)
    body = {key: statement[key] for key in attestation.FIELDS
            if key != "signature"}
    signature = private.sign(json.dumps(body, sort_keys=True,
                                        separators=(",", ":")).encode())
    statement["signature"] = base64.b64encode(signature).decode()
    pem = private.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return statement, pem


def test_a_verified_statement_is_attested_and_bound():
    private = Ed25519PrivateKey.generate()
    statement, pem = _signed(private)
    result = attestation.verify_statement(
        statement, pem, expected_model_digest=statement["model_digest"],
        expected_measurement=statement["tee_measurement"])
    assert result["ok"] is True and result["verdict"] == "attested"


def test_missing_self_signed_or_tampered_input_never_passes():
    private = Ed25519PrivateKey.generate()
    statement, pem = _signed(private)
    assert attestation.verify_statement(None, pem)["reason"] == "no_attestation"
    assert attestation.verify_statement(statement, None)["reason"] == "no_operator_key"
    tampered = dict(statement, model_digest="sha256:" + "b" * 64)
    assert attestation.verify_statement(tampered, pem)["verdict"] == "unverified"
    wrong = attestation.verify_statement(
        statement, pem, expected_model_digest="sha256:" + "c" * 64)
    assert wrong["verdict"] == "mismatch"


def test_stale_statements_are_refused():
    private = Ed25519PrivateKey.generate()
    statement, pem = _signed(private, issued_at=time.time() - 4000)
    assert attestation.verify_statement(statement, pem)["reason"] == "expired"
