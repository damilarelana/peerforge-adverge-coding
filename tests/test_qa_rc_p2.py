"""QA-RC P2 fixes in the coding console (C-01..C-06).

These are the coding-app applicable rows from the 2026-11-20 live QA report
(`qa-rc.md` P2). Each test asserts the shipped source/behaviour, not a grep of
a comment:

* C-01 the shared `.pf-tab` sub-nav is a WAI-ARIA tab set (role=tablist / tab /
  aria-selected), reusing the Settings section-tab pattern;
* C-02 the Runs status select + runs search, the Review filter, and the Sources
  file inputs have programmatic names;
* C-03 light-theme micro labels, the breadcrumb separator, and the focused skip
  link meet AA contrast without changing the type/density ramp;
* C-04 the Runs "Open run" label agrees with the registry's primaryAction;
* C-05 the disabled sequential `Submit task` names the visible CLI note through
  aria-describedby and title (the DOM half lives in test_part379_ui.py);
* C-06 the provider card's meta line exposes its full text in `title`.

The light-theme ratios are recomputed here with the WCAG relative-luminance
formula, so a token edit that reintroduces a marginal pair fails this test
rather than being recorded as fixed.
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
FRONT = ROOT / "gui" / "frontend"
CSS = (FRONT / "shell" / "shell.css").read_text(encoding="utf-8")
KIT = (FRONT / "surfaces" / "surface-kit.js").read_text(encoding="utf-8")
WORK = (FRONT / "surfaces" / "surface-work.js").read_text(encoding="utf-8")
RUNS = (FRONT / "surfaces" / "surface-runs.js").read_text(encoding="utf-8")
REVIEW = (FRONT / "surfaces" / "surface-review.js").read_text(encoding="utf-8")
SETTINGS = (FRONT / "surfaces" / "surface-settings.js").read_text(encoding="utf-8")
QUALITY = (FRONT / "surfaces" / "surface-quality.js").read_text(encoding="utf-8")
INGEST = (FRONT / "components" / "pf-ingest.js").read_text(encoding="utf-8")
PROVIDERS = (FRONT / "components" / "pf-providers.js").read_text(encoding="utf-8")
REGISTRY = (FRONT / "shell" / "pf-registry.js").read_text(encoding="utf-8")


# ── contrast helpers (WCAG 2.x relative luminance) ──────────────────────
def _channel(value: int) -> float:
    ratio = value / 255.0
    return ratio / 12.92 if ratio <= 0.03928 else ((ratio + 0.055) / 1.055) ** 2.4


def _luminance(hex_colour: str) -> float:
    raw = hex_colour.lstrip("#")
    r, g, b = (int(raw[index:index + 2], 16) for index in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def _contrast(foreground: str, background: str) -> float:
    a, b = _luminance(foreground), _luminance(background)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def _tokens(selector: str) -> dict:
    """Every declaration block for *selector*, merged in cascade order."""
    bodies = re.findall(re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert bodies, "missing token block %s" % selector
    return dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", "\n".join(bodies)))


def _rule(selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert match, "missing CSS rule %s" % selector
    # Comments may name the old value they explain; assertions read the rule.
    return re.sub(r"/\*.*?\*/", "", match.group(1), flags=re.S)


# ── C-01: the shared sub-nav is a tab set ───────────────────────────────
def test_c01_shared_subnav_uses_the_tablist_contract():
    """C-01 — role=tablist/tab + aria-selected, reusing the Settings pattern."""
    subnav = KIT.split("function subnav", 1)[1].split("PF.kit =", 1)[0]
    assert 'role: "tablist"' in subnav, "the shared sub-nav is not a tablist"
    assert 'role: "tab"' in subnav, "the shared sub-nav buttons are not tabs"
    assert '"aria-selected": item.id === active ? "true" : "false"' in subnav
    # aria-current belongs to step indicators (pf-stage-strip), not tabs.
    assert "aria-current" not in subnav
    # The pattern was copied from the already-correct Settings tab control.
    assert 'role: "tablist"' in SETTINGS
    assert 'role: "tab"' in SETTINGS
    assert '"aria-selected"' in SETTINGS


def test_c01_every_surface_tab_control_declares_roles():
    """Every surface-local tab set names itself and its selection."""
    for name, text in (("settings", SETTINGS), ("work", WORK),
                       ("quality", QUALITY), ("providers", PROVIDERS)):
        assert 'role: "tablist"' in text, name + " has no tablist"
        assert 'role: "tab"' in text, name + " has no tab"
        assert '"aria-selected"' in text, name + " has no aria-selected"


def test_flow_strip_preserves_link_semantics():
    flow = KIT.split("function flow", 1)[1].split("function timeline", 1)[0]
    assert 'role: "group"' in flow
    assert 'role: "list"' not in flow
    assert 'role: "listitem"' not in flow


def test_provider_model_icon_buttons_have_accessible_names():
    for needle in (
        'aria-label", "Move " + (row.id || "this model") + " up"',
        'aria-label", "Move " + (row.id || "this model") + " down"',
        '"aria-label": draft.model === row.id',
    ):
        assert needle in PROVIDERS, needle


def test_c01_every_tab_control_has_arrow_key_and_roving_tabindex():
    """Every tab set handles Arrow/Home/End and exposes one tab stop."""
    for name, text in (("settings", SETTINGS), ("work", WORK),
                       ("quality", QUALITY), ("providers", PROVIDERS),
                       ("kit", KIT)):
        for key in ("ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown",
                    "Home", "End"):
            assert key in text, f"{name} tab control lacks {key}"
        assert "tabindex" in text, name + " tab control lacks roving tabindex"


# ── C-02: programmatic names ────────────────────────────────────────────
def test_c02_runs_controls_have_programmatic_names():
    assert '"aria-label": "Search runs"' in RUNS
    assert '"aria-label": "Filter runs by status"' in RUNS
    # The visible title stays; the name is now programmatic, not placeholder-only.
    assert 'title: "Filter by the status each run recorded"' in RUNS


def test_c02_remaining_dynamic_controls_have_programmatic_names():
    assert '"aria-label": opts.ariaLabel || null' in KIT
    for needle in (
        'ariaLabel: "Set " + model + " as default for " + record.id',
        'ariaLabel: "Show provider API key"',
        'ariaLabel: "Delete " + (row.id || "this model")',
        'ariaLabel: "Use " + row.engine + " for the workflow"',
        'ariaLabel: "Save route for " + harness',
        'ariaLabel: "Unbind " + harness',
    ):
        assert needle in PROVIDERS, needle
    for needle in (
        'ariaLabel: "Open viewer for run " + run.id',
        'ariaLabel: "Write run " + run.id + " to the Library"',
        'aria-label": "Copy recipe for "',
    ):
        assert needle in SETTINGS, needle
    assert '"aria-label": "Rejection reason"' in REVIEW
    assert '"aria-label": "Member to withdraw"' in RUNS
    assert '"aria-label": "Withdrawal reason"' in RUNS


def test_c02_review_filter_has_a_programmatic_name():
    assert '"aria-label": "Filter review queue by ref, agent, or risk"' in REVIEW
    assert 'placeholder: "Filter ref, agent, risk"' in REVIEW


def test_c02_sources_file_inputs_are_named():
    assert 'type: "file"' in INGEST
    assert '"aria-label": "Choose files to add to this reference set"' in INGEST
    assert '"aria-label": "Choose a reading-list file to load into the links box"' in INGEST


# ── C-03: light-theme contrast ──────────────────────────────────────────
def test_c03_light_tertiary_text_passes_on_every_light_surface():
    """The micro labels/`.pf-micro` use --pf-dim; 4.48:1 on #ECECF2 was below AA."""
    light = _tokens(':root[data-theme="light"]')
    dim = light["pf-dim"]
    muted = light["pf-muted"]
    for surface in ("#ECECF2", "#F6F6FA", "#FFFFFF", "#E4E4EE"):
        assert _contrast(dim, surface) >= 4.5, (
            "light --pf-dim %s on %s is %.2f:1" % (dim, surface,
                                                   _contrast(dim, surface)))
        assert _contrast(muted, surface) >= 4.5, (
            "light --pf-muted %s on %s is %.2f:1" % (muted, surface,
                                                     _contrast(muted, surface)))
    # The tertiary token stays distinguishable from the secondary token.
    assert dim.upper() != muted.upper()
    assert _contrast(dim, muted) > 1.2


def test_c03_breadcrumb_separator_uses_a_text_token_not_a_border_token():
    """C-03 — #A0A0B8 on the light header measured 2.37:1; the `/` is text."""
    light = _tokens(':root[data-theme="light"]')
    dark = _tokens(":root")
    rule = _rule(".pf-crumb__sep")
    assert "var(--pf-border-strong)" not in rule
    token = re.search(r"color:\s*var\(--pf-([a-z-]+)\)", rule)
    assert token, "the separator colour must come from the token set: " + rule
    name = token.group(1)
    assert _contrast(light["pf-" + name], "#F6F6FA") >= 4.5, (
        "light breadcrumb separator %s on the header is %.2f:1"
        % (light["pf-" + name], _contrast(light["pf-" + name], "#F6F6FA")))
    assert _contrast(dark["pf-" + name], "#0F0F1A") >= 4.5


def test_c03_focused_skip_link_passes_in_both_themes():
    """C-03 — #0B0B14 on the light accent measured 3.17:1."""
    light = _tokens(':root[data-theme="light"]')
    dark = _tokens(":root")
    rule = _rule(".pf-skip-link")
    assert "color: var(--pf-bg)" in rule
    assert "#0B0B14" not in rule
    assert _contrast(dark["pf-bg"], dark["pf-cyan"]) >= 4.5, (
        "dark skip link %.2f:1" % _contrast(dark["pf-bg"], dark["pf-cyan"]))
    assert _contrast(light["pf-bg"], light["pf-cyan"]) >= 4.5, (
        "light skip link %.2f:1"
        % _contrast(light["pf-bg"], light["pf-cyan"]))


# ── C-04: one label for opening a run ───────────────────────────────────
def test_c04_open_run_label_agrees_with_the_registry():
    block = REGISTRY.split('id: "runs"', 1)[1][:400]
    assert 'primaryAction: "Open run"' in block
    assert '"Open run"' in WORK or '"Open run"' in RUNS
    assert '"Open run"' in RUNS
    assert "Open in Work" not in RUNS


# ── C-05: the disabled sequential submit explains itself ────────────────
def test_c05_disabled_submit_points_at_the_visible_cli_note():
    assert "SEQUENCE_NOTE_ID" in WORK
    assert 'id: SEQUENCE_NOTE_ID' in WORK, "the CLI note has no id to point at"
    assert 'setAttribute("aria-describedby", SEQUENCE_NOTE_ID)' in WORK
    assert 'setAttribute("aria-disabled", "true")' in WORK
    assert 'setAttribute("title", "Disabled: " + SEQUENTIAL_INPUT)' in WORK
    # The id is on the element the operator actually sees.
    assert '"data-testid": "sequence-cli-notice"' in WORK


# ── C-06: clipped provider meta is discoverable ─────────────────────────
def test_c06_provider_meta_line_carries_the_full_text_in_title():
    card = PROVIDERS.split("function providerCard", 1)[1].split(
        "function providersView", 1)[0]
    anchor = 'cls: "pf-provider-card__meta", text:'
    assert anchor in card, "the provider card meta line is gone"
    meta = card.split(anchor, 1)[1][:400]
    assert "title:" in meta
    assert meta.count("protocolLabel(record.api_protocol)") >= 1, (
        "the title must name the same full text the visible line renders")
