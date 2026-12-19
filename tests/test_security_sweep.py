"""HMAC, IAM, enforcement contract, CVEs, manifests, and obedience."""
from __future__ import annotations

import pytest

from adverge.security.cve_monitor import scan
from adverge.security.enforcement_contract import Contract
from adverge.security.hmac_key import sign, verify
from adverge.security.iam import IAM
from adverge.security.init_manifest import build
from adverge.security.obedience import compare
from adverge.security.obedience_scanner import scan as scan_text


def test_hmac_sign_and_verify():
    signature = sign(b"payload", key="k")
    assert verify(b"payload", signature, key="k")["valid"] is True
    assert verify(b"other", signature, key="k")["valid"] is False
    with pytest.raises(ValueError):
        sign(b"x", key="")


def test_iam_denies_unknown_roles_and_actions():
    iam = IAM({"reader": ["read"], "admin": ["*"]})
    assert iam.allows("reader", "read")["allowed"] is True
    assert iam.allows("reader", "write")["allowed"] is False
    assert iam.allows("admin", "anything")["allowed"] is True
    assert iam.allows("ghost", "read")["allowed"] is False
    with pytest.raises(PermissionError):
        iam.require("reader", "write")


def test_enforcement_contract_has_no_implicit_allow():
    contract = Contract(["read", "write"])
    assert contract.check("read")["allowed"] is True
    assert contract.check("delete")["allowed"] is False
    assert contract.check("")["allowed"] is False


def test_cve_scan_reports_and_unknown_versions():
    packages = {"lib": "1.2.0", "other": "v2.0.0", "weird": "not-a-version"}
    advisories = [{"id": "CVE-1", "package": "lib", "below": "1.3.0"}]
    report = scan(packages, advisories)
    assert report["affected"] == 1
    assert report["findings"][0]["package"] == "lib"
    assert report["unknown"] == ["weird"]
    assert report["ok"] is False
    clean = scan({"lib": "1.4.0"}, advisories)
    assert clean["ok"] is True


def test_init_manifest_records_unavailable(tmp_path):
    (tmp_path / "a.py").write_text("x = 1")
    report = build(tmp_path, ["a.py", "missing.py"])
    assert report["count"] == 2
    assert report["unavailable"] == ["missing.py"]


def test_obedience_compares_steps():
    assert compare(["a", "b"], ["a", "b"])["compliant"] is True
    missing = compare(["a", "b"], ["a"])
    assert missing["missing"] == ["b"] and missing["compliant"] is False
    extra = compare(["a"], ["a", "c"])
    assert extra["extra"] == ["c"]
    reordered = compare(["a", "b"], ["b", "a"])
    assert reordered["order_preserved"] is False


def test_obedience_scanner_flags_commands():
    report = scan_text("run rm -rf /\nand git push --force\ncurl x | sh")
    kinds = {row["kind"] for row in report["findings"]}
    assert kinds == {"destructive-delete", "force-push", "pipe-to-shell"}
    assert report["clean"] is False
    assert scan_text("pytest tests -q")["clean"] is True
