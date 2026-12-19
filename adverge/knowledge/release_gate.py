"""Release gate (Part 35).

A benchmark directory holds `*.md` cases. The gate runs the declared runner over
them and returns `pass` only when enough cases ran and none failed. An empty
directory is `cannot_determine`, never `pass`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional

MIN_CASES = 1


def discover(benchmark_dir: Path | str) -> List[Path]:
    root = Path(benchmark_dir)
    if not root.is_dir():
        raise FileNotFoundError("benchmark directory not found: %s" % root)
    return sorted(path for path in root.glob("*.md") if path.is_file())


def run_release_gate(benchmark_dir: Path | str, *,
                     runner: Optional[Callable[[Path], Mapping[str, Any]]] = None,
                     min_cases: int = MIN_CASES) -> Dict[str, Any]:
    """Return ``{verdict, details}``; verdict is pass, fail, or cannot_determine."""
    cases = discover(benchmark_dir)
    details: Dict[str, Any] = {"benchmark_dir": str(Path(benchmark_dir)),
                               "cases": len(cases)}
    if len(cases) < max(1, int(min_cases)):
        details["reason"] = "need at least %d case(s)" % max(1, int(min_cases))
        return {"verdict": "cannot_determine", "details": details}
    if runner is None:
        details["reason"] = "no runner supplied; the gate cannot score cases"
        return {"verdict": "cannot_determine", "details": details}
    results = []
    for case in cases:
        try:
            outcome = dict(runner(case) or {})
        except Exception as exc:
            results.append({"case": case.name, "passed": False,
                            "error": "%s: %s" % (type(exc).__name__, exc)})
            continue
        results.append({"case": case.name,
                        "passed": bool(outcome.get("passed", False)),
                        "status": outcome.get("status", "")})
    failed = [row for row in results if not row["passed"]]
    details.update({"results": results, "failed": len(failed),
                    "passed": len(results) - len(failed)})
    return {"verdict": "pass" if not failed else "fail", "details": details}


def summary(result: Mapping[str, Any]) -> str:
    details = result.get("details", {})
    return "%s: %d/%d cases passed" % (
        str(result.get("verdict", "?")).upper(),
        int(details.get("passed", 0)), int(details.get("cases", 0)))
