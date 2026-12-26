# PeerForge Adverge — CAPABILITIES (v9.10 build)

The normative document is
[`design/specs/peerforge-adverge-v9.10-spec.md`](../design/specs/peerforge-adverge-v9.10-spec.md),
the single, fully self-contained v9.10 contract (Parts 0–414). It **supersedes
v9.9** and is not an addendum; no live v9.9 specification is shipped here. This
page states what the tree in front of you **does**, and what it only declares.
Where the two differ, the difference is named.

## What runs

| Capability | Entry point | Evidence |
|---|---|---|
| Nine-mode dispatcher | `adverge.orchestrator.run_pipeline` | `adverge/orchestrator/__init__.py`; `doctor --modes` = 9/9 |
| Agent plan and last run | `GET`/`POST /api/v3/agent-plan`; `adverge/agent_plan.py`; Settings → Agents | one plan per mode: exact `selected`, min/max, preferred/fallback, roles, sequence; Save writes the mode atomically, a preview never writes; Last run reads the newest `tasks/<id>/result.json` planned vs actual and says **plan was not recorded** when absent; `tests/test_agent_plan.py`, `tests/test_agent_plan_last_run.py` |
| Swarm Convergence loop (GENERATE/CRITIQUE/REVISE/VERIFY) | `adverge.modes.swarm_convergence` | `tests/test_modes.py::test_swarm_convergence_converges_and_records_evidence` |
| Deterministic verification | `adverge/phases/verify.py` | pytest, coverage, canaries, mypy, ruff, radon run for real |
| Patch necessity (`NPcode`) | `adverge/verification/necessity.py`, `scripts/patch_necessity.py` | each changed unit reverted and re-graded by the oracle; reported beside the verdict, never gated; a unit the oracle could not decide is `undetermined`, not a zero |
| Formal proof verification | `adverge/proof/proof_adapter.py`, `adverge/subsystems/formal_proof.py` | exit-0 verification object; declaration-aware artifact scan; `#print axioms` receipt required; statement hash comparison; `tests/test_proof_adapter_verification.py` |
| Convergence + tiebreaker | `adverge/convergence.py` | `tests/test_engine.py` |
| ExecuGraph audit trail | `adverge/subsystems/execugraph.py` | `tasks/<id>/execugraph.json`; GRAPH-2/3/7 enforced |
| Append-only ledger | `adverge/ledger/` | hash chain checked by `verify_chain` |
| Observation contracts | `adverge/obs/contracts.py` | `tests/test_obs_contracts.py` (4/4) |
| Cost cap / visible stop | `adverge/subsystems/cost_tracker.py` | `BUDGET_STOPPED`, never "completed" |
| Readiness gate | `adverge/subsystems/readiness_gate.py` | refuses a run before tools/agents are ready |
| Service + shell | `gui/backend/main.py`, `gui/frontend/` | eight surfaces; rail · focus · inspector; `node scripts/ui_contract_test.mjs` 68/68; `ui_smoke_test.mjs` 27/27 |
| Advisory artifact review | Runs surface; `POST /api/v3/result/{task_id}/review` and `/review/decision` | rasterizes the SVG, typed backend, Acknowledge/Dismiss append-only; `tests/test_advisory_svg.py`, `tests/test_advisory_ui.py` |
| Operator-console tokens and components | `gui/frontend/shell/shell.css`, `surface-kit.js`, `surface-*.js` | `#0F0F1A` canvas; 9/10/11/13/18 type with no 7/12/22 drift; tabs 10px; 24/21 rows; 232px rail; 344px inspector; typed inspector; health ring + tint + word + reason |
| Observability projection | `GET /api/v3/observability`; Overview → Activity | band · data flow · event timeline · jobs · five-column ledger · checks · artefacts; authenticated read-only; windowed events; operator decisions included |
| Persistent inspector | `pf-shell.js`, `ctx.inspect`, `#pf-inspector` | PROVENANCE · BOUNDARY · SCOPE · FLOW · selection · HEALTH · LATEST; shell-owned; collapsible |
| Cross-surface chain | `pf-registry.js` `FLOW_ORDER` / `FLOW_LINKS`; run links | Sources → Work → Runs → Review / Quality / Cost; `?run=` is the shared key; Settings configures every stage |
| Conversations | `/api/v3/conversations`; Review → Conversations | read-only AgentsView SQLite; missing DB is explicit; no fabricated empty success |
| TUI-first launcher and desktop icons | `adverge/launcher.py`; `/usr/bin/coding`, `/usr/bin/pf-coding`; legacy `peerforge-adverge-coding` + `-gui`; desktop entries **Coding (TUI)** (`coding --tui`, Terminal=true, utilities-terminal, TryExec=coding) and **Coding (GUI)** (`coding --gui`, Terminal=false, product icon) | `tests/test_launcher.py`; flags TTY default TUI, `--tui`, `--gui`, `--web`, `--serve`, `--service`, `--no-start`, `--doctor`, `--once`, `--help`, `--version`; loopback autostart lock/pid/log; no key in argv/logs; legacy wrappers and guide entry preserved |
| Native Linux desktop client | `gui/native/peerforge_native.py`; `.deb` desktop entry (**Coding (GUI)**) | `tests/test_native_client.py`; real GTK/WebKit window loads the same shell and tokens; visually checked under X |
| UI wiring | `scripts/ui_click_audit.mjs`, `scripts/audit_ui_wiring.py` | 8 surfaces, 0 dead controls, 0 bad links, 0 unbacked requests |
| CLI (thin HTTP client) | `python3 -m adverge.cli` | `tests/test_cli.py`; `observability` projection plus the Part 359 commands and human tables |
| Skeleton structure layer (Part 364) | `adverge/skeleton/`; `tests/test_skeleton_structure.py` | parse/validate/quality/compliance/lifecycle; AST-only, no model judge |
| AutoSim program discovery | `GET`/`POST /api/v3/autosim/*`; Settings → Providers → Connections | the host's one loopback broker (installed by the research package) owns the runtime, token and viewer; the card hides its form until the broker is ready, a read never starts a search, no payload carries the token; a completed run writes `final/stage_output.md`, which Runs reads; `tests/test_autosim_client.py`, `tests/test_autosim_routes.py` |
| Provider routing (Part 363) | `adverge/routing/provider_store.py`, `provider_client.py`; Settings → Providers | records, write-only keys, model discovery, mappings that change dispatch; three protocols |
| Terminal console | `adverge tui` (`adverge/tui.py`, `adverge/tui_views/`) | eight-surface operator console: observability rail · focus · inspector; Work composer/plan/run; live SSE activity with polling fallback; run/agent/artefact detail; review/quality/cost drill-downs; read-only sanitation (`c`); confirmed writes through existing `/api/v3` routes (run/stop, review decision, budget, sources text/links/file upload/delete/pattern promote, advisory result-card review decisions, local-engine selection); provider overlay (`p`) adds, keys, fetches, selects, deletes, binds, and unbinds; bearer key resolved from `ADVERGE_API_KEY` then the 0600 state key file; `--once` fixed snapshots; tests `tests/test_tui.py`, `tests/test_tui_plan.py` |
| Build doctor | `python3 -m adverge.cli doctor --all` | 5/5 checks pass |
| Invariant engine | `adverge/invariants/engine.py` | `core_invariants()` green |
| Service install | `deploy/install-service.sh` | namespaced unit (`peerforge-adverge-coding`), refuses ambiguous names and bound ports |
| Debian package | `packaging/debian/`, `scripts/build_deb.sh` | builds `dist/peerforge-adverge-coding_9.10.16_all.deb` entirely in `/tmp`; installs identical `coding`/`pf-coding` launchers, legacy `peerforge-adverge-coding`/`-gui` wrappers, both Coding (TUI)/(GUI) desktop entries and separate guide entry; ships the v9.10 spec and operator-console companion; `postinst` creates the service user and moves to 8766 when 8765 is taken; `scripts/verify_deb.sh --expect-version 9.10.16` PASS |
| Holistic installer | `install.sh`, `uninstall.sh` | copies the checkout to `/tmp` **before** escalating, so a mount root cannot read still installs; uninstall verifies the marker before deleting |
| Cost-aware routing | `adverge/routing/` | registry, pricing, breakers, chains — `tests/test_routing.py` |
| Security primitives | `adverge/security/` | IAM tokens, default-deny authz, evidence chain, host containment |
| Decision gate | `adverge/decisions/` | typed ALLOW/DENY/ABSTAIN, calibration, honesty guards |
| ReRoute | `adverge/reroute/` | policy thresholds, cooldown, hysteresis, replay |
| Performance | `adverge/performance/` | percentiles/SLO, FIFO pools, bounded queries, loop lag, jitter, static buffers, decision cache |
| Memory | `adverge/memory/` | tiered store, lazy loading, buffered JSONL, compaction, triggers, SQLite traces |
| Quality | `adverge/quality/` | lens balance, diversity meter, severity calibration, L1–L3 filter, STE check, attribution split |
| Policy | `adverge/policy/` | escalation ladder, RSI frozen-surface guard, gate/hook/invariant manifests |
| Sentinel | `adverge/sentinel/` | drift detector, detector registry, focus monitor, kill switch, trajectory |
| Receipts + SSE | `adverge/observability/`, `adverge/telemetry/` | config receipts verified per run; SSE framing |
| Retrieval + sources | `adverge/knowledge/` | BM25 rerank, sufficiency gate, curated store, SSRF-guarded fetch, extract/digest |
| Measured research path (Part 361) | `adverge/retrieval/`, `adverge/eval/`, `adverge/microarch/` | four-stage cascade, session source registry, Proposer/Falsifier/Judge, per-slice recall with CI, target metric, microarch probe, Observatory/Atlas/Magero; `tests/test_research_capability.py` (43) + `tests/test_part361_invariants.py` (80) |
| Research surfaces (Part 361) | `/api/v3/research/*`, `adverge research`, Quality → Research | status/eval/replay/budget-stream/rotate/cascade/verify/targets; local session drives cascade → registry → provenance → budget → verification; five UI tabs; `ui_click_audit.mjs` quality subs=6 dead=0 |
| Benchmarks | `adverge/benchmark/` | case runner, bounded sweeps, adaptive pool selection |
| Agent tooling | `adverge/subsystems/` | file broker, bounded read/write, tool repair, output hooks, health/fallback |
| Quality signals | `adverge/subsystems/` | oscillation, stderr filter, failure modes, property canary, readability, MI, debt |
| Constraints | `adverge/subsystems/constraint_preserver.py` | compaction cannot lose a constraint id |
| Counterexamples | `adverge/subsystems/counterexample_*.py` | boundary generation, routing, proof of failure |
| Validators | `adverge/validators/` | Python idiom rules, registry with error isolation, adapters/chain |
| Skill evaluation | `adverge/skilleval/` | tiers 1–3, dedupe, cabinet; synthetic live scores refused |
| Focus sentinel | `adverge/sentinel/focus/` | anchor, rolling window, escalation, redirect, feedback |
| Repository API | `adverge/api/` | bounded, contained, read-only queries and facade |
| Audit | `adverge/audit/` | seeded paired bootstrap; fixtures refused as evidence |
| AgentsView | `adverge/agentsview/`; `/api/v3/conversations`; Review → Conversations | read-only conversation metadata; missing store is explicit; batched writer is separate |
| Overlays | `adverge/overlays/`, `adverge/visualization/` | import graph, cycles, blast radius, cognitive load, metric bands |
| Projects | `adverge/project/` | experiment tree and contained project registry |
| Archify | `adverge/subsystems/archify_bridge.py` | validated self-contained diagrams |
| MCP | `adverge/mcp/` | 11 pure-query tools, JSON-RPC 2.0 stdio server |
| Trace | `adverge/trace/` | spans, maze, tree, verdict; session log |
| Persistence | `adverge/persistence/atomic_commit.py` | atomic writes + verifiable manifest |
| Supply chain | `adverge/security/supply_chain.py` | pinned requirements, artifact hashes, secret scan |

## Offline vs live agents

`ADVERGE_AGENT_MODE` selects the harness:

- `offline` (default) — the deterministic drafter in `adverge/phases/generate.py`
  produces drafts from the task's own code fences, or from a small library of
  well-known task shapes. It is a test harness, not an LLM, and is never
  described as one.
- `http` — a real call over the route's `api_protocol`: OpenAI Chat
  Completions, OpenAI Responses, or the Messages protocol. The key is resolved
  from the write-only credential store first, then `api_key_env`. A missing
  required key is a hard failure, not a quiet fallback.

## Active harnesses and provider routing

The active roster is exactly six harnesses: `opencode`, `pi`, `omp`, `hermes`,
`dsh`, `prime-agent`. `muse`, `kimi`, `devin`, `cline`, and
`deepseek-flash-claudecode` are retired: their adapters are removed with them,
`validate_pool` refuses them, and no interface presents them.

A provider record is one endpoint: id, provider family, display name, base URL,
protocol, key variable, and a curated model list. A key is stored write-only in
`$ADVERGE_STATE_DIR/credentials.json` (0600); no read returns the value. A
mapping binds one harness to one record and model, and `apply_routing` replaces
the agent's endpoint/model/protocol/key reference at dispatch. Disabling a
mapping removes the harness from the runnable pool; deleting it restores the
config entry. The three interfaces share the same endpoints:

```bash
adverge provider add --id openrouter-inkling --provider openrouter \
  --display-name "OpenRouter Inkling" --base-url https://openrouter.ai/api/v1 \
  --model thinkingmachines/inkling:free --api-key-stdin
adverge provider bind opencode --provider openrouter-inkling \
  --model thinkingmachines/inkling:free
adverge provider discover openrouter-inkling
```

The normative contract is Part 363; the web/native form, the TUI `p` frame, and
the CLI call the same API.

## What is declared but not implemented

These paths are an auditable inventory, not release blockers. This build does not promise to build every declared doc/test path; the register exists so a future change can name what is absent.

`reports/BUILD_INVENTORY.csv` lists **0** modules (all declared paths implemented) that exist, import, and fail
closed: touching an unimplemented symbol raises `StubNotImplemented` naming the
path and owning Part. They are not hidden; they are the honest remainder of the
§5.y file register.

A zero needs a reason to be readable, and the first version of this paragraph had a zero
that could not see most of the declarations. `docs/declared_not_built.json` (COD-14) now
scans **every declared file path** — `adverge/`, `packages/`, `packaging/`, `docs/`, `tests/`
— and reports, of **1,174** declared paths: **888 built as named**, **7 forbidden** (the spec
says they must not exist), **4 superseded** (a package or a decision owns the name), and
**275 not built**, split by kind because they are different gaps with different owners:

| kind | absent | what it means |
| --- | --- | --- |
| capability | 6 | the `packages/dsh-adverge` Node/Dsh bundle (Part 239 §307.8): declared and not built; this tree ships the Python engine and the web UI, and a half-built Node package would be a second untested surface |
| doc | 121 | documents the specification names and this tree does not carry |
| test | 148 | test files the specification names; the suite carries other tests for those Parts |

`scripts/declared_not_built.py --check` fails with `stale_declaration` when an entry starts
existing, because a register whose rows have landed is a register that lies. Two of the
superseded paths are worth naming here: Part 144 declares `adverge/events.py:emit_event` and
the tree has `adverge/events/` — the symbol now exists there, with the scope required rather
than guessed — and Part 239 declares `adverge/cli/install.py`, which cannot exist beside
`adverge/cli.py`; the capability lives in `adverge/install.py` (see `docs/installation.md`).

The specification's own stub sites (16 hard, 13 soft placeholders) are in
`reports/STUB_REGISTER.csv`, generated from the spec bytes by
`scripts/stub_register.py`.

## What this build does not claim

- It does not claim every Part is implemented. It claims the engine, service,
  shell, and verification contracts above work, and it names the rest.
- **Part 361 measurements.** The eval-rigor and microarch mechanisms are
  implemented and gated, but no measured `recall_with_ci`, `target_met`,
  `failures_per_million_calls`, or compounding effect size exists yet. The
  service and CLI say so in words. Do not report a number this build has not
  produced.
- **Part 361 edge cases.** All E200–E233 rows now have a named test, including
  partition resume, stale-lock reclamation, redirect hops, excluded domains, key
  resolution, 429 backoff, injection flagging, and the PDF/JS-shell extraction
  cases. Two limits are still named: `continue_after_saturation()` has no
  research round driver to call it, and a crash mid-write is reported as
  `corrupt_session` and halted rather than auto-repaired.
- It makes no network calls in tests and calls no LLM in the default
  configuration.
- **Formal proof.** A prover exit code 0 is not a pass. `adverge/proof/proof_adapter.py`
  scans the emitted artifact declaration-aware for `sorry`, real `axiom`
  declarations, `admit`, `native_decide`, `unsafe`, `implemented_by`, `extern`,
  `opaque`, `skipKernelTC` and `ofReduceBool`, and requires a
  `#print axioms <theorem>` receipt (or a configured `formal_proof.receipt_file`)
  whose printed axiom names are checked (`sorryAx`/disallowed names block). A
  clean scan is not a correctness proof: the receipt is what makes a PROOF pass,
  and a missing receipt is `unverifiable`, never proved.
- **TUI write shape.** Prompts stay line-oriented (one prompt per field or
  explicit decision word), not a graphical modal. Reads stay read-only on
  projections (overview, quality, sanitation); writes go only through existing
  `/api/v3` routes with confirmation (run start, stop, review decision, budget,
  source text/link/file upload/delete/pattern promote, advisory result-card
  review acknowledge/dismiss, local-engine selection, provider overlay). The
  event stream connects to
  `/api/v3/events/{task_id}` and falls back to runtime/status polling without
  labelling a stream end as a failed run. Part 144's outright TUI rejection is
  superseded in part by Parts 362, 363 and 430.
- **AgentsView data.** The Conversations view depends on an external
  `~/.agentsview/agents.db` (or `ADVERGE_AGENTSVIEW_DB`). A missing database is
  reported as “not installed”, not as zero conversations.
- The traceability layer is initialised with a narrow, declared scope (14 Parts
  with real invariant definitions). `check_foundations_sync.py` exits **0**;
  the boundary is stated in `FOUNDATIONS/STATUS.md`, not hidden in a count.

## Verification

Every claim on this page has a command in `reports/VERIFICATION_LOG.md`,
including that command's output and exit code. A number without its command is
not evidence.