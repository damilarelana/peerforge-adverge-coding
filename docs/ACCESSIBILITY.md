# Accessibility — what this console actually implements

This page maps the accessibility behaviour that ships in this build to the code
that implements it and the check that protects it. It is **not** a conformance
certificate: the normative target is Part 341 §341.11, Part 347 §347.3.1,
Part 362 §362.3 and `INV-5033` (WCAG 2.2 AA: focus visible, keyboard complete,
named controls, live regions, reduced motion, 200% zoom, 320 px reflow). The
sections below state what is implemented, then §7 lists the gaps plainly —
including the parts of `INV-5033` that have no automated check.

The UI is one document with eight mounting surfaces: shell frame in
`gui/frontend/shell/`, surfaces in `gui/frontend/surfaces/`, shared components in
`gui/frontend/components/`, and the static verifier
`scripts/verify_ui_contract.py` over all three.

## 1. Keyboard and focus

| Behaviour | Where |
|---|---|
| Skip link “Skip to content” to `#pf-surface-host` | `gui/frontend/shell/pf-shell.js:392-397`; visible-on-focus CSS `gui/frontend/shell/shell.css:1085-1097` |
| Focusable, named `main` target; focused after each route render | `gui/frontend/shell/pf-shell.js:610-616`, `gui/frontend/shell/pf-shell.js:1067` |
| Rail is the full navigation; each row is a real `button` with `aria-current` and an `aria-label` from the registry | `gui/frontend/shell/pf-shell.js:398-432`, `gui/frontend/shell/pf-shell.js:931`, `gui/frontend/shell/pf-registry.js:92` (`ariaLabel` per surface) |
| `Alt+1` … `Alt+8` jump to the eight surfaces; `Alt+H` toggles the help drawer; `Escape` closes it | `gui/frontend/shell/pf-shell.js:1078-1091`; the drawer documents both chords at `gui/frontend/shell/pf-help-drawer.js:128-129` |
| Help drawer is a modal: focus trap, roving `tabindex` over topics, focus returned to the opener | `gui/frontend/shell/pf-help-drawer.js:234-296`, `gui/frontend/shell/pf-focus.js:48-184` |
| Focus survives a re-render: saved by `data-focus-key`, then selector path, then the surface landing node; caret restored for text inputs | `gui/frontend/shell/pf-shell.js:1002`, `gui/frontend/shell/pf-shell.js:1067`, `gui/frontend/shell/pf-focus.js:186-236` |
| Visible focus ring: 2 px `--pf-cyan` on `:focus-visible`; the base `:focus { outline: none; }` is paired with the ring, and the surface host shows a focus-within inset ring instead of an outline | `gui/frontend/shell/shell.css:176-191` |
| Clickable table rows are tabbable and activate on `Enter`/`Space` | `gui/frontend/surfaces/surface-kit.js:232`, `gui/frontend/surfaces/surface-kit.js:247-253` |

Protected by `tests/test_ui_a11y.py` (four static assertions: surface
aria-labels, skip link and navigation labels, focus-visible pairing, live
regions) and by `tests/test_part362_design.py` for the rail and status shapes.
These are source-text assertions, not a keyboard walkthrough.

## 2. Names, roles and live regions

- The shell declares a labelled `nav`, a `main` target, a labelled inspector
  `aside`, and the status bar as `contentinfo`: `gui/frontend/shell/pf-shell.js:398-402`,
  `gui/frontend/shell/pf-shell.js:610-616`, `gui/frontend/shell/pf-shell.js:625-630`,
  `gui/frontend/shell/pf-statusbar.js:215-219`.
- Route changes are announced through a visually hidden polite live region
  (`role="status"`, `aria-live="polite"`, `aria-atomic="true"`):
  `gui/frontend/shell/pf-shell.js:812-817`; it is updated by `announce()` at
  `gui/frontend/shell/pf-shell.js:924-926`.
- The status bar has its own polite live region and announces only genuine
  transitions — run started/finished, connection change, new errors, failed
  persistence, budget/queue/provider/agent warnings: `gui/frontend/shell/pf-statusbar.js:257-267`,
  `gui/frontend/shell/pf-statusbar.js:340-360`.
- A crashed shell and a crashed surface render `role="alert"` cards:
  `gui/frontend/shell/pf-boot.js:67`, `gui/frontend/shell/pf-error-boundary.js:133`.
  Validation errors inside a surface use a per-surface alert (`pf-kit`), and
  inline field state is carried by `aria-invalid` plus the health text:
  `gui/frontend/surfaces/surface-kit.js:143-168`.
- The help drawer is `role="dialog"` with `aria-labelledby`, a `tablist` of
  topics and one `tabpanel`: `gui/frontend/shell/pf-help-drawer.js:191-194`,
  `gui/frontend/shell/pf-help-drawer.js:206-231`. Its focus trap sets
  `aria-modal` while open (`gui/frontend/shell/pf-focus.js:147-165`).
- Form fields are a real `<label for>` plus the control, and the hint/reason is
  a shared visually hidden node referenced with `aria-describedby`
  (`pf-hint-text`): `gui/frontend/surfaces/surface-kit.js:143-168`,
  `gui/frontend/shell/pf-dom.js:167-178`. Hint length is capped at 80 characters
  by the helper rather than by review.
- Charts and data-flow strips expose `role="img"` with a text label; measured
  totals and health lists are labelled lists: `gui/frontend/surfaces/surface-kit.js:336-349`,
  `gui/frontend/surfaces/surface-kit.js:403-417`, `gui/frontend/surfaces/surface-kit.js:433-455`.
- Every surface declares an `ariaLabel` in the registry, and
  `tests/test_ui_a11y.py::test_every_registered_surface_has_an_aria_label`
  fails if one loses it.

Gap: a mounted surface that replaces its table, chart or KPI content after a
poll writes no live region of its own — the focus pane has none. Only route
changes and status-bar transitions are announced (§7.2).

## 3. Colour is never the only cue

- Every health field carries `data-health` with a 1 px ring, an 8% tint, a
  state word and a reason: CSS `gui/frontend/shell/shell.css:640-700`;
  `gui/frontend/surfaces/surface-kit.js:143-168` sets the attribute.
  `tests/test_part362_design.py::test_field_health_is_ring_tint_word_and_reason`
  asserts all four parts.
- Status words are square, uppercase, bordered badges; the active rail row is
  background + border + a 2 px inset bar, not a colour swap:
  `tests/test_part362_design.py::test_status_word_is_square_and_carries_the_word`,
  `tests/test_part362_design.py::test_shell_has_one_rail_and_one_context_strip`.
- KPI and run-outcome cells pair tone with a word and a numeric state, so the
  tone is a second cue rather than the only one: `gui/frontend/shell/shell.css:2320-2328`.
- Published token pairs are checked against WCAG maths at build time:
  `tests/test_ui_structure.py:70-85` recomputes every ratio in the
  specification's contrast table and asserts `>= 4.5:1` with the stated value
  (to 0.02). The token palette itself is pinned by
  `tests/test_part362_design.py:47-59`.
- The in-app “More” contrast control raises secondary text and borders to
  stronger published tokens rather than inventing colours:
  `gui/frontend/shell/shell.css:139-150`, applied at
  `gui/frontend/surfaces/surface-settings.js:148-149`.

Gap: the contrast test covers the published token pairs, not the rendered
result of `color-mix()` tints, hover rules or `opacity: 0.45` disabled buttons
(§7.6).

## 4. Size and type floors

- The control floor is 24 px and is declared on the controls that are targets:
  `.pf-shortcut` `gui/frontend/shell/shell.css:356-371`, `.pf-nav__item`
  `gui/frontend/shell/shell.css:422-446`, `.pf-btn`
  `gui/frontend/shell/shell.css:513-531`, the input/select/textarea base
  `gui/frontend/shell/shell.css:565-580`, and `.pf-select`
  `gui/frontend/shell/shell.css:631`. Density changes row height and type, not
  the floor: `tests/test_part362_design.py::test_provider_model_set_select_keeps_the_24px_control_floor`
  derived from Part 341 §341.11 rule 9.
- Rows are 24 px working / 21 px dense / 26 px comfortable; the type ramp is
  9 / 10 / 11 / 13 / 18 px with 9 px as the floor:
  `gui/frontend/shell/shell.css:60-76`. No stylesheet rule may hardcode a font
  size (`tests/test_part362_design.py:441`), and the visible type uses the
  token scale (`tests/test_part362_design.py:424`). The Part 375 layout pass
  measured the eight surfaces' leaf text at exactly 18/11/10/9 px and recorded
  it in `README.md`; the layout defects that pass fixed are gated by
  `tests/test_part375_layout.py`.

Gaps: checkbox/radio inputs are 12×12 px with `min-height: 0`
(`gui/frontend/shell/shell.css:622-630`) and the `.pf-checkfield` label wrapper
declares no height (`gui/frontend/shell/shell.css:2682-2689`); the status-bar
cells are links inside a 22 px bar (`gui/frontend/shell/shell.css:997-1003`,
`gui/frontend/shell/pf-statusbar.js:215-312`) with no per-cell minimum. Both are
below the 24×24 target the contract states (§7.4).

## 5. Motion

Motion is reduced in two ways, because the OS setting is not always the user's
to change: the `prefers-reduced-motion: reduce` media query
(`gui/frontend/shell/shell.css:1159-1168`) and an in-app override attribute
(`:root[data-reduced-motion="true"]`, `gui/frontend/shell/shell.css:1171-1177`).
The override is applied before first paint from `pf.preferences` by
`gui/frontend/shell/pf-boot.js:81`, `gui/frontend/shell/pf-boot.js:116`,
`gui/frontend/shell/pf-boot.js:134-138`; Settings → Appearance writes it at
`gui/frontend/surfaces/surface-settings.js:146-147`. The static verifier requires
the `data-reduced-motion` selector (`scripts/verify_ui_contract.py`).

Gap: no pytest check asserts the media query exists or that the boot script
applies the override; `CHK-644` has no automated test (§7.7).

## 6. How to verify

Line pointers below were checked against the tree on 2026-11-19;
`tests/test_docs_claims.py` enforces that every backticked file path resolves,
but it does not pin the line numbers, so a moved block needs a pointer update.

Run these from the repository root:

```bash
python3 -m pytest tests/test_ui_a11y.py tests/test_ui_structure.py \
    tests/test_part362_design.py tests/test_part375_layout.py -q   # 57 tests
python3 scripts/verify_ui_contract.py        # static source checks (35 checks)
node scripts/ui_contract_test.mjs            # 68/68 pure-module assertions
node scripts/ui_smoke_test.mjs               # 27/27 minimal-DOM assertions
node scripts/ui_click_audit.mjs              # every control on every sub-view
python3 scripts/audit_ui_wiring.py           # every request has a backend route
```

Measured on 2026-11-19: the four pytest files collect 57 tests; the DOM smoke
test reports 27/27, the runtime contract 68/68, the click audit 8 surfaces with
0 dead controls, and the wiring audit 0 unbacked requests of 47. The smoke test
includes the “one live region in the status bar” assertion
(`scripts/ui_smoke_test.mjs:172`). None of these is a screen-reader pass.

## 7. Gaps (honest)

1. **No assistive-technology or browser automation.** Every check listed above
   is a source-text assertion, a minimal-DOM mount, or a pure-module sandbox.
   There is no axe-style rule engine, no computed-style assertion, and no
   recorded screen-reader run. Passing them is necessary, not sufficient.
2. **In-place data refresh is silent.** Route changes
   (`gui/frontend/shell/pf-shell.js:812-817`) and status-bar transitions
   (`gui/frontend/shell/pf-statusbar.js:340-360`) are announced; a mounted
   surface replacing a table or chart after a poll is not, and the focus pane
   has no live region.
3. **Wide tables cannot be scrolled from the keyboard.** `.pf-table-scroll`
   has `overflow: auto` (`gui/frontend/shell/shell.css:899-905`) but no
   `tabindex`, and cells are not focusable unless the row is clickable
   (`gui/frontend/surfaces/surface-kit.js:232-253`). A keyboard-only user at a
   narrow window cannot reach columns past the edge.
4. **Two target families sit below the stated 24×24 floor.** Checkbox and radio
   inputs are 12×12 px with `min-height: 0`
   (`gui/frontend/shell/shell.css:622-630`; the `.pf-checkfield` label adds no
   height, `gui/frontend/shell/shell.css:2682-2689`), and the status-bar cells
   are links in a 22 px bar (`gui/frontend/shell/shell.css:997-1003`,
   `gui/frontend/shell/pf-statusbar.js:215-312`).
5. **Field error text is not associated with its control.** `surface-kit.field()`
   sets `aria-invalid` and an `aria-describedby` for the hint/reason, but the
   `.pf-field__error` span gets no id and is not referenced
   (`gui/frontend/surfaces/surface-kit.js:143-168`), so a screen reader may
   announce “invalid” without the reason.
6. **Contrast is verified on tokens, not on rendering.** The test recomputes
   the specification's published pairs only (`tests/test_ui_structure.py:70-85`);
   `color-mix()` tints, hover colours, and disabled `opacity: 0.45`
   (`gui/frontend/shell/shell.css:513-560`) are not measured, and the light
   theme is not tested as a separate pair set.
7. **Reduced motion has no behavioural test.** The CSS exists and the static
   verifier requires its selector, but no pytest asserts the media query or
   that the in-app override is applied; `CHK-644` is unclaimed by a test.
8. **`INV-5033` also names 200% zoom and 320 px reflow, and neither is
   automated.** Responsive breakpoints exist (`gui/frontend/shell/shell.css`
   media queries at 1200/1060/…/560 px) and tables scroll instead of stacking,
   which is a deliberate shape, but no check renders at 200% zoom or 320 px.
9. **No `forced-colors` / `prefers-contrast` support and no RTL handling.** The
   only contrast override is the in-app “More” toggle
   (`gui/frontend/shell/shell.css:139-150`).
10. **Clickable rows are tabbable but not announced as controls.** They handle
    `Enter`/`Space` (`gui/frontend/surfaces/surface-kit.js:247-253`) but carry
    no `role` or accessible instruction; a screen reader reads a data row.

## 8. Changing this page

If a control, role or live region moves, update the pointer here in the same
change, and keep `tests/test_ui_a11y.py` (or the test named in the row) the
place that fails when a claimed affordance disappears. This page only claims
what those files contain; `tests/test_docs_claims.py` fails when a backticked
path in this document no longer resolves.
