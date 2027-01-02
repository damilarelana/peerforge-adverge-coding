"""Coverage measurement (VER-5, Part 3.7).

Line >= 0.80 and branch >= 0.70 by default. Coverage is measured by running
the suite under ``coverage`` and reading the JSON report. Missing coverage
data fails closed (0.0), never "unknown = pass".
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict

DEFAULT_TIMEOUT = 180


def measure_coverage(workdir: Path, *, timeout: int = DEFAULT_TIMEOUT,
                     source: str = "src") -> Dict[str, Any]:
    workdir = Path(workdir)
    if not (workdir / source).exists():
        return {"coverage_line": 0.0, "coverage_branch": 0.0,
                "available": False, "detail": "no %s directory" % source}
    with tempfile.TemporaryDirectory() as tmp:
        data_file = Path(tmp) / ".coverage"
        env = dict(os.environ)
        env["COVERAGE_FILE"] = str(data_file)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.pop("PYTEST_ADDOPTS", None)
        run = [sys.executable, "-m", "coverage", "run",
               "--branch", "--source", source,
               "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]
        try:
            run_result = subprocess.run(run, cwd=str(workdir), capture_output=True,
                                       text=True, timeout=timeout, env=env)
        except (subprocess.TimeoutExpired, OSError) as exc:
            return {"coverage_line": 0.0, "coverage_branch": 0.0,
                    "available": False, "detail": str(exc)}
        json_path = Path(tmp) / "coverage.json"
        report = [sys.executable, "-m", "coverage", "json", "-o", str(json_path),
                  "--pretty-print"]
        try:
            report_result = subprocess.run(report, cwd=str(workdir),
                                           capture_output=True, text=True,
                                           timeout=60, env=env)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
        except (subprocess.TimeoutExpired, OSError, ValueError) as exc:
            return {"coverage_line": 0.0, "coverage_branch": 0.0,
                    "available": False, "detail": str(exc)}
        coverage_output = ((run_result.stdout or "") + (run_result.stderr or "")
                           + (report_result.stdout or "") + (report_result.stderr or ""))
        totals = payload.get("totals", {})
        line = float(totals.get("percent_covered", 0.0)) / 100.0
        branch_covered = totals.get("covered_branches")
        branch_total = totals.get("num_branches")
        if branch_total:
            branch = float(branch_covered or 0) / float(branch_total)
        else:
            branch = line
        return {
            "coverage_line": round(line, 4),
            "coverage_branch": round(branch, 4),
            "available": True,
            "statements": totals.get("num_statements"),
            "missing": totals.get("missing_lines"),
            "output": coverage_output[-1200:],
        }