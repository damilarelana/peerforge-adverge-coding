# Architecture
## Swarm communication topologies (control plane)

`adverge/swarm/topology.py` (shared byte-identical module) defines the
communication-graph axis beside the AC mode id: `complete`, `mesh` (full or
degree-bound), `federated` (mesh inside sub-groups + complete across
sub-groups), `parallel_paths` (full roster duplicated into independent complete
and mesh branches, then same-member reconciliation using both branches'
objections and revised outputs), `ring`, `star`, and `debate`.
Orchestration (the AC mode's
`PhasePlan`) is the super-system and calls topology for per-phase pairs and
visibility; the interaction protocol (typed objections, debate suffix,
deterministic gate) is the per-edge contract.  `swarm_convergence` keeps its
full pipeline and stays selectable in the UI/UX mode selector; its default
topology is `mesh`.  `adverge/phases/model_critique.py` filters each critic's
visible drafts by topology and runs critics in parallel when allowed;
`adverge/modes/_common.py` records the resolved topology and a bounded shared
stream (`tasks/<task_id>/swarm_stream.json`) on the stage result. Shared
coordination also includes a bounded `Blackboard` primitive and `scaling.py`
estimates; PhasePlan engines do not poll the blackboard by default. Full
reference: `docs/SWARM_TOPOLOGIES.md`; diagram (Mermaid `flowchart`):
`docs/diagrams/swarm-topology-protocol-orchestration.mmd`.

**Authority:** the decision record (Parts 0–429),
the single, fully self-contained v9.10 contract. It **supersedes v9.9** and is
not an addendum; no live v9.9 specification is shipped in this repository. This
page is a map of the shipped build, not a second specification. Where it
and the spec differ, the spec wins. The visual companion is
the operator-console density contract.
Mode names, accepted legacy spellings and refusal codes are normative in
[`MODE_NAMING.md`](MODE_NAMING.md).

## 1. Runtime shape

```mermaid
flowchart LR
  CLI["CLI<br/>adverge.cli"]
  LAUNCH["Launcher<br/>coding / pf-coding<br/>adverge/launcher.py"]
 TUI["TUI<br/>adverge/tui.py<br/>operator console + provider overlay"]
  WEB["Web shell<br/>gui/frontend"]
  NATIVE["Native window<br/>GTK3 + WebKit2"]
  API["FastAPI service<br/>gui/backend/main.py"]
  OBS["Observability projection<br/>/api/v3/observability"]
  CONV["AgentsView (read-only)<br/>/api/v3/conversations"]
  ENGINE["Engine<br/>orchestrator + 7 AC modes + 3 capabilities"]
  STATE["State<br/>ledger / tasks / config / source store"]

 CLI -->|HTTP + Bearer key| API
 LAUNCH -->|reuse/start loopback| API
 LAUNCH -->|TTY default / --tui| TUI
 LAUNCH -->|--web opens| WEB
 LAUNCH -->|--gui| NATIVE
 TUI -->|same projection| OBS
  WEB -->|same-origin HTTP + SSE| API
  NATIVE -->|loads same shell| API
  NATIVE -. starts sidecar when needed .-> API
  API --> OBS
  API --> CONV
  API --> ENGINE
  ENGINE --> STATE
  API --> STATE
```

- The service is the only data path. The web shell, native window, TUI, and CLI
  read the same endpoints; none computes a second version of spend, readiness,
  verification, or event volume.
- Headless clients prefer `ADVERGE_API_KEY` and the documented 0600 key file;
  when a loopback service rejects a missing/stale bearer with 401, the CLI/TUI
  trades loopback access for the same-origin `HttpOnly` `pf_console_session`
  cookie from `GET /` (the existing browser console path) and retries once.
  The cookie stays in process memory, is never printed, and non-loopback bases
  never use this fallback; this keeps the installed system service usable when
  its private `/var/lib/.../api_key` is not readable by the operator.
- `GET /api/v3/observability` is a read-only, authenticated projection over the
  task ledger, each run's `events.jsonl` and `execugraph.json`, the operator
  decision logs, and the `final/`/`work/` trees. It is not a second engine.
- `GET /api/v3/conversations` reads the external AgentsView SQLite database in
  read-only mode. A missing or unreadable database returns `observed:false` and
  a reason; it never fabricates an empty success.
- The native window is a GTK 3 shell around a WebKit2 view of the exact same
  `gui/frontend/` tree. It starts `gui.backend.main:app` on loopback when no
  engine is attached and stops it when the window closes.
 - `coding` and `pf-coding` (identical installed launchers over `adverge/launcher.py`) are TUI-first: an interactive TTY with no arguments reuses a healthy loopback service or starts the user-owned `adverge.cli serve --host 127.0.0.1 --port N` without sudo, then launches `adverge.cli tui`; `--tui`, `--gui`, `--web`, `--serve`, `--service URL`, `--no-start`, `--doctor`, `--once`, `--help` and `--version` are explicit. The launcher keeps lock/pid under the user state root and the bounded log under the user cache, uses bounded readiness, verifies the read-only trust plane in installed trees, leaves the service and runs alive after the TUI exits, refuses non-loopback URLs, and prints no key material. Legacy `/usr/bin/peerforge-adverge-coding` (serve default + `--tui`) and `/usr/bin/peerforge-adverge-coding-gui` are preserved. Desktop entries are **Coding (TUI)** (`coding --tui`, Terminal=true, `utilities-terminal`, `TryExec=coding`) and **Coding (GUI)** (`coding --gui`, Terminal=false, product icon), with the guide entry separate. Diagram sources: flowchart LR [`docs/diagrams/launcher-lifecycle.mmd`](diagrams/launcher-lifecycle.mmd) and sequenceDiagram [`docs/diagrams/launcher-sequence.mmd`](diagrams/launcher-sequence.mmd).
- `adverge tui` is the terminal operator console over the same API: the
  overview projection, Work composer/plan/run, Sources, Review, Runs (live SSE
  activity with runtime/status polling fallback), Quality, Cost and Settings
  surfaces plus the provider overlay. Reads are read-only projections; writes
  (run, stop, review decision, budget, source text/link/file upload/delete and
  pattern promote, advisory result-card review decisions, local-engine
  selection, provider configuration) use the existing `/api/v3` routes with
  explicit confirmation.
  Headless bearer auth resolves `ADVERGE_API_KEY` then the documented 0600
  state key file; 401 renders `auth_required` with the key source and disables
  writes. `--once` renders deterministic snapshots with no ANSI escapes.
- `adverge/skeleton/` is an optional deterministic structure layer: it parses a strict YAML-subset skeleton with no YAML library, validates AST signatures and contracts (each must name its own function and parse as a safe expression), scores quality, checks a draft's function/argument/security compliance, and enforces DRAFT→REVIEWED→ACTIVE→SUPERSEDED. With no skeleton, behaviour is unchanged.
- A provider route is a dispatch-time overlay: a mapping replaces the agent's
  `api_base`, `api_backend`, `api_protocol`, and key reference. The config file
  keeps the canonical six-agent pool; `apply_routing` never rewrites it.
- `swarm_sequential` spawns one CLI harness per step through
  `adverge/phases/cli_harness.py` (`run_in_worktree`) and
  `adverge/phases/agent_spawner.py` (`spawn_cli_agent`). Two paths are
  supported: an `exec` argv (preferred; prompt appended as the last argument)
  and, for the shipped/documented `command` shape, `/bin/sh -lc <command>` with
  the prompt on stdin. Both run with cwd = the step worktree, a persistent 0700
  workspace, and a process-group deadline that kills a hung harness; the step
  record and the launch snapshot name which path ran (`spawn_mode`). An
  interactive CLI that ignores stdin is bounded by the step timeout — that is
  stated, not assumed away. See [`MODE_NAMING.md`](MODE_NAMING.md).

- A sequential step after the first is shown **what the earlier steps wrote**
  (PART 416): the accepted steps' own reports, chronological with the newest
  last, each line quoted so untrusted text cannot form a heading or a table row,
  each message redacted with the log-tail patterns, the whole block bounded by
  `prior_outputs_max_chars` (6000 default) with the oldest dropped first.
  `prior_outputs` selects `accepted` (default), `latest` or `off`; every step
  record states `{steps, chars, truncated, mode}`. This is state under a budget,
  not an append-only transcript — an unbounded transcript grows the prompt
  `O(T)` and cumulative tokens `O(T²)`, which is the failure mode PART 140
  measures.

- Health is measured, and it is measured the way dispatch works (PART 416). A
  roster row can declare a shell wrapper (`zsh -c 'source ~/.zshrc; pi'`); the
  wrapper's `source` is what puts the harness on PATH, so a bare
  `command -v pi` answers 127 under the minimal PATH a service or cron job
  provides while the spawn succeeds. The shipped probes therefore run in the
  same wrapper as the command, and a probe that fails while the dispatch
  command resolves is named `health_check_disagrees_with_dispatch` (with
  `dispatch_resolvable` in the health record) instead of being reported as a
  broken harness. `tests/test_part479_health_matches_dispatch.py` refuses a
  roster that reintroduces the mismatch.

- That carried block is reduced by a **carry ladder** (PART 417), not one lever:
  `verbatim` → `distill` → `fold` → `ref` → `drop`, descended only as far as the
  budget requires, newest-first with the residual spent nearest-first so the
  oldest falls off first, and never with an older report in more detail than a
  newer one. A dropped report is counted and named. Inline media is never
  carried as bytes, for any format (PART 422): a `data:` URI, an HTML media
  element with an embedded payload, a markdown reference image and a bare base64
  block become bounded pointers and are counted, because a prompt is the one
  place a binary cannot be used for anything. A binary/non-text committed file is
  named `omitted: binary or non-text file`, never rendered as mojibake. The step
  record carries `prior_outputs.tiers`, so what each model was shown is
  checkable.

## 2. Interface shape

```mermaid
flowchart LR
  R["Rail 232px<br/>01–08 surfaces<br/>context facts"]
  F["Focus<br/>page head · regions · table/form<br/>only primary scroll"]
  I["Inspector 344px<br/>PROVENANCE · BOUNDARY · SCOPE<br/>FLOW · selection · HEALTH · LATEST"]
  R --> F --> I
```

The shell is `header 34px / body(rail · focus · inspector) / status 22px`.
The header is a shortcut strip, not the full navigation; the rail is the full
surface register. The inspector is shell-owned and outside the surface host. A
surface supplies data through `ctx.inspect(sections, selection)`; it never
supplies inspector DOM. Closing the inspector (the pane's ✕ button or the
header `Inspector` toggle) removes the third column and the focus pane widens;
the pane clears so stale facts cannot show, and the closed state persists per
browser (`pf-inspector-closed`). A refresh of the same route keeps it closed;
navigating to another surface or a genuine new `ctx.inspect` selection reopens
it. A route change clears selection sections.

Inside a surface:

- A **page head** carries the eyebrow, noun, at most one state chip, the
  sub-view control, and the last measured read.
- A **region** has a header, one purpose sentence, the body, and a provenance
  footer. It is a ruled section, not a card in a card.
- A **workbench** is **Scope** (filters/sections) and **Focus** (table/detail/
  form). The shell inspector is the third pane. The surface never repeats the
  global rail.
- Low-frequency sub-views remain addressable. Settings → Advanced is three tabs
  (`Engine`, `Sources`, `Platform`); one group is visible at a time.

| Surface | Sub-views | Shape |
|---|---|---|
| Overview | `home`, `activity`, `fleet` | situation dashboard; Activity is the observability board |
| Work | eight mode routes | composer + run detail; an open run fills the focus pane; a `swarm_sequential` run lists its chain steps from `/api/v3/sequential/status` |
| Sources | `library`, `add`, `patterns` | Scope/Focus; source detail in the inspector |
| Review | `queue`, `history`, `conversations` | Scope/Focus; queue decisions + read-only AgentsView metadata |
| Runs | `all`, `graph`, `experiments`, `time-travel` | Scope/Focus; run detail below the table and in the inspector |
| Quality | `invariants`, `checks`, `blind-spots`, `ablation`, `calibration`, `research` | dashboard; reports and disclosures |
| Cost | `today`, `modes`, `budget`, `pareto` | dashboard; budget form; Pareto links to runs |
| Settings | `appearance`, `behaviour`, `providers`, `data`, `advanced`, `about` | Scope/Focus; typed inspector |

The register is `gui/frontend/shell/pf-registry.js`. It also carries each
surface's boundary (`boundary`, `reads`, `writes`) and the flow links the
inspector renders. The eight-surface budget is normative; a read-only
projection such as Activity is a sub-view, never a ninth surface.

### 2.1 The feature chain

```mermaid
flowchart LR
  S[Sources] --> W[Work]
  W --> R[Runs]
  R --> V[Review]
  R --> Q[Quality]
  R --> C[Cost]
  T[Settings] -. configures .-> S
  T -. configures .-> W
  T -. configures .-> R
```

`?run=<task_id>` is the shared key. A source is attached to a run; a run writes
phases, events, artefacts, and cost; Review decides artefacts; Quality measures
verification; Cost reads the ledger. A surface may show an upstream count and
link to the owner, but not recompute it.

### 2.2 Agent plan and last-run evidence

The plan is resolved from the saved mode config at read time and again at
dispatch; the Last run card reads the run's own frozen record instead of
re-resolving today's config.

```mermaid
sequenceDiagram
  autonumber
  participant UI as Settings Agents
  participant API as FastAPI service
  participant Resolver as Agent plan resolver
  participant Config as Saved mode config
  participant Engine as AC engine
  participant Result as Run result

  UI->>API: GET /api/v3/agent-plan
  API->>Resolver: plans_for(config, AC_MODES)
  Resolver->>Config: read saved mode plan
  Config-->>Resolver: pool, selected, bounds, fallback, sequence
  Resolver-->>API: plan plus warnings
  API->>Result: newest result.json by mtime
  Result-->>API: frozen plan and agent_attempts
  API-->>UI: roster, modes, last_run planned vs actual
  UI->>API: POST /api/v3/agent-plan (Save)
  API->>Resolver: save_plan(mode, body)
  Resolver->>Config: validate, then atomic write
  Config-->>API: saved plan
  Engine->>Resolver: resolve_plan(config, mode, session_config)
  Resolver-->>Engine: exact dispatch plan
  Engine->>Result: write plan and agent_attempts
```

A read makes no model call and reads no credential. A missing tasks root or no
readable record yields no Last run; an unreadable newest record is skipped rather
than rendered as an empty success. A readable record without a frozen plan
renders the explicit "plan was not recorded" state. The editor is
gated by `tests/test_agent_plan.py`; the comparison and its empty state by
`tests/test_agent_plan_last_run.py`.

### 2.3 The run page's terminal frame

The run surface re-reads `/api/v3/status/<id>` on every event that can change the
run's own state, and reloads the artefact list once the run is terminal. The
engine's last event is `run_finished` (type, `status`), not `run_completed`; the
list named only the block/fail family, so the last re-read was the FINAL_OUTPUT
`graph_transition` — sent before the task row was written as `completed`. A solo
run then read RUNNING and "no output file" until the page was reloaded. The
surface now paints the terminal word from the event, reloads artefacts, and
re-reads the canonical row at 600 ms and 2.4 s. `tests/test_part377_run_state_refresh.py`
pins the list, both retries and the reload.

### 2.4 The final output reader

The run surface names the deliverable, its checks and its state; the reader is
what makes the answer accessible. `_deliverable` returns the file's text (capped
at 256 KiB, `truncated` when it was), and `run_artifacts.build` puts the same
text on the manifest's document row, so `/api/v3/result/<task>` and
`/api/v3/run/<task>/artefacts` agree without a second read. The Work surface
offers **View final output** in the run activity, the status row and the
delivered section; the dialog shows the text with Download .md, Copy and Close,
and auto-opens once per task when a run reaches a terminal state with a real
output. A placeholder or an absent file keeps the dialog closed and the page
names the state instead. `tests/test_final_output_viewer.py` and
`tests/test_part371_deliverable.py` pin the text, the cap, the buttons and the
dialog.

## 3. Theme and density

| Layer | Rule |
|---|---|
| Canvas | `--pf-bg #0F0F1A`; panel `#151520`; raised `#1A1A2E`; sunken `#0B0B12`; hairline `#30363D` |
| Type | 9px micro, 10px data, 11px body, 13px title, 18px display; no 7/12/22 drift; tabs 10px; monospace; tabular numerals; 1.45 line-height |
| Rows | 24px working, 21px dense; tables stay one line and scroll horizontally rather than stacking cells |
| Geometry | 2–3px radii; 232px rail; 344px inspector; 34px header; 22px status |
| Field health | `data-health` + 1px ring + 8% tint + state word + reason; value text stays `--pf-fg` |
| Controls | every `input`/`select`/`textarea`/`option` has explicit background and colour; autofill overridden |
| Contrast | Part 362 §362.3; every foreground/background pair ≥ 4.5:1 |
| Motion | respects `prefers-reduced-motion` and the in-app override |

Theme, density, contrast, and motion are stored under `pf.preferences` and
applied by the no-flash boot script before first paint. The native window uses
a stable default origin so `localStorage` survives a restart.

## Task tree, coordination, layered safety and mode-neutral activity (PART 433)

`swarm_tasktree` is a selectable AC mode using coding roster harnesses, the
saved agent plan and provider/model routes. `adverge/swarm/task_tree.py` is the
stdlib five-table task tree over `adverge/swarm/blackboard.py`;
`adverge/orchestration/task_coordination.py` wraps existing modes default-on with
explicit opt-out (`coordination: false` or `{"task_tree": false}`), writing
`tasks/<id>/coordination/board.json` without changing any mode's phases,
topology or gate. `adverge/integrity/action_monitor.py` adds the layered
pre-spawn gate (`off`/`observe`/`enforce`, fail-closed classifier, team/member
containment and `.blocked.json`) and the bounded cross-agent `OfflineMonitor`.
`adverge/budget/limits.py` adds operator-armed wall/call ceilings and one-shot
0.25/0.5/0.75/0.9 time-remaining reminders carried as `TIME REMAINING ...` in
prompts. `adverge/observability/run_record.py`, `swarm_map.py` and
`swarm_activity.py` normalize all ported modes for the bounded read-only
`/api/v3/runs/swarm-activity`, `/api/v3/runs/swarm-map` and
`/api/v3/observability/swarm-activity` projections and the Runs Graph Swarm
Activity panel. The TUI knows `swarm_tasktree` (TASK TREE lane, mode-plan phase
order, generic terminal statuses).

Diagrams (Mermaid `flowchart`):
[`docs/diagrams/swarm-coordination-safety.mmd`](diagrams/swarm-coordination-safety.mmd)
and [`docs/diagrams/swarm-tasktree-role-routing.mmd`](diagrams/swarm-tasktree-role-routing.mmd).
Full reference: [`docs/swarm_tasktree.md`](swarm_tasktree.md) and
[`docs/learnings/swarm-team-scaling-learnings.md`](learnings/swarm-team-scaling-learnings.md).
Boundary: the monitor inspects the outgoing prompt and argv only (not tool calls
inside an external CLI harness); helpers run sequentially in this build.

## Application data architecture (2026-12-15)

The application is self-contained in this repository root. Shipped code, configuration defaults, assets and documentation are read-only inputs; user data and runtime state live outside the application package.

| Layer | Where it lives | Notes |
|---|---|---|
| Shipped defaults | `config/`, `assets/`, `docs/`, shipped references | read-only; never overwritten by normal use |
| User data and state | `$ADVERGE_STATE_DIR` or `~/.local/state/peerforge-adverge-coding`; installed service `/var/lib/peerforge-adverge-coding/`; curated sources via `$ADVERGE_SOURCES_DIR` | tasks, workspace, ledgers, logs, provider records and curated sources stay on the user's machine |
| Optional user workspace | an absolute writable folder chosen in Settings -> Data workspace, or `--workspace PATH` for one run | curated writes go to that folder; runtime state stays in the user state root; an invalid path is an explicit error with no silent fallback |

The GUI and local API write only through the runtime data resolver. Shipped defaults remain read-only and are merged with the active private layer at load time. Every save returns and displays the exact saved path. Nothing the user adds is uploaded to GitHub, and the application package contains no personal data.

Diagram sources:
 - flowchart LR: [`docs/diagrams/data-locations.mmd`](diagrams/data-locations.mmd)
 - flowchart LR: [`docs/diagrams/launcher-lifecycle.mmd`](diagrams/launcher-lifecycle.mmd)
 - sequenceDiagram: [`docs/diagrams/launcher-sequence.mmd`](diagrams/launcher-sequence.mmd)
 - sequenceDiagram: [`docs/diagrams/data-location-write-path.mmd`](diagrams/data-location-write-path.mmd)
- stateDiagram-v2: [`docs/diagrams/data-location-decision.mmd`](diagrams/data-location-decision.mmd)
- classDiagram: [`docs/diagrams/data-location-workspace-binding.mmd`](diagrams/data-location-workspace-binding.mmd)
- user-guide visual: [`docs/user-guide/images/data-locations.svg`](user-guide/images/data-locations.svg)

## 4. Packaging and process lifetime

```mermaid
flowchart LR
   DEB[".deb"] --> OPT["/opt/peerforge-adverge-coding"]
   DEB --> BIN["/usr/bin/peerforge-adverge-coding<br/>legacy serve default + --tui"]
   DEB --> CODE["/usr/bin/coding + /usr/bin/pf-coding<br/>identical TUI-first launchers"]
   DEB --> GUI["/usr/bin/peerforge-adverge-coding-gui"]
   DEB --> UNIT["systemd unit"]
   DEB --> ENTRY["desktop entries: Coding (TUI) + Coding (GUI) + Guide"]
   CODE --> LAUNCHER["adverge/launcher.py"]
   LAUNCHER --> SIDECAR2["reuse/start loopback service"]
   GUI --> SIDECAR["loopback FastAPI sidecar"]
   SIDECAR --> ENGINE2["engine"]
   SIDECAR2 --> ENGINE2
```

- Icon assets: `docs/user-guide/images/readme-icon.svg` is the flat geometric
  product mark; packaging installs `peerforge-adverge-coding.svg` in
  `hicolor/scalable/apps`.
- The service unit and native launcher are namespaced
  `peerforge-adverge-coding` so sibling PeerForge builds can coexist.
- The native launcher keeps the engine on `127.0.0.1`, passes the API key
  through the child environment, pins navigation to the engine origin, and
  stops the sidecar on window close, `Ctrl+Q`, or a signal.
- `install.sh` is the entry point: default service install, `gui`/`all` for the
  native client. `scripts/build_deb.sh` stages in `/tmp`; the package ships the
  v9.10 spec and the operator-console companion; `verify_deb.sh` checks the
  payload; `test_install_rootless.sh` runs a real `dpkg --root` install/purge.
- macOS `.app` construction is an external build obligation (`T-MODE-03`). It
  is not claimed on a Linux host.

## 5. Where the maps live

| Map | Path |
|---|---|
| Feature/component traceability | `FOUNDATIONS/traceability.json` |
| Six diagram styles per item | `FOUNDATIONS/diagrams/features/`, `FOUNDATIONS/diagrams/components/` |
| Diagram source vs retained legacy sets | `FOUNDATIONS/diagrams/README.md`, `FOUNDATIONS/diagrams/legacy_toplevel.txt` |
| Accessibility contract, verification, and gaps | `docs/ACCESSIBILITY.md` |
| POC/refimpl trees and test harnesses | `docs/POC_MAP.md` |
| Operator-console visual contract | the operator-console density contract |
| UI provenance and source decisions | `docs/UI_UX_PROVENANCE.md` |
| Current capability statement | `docs/CAPABILITIES.md` |
| Verification evidence | `reports/VERIFICATION_LOG.md` |
| Surface register | `gui/frontend/shell/pf-registry.js` |
| Projection contract | Part 362 §362.12; `gui/backend/main.py` `/api/v3/observability` |
| Inspector contract | Part 362 §362.14; `gui/frontend/shell/pf-shell.js` `ctx.inspect` |
| Terminal client | Part 362 §362.15; `adverge/tui.py`, `adverge/cli.py observability` |

The generated diagrams are rebuilt from `FOUNDATIONS/features/*.yaml` and
`FOUNDATIONS/components/*.yaml`:

```bash
python3 scripts/continuity/regenerate.py
python3 scripts/continuity/check_foundations_sync.py
```

## 6. Research path (Part 361)

Part 361 adds measurement, not a second application. It reuses the service, the
ledger, the source store, and the eight-surface shell.

```text
Work / research query
  → ResearchCascade (adverge/retrieval/cascade.py)
      Stage 1 memory → Stage 2 identifier/URL → Stage 3 scholarly → Stage 4 web
  → SourceRegistry (session-scoped; verdicts ok/empty/blocked/rate_limited/error/budget_exhausted)
  → Proposer → Falsifier → Judge (adverge/retrieval/verify_claim.py)
  → Observatory / BlindSpotAtlas / MageroCycle (adverge/retrieval/compounding.py)
  → eval rigor, budget meter, microarch probe
  → Quality → Research (five ?tab= views)
```

| Layer | Module | Contract |
|---|---|---|
| Cascade | `adverge/retrieval/cascade.py` | cost-ordered stages; a Stage-3 partial never escalates; empty query never reaches a source |
| Registry | `adverge/retrieval/source_registry.py` | per-session; validation fails closed; `retracted=None` means unchecked, never false |
| Verification | `adverge/retrieval/verify_claim.py` | Falsifier blind to the verdict; Judge must differ from Proposer |
| Eval rigor | `adverge/retrieval/eval_rigor.py` | per-slice recall, binomial SE only above threshold, completeness, target gate |
| Microarch | `adverge/retrieval/microarch_probe.py` | retrieval-only scope; every unavailable measurement is a named skip, never 0 |
| Compounding | `adverge/retrieval/compounding.py` | append-only Observatory, deterministic Atlas, Magero applies to the next session |
| Connectors | `adverge/retrieval/connectors.py` | transport injected; per-connector token bucket; parsers tested offline |
| Budget/target | `adverge/microarch/budget_meter.py`, `target_metrics.py` | per-call accounting; `guard()` halts at the envelope; unmet renders `not met` |
| State records | `adverge/eval/wavefunction_bench.py` | append-only JSONL; recomputable provenance hash; replay is idempotent |
| API | `gui/backend/main.py` | `/api/v3/research/{status,eval,replay,budget-stream,magero/rotate}` |
| CLI | `adverge/cli.py` | `adverge research status|eval|replay|weights|augment` |
| UI | `gui/frontend/surfaces/surface-quality.js` | Quality → Research; five tabs; source tier always named |

Design constraints:

- No new surface, no second navigation. Research is a Quality sub-view inside
  the existing eight-surface shell.
- Importing `adverge.retrieval` opens no network connection. Connectors require
  an injected transport and fail with `transport_not_configured` otherwise.
- FREEZE-1 surfaces (GENERATE/CRITIQUE/REVISE/VERIFY, convergence, tiebreaker,
  mode registry, AGENT-PURGE) are untouched.
- Measured values that do not exist yet are reported as words
  (`not configured`, `loaded_no_retrieval`, `n/a`), never as zero.

## 7. Operator console implementation (Part 362)

| Concern | Implementation | Rule |
|---|---|---|
| Rail | `pf-shell.js`, `.pf-rail` | eight surfaces, numbered, hints, context facts; full navigation |
| Progress dock | `#pf-progress-dock`, `dockModel` in `pf-shell.js` | lower-left in the rail; page/view label always, `No active task` when idle, segmented phases only from real payloads, ARIA progressbar only for a real done/total, spinner only while live |
| Focus | `pf-surface-host` | only primary scroll container; one surface at a time |
| Inspector | `#pf-inspector`, `ctx.inspect` | typed sections, shell-owned; selection-scoped facts only; closable (✕), persisted and cleared on close, reopens on surface/selection |
| Projection | `GET /api/v3/observability` | authenticated, read-only, windowed events, flow/jobs/artefacts/checks |
| Activity board | `surface-overview.js` Activity | band + flow + timeline + jobs + ledger + checks + artefacts |
| Tables | `surface-kit.js` | one line per row, right-aligned numerics, sticky head, horizontal scroll |
| Status fields | `[data-health]`, `.pf-field__state` | ring + tint + word + reason, never colour alone |
| State words | `.pf-badge`, `.pf-prov` | borderless colour-only word (no frame/fill/uppercase), status classes and `data-status` retained |
| Active step | `.pf-stage[data-state="current"]::before`, `.pf-region__dot` | pulsing accent dot instead of an uppercase "NEXT" label; no tooltip; off under reduced motion |
| Conversations | `surface-review.js`, `/api/v3/conversations` | read-only AgentsView metadata; missing DB is explicit |
| Terminal | `adverge/cli.py observability`, `adverge/tui.py`, `adverge/tui_views/` | same projection across eight TUI surfaces; reads are projections, writes use existing API routes after confirmation; `--once` snapshot |
| Native | `gui/native/peerforge_native.py` | same shell and tokens; no second stylesheet or navigation; run it with the **system** `python3`, because `python3-gi`/WebKit are distro packages a project venv does not see — the launcher says so when `gi` is missing |
| Runs ledger | `surface-runs.js`, `GET /api/v3/runs` | four band cells; six columns; `outcome.note` + `outcome.source` (`queue` / `deliverable` / null) — the queue's recorded reason wins, and only a `queue` sentence is drawn under the outcome word |
| Table text | `.pf-wrap` on a prose or token cell | a sentence wraps; an id, time, count or amount stays nowrap, so no figure reflows to pay for a table's width |
| QA hardening | Part 362 §362.20; CSS/JS/service | numeric `td.pf-num` stays `table-cell`; band min 96px; write→read refresh; ingest reasons/bounds; bulk persistence; Advanced tabs; state isolation |

Tests that guard the contract:

- `tests/test_part362_design.py` — tokens, rail, inspector, IA, projection,
  field health, table density, chain, terminal.
- `tests/test_progress_dock_ui.py` — pure dock state/route-label derivation,
  no fabricated progress, ARIA attributes, token CSS, button busy/disabled
  states and `K.button` options.
- `tests/test_service.py` — observability windowing, operator events, bulk
  decisions, conversations, bounds.
 - `tests/test_tui.py` — native prompt-first shell frame, status words, `--once`.
- `tests/test_launcher.py` — canonical aliases, TTY default, explicit modes/flags, attach/no-start, autostart lock/pid/log/bounded readiness, doctor redaction, desktop entries, legacy wrapper preservation.
- `tests/test_tui_plan.py` — pure model/key/auth/SSE reducers, 120×40 and 80×24 snapshots, provider-overlay precedence, `S` stop scope, write confirmations/refusals, Unicode cell clipping.
- `scripts/verify_ui_contract.py`, `scripts/ui_smoke_test.mjs`,
  `scripts/ui_click_audit.mjs`, `scripts/audit_ui_wiring.py`.

## The native tier (Part 366)

Python drives, the native tier computes, Python verifies. Six `cdylib` crates and
three binaries sit behind one C ABI (`PfBuf` + JSON envelope, version handshake
first), and **every call has a pure-Python twin that stays the default**:
`PEERFORGE_NATIVE=0`, a missing artefact or a refused handshake all fall back
without raising into a request. Five entry points are delegated, each with a parity
test: `TraceDB`, `pattern_observatory.analyse`, `canonicalize._fenced_blocks`,
`structural_convergence.{signature,report}` / `swarm_graph.analyse`, and
`BlindSpotAtlas._embed`. `spawn` has no tree caller, and `pf-cli`/`pf-stream`/
`pf-matrix` are installed but not wired — the spec's gap register says so rather
than implying a complete tier.

Pins are checked on load (`adverge/native/manifest.json`, `ML_SHA_MISMATCH` refuses
the library), the buffer has exactly one free site (`adverge/native/envelope.py`),
and native code is unreachable from the frozen AC engine or `convergence.py`. Build
with `make native && make manifest`; a host without a toolchain loses speed and
nothing else. Full account: `docs/native_tier.md`.

## Provider records and harness routes: one store, four surfaces

Part 363 replaced the config-overlay provider model with records. The constraints,
in the order they bite:

1. **One store, one vocabulary.** A record is one routable endpoint in
   `$ADVERGE_STATE_DIR/provider_records.json`; the catalog only prefills a form. A
   provider the catalog has never heard of is a valid record, and an id that is
   not a catalog id is not special-cased anywhere.
2. **A record may carry no models.** An endpoint that publishes nothing (or
   answers `401` until a key is stored) must still be creatable, otherwise the key
   can never be stored. The route then reports `no model is selected`.
3. **Fetch is a read; saving the list is a write.** The model-list URL derivation
   is one idempotent function (a doubled `/models` suffix was the failure that
   made every fetch answer `base URL must start with http:// or https://`). The
   saved list is the routing picker's menu: web Save, TUI `f`, CLI
   `provider discover ID --save` all write the same `models` array, and a default
   outside it is refused.
4. **A route is a confirmed provider *and* a confirmed model.** The routing row's
   model cell is a picker over the record's saved list, not free text; a value the
   endpoint no longer publishes is shown as `(not in the saved list)` rather than
   silently kept.
5. **Keys are write-only.** The store exposes `key_state` (present / missing /
   none) and a setter; there is no getter on any request path.
6. **Readiness precedes dispatch.** `mapping_problems` → `ROUTE_BLOCKED`; a route
   file that cannot be read fails closed (`ROUTE_UNREADABLE`); `apply_routing`
   then replaces the endpoint, model, protocol and credential on a deep copy, so
   the harness configuration stays human-owned and reproducible.
7. **A read failure is JSON, never silence.** A provider read that cannot reach
   its state answers `503` with the reason, because an empty body on
   `GET /settings/providers` is indistinguishable from "no providers".
8. **One saved list, two subsets (§363.18).** `models` is replaced in place by a
   fetch; `curated` and `free` are subsets of it, pruned when a refetch drops an
   id, and refused (`422`, field named) when a selection names an id the list does
   not carry. A default the new list no longer carries is kept and reported as
   `default_status: not-in-list`, which blocks its route before a spawn. Free
   candidates are the operator's picks plus labelled ids (`free`, `:free`), because
   some providers serve free models without labelling them. The web record row
   shows the curated chips and a select per set, the form's **Saved list: curated
   and free** editor ticks saved rows, `provider select` and the TUI's `s` call
   the same `POST /settings/providers/{id}/selection`, and
   `POST /settings/providers/{id}/default` is the only other default write.

**The packaged policy seeds the matrix (2026-12-13).** `policy_records()` turns
`config/local_model_policy.json` into the same record shape, and
`effective_records()` merges those rows under the saved ones: a saved record wins
by id, so an operator edit is never shadowed by a packaged default, and a cloud
row appears only when its key variable is set. `harness_status()` and the
console's `_provider_rows()` read the effective rows; write paths keep
`records()`/`record()` so a packaged default is never overwritten or deleted.
Without this a fresh installed state reported `0 provider records` even though
the policy already named endpoints.

```mermaid
flowchart LR
  P["config/local_model_policy.json<br/>(packaged, read-only)"] --> PR["policy_records()"]
  S["$ADVERGE_STATE_DIR/<br/>provider_records.json<br/>(operator, writable)"] --> R["records()"]
  PR --> E["effective_records()<br/>saved wins by id"]
  R --> E
  E --> C["harness_status / console rows"]
  R --> W["write paths<br/>promote, save, delete"]
```

Surfaces: the web console (`Settings → Providers`, tabs Providers / Routing /
Checks), the native window (same shell), the TUI (`p` frame: `a` add, `k` key,
`f` fetch+save, `d` delete, `b` bind, `u` unbind), and `adverge/provider` in the
CLI. Every write goes through the same API, so no surface computes its own
readiness.

Covered by `tests/test_provider_routing.py`, `tests/test_part365_provider_endpoints.py`.

## Per-mode agent pools

`select_agents` now takes the mode into account: the eligible set is
`modes.<mode>.pool` when declared and the whole roster otherwise, so an unconfigured
install is unchanged, and `min_agents` / `max_agents` come from the same block instead
of being carried by every caller. A session request is honoured inside the pool; a
request below the floor is filled from the pool and never from an agent the mode does
not admit.

`adverge/modes/pool.py` is a helper, not a mode: it is listed in
`doctor.NON_MODE_MODULES`, otherwise `doctor --modes` reports `extra=['pool']` and
fails a correct tree. The mode names it accepts are normalised through
`adverge.modes.aliases`, and the dispatchable set comes from
`adverge.modes.registry.PORTED_MODES` (twelve dispatch ids in this harness;
`NOT_PORTED_MODES` is empty). `SELECTABLE_MODES` is the nine AC modes a
selector may render (the opt-in `swarm_phased` and `swarm_tasktree` included); Batch, RSI and
System are capability rows (Part 394/395), not modes.
See [`MODE_NAMING.md`](MODE_NAMING.md) and
[`diagrams/swarm-modes.mmd`](diagrams/swarm-modes.mmd).

## AC modes and capabilities (Parts 394–395)

`adverge/modes/registry.py` declares `AC_MODES` (nine), `SELECTABLE_MODES`
(`PORTED_MODES ∩ AC_MODES`) and `ORCHESTRATION_CAPABILITIES` (Batch, RSI,
System). `PORTED_MODES` and `ALL_MODE_IDS` are twelve: the ten historical ids,
the opt-in AMS phased structure and the selectable task-tree mode, none of which
replaces the convergence default. The three
capability ids left the selector, not dispatch.

`adverge/orchestration/capabilities.py` is the single honesty point.
`available` is measured from the runner import; `integral` is measured from the
declared `integral_module` requiring `INTEGRAL = True`; `entry` is the resolved
module:symbol. A legacy capability id reached through `--mode` still runs and
records `CAPABILITY_NOT_AC_MODE`; `--capability` is the explicit entry point.
`GET /api/v3/modes` serves the nine AC modes under `modes` and the three under
`capabilities`.

Batch is integral in this harness: `adverge/orchestration/batch.py` runs
independent items with one invocation scope per attempt, retry then quarantine,
and an accepted-artifact summary. `swarm_batch` is its compatibility adapter.
RSI and System are now `integral: true`; all three orchestration layers have measured rows.

## Invocation lifecycle (Part 396)

Every coding spawn — `phases/agent_spawner.spawn_agent` (generate, model
critique, model revise) and `spawn_cli_agent` (the sequential chain) — opens an
`InvocationScope` under `task_dir/invocations/<invocation_id>/`. The scope
records a start checkpoint, the context reading (tokens, utilisation,
truncation), an effect on success and a handoff with no effect on failure. An
invocation with no effect is not complete. Thresholds are 70% refresh, 85%
compact and 92% stop; they are computed and recorded with each observation, and
no shipped caller currently branches on `refresh`/`compact`/`stop`. A scope never
manufactures a missing task directory. See
[`diagrams/invocation-lifecycle.mmd`](diagrams/invocation-lifecycle.mmd).

## Mode-level handoff (Part 397)

Every AC mode, not only `swarm_sequential`, has a handover a fresh process can
read. `adverge/runner/mode_handoff.py` writes `tasks/<task_id>/mode_handoff.json`
at the mode boundary: goal, constraints, refs, phase, accepted artifact refs,
pending work and the last error. It is bounded and redacted and never contains
a prompt or transcript.

`run_pipeline` calls `prepare()` before dispatch and `finish_result()` after it;
`modes/_common.run_stage` adds a start and result checkpoint around the shared AC
loop. A run with `resume_from_handoff: true` gets the compact handoff block as
its task prefix and records `resumed: true`. `runner/handoff.py` remains the
sequential chain's pinned contract; the generic record is additive. See
[`MODE_HANDOFF.md`](MODE_HANDOFF.md) and
[`diagrams/mode-handoff.mmd`](diagrams/mode-handoff.mmd).

## Stage modes (Part 393)

The mode is the default for every model-call-dependent stage. A session may
override one stage without changing the global mode: `effective_stage_mode`
reads `session_config.stage_modes[stage]`, then `session_config.mode`, then the
caller's default. In the shared AC loop the two live lookups are `critique`
and `revise`.

- `critique: swarm_solo` keeps the deterministic objections and skips the model
  critique; any other mode asks each critic to spawn a `CRITIQUE` turn.
- `revise: swarm_solo` uses the mechanical revision; any other mode asks each
  agent to spawn a `REVISE` turn. A model revision replaces the draft only when
  it contains both an implementation and a tests block.
- `verify` is not a stage mode. The AST/test/canary gate always runs.

The composer matrix exposes only `critique` and `revise` and sends
`session_config.stage_modes`; the queue and `run_pipeline` preserve it in
`tasks/<id>/session_config.json`. `adverge/stage_modes.py` owns the closed
`MODES` and `STAGES` tuples; `tests/test_stage_modes_coding.py` proves the two
modes take different model paths.

## Generated user-guide reference

`scripts/user_guide_contract.py` reads the shipped CLI parsers, API route tables, UI navigation model and the narrative guide, then writes `docs/user-guide/features.json`, `REFERENCE.md` and `reference.html`. `scripts/user_guide_pdf.py` derives `USER-GUIDE.md` and `user-guide.pdf` (cover + narrative + reference) from the same HTML. Every row names its source file; no model writes a row. The service serves the directory at `/docs/user-guide/` and the header links it as **Guide**, so the editions are reachable without searching the install prefix. `tests/test_user_guide_contract.py` runs both generators in `--check` mode and fails on drift, a missing source, a broken guide image/anchor, a missing edition link, or a missing app route/navigation declaration. See `docs/diagrams/user-guide-pipeline.mmd` and `docs/user-guide/README.md`.


## Sanitation check (whole task corpus)

`dedupe_report(policy)` reads every saved task input (the per-task object index)
and groups exact bytes and normalised text, with superset/subset relations.
`GET /api/v3/system/sanitize` exposes the report read-only; the Settings → Data
card and the TUI Sources pane render it. Task inputs have no trash, so there is
no apply path in this product.

```mermaid
flowchart LR
  A[uploaded task inputs] --> I[object index]
  I --> D[dedupe_report]
  D --> R[read-only report]
  R --> W[Settings · Data]
  R --> TUI[TUI Sources]
```

## Everyday vs advanced, measured (2026-12-02)

The shared register's PART 471 closed a settings-partition defect in the research
tree. This product has no `settings-map.js` and needs none: Settings is a
two-level page (seven categories; the default Appearance category renders four
fields), so the everyday/advanced split is the category row plus the Advanced
category rather than a six-row key budget. The rail is the eight declared
surfaces, one primary action per surface (`Start a run`; `Open quality` is
quieter). `scripts/verify_ui_contract.py --strict` remains the UI gate.

Shared-blob refcounting (PART 472) has no surface here: task inputs are file
paths, a delete moves a path to the manifest-backed trash, and scan-only
sanitation never purges. Do not port a blob store to satisfy a row.


## Sequential context and the finished-chain gate

`swarm_sequential` does not append an unbounded transcript. Each step is shown
the **accepted lineage** under a byte budget (`prior_outputs_max_chars`, default
6000): the newest report is rendered first and may use three quarters of the
budget, the residual is spent nearest-first, and a report descends the ladder
`verbatim → distill → fold → ref → drop` only when the budget cannot absorb it.
Inline media is stripped before any rung; every carried line is quoted and
redacted; the step record carries `prior_outputs: {steps, chars, truncated, mode,
tiers}`. The trigger is the budget, not the chain length.

The ladder is not the whole plan. `adverge/runner/context_plan.py` (PART 421)
composes it with a per-model window fitter (`adverge/runner/context_budget.py`)
and the shared invocation ledger, at six named trigger points:

| trigger | when | effect |
|---|---|---|
| `pre_render` | before any rung | inline media becomes a reference; secret shapes are redacted |
| `ladder` | rung selection | newest-first, three-quarters cap, nearest-first residual |
| `guard` | after the ladder | a dropped step's commit/ref/path/digest is named in a bounded `Provenance` footer; ladder + footer never exceed the cap |
| `fit` | after assembly | the whole prompt is fitted to the model window with `max(1024, window // 6)` reserve; unknown window passes the exact prompt |
| `budget` | after the fit | utilisation maps to `continue`/`refresh`/`compact`/`stop` and is recorded as an observation; no shipped caller branches on the action yet |
| `post_spawn` | around the step | the step record carries the context facts, an `InvocationScope` ledger records the observation under `seq/invocations/step-N-<harness>/`, and the window is exported as `PEERFORGE_CONTEXT_WINDOW` / `PEERFORGE_CONTEXT_TRUNCATED` |

An agent row may declare `context_window` (also `model_context_window` /
`context_length`) because a CLI harness picks its own model. A non-UTF-8 message,
artifact or committed file is decoded with replacement: a bad byte is a bounded
record, not a dead chain.

The shared plan also carries an optional **semantic gravity field** layer
(`adverge/runner/context_field.py`): exact anchors/system/instruction entries
are never merged, the recent window stays exact, older entries are represented
in a bounded fixed number of mass-weighted gist wells, and every exact retired
entry is appended to `tasks/<id>/context/orbital_memory.jsonl` for rare-term
query recall. It is enabled by the additive `context_field` config block and
composed with — never substituted for — the ladder, provenance guard and window
fitter; `spawn_agent`, the sequential chain `plan`, and the shared
`context_plan` callers opt in explicitly. The flow is a Mermaid `flowchart TD`
in `docs/diagrams/sequential-context-ladder.mmd`, Mermaid `flowchart LR` in
`sequential-context-triggers.mmd` and `cross-mode-context-rule.mmd`, and the
data-location boundary is Mermaid `flowchart LR` in `diagrams/data-locations.mmd`;
task-local orbital memory stays under the user state/task root at
`tasks/<id>/context/orbital_memory.jsonl`, never in the package or workspace roots.

A chain writes `final/stage_output.md` only for `completed`, `no_lift` or
`no_improvement`. `aborted`, `failed`, `interrupted` and `skipped` return
`final_output: null`, because an aborted chain that published an earlier step
looked like a completed answer. A `no_improvement` chain publishes the last
harness's *report* when there is one, never a rejected step's committed files.
See [`diagrams/sequential-context-ladder.mmd`](diagrams/sequential-context-ladder.mmd),
[`diagrams/sequential-context-triggers.mmd`](diagrams/sequential-context-triggers.mmd),
[`diagrams/sequential-step-sequence.mmd`](diagrams/sequential-step-sequence.mmd)
and [`diagrams/sequential-context-state.mmd`](diagrams/sequential-context-state.mmd).

## One pre-send context rule for every model call (PART 423)

The chain was one consumer; the phase pipeline was another. `context_plan.prepare_prompt`
is now the single pre-send rule for every model call: payload strip, credential
redaction, fit when a window is published, a 200 000-character runaway guard when
not, and a head + salient middle + tail bound with a visible marker. It runs in
`phases/agent_spawner.spawn_agent`/`spawn_cli_agent` (the window is read from the
agent row and recorded on the ledger), and `orchestrator.run_pipeline` scrubs the
task text once at ingress. Critique peer drafts and revise drafts/objections are
bounded at their sources. See
[`diagrams/cross-mode-context-rule.mmd`](diagrams/cross-mode-context-rule.mmd).

## Live runtime surface

Every agent/step/item call made by a phased run, a task-specific pattern, or a
batch is registered as one **activity unit** (`subagent`, `phase`, or `job`) in
`adverge/orchestration/runtime.py`:

- units are owner-fenced; settlement is **first-wins**; a throwing producer
  force-fails only its record (`orphaned`); teardown is safe after an exception;
- each unit owns a bounded output ring with absolute offsets, and reads below the
  retained window are **lossy** (a gap marker), never errors;
- every transition is appended to `tasks/<id>/runtime/events.jsonl`, which the
  server replays through `snapshot_from_events()` — that is how a GUI sees a run
  executed by another process. The replay is incremental: the first poll reads
  the log, later polls read only appended bytes, and a replaced or truncated log
  resets to the new file;
- `InvocationScope` records `runtime_id`/`parent_id`, so a recorded call can be
  traced to the live unit and owner run;
- the console reads `GET /api/v3/runtime/status` and draws the quiet chip; the model result also
  carries the `runtime` snapshot. Diagram:
  `docs/diagrams/runtime-surface.mmd`.

## Key store and audit

Provider keys are never packaged, never read from a checkout and never printed:

- the single store is `~/.config/peerforge/secrets.env` (mode `0600`, outside every
  checkout); the `/etc/peerforge/secrets.env` copy exists only for the system unit
  and is created empty, never overwritten;
- `scripts/audit_keys.py` reports store path/mode/in-checkout posture, every
  provider slot by name, and each record's resolved state; `--probe` makes one
  small completion per route (advisory), with `max_tokens=2048` because reasoning
  models spend budget before answering;
- the release audit runs that check for every product before
  replacing packages; the debs' post-install scripts send a desktop notification
  and print the same guidance, and write a non-secret first-run hint file. They
  only test whether the store exists — they never read, copy or write a key;
- rotation: edit the store (mode `0600`), then run `scripts/audit_keys.py --probe`.
  Diagram: `docs/diagrams/key-store-flow.mmd`.

## AI use and limitations

The product orchestrates third-party models and produces AI-generated output that
can be wrong or incomplete. Intended use, non-goals, provider channels and data
flow are in `docs/AI_USE_AND_LIMITATIONS.md` and
`docs/PROVIDER_DISCLOSURE.md`; the verification structures named above are not a
safety evaluation.

## Hardware envelope (2026-12-08)

The six measured P4 rows are one projection, not a second catalogue:
`adverge/hardware_envelope.present()` validates `adverge/hardware_recipe_table.json`
and returns a table with the unit, source and observation date. The Connections
surface renders that table; a missing or invalid row is carried as
`status: "unavailable"` with its reason, never as a zero price. The source
diagram is `docs/diagrams/hardware_envelope.mmd` (Mermaid `flowchart LR`).

```mermaid
flowchart LR
    A[hardware_recipe_table.json] --> B[hardware_envelope.validate_row]
    B --> C[present]
    C --> D[/api/v3/connections]
    D --> E[Connections surface]
    B --> F[tests/test_hardware_envelope.py]
```

## Interaction and run lifecycle (2026-12-08)

Destructive actions use one in-DOM dialog primitive, not `window.confirm`,
`alert` or `prompt`: the dialog is styled, focus-managed, testable and cannot be
suppressed by the browser. The plain-JS consoles expose `PF.dialog`; the study
client mounts `DialogHost`.

`adverge/run_contract.py` is the single run-state vocabulary. A status read
carries `terminal`, `cancellable` and `lifecycle`, and
`GET /api/v3/run-contract` publishes the same document. A terminal state never
moves back to a live one; a retry is a new run with a new id.

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> completed
    running --> failed
    running --> cancelled
    running --> timeout
    running --> interrupted
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
    timeout --> [*]
    interrupted --> [*]
```

## Prompt understanding, the task route and the final-output canvas (2026-12-08)

**Every run reads the prompt before a mode dispatches.** `run_pipeline` calls
`query_understanding.understand()` once. The local classifier has three layers:

1. a **deterministic keyword floor** over this product's subject vocabulary
   (`adverge/config.json` → `query_understanding.subject_keywords`);
   short tokens (four characters or fewer) match whole words plus simple
   plurals, while longer keywords match word-prefix stems (`diagnos`, `infra`);
2. a **ranked local model chain** (`decider-2B` → `minicpm5-2b:q4`) that may
   fill an otherwise-general subject and an otherwise-default intent;
3. a **binary probe** (`d1-2B --ask`) that records `subject_medical` with a
   calibrated label.

There is **no cloud decision model**. The keyword subject wins on positive
evidence; a model answer that fails the schema falls to the floor. The result —
subject, intent, brief, sources, stages, decision attempts and probe — is
written to `tasks/<id>/query_understanding.json` and returned in the run result.
A classifier outage never refuses the run.

When understanding runs on the workflow model (`query_understanding.use_workflow_model`),
`_workflow_record()` resolves an explicit harness mapping first, then the
effective provider store: saved records win by id, packaged
`config/local_model_policy.json` defaults fill an empty state directory, keyed
records sort first, and the policy's active engine sorts ahead of other policy
defaults. The stored credential then the named environment/secrets file supply
the key; with no usable record the unchanged local chain answers. Workflow
attempts are recorded as `harness: "workflow"`.

`route_plan.plan()` turns the understood intent/subject into the product's
declared sources and its work-pattern stages. The route is an applicability
record, not a network route. `task_kind.preflight` remains the refusal decision:
`run_pipeline` calls it once per run, before any mode dispatches, and records
`tasks/<id>/task_kind.json` plus `task_route` in the result. A mismatch refuses
only when the config sets `task_kind.preflight: "refuse"`; the default is
advisory.

**Final-output canvas.** The answer reader is `pf-final-canvas.js`/`.css` in the
sibling consoles (research keeps its own reference modal). It renders structured
content with media in the reading flow, opens a coupled viewer with per-item
save, saves `.md`/`.html`/`.json`, prints to PDF, shows the five-state pipeline,
the terminal event log and the findings/activity/gaps panes. It is one design
copied into each tree, not a runtime dependency. The style engine `pf-doc-style.js`/`.css` is additive: Save, Print and PDF
become menus and Preview opens a docked pane inside the same reader. A long
poster is measured and fitted to one A2 sheet (`--poster-fit`, 1.0 down to
0.55); the status names the measured scale.

**Hardware envelope is a reference.** The six-row table on Connections/Settings
answers "which model fits this GPU tier and what does a million output tokens
cost?"; it does not change routing. It is collapsed behind a reference
disclosure; the module and CLI (`--validate`, `--probe`, `--run-cost`) remain.

**Diagrams.** `assets/diagrams/query_understanding.mmd` (Mermaid `flowchart`) and
`query_understanding.txt` (ASCII twin); `final_output_canvas.mmd`/`.txt`;
`prompt_routing.mmd`/`.txt` for the research source router with its medical gate.

## Task plan, skills/tools/services, ArtCraft (2026-12-10)

`adverge/task_plan.py` turns the pre-run task route into a reviewable plan:
ordered steps (understand, route, each work-pattern stage, verify, deliver),
per-step skills/tools/services, a measured pool from `adverge/task_catalog.json`,
coverage, and evidence-bound tracking. The orchestrator writes
`tasks/<id>/task_plan.json` before dispatch and attaches `result["task_plan"]`
after; a stage is complete only up to the run's recorded `stages_completed`, and
`verify` is complete only when a verifier actually ran. The reader shows a
**Plan** tab in the shared canvas (research: a route-details block).

`adverge/artcraft.py` discovers the locally installed ArtCraft suite (17 apps),
allowlists PdfCraft's deterministic PDF verbs with read/write roots, and exposes
every app through its stdio MCP bridge. A run's final Markdown is converted to PDF by
WordCraft and checked with `pdfcraft info` + `pdfcraft check` at run end; `scripts/artcraft.py` is the
agent-facing CLI. The catalog is declared data; availability is measured, never
assumed. Decision record: the decision record;
diagram: `assets/diagrams/task_plan.mmd` + `.txt`.

## Verification spine (2026-12-09)

Three gates run as ordinary tests, and one script produces a receipt. They are
additive: no product code path, route or surface changed except the Connections
refusal described below.

| gate | command | what it decides |
|---|---|---|
| engine import graph | `python3 -m pytest -q tests/test_architecture_engine.py` | every module-scope import edge in `adverge/` is acyclic, and the scan read the tree |
| contract properties | `python3 -m pytest -q tests/property/test_contract_properties.py` | 250 seeded trials over the run lifecycle and the hardware envelope |
| mutation probe | `python3 -m pytest -q tests/test_gate_mutation.py` | three registered defects in a temporary copy are each caught |
| mutation receipt | `python3 scripts/gate_mutation.py --text` | the same, with one line per mutation and a control |

The detector counts **module-scope** imports only. A function-local import is the
standard cycle-breaker and runs after the module has initialised; counting it
made every deliberate break a violation. `if TYPE_CHECKING:` imports are excluded
for the same reason. `from package import submodule` resolves to the submodule,
not to the package's `__init__`.

One user-visible fix came out of the property work: `hardware_envelope.present()`
is now total. A recipe table named by `PEERFORGE_HARDWARE_RECIPE_TABLE` that is
missing, unreadable or not JSON renders a refusal sentence on Connections instead
of raising through the route; no row invents a `$0`. The presentation keeps the
six-row geometry and every unavailable row carries its reason.

The decision record — including what was deliberately **not** adopted (Lean 4
proofs, TLA+/Z3, full mutation testing, whole-tree mypy, a new runtime) — is
the decision record. Its gate pipeline is a Mermaid
`flowchart LR`; no second copy is kept here.

The deterministic task-kind preflight runs once per run in `run_pipeline`, before
the mode dispatcher, so every mode records `tasks/<id>/task_kind.json` and
`task_route` in the result. It is advisory by default; only
`task_kind.preflight: "refuse"` blocks. The applicability record is carried as
`task_route`, because `route` is already the provider receipt in some consoles.

**What the property tests found.** `run_contract.transition_allowed` already
refused a terminal-to-terminal move (`completed -> failed`), but its docstring
said only that a terminal state never moves back to a live one. The code is right
— a retry is a new run with a new id — and the sentence now says so. Behaviour is
unchanged; the five copies remain byte-identical.

## Efficiency receipt (2026-12-09)

`adverge/efficiency_receipt.py` and `scripts/efficiency_receipt.py` read the existing call ledger,
result, final output and quality verdict; they produce `efficiency.json` only
on request and a quality-first baseline comparison. The module is not imported
by any runtime path and never estimates a missing token, cost or verdict.
`first_read_chars` is a character count, not attention minutes; `leverage` is
`not_measured` because there is no capability registry. Contract:
`docs/EFFICIENCY_GATE.md`; decision record:
the decision record.

## Program artifact readiness (2026-12-09)

`adverge/program_artifact.py` and `scripts/program_artifact.py` validate a readable program or
simulation artifact: source hash and entrypoint, equation-to-line ranges,
unit-labelled parameters, assumptions, a held-out split, a persistence baseline,
validation/test metrics, lineage, and declared execution evidence. The validator
parses the source with `ast` and **never executes or imports it**; an
`execution_state` of `declared`/`not_run` is not a reproduction. The existing
final-output reader already renders code, tables, text and media, so the receipt
is a sidecar rather than a new modal. Contract: `docs/PROGRAM_ARTIFACT.md`;
decision record: the decision record.

## AutoSim program discovery (2026-12-09)

AutoSim is an external program-synthesis engine: an agent writes a candidate
program for a dataset, AutoSim scores and admits it, and the admitted versions
live in a knowledge base with a viewer. This repository neither installs nor
downloads it, and never imports it or executes a candidate.

**One shared broker, owned by the research package.** Both consoles run as
`peerforge`, so coding uses the same runtime (`/opt/peerforge-autosim`), token
and state (`/var/lib/peerforge-autosim`) and the same loopback broker
(`:8795`). Coding ships no second unit and no provisioner: a second unit would
compete for the port and duplicate the runtime. The apps root is shared through
`PEERFORGE_AUTOSIM_APPS=/var/lib/peerforge/autosim/apps`.

Coding carries the seam only:

* `adverge/autosim_client.py` separates *available* (token + a broker that
  answers) from *ready* (the runtime answers), resolves the token with the
  system path first, and resolves an application **name** under a configured
  root — a separator, `..` or a symlinked escape is refused;
* `gui/backend/main.py` serves `GET /api/v3/autosim/status`,
  `POST /api/v3/autosim/discover`, `POST /api/v3/autosim/viewer` and
  `POST /api/v3/autosim/handoff`; mutations sit behind `require_api_key`, a read
  never starts a search and no payload carries the token;
* the Program discovery card lives in Settings → Connections
  (`gui/frontend/surfaces/surface-settings.js`); its form stays hidden until the
  broker is ready, the viewer opens in a separate window, and a completed run can
  be written to Runs;
* `adverge/autosim_task.py` writes `result.json`, `final/stage_output.md`,
  `report.json` and `autosim.json`; `/api/v3/result/<task_id>` already reads
  `final/stage_output.md`, so the hand-off needs no second reader.

The flow and its trust boundary are the Mermaid `sequenceDiagram` in
`docs/diagrams/autosim-discovery.mmd`. Contract: `docs/AUTOSIM_SERVICE.md`;
decision record: `docs/plans/2026-12-09-autosim-integration.md`.

## Final-output content pipeline (2026-12-12)

```mermaid
flowchart LR
  A["recorded answer file"] --> F["fenced block<br/>mermaid · chart · stats · timeline"]
  A --> Q["> [!tone] callout"]
  F --> P["pf-doc-style.js parser"]
  Q --> P
  P --> B["block: type + validated spec"]
  B --> C["pf-final-canvas.js<br/>inline SVG / Mermaid / cards / rail"]
  B --> E["document engine<br/>HTML · PDF · poster · slide"]
  V["vendor/mermaid.min.js<br/>lazy, first diagram"] --> C
```

The canvas and the document engine share one parser, so a block reads the same
in both. Mermaid is rendered in the console and carried as source in a printed
edition; an unsupported chart type becomes a table naming the type. Catalogue:
the decision record.

## Documentation packaging: what ships (2026-12-13)

`scripts/check_docs.py` runs on the staged payload immediately before `dpkg-deb`,
beside `check_secrets.py`, and refuses the build when:

1. an internal document reached the payload — `OPEN_GAPS.md` (the register of
   unfixed defects), `HANDOFF.md`, `ARCHITECTURE.md`;
2. a shipped document names the build machine — an absolute developer home or
   media path, or the build user's account or host name;
3. a shipped documentation page reaches off the machine — a remote `src`, a
   remote stylesheet import, or an embedded foreign document.

What may ship is the build script's allowlist: `docs/user-guide/**` plus the
transparency documents it names (`AI_USE_AND_LIMITATIONS`, `PROVIDER_DISCLOSURE`,
`KEY_SECURITY`, `UPLOAD_GUIDE`, …). Vendored third-party trees are out of scope.
An interactive guide page may load local scripts; only a remote fetch is a
finding. Permissions stay `0644` root-owned. Covered by
`tests/test_doc_packaging.py`.

```mermaid
flowchart LR
  S["stage the payload"] --> K{"check_secrets.py<br/>credentials"}
  K -->|clean| D{"check_docs.py<br/>internal docs, build paths,<br/>remote content"}
  K -->|finding| X["refuse the build"]
  D -->|clean| B["dpkg-deb"]
  D -->|finding| X
```

## Local inference engines and the local-llm arbiter (2026-12-14)

Two tuned engines share this machine's 8 GiB card and only one can be loaded at
a time: **Magnitude** on `http://127.0.0.1:10100/inference/v1` (Qwen4 35B-A3B
IQ2_S, `262,144` context) and **Strata** on `http://127.0.0.1:8080/v1`
(`qwen4-35b-a3b-compact`, `32,768`). The briefs are
`~/.local/share/local-llm/README.md`, `HARNESS-MAGNITUDE.md` and
`HARNESS-STRATA.md`; the single supported state changer is the arbiter
`~/.local/share/local-llm/local-llm` (`use`, `ensure`; exit 0 ready, 1 failed,
2 lock held).

At boot, `local-llm.service` (enabled) runs `local-llm boot`, which loads the
engine on record in `~/.local/share/local-llm/engine` (default `magnitude`) and
verifies its plan; `magnitude-qwen4.service` and `strata-qwen4.service` are
installed disabled, so only the arbiter starts either engine. `local-llm use`
holds a `flock` on `~/.local/share/local-llm/lock` (15-minute ceiling): a
concurrent caller waits and then proceeds; exit 2 means a switch is in flight
and the caller retries after a minute. Measured: Strata loads in ~18 s, Magnitude
cold in ~4 min, `local-llm boot` is a 1.9 s no-op when healthy; `local-llm open`
opens the active GUI (`:10100` Magnitude, `:8080` Strata).

`scripts/local_engine.py` is the application-side contract, shared by all five
repositories: `engine_for_url` recognizes only the two loopback engine ports
(8080, 10100; llama.cpp moved to 8081), `ensure_ready` runs `use`/`ensure`
before a session's first request (cached 30 minutes; a 1 h idle unload is
primed, never triggered by a request), and `recovery_delay` applies the brief's
422 `model_does_not_fit` and 404/409/503/refused actions. The completion path
(`adverge/inference/chat.py`, `scripts/llm_provider.py`, `src/llm_manager.py`)
runs that preflight for engine endpoints only; cloud records are untouched.
`scripts/gpu_lease.py` classifies 8080 and 10100 as `heavy`.

```mermaid
flowchart LR
  C["provider call (base URL on 8080 or 10100)"] --> P["local_engine.engine_for_url"]
  P -->|not an engine| H["HTTP request"]
  P -->|strata or magnitude| U{"arbiter engine matches?"}
  U -->|no| USE["local-llm use ENGINE"]
  U -->|yes| ENS["local-llm ensure"]
  USE --> ENS
  ENS -->|0 ready| H
  ENS -->|1 failed| E["LocalEngineError: name brief, refuse"]
  ENS -->|2 lock held| W["wait, retry"] --> ENS
  H --> R{"422/404/409/503 or refused?"}
  R -->|yes| REC["recovery_delay: re-ensure, backoff"] --> H
  R -->|no| OK["completion or ChatError"]
```

## Literature provenance

`adverge/literature/` provides one portable engine: `citations.py` audits references and attributed claims (Crossref/OpenAlex metadata when online, deterministic local support, optional judge returning verdict + coordinates only), `datasets.py` curates schema-first tables with source-file/cell or PDF-bbox provenance, and `store.py` bounds saved runs per kind. `netfetch.py` guards open-access fulltext fetches (scheme, public host, redirects, byte cap).

Surfaces: CLI `adverge literature` and API `POST /api/v3/literature/citations/check`, `POST /api/v3/literature/datasets/curate`, with list/get/status routes; all routes share the API-key dependency and `/api/v3/literature` uploads decode bounded base64 JSON into a temporary directory. Diagram type: Mermaid `flowchart LR` (`docs/diagrams/literature-provenance.mmd`).

```mermaid
flowchart LR
  S["Report/text/table upload"] --> C["Citation audit or dataset curation"]
  C --> I["Local fulltext index or source cell"]
  I --> V["Deterministic quote/location verification"]
  V --> O["Bounded store + API/CLI result"]
```

## Adversarial code review

`adverge/adversarial/` adds a spec/diff review gate alongside the existing `phases/critique.py`, `swarm_reviewer`/`swarm_verifier` and `PatternRunner` review patterns. `contract.py` derives deterministic negation/path/test/size checks from specs and repository contract docs; `review.py` runs parallel read-only critic lanes (`spec_compliance`, `architecture_security`, `correctness_edges`) with fresh provenance identities, then a moderator deduplicates violations. Deterministic and provenance failures veto critic PASS; missing spec/critics/valid JSON returns `NEEDS_REVIEW`. `cli.py`/`adverge adversarial`/`scripts/adversarial_review.py` accept any harness executable via `--critic lane=COMMAND`, and install the portable skill to `~/.agents/skills/critic/SKILL.md`. Diagram type: Mermaid `flowchart LR`.

```mermaid
flowchart LR
  C["Spec + AGENTS + explicit contract"] --> D["Deterministic negation/path/test gate"]
  C --> L1["Read-only critic: spec compliance"]
  C --> L2["Read-only critic: architecture/security"]
  C --> L3["Read-only critic: correctness/edges"]
  D --> M["Moderator synthesis + dedupe"]
  L1 --> M
  L2 --> M
  L3 --> M
  M --> V["PASS / PASS_WITH_NOTES / FAIL / NEEDS_REVIEW"]
  D -->|violation veto| V
```

Nominal-user path: the `.deb` installs `coding-adversarial` (`pf-coding-adversarial`) and `coding adversarial` / `adverge adversarial`, ships `docs/adversarial_contract.md`, auto-configures critic lanes from the product provider seam (`providers.py`), and runs `workflow.apply_workflow_gate` after completed pipeline results. Review receipts are written under the task directory; no manual `/usr/local`, skill-symlink or external harness setup is required. Optional `--critic lane=COMMAND` overrides remain. Critic lanes resolve configured provider mappings (explicit `adversarial`/`workflow`, harness bindings, saved records, active policy) with stored id/env-name credentials, `$PEERFORGE_SECRETS`/`~/.config/peerforge/secrets.env`/`/etc/peerforge/secrets.env`/process-env fallback and multi-route fallback; the product state slug is stable across checkout and installed prefixes.

Automatic gate→stage repair: `run_pipeline` calls `adverge/pipeline/gate_repair.py`
after a blocking workflow receipt; `stage_owner.py` routes findings to the
owning `revise` stage (`adverge/phases/model_revise.py`) with the original
output and structured tickets, re-gates in bounded rounds, records lineage and
restores the best revision or stays blocked. Security/deterministic/escalated
findings remain fail-closed.

Formal strictness + final verification + two-lead approval:
`workflow.apply_workflow_gate` stacks math-scoped layers in the same receipt
(non-math pass-through). `formal_strictness.py` adds Lean escape-hatch, Python
zero-float and LaTeX hygiene vetoes; `final_verification.py` adds dual-mode
verifier replay, Lean build/axiom allowlist, and Hostile Striker/Blind Referee
receipt validation. The content evidence gate also runs in the workflow gate;
deterministic `content_evidence`, `formal_*` and `final_verification` findings
route to the owning revise stage for option-1 repair. `run_pipeline` opens the
Strategy/Publication Co-Lead charter before dispatch (`strategy_charter.json`),
keeps a two-way file mailbox (`strategy_mailbox.jsonl`) through gate and
repair, and separately checks the gate receipt and artifact SHA-256 before
approving/holding promotion in `strategy_lead.json`; discovery/repair cannot
self-promote.

Diagram source: [`docs/diagrams/adversarial-code-review.mmd`](diagrams/adversarial-code-review.mmd) (Mermaid `flowchart LR`).

The public architecture and workflow SVGs use a slide grammar: white canvas, ink/muted/one-accent palette, shape legend (lead, existing stage, independent check/gate, output), and numbered rules below the figure. Existing components remain listed; the figures add the two-lead separation, stage-owned repair return, math-scoped pass-through and published/withheld outputs without renaming the existing AC modes.

Read-only two-lead visibility is exposed without a new write path: `coding strategy --task-dir DIR|--task-id ID [--json]` (also `adverge strategy`) renders `strategy_lead.json`, `strategy_charter.json`, `strategy_mailbox.jsonl` and `repair_lineage.json`; the TUI opens the same panel with `coding --once --strategy-task-dir DIR` or interactively with `coding --tui --strategy-task-dir DIR` (also `adverge.cli tui`). Missing records are reported unavailable; no model call or publication write occurs.

## Shared auto-provisioned services (2026-12-26)

Coding consumes the research package's shared AutoSim broker (`:8795`) and
Rocq4All checker (`:8796`). `peerforge-adverge` is in `Recommends` so apt's
default install pulls the provider package; coding's postinst enables/starts any
present `peerforge-autosim-*` and `peerforge-rocq4all-*` units without failing
when absent. Those runtimes are downloaded/built by enabled root provisioners
into read-only `/opt`, while service state and coding task state stay under
`/var/lib/peerforge-*`; coding's own `/opt/peerforge-adverge-coding` tree stays
read-only.

`peerforge-coding-tools-provision.service` is default-enabled and auto-provisions
Playwright 1.65.2 + Chromium 159/revision 1255, Manim 0.22.1, Lean 4.36.0 + Lake,
Z3 4.15.4, and cvc5 1.1.2 into `/opt/peerforge-tools` with `/usr/local/bin`
wrappers; no user opt-in is required. `adverge/toolchain.py` resolves the shared
browser path and Python package. Manual pinned fallback is in
`docs/installation.md#system-requirements-debian-package`. See
[`docs/diagrams/toolchain-autoprovision.mmd`](diagrams/toolchain-autoprovision.mmd) (Mermaid `flowchart LR`).
