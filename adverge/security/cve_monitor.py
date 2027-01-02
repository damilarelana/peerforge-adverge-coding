"""CVE monitoring (Part 281).

Compares declared dependency versions against advisory ranges and reports
affected packages. A version that cannot be parsed is `unknown`, never assumed
safe.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Tuple


def _version(text: str) -> Tuple[int, ...] | None:
    try:
        return tuple(int(part) for part in str(text).strip("v").split("."))
    except ValueError:
        return None


def scan(packages: Mapping[str, str], advisories: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    findings = []
    unknown = []
    for package, version in sorted(packages.items()):
        current = _version(version)
        if current is None:
            unknown.append(package)
            continue
        for advisory in advisories:
            if advisory.get("package") != package:
                continue
            low = _version(advisory.get("below", "0"))
            if low is not None and current < low:
                findings.append({"package": package, "version": version,
                                 "advisory": advisory.get("id"),
                                 "fixed_in": advisory.get("below")})
    return {"packages": len(packages), "findings": findings,
            "affected": len(findings), "unknown": unknown,
            "ok": not findings and not unknown}
