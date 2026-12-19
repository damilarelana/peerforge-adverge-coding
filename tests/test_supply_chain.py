"""Supply-chain gate tests (Part 206)."""
from __future__ import annotations

import hashlib

import pytest

from adverge.security.supply_chain import (SupplyChainError, check_hashes,
                                          check_requirements, enforce,
                                          scan_secrets)


def test_requirements_must_be_exactly_pinned():
    good = check_requirements("requests==2.32.3\nflask==3.0.0 ; python_version >= '3.9'\n")
    assert good.ok is True and good.determined is True and good.findings == []
    bad = check_requirements("# comment\nrequests>=2.0\nflask~=3.0\n"
                             "git+https://example.org/x.git\n-r base.txt\n")
    problems = [row["problem"] for row in bad.findings]
    assert problems.count("not pinned with ==") == 3
    assert "option line" in problems
    assert bad.ok is False


def test_artifact_hashes_are_verified(tmp_path):
    target = tmp_path / "a.txt"
    target.write_text("hello", encoding="utf-8")
    digest = hashlib.sha256(b"hello").hexdigest()
    assert check_hashes({"a.txt": digest}, base=str(tmp_path)).ok is True
    mismatch = check_hashes({"a.txt": "0" * 64}, base=str(tmp_path))
    assert mismatch.ok is False and mismatch.findings[0]["problem"] == "hash mismatch"
    missing = check_hashes({"absent.txt": digest}, base=str(tmp_path))
    assert missing.ok is False and missing.determined is False


def test_secret_scan_redacts_and_enforce_raises():
    text = ('ok line\n'
            'api_key = "abcdefghijklmnopqrstuvwxyz123456"\n'
            '-----BEGIN PRIVATE KEY-----\n')
    report = scan_secrets(text)
    assert report.ok is False
    kinds = {row["kind"] for row in report.findings}
    assert kinds == {"private-key", "token-literal"}
    for row in report.findings:
        assert row["redacted"].endswith("*" * 8)
        assert "abcdefghijklmnopqrstuvwxyz" not in row["redacted"]
    with pytest.raises(SupplyChainError):
        enforce(report)
    with pytest.raises(SupplyChainError):
        enforce(check_hashes({"absent.txt": "0" * 64}, base="."))
    enforce(check_requirements("requests==2.32.3\n"))
