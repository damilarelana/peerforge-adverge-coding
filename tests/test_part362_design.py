"""Part 362 — the operator console: tokens, rail, inspector, field health.

These are static guards over the shipped files. They fail if the console
regresses to a proportional, pill-shaped, card-stacked dashboard, or if a
control loses the two halves of its contrast pair.

They do not claim a visual pass; the screenshot review is the visual pass.
"""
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



import re
from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
CSS = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")
SHELL = (ROOT / "gui/frontend/shell/pf-shell.js").read_text(encoding="utf-8")
REGISTRY = (ROOT / "gui/frontend/shell/pf-registry.js").read_text(encoding="utf-8")
KIT = (ROOT / "gui/frontend/surfaces/surface-kit.js").read_text(encoding="utf-8")
OVERVIEW = (ROOT / "gui/frontend/surfaces/surface-overview.js").read_text(encoding="utf-8")
WORK = (ROOT / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
RUNS = (ROOT / "gui/frontend/surfaces/surface-runs.js").read_text(encoding="utf-8")
REVIEW = (ROOT / "gui/frontend/surfaces/surface-review.js").read_text(encoding="utf-8")
SOURCES = (ROOT / "gui/frontend/surfaces/surface-sources.js").read_text(encoding="utf-8")
SETTINGS = (ROOT / "gui/frontend/surfaces/surface-settings.js").read_text(encoding="utf-8")
PROVIDERS = (ROOT / "gui/frontend/components/pf-providers.js").read_text(encoding="utf-8")
CLI = (ROOT / "adverge/cli.py").read_text(encoding="utf-8")
SERVICE = (ROOT / "gui/backend/main.py").read_text(encoding="utf-8")
INDEX = (ROOT / "index.html").read_text(encoding="utf-8")
NATIVE = (ROOT / "gui/native/peerforge_native.py").read_text(encoding="utf-8")
SPEC = (CHECKOUT / "design/specs/peerforge-adverge-v9.10-spec.md").read_text(encoding="utf-8")


def _root_block() -> str:
    """Every plain `:root` block, concatenated.

    `shell.css` carries two: the shared canonical type-scale block and the
    console's palette block. The cascade merges them; this parser must too, or
    a token in the second block looks missing.
    """
    return "\n".join(re.findall(r":root\s*\{([^}]*)\}", CSS))


def _token(name: str) -> str:
    match = re.search(rf"--{re.escape(name)}:\s*([^;]+);", _root_block())
    assert match, f"token --{name} is missing from the :root block"
    return match.group(1).strip()


def test_build_tokens_are_the_published_palette():
    """INV-5287 / CHK-826 — Part 362 §362.3.1 is the build palette."""
    assert _token("pf-cyan").upper() == "#6B9DF6"
    assert _token("pf-ok").upper() == "#63C58F"
    assert _token("pf-amber").upper() == "#D8A55F"
    assert _token("pf-warn").upper() in ("VAR(--PF-AMBER)", "#D8A55F")
    assert _token("pf-danger").upper() == "#E57E7A"
    assert _token("pf-bg").upper() == "#0F1115"
    assert _token("pf-panel").upper() == "#15181E"
    assert _token("pf-bg-raised").upper() == "#1B2027"
    assert _token("pf-border").upper() == "#2B333F"
    assert _token("pf-muted").upper() == "#8F9AAA"
    assert _token("pf-dim").upper() == "#778392"
    # The pale teal #4DD0E1 is the diagram palette, not the console accent.
    assert _token("pf-cyan").upper() != "#4DD0E1"


def test_default_font_is_monospace_and_nothing_overrides_it():
    """INV-5287 / V1 — a proportional body is the regression this prevents."""
    font = _token("pf-font").lower()
    assert "mono" in font
    assert "-apple-system" not in font
    # A surface may use a shorter stack, never a proportional family.
    for match in re.finditer(r"font-family:\s*([^;]+);", CSS):
        value = match.group(1).lower()
        assert ("mono" in value or "inherit" in value or "var(--pf" in value), value


def test_no_rectangular_control_has_a_pill_radius():
    """INV-5287 / V2 — no border-radius above 3 px on a control."""
    radii = [int(v) for v in re.findall(r"border-radius:\s*(\d+)px", CSS)]
    assert all(r <= 3 for r in radii), f"a radius above 3px is a pill: {radii}"
    assert _token("pf-radius") == "3px"
    assert _token("pf-radius-sm") == "2px"
    assert "border-radius: 999px" not in CSS
    # The dot is a circle by definition and is the one non-rectangular shape.
    assert re.search(r"\.pf-dot\s*\{[^}]*border-radius:\s*50%", CSS, re.S)


def test_shell_has_one_rail_and_one_context_strip():
    """INV-5288 / CHK-827 — the rail is the full navigation."""
    assert 'cls: "pf-rail"' in SHELL
    assert 'id: "pf-rail"' in SHELL
    assert 'cls: "pf-context"' in SHELL
    assert 'cls: "pf-shell__body"' in SHELL
    assert "'aria-label': \"Surfaces\"" in SHELL or '"aria-label": "Surfaces"' in SHELL
    # Eight numbered rows, built from the registry, not a literal list.
    assert "registry.SURFACES.map" in SHELL
    assert 'cls: "pf-nav__num"' in SHELL
    assert 'cls: "pf-nav__hint"' in SHELL
    # The active row is background + border + a 2 px inset bar, not colour alone.
    assert "box-shadow: inset 2px 0 0 var(--pf-cyan)" in CSS


def test_every_surface_page_head_carries_an_eyebrow():
    """INV-5289 / CHK-828 — a surface·sub label precedes the title."""
    assert 'cls: "pf-page__eyebrow"' in KIT
    assert "route.surface" in KIT and "route.sub" in KIT


def test_field_health_is_ring_tint_word_and_reason():
    """INV-5290 / CHK-829 — the four parts of a health field."""
    for tone in ("ok", "warn", "fail"):
        assert f'.pf-input[data-health="{tone}"]' in CSS, tone
    assert "box-shadow: inset 0 0 0 1px" in CSS
    assert "color-mix(in srgb, var(--pf-ok) 7%, var(--pf-bg-sunken))" in CSS
    assert ".pf-field__state" in CSS
    assert 'control.setAttribute("data-health", health)' in KIT
    assert 'cls: "pf-field__state"' in KIT


def test_controls_declare_both_halves_of_their_contrast_pair():
    """INV-5291 / CHK-830 — the white-on-white fix, enforced."""
    assert "select option" in CSS
    assert "background: var(--pf-bg-raised)" in CSS.split("select option", 1)[1][:400]
    assert ":-webkit-autofill" in CSS
    assert "-webkit-box-shadow: 0 0 0 1000px var(--pf-bg-sunken) inset" in CSS
    # No unconditional white field outside the print and light-theme blocks.
    dark = CSS.split(':root[data-theme="light"]', 1)[0]
    assert not re.search(r"background:\s*#FFFFFF", dark, re.I)


def test_status_word_is_borderless_and_carries_the_word():
    """INV-5292 / CHK-831 — colour-only word, never a boxed uppercase badge."""
    badge = CSS.split(".pf-badge {", 1)[1].split("}", 1)[0]
    assert "border: 0" in badge
    assert "background: transparent" in badge
    assert "text-transform" not in badge
    assert "letter-spacing" not in badge
    for kind, token in (("ok", "--pf-ok"), ("warn", "--pf-warn"),
                        ("danger", "--pf-danger"), ("info", "--pf-cyan")):
        assert f".pf-badge--{kind} {{ color: var({token}); }}" in CSS
    assert 'text: text(label)' in KIT  # the word is always rendered
    assert '"data-status": kind || statusKind(label)' in KIT
    prov = CSS.split(".pf-prov {", 1)[1].split("}", 1)[0]
    assert "border: 0" in prov and "text-transform: none" in prov


def test_tables_are_dense_and_have_a_two_line_cell():
    """INV-5293 / CHK-832 — sticky head, 24/21 px rows, one hairline."""
    table = CSS.split(".pf-table {", 1)[1].split(".pf-table-scroll", 1)[0]
    assert "position: sticky" in table
    assert "height: var(--pf-row)" in table
    assert "height: var(--pf-row-compact)" in table
    assert "border-bottom: 1px solid var(--pf-border)" in table
    assert ".pf-cell__name" in CSS and ".pf-cell__sub" in CSS
    assert 'cls: "pf-cell__sub"' in KIT


def test_inspector_is_typed_and_ends_with_route_and_read():
    """INV-5294 / CHK-833 — five named sections, not a card pile.

    Part 362 §362.14 moved the inspector from Settings into the shell. The
    titles are the same; the ownership is now one place for every surface.
    """
    for name in ("Provenance", "Boundary", "Scope", "Flow", "Health", "Latest"):
        assert f'"{name}"' in SHELL, f"inspector section {name} missing"
    assert 'cls: "pf-inspector"' in SHELL
    assert 'id: "pf-inspector"' in SHELL
    assert 'ctx.inspect' in SHELL
    latest = SHELL.split('title: "Latest"', 1)[1][:500]
    assert "route" in latest
    assert 'cls: "pf-insp__title"' in KIT


def test_ledger_is_five_columns_and_relative_time():
    """INV-5295 / CHK-834 — time, severity, type, message, ref."""
    work = (ROOT / "gui/frontend/surfaces/surface-work.js").read_text(encoding="utf-8")
    for label in ("Time", "Kind", "Severity", "Message", "Ref"):
        assert f'label: "{label}"' in work, label
    assert "K.ago(" in work
    assert "newest first" in work


def test_missing_data_is_an_em_dash_not_zero():
    """INV-5296 / CHK-835 — the display helpers default to —."""
    assert 'if (value === null || value === undefined || value === ""' in KIT
    assert 'return "—"' in KIT or 'return "—";' in KIT


def test_one_stylesheet_and_one_shell_for_both_clients():
    """INV-5298 / CHK-837 — native is a window onto the same shell."""
    links = re.findall(r'<link[^>]+rel="stylesheet"', INDEX)
    assert len(links) == 1, "the shell must load exactly one stylesheet"
    assert "WebKit2" in NATIVE
    assert "gui/frontend/shell/shell.css" in INDEX
    assert 'gui/shared/data-clean-panel.js' in INDEX
    assert 'data-style-href="gui/shared/data-clean-panel.css"' in INDEX


def test_provider_keys_are_presence_facts_with_a_ring():
    """A key is shown as presence and source; its value never reaches the page."""
    assert 'cls: "pf-provider-card__key"' in PROVIDERS
    assert '"data-health"' in PROVIDERS
    assert 'cls: "pf-dot"' in PROVIDERS
    assert "keyTone" in PROVIDERS
    assert 'type: "password"' in PROVIDERS
    assert "Show" in PROVIDERS and "Hide" in PROVIDERS


def test_inspector_is_shell_owned_and_collapsible():
    """INV-5306 / CHK-845 — one inspector outside the surface host."""
    body = CSS.split(".pf-shell__body {", 1)[1].split("}", 1)[0]
    assert "var(--pf-rail-w) 6px minmax(0, 1fr) 6px var(--pf-inspector-w)" in body
    assert ':root[data-inspector="closed"] #pf-resizer-inspector { display: none; }' in CSS
    assert 'cls: "pf-resizer", id: "pf-resizer-rail", role: "separator"' in SHELL
    assert 'cls: "pf-resizer", id: "pf-resizer-inspector", role: "separator"' in SHELL
    assert ':root[data-inspector="closed"] .pf-inspector { display: none; }' in CSS
    assert 'cls: "pf-inspector"' in SHELL
    assert 'id: "pf-inspector"' in SHELL
    assert 'id: "pf-surface-host"' in SHELL
    host_index = SHELL.index('id: "pf-surface-host"')
    inspector_index = SHELL.index('id: "pf-inspector"')
    assert inspector_index > host_index
    assert "aria-label': 'Inspector'" not in SHELL  # the label is a plain attribute
    assert '"aria-label": "Inspector"' in SHELL
    assert "aria-pressed" in SHELL and "data-inspector" in SHELL


def test_registry_declares_every_surface_boundary_and_the_chain():
    """INV-5299 / CHK-838 — the placement matrix has a code mirror."""
    for surface in ("overview", "work", "sources", "review", "runs",
                    "quality", "cost", "settings"):
        assert f"{surface}: {{" in REGISTRY
        assert "boundary:" in REGISTRY
        assert "reads:" in REGISTRY
        assert "writes:" in REGISTRY
    assert 'var FLOW_ORDER = ["sources", "work", "runs", "review", "quality", "cost"]' in REGISTRY
    assert "FLOW_LINKS" in REGISTRY
    assert "sources: [\"work\"]" in REGISTRY
    assert "settings: [\"sources\", \"work\", \"runs\", \"cost\"]" in REGISTRY


def test_activity_is_the_observability_board():
    """INV-5303 / CHK-842 — the projection has one home and one read."""
    for token in ("/observability?limit=200&window_minutes=1440&bucket_minutes=60",
                  "DATA FLOW", "EVENT TIMELINE", "RUN JOBS", "EVENT LEDGER",
                  "HEALTH CHECKS", "ARTEFACTS", "K.flow", "K.timeline",
                  "K.checks", "K.ledger"):
        assert token in OVERVIEW, token
    assert "No event landed in this window" in OVERVIEW
    assert "observability" in OVERVIEW


def test_projection_endpoint_is_read_only_and_authenticated():
    """INV-5301 / INV-5302 / CHK-840-841."""
    assert '@app.get("/api/v3/observability")' in SERVICE
    assert "Depends(require_api_key)" in SERVICE.split(
        '@app.get("/api/v3/observability")', 1)[1][:500]
    assert '@app.post("/api/v3/observability"' not in SERVICE
    for field in ("measured_at", "window_minutes", "bucket_minutes", "totals",
                  "flow", "buckets", "events", "jobs", "artefacts", "checks"):
        assert f'"{field}"' in SERVICE, field
    # interrupted is counted separately from failed
    assert '("failed", "error", "timeout", "blocked")' in SERVICE
    assert 'str(row.get("status")).lower() == "interrupted"' in SERVICE
    assert "_task_event_rows" in SERVICE and "_generated_files" in SERVICE


def test_run_id_links_the_surface_chain():
    """INV-5305 / CHK-844 — the same run id reaches every downstream view."""
    assert "?run=" in WORK and "?run=" in OVERVIEW
    # C-04: Runs' primaryAction is "Open run" in the registry, so the control
    # that opens a selected run uses the same label (not "Open in Work").
    assert 'primaryAction: "Open run"' in (ROOT / "gui/frontend/shell/pf-registry.js").read_text(encoding="utf-8")
    assert "Open run" in RUNS
    assert "Open in Work" not in RUNS
    assert "ctx.navigate(\"work\"" in RUNS
    assert "ctx.inspect" in WORK and "ctx.inspect" in RUNS
    assert "ctx.inspect" in REVIEW and "ctx.inspect" in SOURCES
    assert "ctx.inspect" in SETTINGS


def test_workbench_surfaces_delegate_selection_context_to_the_shell():
    """INV-5306 — a workbench is scope + focus; the inspector is shell-owned."""
    for name, text in (("runs", RUNS), ("review", REVIEW),
                       ("sources", SOURCES), ("settings", SETTINGS)):
        assert "context:" not in text, f"{name} still renders an inline context pane"


def test_cli_observability_renders_the_projection():
    """INV-5309 / CHK-848 — terminal parity, no second computation."""
    assert 'add_parser("observability"' in CLI
    assert 'add_parser("tui"' in CLI
    assert "_observability_text" in CLI
    assert "/observability?limit=" in CLI
    assert "Event density" in CLI
    assert "_fmt_money(row.get(\"cost_usd\"))" in CLI
    TUI = (ROOT / "adverge/tui.py").read_text(encoding="utf-8")
    assert "render_frame" in TUI and "INSPECTOR" in TUI and "SURFACES" in TUI
    assert "/observability?limit=" in TUI


def test_part_362_documents_the_information_architecture_and_projection():
    """CHK-838..CHK-849 — the written contract exists where the build reads it."""
    for heading in ("## 362.11 Information architecture",
                    "## 362.12 The observability projection",
                    "## 362.13 Cross-surface chaining",
                    "## 362.14 The persistent inspector",
                    "## 362.15 Terminal parity",
                    "INV-5310", "CHK-849"):
        assert heading in SPEC, heading
    assert "**Cursor after this Part:** next free Part number **363** / INV-5317 / CHK-856" in SPEC


def test_console_density_primitives_are_styled():
    """The flow, timeline, band, and inspector are one visual grammar."""
    assert ".pf-flow__stage" in CSS
    assert ".pf-timeline-bars" in CSS and ".pf-bar" in CSS
    assert ".pf-inspector" in CSS and ".pf-insp__flow" in CSS
    assert ".pf-console-grid" in CSS


def test_review_conversations_is_a_real_read_only_subview():
    """The registered sub-view is not a dead destination."""
    assert '"conversations"' in REGISTRY
    assert 'id: "conversations"' in REVIEW
    assert "/conversations?limit=100" in REVIEW
    assert "conversationsObserved" in REVIEW
    assert "AgentsView" in REVIEW
    assert '@app.get("/api/v3/conversations"' in SERVICE
    assert "Depends(require_api_key)" in SERVICE.split(
        '@app.get("/api/v3/conversations"', 1)[1][:300]
    assert "AgentsView database not found" in SERVICE


def test_advanced_is_three_tabs_with_one_group_region():
    """Part 349 §349.5.4 — three tabs, one group's values at a time."""
    assert "ADVANCED_TABS" in SETTINGS
    assert 'id: "engine"' in SETTINGS
    assert 'id: "sources"' in SETTINGS
    assert 'id: "platform"' in SETTINGS
    assert "state.advancedGroup" in SETTINGS
    assert "settings-" in SETTINGS
    assert 'key: "routing"' not in SETTINGS  # routing moved to Providers


def test_work_state_transitions_and_live_cleanup():
    """QA: run → composer clears the stream, checklist, and picker state."""
    assert "function closeLive()" in WORK
    assert "closeLive();" in WORK
    assert "state.pickerNode = null" in WORK
    assert 'data-check="description"' in WORK
    assert "state.connection = \"unknown\"" in WORK


def test_source_save_refreshes_the_library():
    assert "loadLibrary();" in SOURCES
    assert 'state.notice = "Saved.";' in SOURCES
    assert "loadLibrary();\n                return;" in SOURCES


def test_link_rejection_is_a_row_error_not_a_queued_success():
    ingest = (ROOT / "gui/frontend/components/pf-ingest.js").read_text(encoding="utf-8")
    assert "out.data.ok === false" in ingest
    assert "rejected[0].reason" in ingest
    assert 'label: "Reason"' in ingest


def test_bulk_review_writes_one_decision_per_item():
    assert "recorded" in SERVICE
    assert '"bulk": True' in SERVICE
    assert 'path = _state_dir() / "review_decisions.jsonl"' in SERVICE


def test_dense_tables_do_not_stack_numeric_cells():
    """The .pf-num helper must not turn a numeric <td> into a block."""
    table_num = CSS.split(".pf-table td.pf-num {", 1)[1].split("}", 1)[0]
    assert "display: table-cell" in table_num
    assert "white-space: nowrap" in table_num
    assert "grid-template-columns: repeat(auto-fit, minmax(96px, 1fr))" in CSS


def test_qa_hardening_is_normative_and_guarded():
    """INV-5311..INV-5316 / CHK-850..CHK-855 — manual QA fixes are in the spec."""
    for token in (
        "## 362.20 Manual-QA hardening",
        "362.20.1 Dense geometry",
        "362.20.2 Write-then-read coherence",
        "362.20.3 Ingest failure",
        "362.20.4 Review bulk decisions",
        "362.20.5 Settings Advanced",
        "362.20.6 State isolation",
        "INV-5316", "CHK-855", "T-UX-64",
    ):
        assert token in SPEC, token


def test_qa_geometry_is_guarded_in_code():
    assert "display: table-cell" in CSS.split(".pf-table td.pf-num {", 1)[1].split("}", 1)[0]
    assert "grid-template-columns: repeat(auto-fit, minmax(96px, 1fr))" in CSS
    assert "white-space: nowrap" in CSS.split(".pf-table td {", 1)[1].split("}", 1)[0] or \
        "white-space: nowrap" in CSS.split(".pf-table th,\n.pf-table td {", 1)[1].split("}", 1)[0]
    assert "button.pf-chip" in CSS


def test_write_then_read_coherence_is_guarded_in_code():
    assert 'state.notice = "Saved.";' in SOURCES
    assert "loadLibrary();" in SOURCES
    assert "state.pickerNode = null" in WORK
    assert 'data-check="description"' in WORK
    assert "function closeLive()" in WORK


def test_ingest_failure_and_bounds_are_guarded():
    ingest = (ROOT / "gui/frontend/components/pf-ingest.js").read_text(encoding="utf-8")
    assert "out.data.ok === false" in ingest
    assert "rejected[0].reason" in ingest
    assert 'label: "Reason"' in ingest
    assert ".name or \"upload\"" in SERVICE
    assert "task_description exceeds 20,000 characters" in SERVICE
    assert "title exceeds 200 characters" in SERVICE
    assert "body exceeds 200,000 characters" in SERVICE


def test_bulk_review_and_state_isolation_are_guarded():
    assert "recorded" in SERVICE
    assert '"bulk": True' in SERVICE
    assert "def _budget_path" in SERVICE
    assert "return _state_dir() / \"budget.json\"" in SERVICE
    assert "AgentsView database not found" in SERVICE
    assert "render_frame" in (ROOT / "adverge/tui.py").read_text(encoding="utf-8")
    assert "/observability?limit=" in (ROOT / "adverge/tui.py").read_text(encoding="utf-8")


def test_advanced_three_tabs_are_guarded():
    assert "ADVANCED_TABS" in SETTINGS
    assert 'id: "engine"' in SETTINGS
    assert 'id: "sources"' in SETTINGS
    assert 'id: "platform"' in SETTINGS
    assert 'key: "routing"' not in SETTINGS
    assert "state.advancedGroup" in SETTINGS
    assert "scalarSave" in SETTINGS


def test_typography_uses_the_token_scale_everywhere_visible():
    """No stray 7px/12px text; status/state words use the micro token."""
    assert "font-size: 7px" not in CSS
    assert "font-size: 12px" not in CSS
    assert "font-size: 22px" not in CSS
    tab = CSS.split("\n.pf-tab {", 1)[1].split("}", 1)[0]
    assert "font-size: var(--pf-fs-data)" in tab
    badge = CSS.split(".pf-badge {", 1)[1].split("}", 1)[0]
    assert "font-size: var(--pf-fs-micro)" in badge
    state = CSS.split(".pf-field__state {", 1)[1].split("}", 1)[0]
    assert "font-size: var(--pf-fs-micro)" in state
    key = CSS.split(".pf-provider-card__key {", 1)[1].split("}", 1)[0]
    assert "font-size: var(--pf-fs-micro)" in key
    model = CSS.split(".pf-model-row {", 1)[1].split("}", 1)[0]
    assert "padding: 3px 2px" in model


def test_no_stylesheet_rule_hardcodes_a_font_size():
    """Part 363 §363.12 / INV-5325: one token ramp, no stray pixel sizes."""
    assert not re.search(r"font-size:\s*\d", CSS), "a font-size is hardcoded"
    for cls in (".pf-provider-card__name b", ".pf-provider-card__meta",
                ".pf-model-row", ".pf-route-table", ".pf-checkfield"):
        assert cls in CSS
    assert "padding: 3px 6px;" in CSS.split(".pf-input,", 1)[1][:400]
    assert "padding: 4px 8px;" in CSS.split(".pf-btn {", 1)[1][:300]


def test_provider_model_set_select_keeps_the_24px_control_floor():
    """Part 363 §363.18 / §347.3.1 — the boxed select is a control, not a row.

    The per-record curated/free sets are offered through a real ``select``
    (``pickerCell()`` in ``gui/frontend/components/pf-providers.js``; wrapper
    class ``pf-model-set``, select class ``pf-select``,
    ``data-testid="model-set-select"``).  A selector-specific
    ``min-height: 20px`` used to shrink it below the control floor, so density
    changed hit area.  The base control contract wins: interactive targets stay
    at least 24x24 CSS px at every density (Part 341 §341.11 rule 9).
    """
    assert "function pickerCell(" in PROVIDERS
    assert '"data-testid": "model-set-select"' in PROVIDERS
    assert 'cls: "pf-select"' in PROVIDERS
    base = re.search(r"\n\.pf-select\s*\{([^}]*)\}", CSS)
    assert base, "the base .pf-select control rule is missing"
    assert re.search(r"min-height:\s*24px", base.group(1)), \
        "the .pf-select control floor must stay 24px"
    block = re.search(r"\.pf-model-set\s+\.pf-select\s*\{([^}]*)\}", CSS)
    assert block, "the .pf-model-set .pf-select rule is missing"
    heights = [int(v) for v in re.findall(r"min-height:\s*(\d+)px", block.group(1))]
    assert all(h >= 24 for h in heights), (
        ".pf-model-set .pf-select lowers the 24px control floor: "
        f"declared {heights} px")
