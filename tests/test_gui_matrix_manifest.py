"""Every surface module in the console has a screenshot in the QA matrix.

The 2026-12-07 pass captured the shell, every surface and the router's
not-found. This gate keeps that true: the surface directory is the source of
truth, not a hand-kept list that can fall behind it.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SURFACES = ROOT / "gui" / "frontend" / "surfaces"
MATRIX = ROOT / "docs" / "qa" / "2026-12-07-gui-matrix" / "coding"

#: Modules that are not routed surfaces. The not-found module is rendered by the
#: router's fallback, so it has no id of its own; its shot is asserted below.
NOT_A_SURFACE = {"surface-kit.js", "surface-not-found.js"}


def _surface_names() -> set[str]:
    names = set()
    for path in SURFACES.glob("surface-*.js"):
        if path.name in NOT_A_SURFACE:
            continue
        names.add(path.stem[len("surface-"):])
    return names


def _manifest() -> list[dict]:
    return json.loads((MATRIX / "manifest.json").read_text(encoding="utf-8"))


def test_every_surface_has_a_screenshot():
    covered = {row["route"].split("#/")[-1].split("/")[0] for row in _manifest()}
    missing = sorted(_surface_names() - covered)
    assert not missing, (
        "these surfaces have no screenshot in the QA matrix: %s" % missing)


def test_every_manifest_entry_names_a_file_that_exists():
    for row in _manifest():
        path = MATRIX / row["file"]
        assert path.is_file(), row["file"]
        assert path.stat().st_size > 1024, "%s is too small to be a page shot" % row["file"]


def test_the_router_fallback_is_captured():
    assert any(row["file"].endswith("not-found.png") for row in _manifest())
