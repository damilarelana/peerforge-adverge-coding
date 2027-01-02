# UI/UX pattern canon — web, native, TUI, CLI

Converged constraints from design systems refined over decades. They exist to be audited
against, not admired: each rule is a prohibition someone learned by shipping the mistake.
Cite the rule, name the file, state the consequence.

Sources read for this note: Atomic Design ch. 2 (atomicdesign.bradfrost.com) — the five
stages, and that organisms are "composed of groups of molecules and/or atoms and/or other
organisms", i.e. composition, not unbounded recursion; GNOME HIG menus — primary menu
(app-wide) vs secondary menu (this view), with the depth limits below; the IA patterns
playbook (never nest accordions; one overlay) and the product anti-pattern catalogue
(output mistaken for value; no identifiable user/problem; untestable success). Rules
marked (summarised) come from canonical sources named but not re-fetched this pass: verify
before quoting them in a review.

## The nesting rules, by surface

### Web GUI

    navigation     depth <= 2. Sidebar navigation stops being scannable at three levels;
                   prefer breadth (scanning) over depth (clicks).
    accordions     never nested. Three or more levels means list -> detail page.
    overlays       one overlay maximum. Modal-on-modal is forbidden, and so is a modal that
                   contains its own sub-flow. Detail with steps is a page.
    components     atoms contain no atoms; molecules compose atoms; organisms compose
                   molecules/atoms; templates place organisms; pages pour real data in. An
                   organism inside an organism is a template or a mislabelled molecule.
    containers     never everything in a card, and never a group box around one control.
                   Proximity first, then similarity, then a container.
    spacing        space between groups >= 2x the space within a group; equal spacing
                   everywhere destroys hierarchy.
    actions        one primary action per screen. Three equally weighted primaries means
                   none reads as primary; secondary actions are quieter, tertiary actions
                   move into an overflow.

### Native GUI

    menus          3-12 items at the top level; 3-6 per submenu; no submenu with fewer than
                   three items; no submenu inside a submenu.
    tabs           no nested tabs; no mixing horizontal with vertical tabs.
    dialog layout  no widget stacks where avoidable; no group box around a single widget;
                   never place antagonistic actions adjacent (Save next to Delete).
    scroll         a scrolling form has one sticky action row; the action must not scroll
                   out of reach.

### TUI

    depth          the same nav rule as web: any screen within two keystrokes of home.
    keys           one keystroke, one meaning, everywhere. A key that means "back" in one
                   pane and "delete" in another is a defect, not a shortcut.
    density        a table shows the columns you act on; the rest move to a detail pane.
                   Never truncate a value without a way to see it whole.
    feedback       every long action has a visible in-progress state and a completion state
                   in the same region of the screen.

### CLI

    command shape  verb first (`profiles list`), never a flag that changes the noun.
    output         one record per line, aligned columns, no decorative borders, nothing a
                   pipe must strip before use.
    refusals       exit non-zero, one line, naming reason and remedy. A refusal printed to
                   stdout is a bug in a pipeline.
    confirmation   destructive verbs require an explicit token; everything else is either
                   reversible or it is not a CLI action.

## Audit checklist

    1. Nav depth > 2 anywhere?                        -> flatten, or move to a page
    2. Nested accordion, modal-on-modal, modal with a sub-flow?
                                                     -> page or drawer
    3. More than one primary action on a screen?      -> one primary, the rest quieter
    4. Everything in cards / single-widget group?     -> proximity instead of containers
    5. Group spacing < 2x inner spacing?              -> raise the group gap
    6. Native: nested submenu, nested tabs, widget stack, lone group box? -> flatten
    7. TUI: one key, two meanings?                    -> rename one
    8. CLI: prose before data, refusal on stdout, flag-for-noun?
                                                     -> verb-first, one line, exit non-zero

## Product rules that decide whether any of the above matters

    one metric per feature      shipping without naming the metric is the build trap;
                                "it works" is not a metric.
    no vanity scoreboard        a number that can only go up measures nothing.
    roadmap is not a promise    "later" is a decision, not a date.
    problem before solution     a feature without a named user and problem is an
                                untested hypothesis.
    outcome over output         a delivered page is not a delivered change in behaviour.

## How peerforge-adverge-coding stands (measured, not assumed)

    surfaces       the console and the native shell render the same JSON. A panel in one and
                   not the other is a parity gap, and parity means the same facts in the same
                   order — not "both have a page".
    nesting        mode -> pool -> harness is three levels of *data*, not of navigation: the
                   rule is that no pool may be three clicks away. Tabs for the mode, a list
                   for harnesses, chips for the selection.

## Evidence-first screen scope (2026-12-21)

The shell already exposes the low-risk accessibility primitives: a skip link to
`#pf-surface-host`, global `:focus-visible` rings, reduced-motion guards and
labelled status cells. This pass records the screen scope; no UI code was
changed in this repository.

| Surface | Existing evidence/state | Decision |
|---|---|---|
| Overview | Registered surface has `ariaLabel`; metrics/band cells carry text values and focusable cell treatment | Keep current read-only evidence density; no change |
| Work | Task/final-output panel has explicit status, Copy action, empty/error states and final-output canvas | Keep one primary action; no change |
| Runs / Quality / Review | Run timeline and review/quality statuses use text + colour-only state word (no box); `role=status` live regions exist for shell updates | No colour-only status change needed; no change |
| Sources / Cost / Settings | Source and cost tables carry explicit values; settings groups use chips and labelled controls; provider key rows include text state beside the dot | Keep existing provider/edit contract; no change |
| Not found | Surface renders an explicit not-found explanation and keeps the address | Existing refusal state; no change |
| Native GTK shell | Renders the same JSON facts as the console; status bar and stage strip carry text | Do not force web-only patterns onto the native shell |

## Shared canvas and doc-style tab semantics (2026-12-21)

The coding copies of `pf-final-canvas.js` and `pf-doc-style.js` now match the
shared contract: roving `tabindex` and Arrow/Home/End navigation for canvas and
doc-style tabs, and no `aria-pressed` on `role="tab"` doc-style buttons.
`tests/test_final_output_canvas.py` and `tests/test_doc_style_static.py` guard
it. The provider model editor's glyph-only reorder/default controls now carry
descriptive `aria-label`s alongside their hints. The data-flow strip is a
labelled group whose stages are plain divs or links, so linked stages keep their
link role.

## Tab keyboard semantics (2026-12-21)

All surface tab controls now carry the full keyboard contract: shared sub-nav
tabs, provider/workspace views, Quality research views, Settings section tabs
and Settings advanced tabs expose roving `tabindex` and handle
Arrow/Home/End movement through their existing navigation/render paths.
`tests/test_qa_rc_p2.py` guards the contract.

Deferred (not done in this low-risk pass): a persistent sample/demo banner
(no sample mode), clean-VM install-matrix CI, and a visual implementation of
the reference-only `blast-radius-rings.js` skeleton (it is non-functional and
must not be turned into production graph code without its own decision).

## Dynamic control accessible names (2026-12-22)

`K.button` accepts an `ariaLabel` option. Provider selection, key reveal/delete,
local-engine Use, routing Save/Unbind, AutoSim run actions, recipe copy, and
review/withdraw inputs now carry context-aware accessible names; the provider
key reveal updates its name between Show and Hide.


## Contextual inspector, state words and active-step pulse (2026-12-24)

- The shell inspector closes all the way (✕ in the pane header or the rail
  toggle), clears its body, persists closed state per browser
  (`pf-inspector-closed`), stays closed on a same-route refresh, and reopens on
  a surface navigation or a genuine new selection.
- `.pf-badge` and `.pf-prov` are borderless, colour-only state words retaining
  their tone classes and `data-status`; no boxed uppercase badge grammar.
- The ingest stage strip's current stage (`.pf-stage[data-state="current"]::before`)
  and the Overview next region (`.pf-region__dot`) carry a pulsing accent dot
  instead of a "NEXT" label; there is no tooltip and the pulse stops under
  `prefers-reduced-motion` / the in-app reduced-motion switch.
