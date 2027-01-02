"""Console inspector closure, borderless state words, and the active-step pulse.

The coding console's right inspector closes all the way (the centre reclaims
the column), clears on close so no stale facts show, persists the closed state
per browser, stays closed across a refresh of the same route, and reopens on a
surface navigation or a genuine new selection. State words are colour-only, and
the active process step carries a pulsing dot instead of a "NEXT" label.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")
SHELL = (ROOT / "gui/frontend/shell/pf-shell.js").read_text(encoding="utf-8")
KIT = (ROOT / "gui/frontend/surfaces/surface-kit.js").read_text(encoding="utf-8")
OVERVIEW = (ROOT / "gui/frontend/surfaces/surface-overview.js").read_text(encoding="utf-8")


def test_inspector_close_button_persists_and_clears_the_pane():
    assert 'id: "pf-inspector"' in SHELL
    assert 'cls: "pf-inspector__close"' in SHELL
    assert "data-testid\": \"inspector-close\"" in SHELL
    assert '"aria-label": "Close inspector"' in SHELL
    assert 'INSPECTOR_CLOSED_KEY = "pf-inspector-closed"' in SHELL
    assert "win.localStorage" in SHELL
    assert "function closeInspector()" in SHELL
    assert "function openInspector()" in SHELL
    assert "dom.mount(inspectorBody, [])" in SHELL
    assert "inspectorStoreClosed(true)" in SHELL
    assert ':root[data-inspector="closed"] .pf-inspector { display: none; }' in CSS
    assert "var(--pf-rail-w) 6px minmax(0, 1fr)" in CSS.split(':root[data-inspector="closed"] .pf-shell__body', 1)[1][:120]


def test_same_route_refresh_keeps_it_closed_and_new_selection_reopens():
    assert "if (!inspectorOpen) return;" in SHELL
    assert "inspectorClosedRoute !== routeKey" in SHELL
    assert "inspectorClosedPanel === selected" in SHELL
    assert "inspectorClosedPanel === undefined" in SHELL
    assert "openInspector();\n      }" in SHELL


def test_state_words_are_colour_only_not_boxed_or_uppercase():
    badge = CSS.split(".pf-badge {", 1)[1].split("}", 1)[0]
    assert "border: 0" in badge
    assert "background: transparent" in badge
    assert "text-transform" not in badge
    assert "letter-spacing" not in badge
    prov = CSS.split(".pf-prov {", 1)[1].split("}", 1)[0]
    assert "border: 0" in prov
    assert "text-transform: none" in prov


def test_overview_next_label_is_a_pulsing_dot_and_current_stage_pulses():
    assert 'label: "NEXT"' not in OVERVIEW
    assert "pulse: true" in OVERVIEW
    assert "o.pulse ? el(ctx, \"span\", { cls: \"pf-region__dot\", \"aria-hidden\": \"true\" })" in KIT
    assert ".pf-region__dot" in CSS
    assert ".pf-stage[data-state=\"current\"]::before" in CSS
    assert "@keyframes pf-step-pulse" in CSS
    assert "animation: pf-step-pulse" in CSS
    assert "title" not in CSS.split(".pf-stage[data-state=\"current\"]::before", 1)[1].split("}", 1)[0]
    assert "prefers-reduced-motion: reduce" in CSS
    reduced = CSS.split(".pf-stage[data-state=\"current\"]::before { animation: none; }")
    assert len(reduced) > 1
    assert ':root[data-reduced-motion="true"] .pf-region__dot { animation: none; }' in CSS
