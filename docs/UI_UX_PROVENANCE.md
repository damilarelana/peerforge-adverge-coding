# UI/UX provenance — what this build learned, and from where

This note exists so the next UI change starts from the design that already
exists rather than inventing a parallel one. It records the sources read for the
v9.10 interface polish, the rule each source contributed, and the places where a
source was deliberately **not** followed.

Read on 2026-11-05. The normative source is always
`design/specs/peerforge-adverge-v9.10-spec.md`; the sibling repositories and the
archive are design inputs, not authority over this build.

## 1. Sources

| Source | What it establishes |
|---|---|
| `design/specs/peerforge-adverge-v9.10-spec.md` Part 306 | The native client is a first-class surface: existing FastAPI backend as a sidecar, existing `gui/frontend/` shell in the window, desktop package. |
| Same spec, Part 303 §307.5 | A Linux `.deb` must install a desktop entry that launches a client against the local API. |
| Same spec, Part 308 `INV-4132`, `T-MODE-03` | The native build is maintained, not a stub; macOS `.app` is an external build obligation. |
| Same spec, Part 359 | One contract, four entry points (web, native, TUI, CLI). Eight surfaces, eight status cells, no ninth surface, no native-only metric computation. |
| Same spec, Part 362 | The operator console: rail · focus · inspector, dense monospace type, health rings, typed inspector, observability projection, cross-surface chain, terminal projection, and the Part 363 provider frame. |
| Reference screenshots (Home, Metrics & Observability, Providers & routing, Ingestion Workbench) | Eight-cell situation board, three-pane density, field-level health rings, file tree + runbook + job terminal on one screen. |
| `design/specs/archive/improvement-plans/gui-dshplugin-improvement-plans.md` | Native GUI preservation directive; sidecar architecture; Linux `.deb` and macOS `.app` packaging; single install entry point. |
| `../peerforge-adverge-research/native-gui/native_shell.py` and `nav_contract.tsv` | Contract-driven navigation; status defaults must claim nothing (`run: unknown`, not `idle`); a headless host gets a typed refusal, not a crash. |
| `../peerforge-adverge-research/tests/test_part342_cli_surfaces.py` | Tests for “defaults claim nothing” and “facts are read, not guessed”. |
| `../supervisor-prep/docs/GUI_UX_BENCHMARKS.md` | Honest sparse/unknown states (`—`, named unknowns), timestamp provenance, read-only GUI, no fabricated numbers, copyable human-executed commands. |
| `../supervisor-prep/docs/GUI_PROGRESSION.md` | One server, one page, two shells; deep-linkable tabs; header parity; no native-only data path. |
| `../supervisor-prep/docs/INGESTION_OBSERVABILITY.md` | Native window is the same web surface, not a separate toolkit; fallback is explicit; omissions are listed. |
| `../job-search/docs/native-gui.md` and `../job-search/gui/shell.py` | Mature GTK3/WebKit2 shell: managed sidecar, stable port reuse, desktop entry/icon, keyboard chords that do not fight WebKit, two interpreters, honest footer, close semantics. |

## 2. Adopted rules and where they landed

| Rule | Source | Landing in this build |
|---|---|---|
| One page, two shells. The native window renders the same shell; no fork. | supervisor, job-search, spec Part 306 | `gui/native/peerforge_native.py` loads the service root; no surface list or dashboard exists in the launcher. |
| The service owns every number. The client computes none. | spec Part 359, research native shell | The window reads only what the service serves; the launcher has no ledger or spend logic. |
| Stable origin so `localStorage` preferences survive a restart. | job-search port-reuse note, spec Part 360 | Default `http://127.0.0.1:8765`; attach when a PeerForge engine already answers. |
| Managed loopback sidecar, key through the environment, never argv. | spec Part 360, job-search | `backend_environment()`; origin-pinned navigation. |
| Distinct application identity when two sibling products share a product name. | job-search (`PeerForge · Job Search`) | Window/menu title is `PeerForge Adverge Coding`; the service still reports `PeerForge Adverge` on `/api/v3/info`. |
| WebKit keeps its standard chords; shell actions use non-conflicting ones. | job-search shortcut table | `Ctrl+R` reload and `Ctrl+Q` close remain; shell-only `Ctrl+Alt+B` (browser) and `Ctrl+Alt+D` (data folder) do not take a WebKit chord. |
| External links leave the privileged window; `target=_blank` is a separate WebKit signal. | job-search external-link handling, shell `pf-dom.js` | `create` and `decide-policy` share `should_open_external()`. |
| Downloads are a real action, not a dead control. | shell export controls; job-search “dead control” audits | `download-started` saves to the user's Downloads folder (data-folder fallback), sanitises the name, and never overwrites. |
| A headless launch refuses with a message; it does not attempt a window. | research native shell typed refusal | `_fatal()` opens a dialog only when a display exists. |
| A diagnostic path must work without a display. | job-search `--dry-run` | `--dry-run` prints the resolved URL, attach state, and both interpreters. |
| Every timestamp and unknown has a provenance or a dash. | supervisor benchmarks, spec Part 359 | Web shell page headers, status bar, and all unknown cells. |
| Deep links, not router-only state. | supervisor GUI progression | Hash routes (`#/work/<mode>?run=…`, `?item=…`) are the native and browser addresses. |
| Dense but readable data typography: 9px micro, 10px data, 11px body, 13px title, 18px display; 1.45 line-height; 24/21px rows; monospace everywhere; tabular numerals. | supervisor `mission-control.css` / `home.css` / `settings.css`; job-search `control.css`; Part 362 §362.3 | `shell.css` tokens; every surface uses the same scale; tables stay one line and scroll rather than stacking numeric cells. |
| Surface shape follows the job: dashboards stay standalone; workbenches use Scope → Focus; selection detail lives in the shell inspector; low-frequency views remain addressable. | supervisor `GUI_PROGRESSION.md`; job-search `control.css` rail/centre/inspector; Part 362 §362.11 | `K.workbench`, `K.subnav`; shell `#pf-inspector`; Overview/Quality/Cost dashboards; Review/Sources/Runs/Settings Scope/Focus + inspector. |
| A persistent typed inspector is the third pane, not a page-local card pile. | job-search `control.css` inspector; Part 362 §362.14 | `#pf-inspector`; `PROVENANCE`/`BOUNDARY`/`SCOPE`/`FLOW`/selection/`HEALTH`/`LATEST`; `ctx.inspect` accepts data only. |
| A health field is ring + tint + word + reason, never colour alone. | Part 362 §362.5.4; supervisor settings/provider panels | `[data-health]`, `.pf-field__state`, provider key/model fields, filter tabs. |
| Numeric table cells must remain table cells. | QA regression (2026-11-07) | `.pf-table td.pf-num { display: table-cell }`; `.pf-num` is inline-block for inner spans. |
| Darker canvas with a raised surface, sharp text rendering, and monospace figures. | supervisor `mission-control.css` (`#0f0f1a` / `#1a1a2e`); job-search `control.css` | `shell.css` `--pf-bg #0F0F1A`, `--pf-bg-raised #1A1A2E`; `text-rendering: optimizeLegibility`; Part 362 contrast table. |

## 3. Deliberately not adopted

| Not adopted | Why |
|---|---|
| A **second** terminal status grammar | Part 144 rejected a TUI as scope creep; Part 362 §362.15.3 superseded that for a three-pane projection. Part 363 adds a provider frame that calls the same API; it does not invent a second grammar or a second status model. |
| Tauri/Electron as a required build chain | Part 306 names Tauri or Electron; Part 360 reads that as “or a system-WebKit GTK wrapper.” The GTK client reuses the installed renderer and needs no Node/Rust toolchain; the package is `Architecture: amd64` because its bundled Python closure includes a compiled `pydantic-core` wheel. `gui/src-tauri/` is not shipped as a stub. |
| A separate native run panel, chat, or settings surface | The web shell already owns those controls. A second implementation would create two computations of one state, which Part 359 forbids. |
| A second navigation or a ninth surface | The eight-surface register is normative. The GTK header bar is OS chrome, not navigation. |
| Native-only status facts read from the workspace | The service is the single source. The research Tk shell reads files because it has no service; this build does not need to. |
| Automatic browser fallback that hides a missing native stack | The package depends on GTK/WebKit; `verify_deb.sh` fails if they are absent. The launcher names the missing package instead of silently changing surfaces. |
| Rebuilding the macOS `.app` on Linux | `T-MODE-03` is an external build obligation; claiming it from this host would be false. |

## 4. Verification map

| Claim | Gate |
|---|---|
| The window is real, packaged, and has a menu entry | `tests/test_native_client.py`, `scripts/verify_deb.sh` |
| The key is not in argv; only loopback is accepted | `tests/test_native_client.py` |
| Navigation is origin-pinned; external links leave | `tests/test_native_client.py` (`should_open_external`) |
| Downloads cannot escape the folder or overwrite | `tests/test_native_client.py` (`download_destination`) |
| Headless refusal does not attempt GTK | `tests/test_native_client.py` |
| The wrapped shell still has eight surfaces and no dead controls | `node scripts/ui_contract_test.mjs`, `node scripts/ui_smoke_test.mjs`, `node scripts/ui_click_audit.mjs`, `python3 scripts/audit_ui_wiring.py` |
| The specification still validates | `python3 scripts/continuity/validate_spec.py` |

This note is descriptive. When it conflicts with the specification, the
specification wins and this note is corrected.

## 5. Part 361 — where research observability sits (2026-11-06)

The improvement plan asked for "one rail link, five tabs". Part 362 later
restored the global eight-surface rail; research remains a **Quality sub-view**,
not a ninth surface, because a ninth surface would duplicate navigation and
violate the eight-surface budget.

| Decision | Why | Landing |
|---|---|---|
| Research is a **Quality sub-view**, not a ninth surface | Research observability answers "is the evidence any good?", which is the same question Quality already asks. | `pf-registry.js` `subs: [..., "research"]`; Quality page sub-views **Invariants · Checks · Research**; low-frequency views under **Advanced** |
| Five internal views are `?tab=` values, not subs | They are predicates over one dataset (the research status payload). Part 347 §347.2.2 says a predicate is a query value, never a sub. | `#/quality/research?tab=run|observatory|blind-spots|magero|eval` |
| Run is a dashboard card set, not a third pane | The surface itself is a sub-view; a nested scope/focus/inspector would be an independent view inside an unrelated one. | `K.card` + `K.kv` + `K.table` |
| The active source tier is always named | A spinner that hides whether the cascade is at memory or web hides the cost and the confidence. | Run shows `Source tier`; loading says `tier: unresolved` |
| Unmet targets read **not met**, disabled reads **disabled** | `0` is a measurement; an unmet target and a disabled target are not. | `surface-quality.js` target table |
| Empty state points to Work | A research view with no session must not look like a successful empty run. | `K.empty(..., "Open Work")` |

## 6. Part 362 — operator console restored (2026-11-07)

The four reference screens were not a new design; they were the design the
project had already shipped in a sibling codebase. Part 362 turns each observed
pattern into a rule and a test:

| Reference pattern | Landing | Test |
|---|---|---|
| Eight-cell situation board, five runs, three next actions | Overview Home; band min 96px keeps eight cells on one row at 1440 | `tests/test_part362_design.py`, smoke |
| 3-pane rail · centre · inspector | shell `#pf-rail` · `#pf-surface-host` · `#pf-inspector`; surface workbench is Scope/Focus | UI contract, click audit |
| KPI strip + data flow + timeline + jobs + ledger + checks + artefacts | Overview → Activity; `/api/v3/observability` | service + design tests |
| Health rings on key/model fields | `[data-health]`, `.pf-provider-card__key`, routing table | design tests |
| File tree + runbook + job terminal + script map | Sources/Work ingest and run detail | smoke/click audit |
| White text on black, not white-on-white controls | explicit control/option/autofill CSS; dark/light audits | design + verifier |
| Dense rows that stay rows | `.pf-table td.pf-num { display: table-cell }`; nowrap cells | design test |

The companion [`../design/OPERATOR-CONSOLE-DENSITY.md`](../design/OPERATOR-CONSOLE-DENSITY.md)
is the visual contract; Part 362 is normative when they differ.

Verification for the current UI: `node scripts/ui_contract_test.mjs` (69/69),
`node scripts/ui_smoke_test.mjs` (30/30), `node scripts/ui_click_audit.mjs`
(8 surfaces, 0 dead, 0 bad links), `python3 scripts/audit_ui_wiring.py`
(69 requests, 0 unbacked), `python3 scripts/verify_ui_contract.py` (34/34).

## 7. Lower-left progress dock and button activity (2026-12-14)

The sibling consoles established a quiet page/view-aware status block and an
explicit busy/disabled control grammar. Coding adopts both without growing the
closed 33-file frontend inventory: the logic lives in existing
`gui/frontend/shell/pf-shell.js` and the styles in existing
`gui/frontend/shell/shell.css`.

| Rule | Source | Landing in this build |
|---|---|---|
| One lower-left dock, always naming place | supervisor `/ progress-dock.js`; job-search `.pf-dock` | `section#pf-progress-dock.pf-progress-dock` inside `.pf-rail` below `.pf-rail__scroll` and above `.pf-rail__foot`; `dockView` names `work` composer vs `?run=` detail, `runs` list vs detail, `sources` add/library/patterns, `quality/research`, and every other route. |
| Only measured progress; no invented percentage | Part 362 §362.5.1 / INV-5296; sibling dock honesty rules | `dockModel` renders segmented phases only from real `progress` arrays, `/sequential/status` steps/failed_step, ingest commit rows, or runtime-chip units. With no done/total the track is absent; ARIA `progressbar` with `min/max/now/valuetext` exists only when a real total exists. |
| Reuse existing reads and surface state | runtime chip / Work / Sources | The dock reuses `refreshRun` (`/api/v3/tasks`), fetches `/api/v3/status/{id}` only while a run is active, reads `/api/v3/sequential/status` for chain runs, consumes the runtime chip's existing `/api/v3/runtime/status` payload via a listener, and exposes `ctx.dock.setActivity` / `setIngest` for immediate Starting/Queued and ingest rows. |
| Accessible live status; motion respected | Part 341 a11y; reduced-motion override | `role="status"` + `aria-live="polite"`; spinner only while live; `prefers-reduced-motion` and `[data-reduced-motion="true"]` disable the dock spinner, live segment pulse and button busy spinner. |
| Press, disabled and busy button grammar | supervisor `pf-design-system.css`; job-search `control.css` | `.pf-btn:active:not([disabled]):not([aria-disabled="true"])`, `[aria-disabled="true"]` disabled styling, `[aria-busy="true"]` cursor progress + `currentColor` `::before` spinner using `@keyframes pf-spin`; `K.button` adds `busy` and `ariaDisabled` options while preserving class/type/disabled/test-id behavior. Existing `.pf-btn` declaration prefix and `padding: 4px 8px;` pins are unchanged. |
| Token-only CSS | Part 362 palette/type contract; Part 380 type scale | Dock and button additions use `--pf-*` tokens only, no hex/rgb literals, every `font-size` is a `var(--pf-fs-*)`/`var(--pf-c-*)` role, and radii stay <=3px (50% only for dot/spinner). |

Verification: `tests/test_progress_dock_ui.py` (pure `dockView`/`dockModel`
helpers under node, idle/no-fake-progress, ARIA/static wiring, token CSS,
`K.button` attrs), `scripts/verify_ui_contract.py`, `node
scripts/ui_contract_test.mjs`, `node scripts/ui_smoke_test.mjs`, and
`python3 scripts/audit_ui_wiring.py`.


## 2026-12-24 — context inspector closure, state words and step pulse

- The shell inspector closes from its header ✕ (and the rail toggle), hides
  with `data-inspector="closed"`, clears its body, persists closed state per
  browser (`pf-inspector-closed`), stays closed across same-route refresh and
  reopens on another surface or a genuine new selection.
- Status words (`.pf-badge`, `.pf-prov`) are colour-only and borderless,
  retaining tone classes and `data-status`; the active ingest stage and the
  Overview next-actions region carry a pulsing accent dot with no tooltip and
  no uppercase "NEXT" label, disabled under reduced motion.
- Verified: `tests/test_console_inspector_ui.py` (4 passed), `test_part362_design.py`,
  `test_part375_layout.py`, `test_qa_rc_p2.py` (targeted 124 passed).
