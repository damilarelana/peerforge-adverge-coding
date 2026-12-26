"""Supply-chain checks (Part 206).

Three deterministic gates over declared dependencies and files:

* ``check_requirements`` -- a pinned requirement (``name==version``) is
  mandatory; ranges and VCS URLs are unpinned (fail).
* ``check_hashes`` -- every declared artifact hash must match its file.
* ``scan_secrets`` -- a proposed file must not contain obvious credential
  material (a private key block or a long token literal).

None of these reaches the network. A check that cannot run reports
``determined=False``, never a pass.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

PINNED = re.compile(
    r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*(?P<version>[A-Za-z0-9.!+_-]+)"
    r"(?:\s*;.*)?$")
SECRET_PATTERNS = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("token-literal", re.compile(
        r"(?i)\b(?:api[_-]?key|token|secret|password)\s*[=:]\s*['\"]"
        r"[A-Za-z0-9_\-./+=]{24,}['\"]")),
    ("bearer-literal", re.compile(r"Bearer\s+[A-Za-z0-9._-]{40,}")),
)


class SupplyChainError(RuntimeError):
    """A supply-chain gate failed; the build must stop."""


@dataclass
class Report:
    name: str
    ok: bool
    determined: bool = True
    findings: List[Dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"check": self.name, "ok": self.ok,
                "determined": self.determined, "findings": self.findings}


def check_requirements(text: str) -> Report:
    """Every non-empty, non-comment requirement must be pinned exactly."""
    findings: List[Dict[str, Any]] = []
    for number, raw in enumerate((text or "").splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("-"):
            findings.append({"line": number, "requirement": line,
                             "problem": "option line"})
            continue
        if not PINNED.match(line):
            findings.append({"line": number, "requirement": line,
                             "problem": "not pinned with =="})
    return Report("requirements-pinned", not findings, True, findings)


def check_hashes(declared: Mapping[str, str], *, base: Optional[str] = None) -> Report:
    """``declared`` maps relative path -> sha256 hex."""
    root = Path(base or ".")
    findings: List[Dict[str, Any]] = []
    determined = True
    for relative, expected in sorted(declared.items()):
        path = root / relative
        if not path.is_file():
            determined = False
            findings.append({"path": relative, "problem": "missing"})
            continue
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != str(expected).lower():
            findings.append({"path": relative, "problem": "hash mismatch",
                             "expected": expected, "actual": actual})
    return Report("artifact-hashes", not findings and determined,
                  determined, findings)


def scan_secrets(text: str) -> Report:
    """Report credential-like material with a line number and a redacted hit."""
    findings: List[Dict[str, Any]] = []
    for number, line in enumerate((text or "").splitlines(), start=1):
        for kind, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if match:
                findings.append({"line": number, "kind": kind,
                                 "redacted": match.group(0)[:4] + "*" * 8})
    return Report("secret-scan", not findings, True, findings)


def enforce(*reports: Report) -> None:
    """Raise on the first failed or undetermined report."""
    for report in reports:
        if not report.determined:
            raise SupplyChainError("%s: cannot determine" % report.name)
        if not report.ok:
            raise SupplyChainError("%s: %d finding(s)"
                                   % (report.name, len(report.findings)))
