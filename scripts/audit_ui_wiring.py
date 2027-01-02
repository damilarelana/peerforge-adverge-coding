#!/usr/bin/env python3
"""UI wiring audit — every control does something, every request has a route.

Two failures are possible and both are release blockers:

1. a control that produces no effect when clicked (a dead button), or an
   internal link whose surface/sub does not exist;
2. a request the UI makes that the backend does not serve (a 404 the user sees
   as "this page does not work").

The first is measured by ``scripts/ui_click_audit.mjs``, which mounts all eight
surfaces and every sub-view against a stub API and clicks every control. The
second is measured here by matching recorded request paths against the live
FastAPI route table.

Usage: python3 scripts/audit_ui_wiring.py [--json]
Exit codes: 0 pass, 1 a dead control / bad link / unbacked request, 2 cannot run.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
NODE_AUDIT = ROOT / "scripts" / "ui_click_audit.mjs"
API_PREFIX = "/api/v3"


def run_node_audit() -> Dict[str, Any]:
    result = subprocess.run(["node", str(NODE_AUDIT), "--json"],
                            cwd=str(ROOT), capture_output=True, text=True, timeout=300)
    if result.returncode not in (0, 1):
        raise RuntimeError("click audit failed to run: %s" % result.stderr[-800:])
    try:
        return json.loads(result.stdout)
    except ValueError as exc:
        raise RuntimeError("click audit produced no JSON: %s" % exc) from exc


def backend_routes() -> List[Tuple[str, Tuple[str, ...]]]:
    sys.path.insert(0, str(ROOT))
    from gui.backend.main import app  # noqa: PLC0415

    rows: List[Tuple[str, Tuple[str, ...]]] = []
    for route in app.routes:
        path = getattr(route, "path", "")
        methods = tuple(sorted(getattr(route, "methods", []) or []))
        if path.startswith("/api/"):
            rows.append((path, methods))
    return sorted(rows)


def route_pattern(path: str) -> str:
    """FastAPI path -> anchored regex (``{param}`` matches one segment)."""
    escaped = re.escape(path)
    escaped = re.sub(r"\\\{[^}]+\\\}", "[^/]+", escaped)
    return "^" + escaped + "$"


def split_entry(entry: str) -> tuple:
    """``"PUT /settings/mappings/x"`` -> (``PUT``, ``/settings/mappings/x``)."""
    if " " in entry:
        method, _, path = entry.partition(" ")
        if method.isalpha() and path.startswith("/"):
            return method.upper(), path
    return "GET", entry


def normalise(path: str) -> str:
    clean = path.split("?")[0].rstrip("/")
    if not clean.startswith("/api/"):
        clean = API_PREFIX + clean
    return clean or "/"


def match(path: str, routes: List[Tuple[str, Tuple[str, ...]]],
          method: str = "GET") -> List[str]:
    """Exact route match, or prefix match for a string the UI concatenates.

    ``"/membership/" + id`` appears in source as the prefix ``/membership/``;
    it is backed when some route begins with that prefix and continues with a
    parameter. The bare API base ``/api/v3`` is not a request.
    """
    target = normalise(path)
    if target == API_PREFIX:
        return ["base"]
    hits = []
    for route_path, methods in routes:
        if method not in methods:
            continue
        if re.match(route_pattern(route_path), target):
            hits.append("%s %s" % ("/".join(methods), route_path))
    if not hits:
        # normalise() strips a trailing slash, so probe both forms
        for probe in (target + "/", target):
            if not probe.endswith("/"):
                continue
            for route_path, methods in routes:
                if method not in methods:
                    continue
                if route_path.startswith(probe) and "{" in route_path:
                    hits.append("%s %s" % ("/".join(methods), route_path))
            if hits:
                break
    return hits


def static_paths() -> List[str]:
    """Paths referenced in frontend source, including those only reachable after
    an interaction the click audit does not perform (file upload, JSON editor)."""
    pattern = re.compile(r"""["'](/[a-z][a-z0-9_\-/]*)["']""")
    found = set()
    for path in (ROOT / "gui" / "frontend").rglob("*.js"):
        text = path.read_text(encoding="utf-8", errors="replace")
        for match_obj in pattern.finditer(text):
            value = match_obj.group(1)
            if value.startswith(("/api/", "/gui/", "/docs", "/openapi")):
                found.add(value)
    return sorted(found)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--skip-click", action="store_true",
                        help="compare request paths only (no browser mount)")
    args = parser.parse_args(argv)

    try:
        routes = backend_routes()
    except Exception as exc:  # cannot determine
        print("cannot import the backend: %s" % exc, file=sys.stderr)
        return 2

    report: Dict[str, Any] = {"routes": len(routes), "dead": [], "badLinks": [],
                              "unbacked": [], "requests": []}
    if not args.skip_click:
        try:
            click = run_node_audit()
        except Exception as exc:
            print(str(exc), file=sys.stderr)
            return 2
        report["dead"] = click.get("dead", [])
        report["badLinks"] = click.get("unknownTargets", [])
        report["requests"] = click.get("requests", [])

    # Recorded requests are method-exact: a POST to a GET-only route is a dead
    # button. Source-scanned literals have no method, so they only need to be
    # backed by *some* route (the method is asserted at the call site instead).
    recorded = set(report["requests"])
    scanned = set(static_paths())
    candidates = sorted(recorded | scanned)
    for entry in candidates:
        if entry in recorded:
            method, path = split_entry(entry)
            backed = match(path, routes, method)
        else:
            method, path = "GET", entry
            backed = match(path, routes, "GET") or match(path, routes, "POST") \
                or match(path, routes, "PUT") or match(path, routes, "PATCH")
        if path.startswith(("/gui/", "/docs", "/openapi")):
            continue
        if not backed:
            report["unbacked"].append(entry)
    report["unbacked"] = sorted(set(report["unbacked"]))

    ok = not report["dead"] and not report["badLinks"] and not report["unbacked"]
    if args.json:
        report["ok"] = ok
        print(json.dumps(report, indent=2))
    else:
        print("routes      : %d" % report["routes"])
        print("requests    : %d checked" % len(candidates))
        print("dead        : %d" % len(report["dead"]))
        for row in report["dead"]:
            print("  DEAD   %s/%s  %s (%s)" % (row.get("surface"), row.get("sub"),
                                               row.get("label"), row.get("outcome")))
        print("bad links   : %d" % len(report["badLinks"]))
        for row in report["badLinks"]:
            print("  BADLINK %s/%s -> %s" % (row.get("surface"), row.get("sub"),
                                             row.get("href")))
        print("unbacked    : %d" % len(report["unbacked"]))
        for path in report["unbacked"]:
            print("  404?   %s" % path)
        print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
