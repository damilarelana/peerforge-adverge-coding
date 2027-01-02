# POC / reference-implementation map

This page names the proof-of-concept and reference trees in this repository,
what each demonstrates, the production module it stands in for, and the check
that gates it. It is a map of the tree as it exists, not a claim that every
Part has a POC.

**Parts 419–426** (the carry ladder, the commit-deliverable final answer, the
composed context plan, the format-agnostic carry contract and the one pre-send
rule for every model call) are product code
plus their tests — `handoff.py`, `context_plan.py`, `context_budget.py`,
`chain.py`, and `tests/test_part417_carry_ladder.py`,
`test_part379_chain.py`, `test_part484_context_plan.py`. They have no separate refimpl tree because the
product module and its gate are the evidence; the refimpl trees below prove
older Parts.

**Part 424** (the AMS phased mode and the shared re-evaluation gate) is
product code plus its tests — `adverge/modes/swarm_phased.py`,
`adverge/orchestration/phases.py`, `adverge/orchestration/rsi.py`, and
`tests/test_ams_phased_mode.py` / `tests/test_ams_rsi_revalidation.py`. **The
product tree is the POC**; there is no `part424_refimpl/` tree to add.

**Part 425** (work-kind detection and the pattern catalogue in the coding
harness) is product code plus its tests: `adverge/orchestration/patterns.py`,
the `pattern` setting on `swarm_phased`, and `tests/test_work_kinds_patterns.py`
plus the adapter/batch checks. **The product tree is the POC**; no
`part425_refimpl/` tree is added.

**Part 426** (the live runtime surface in the coding harness) is product code plus
its tests: `adverge/orchestration/runtime.py`, the registry wiring in the phased
and batch adapters, and `tests/test_runtime_surface.py` plus the adapter checks.
**The product tree is the POC**; no `part426_refimpl/` tree is added.

**Specification authority.** `design/specs/peerforge-adverge-v9.10-spec.md` is
the single, fully self-contained v9.10 contract (Parts 0–426). It **supersedes
v9.9** and is not an addendum; no live v9.9 specification is shipped here. The
refimpl trees below are evidence about that contract, never a second spec.

Terms used below, because the repository mixes them:

| Term | Meaning here |
|---|---|
| **POC** | the product tree itself: `adverge/`, `gui/`, `native/`, `deploy/`, `packaging/`, `scripts/`, `tests/`. There is no `poc/` subdirectory; the shipped implementation is the proof of concept. |
| **refimpl** | an executable reference script that demonstrates one Part's contract against the real specification or shipped code. It lives under `design/specs/audits/` and is not imported by the product; it is evidence *about* the POC, never the POC itself. |
| **fixture** | data or scaffolding a test consumes: fake harness scripts, fake API payloads, a minimal DOM. Not a POC, not product. |
| **harness** | a runner that mounts or exercises product code against fixtures (`tests/part379_work_dom_harness.mjs`, the `scripts/ui_*.mjs` family). |
| **product** | code shipped to an operator: `adverge/`, `gui/`, `native/`, `deploy/`, `packaging/`. |

## 1. Reference implementations (POC / refimpl)

| Path | Demonstrates | Owning production module | Gating check | Mark |
|---|---|---|---|---|
| `design/specs/audits/part364_refimpl/test_skeleton.py` | Part 364 skeleton layer: 14 assertions `T-POC-360-01`…`14` over parse/hash, validate, quality score, required/ensured contracts, `SKEL_MISSING` / `SKEL_SIGNATURE` / `SKEL_SCHEMA` / `SKEL_SECURITY`, the four-state `Lifecycle`, and attribute-level `eval` refusal. Runs standalone, exits non-zero on any failure. | `adverge/skeleton/` (`parser.py`, `validator.py`, `compliance.py`, `quality.py`, `state_machine.py`) | **No pytest test executes this script.** The production layer is gated by `tests/test_skeleton_structure.py` (11 tests) which mirrors the same behaviours against the real imports. The spec names the POC in `CHK-866`. | POC script — not product, not in the suite |
| `design/specs/audits/part404_refimpl/test_harness_trust.py` | Part 404 harness trust: 14 assertions `T404-01`…`14` over the closed set, the renamed-command refusal, the protocol exemption, model-family independence, draft duplication, the neutralised/ fenced peer body, the executable digest and the closed policy. No network, no model call. | `adverge/integrity/harness_trust.py` | `tests/test_part404_harness_trust.py::test_the_reference_script_passes` runs the script and asserts `SUMMARY: 14/14`. | POC script — not product, gated by pytest |
| `design/specs/audits/part413_refimpl/test_run_artifacts.py` | Part 413 run-detail artifacts: two assertions that `build()` returns a final document plus a self-contained status SVG, that both validate against the shared output manifest, and that the figure names the run/status and carries no external URL with a 9/10px label floor. Runs standalone under pytest. | `adverge/run_artifacts.py`, `adverge/output_manifest.py` | `tests/test_run_artifacts.py` (2 tests) mirrors the same two behaviours against the real imports. | POC script — not product, mirrored by pytest |
| `design/specs/audits/part365_refimpl/test_endpoints.py` | Part 365 provider endpoints: 11 assertions that the registry rows parse, name the corrected reachable hosts, and that every registry host is admitted by both network allowlists. No network access. | `adverge/routing/provider_catalog.py` plus the registry table in `design/specs/peerforge-adverge-v9.10-spec.md` | `tests/test_part365_provider_endpoints.py` (3 tests) runs the script and asserts `SUMMARY: 11/11`, names the corrected providers, and proves the audit fails when an allowlist entry is removed. | POC/audit script — gated by pytest |

Observed on 2026-11-27: `python3 design/specs/audits/part404_refimpl/test_harness_trust.py .`
prints `SUMMARY: 14/14` and exits 0.

Observed on 2026-11-19: `python3 design/specs/audits/part364_refimpl/test_skeleton.py`
prints `{'total': 14, 'failed': 0}` and exits 0;
`python3 design/specs/audits/part365_refimpl/test_endpoints.py .` prints
`SUMMARY: 11/11` and exits 0.

## 2. Fixtures and harnesses

These are not POCs; they exist so product tests can mount the real code without
a network or a model.

| Path | What it provides | Consumer / gate | Mark |
|---|---|---|---|
| `tests/part379_helpers.py` | Fake CLI-harness scripts plus real temporary git repositories; `make_script()`, `git()`, `shell()` helpers used by the Part 379 runner tests. No model, no network. | `tests/test_part379_chain.py` (50 tests), `tests/test_part379_cli.py` (18), `tests/test_part379_status.py` (9) | fixture |
| `tests/part379_work_dom_harness.mjs` | Minimal DOM that mounts the real `surface-work.js` with a fake `GET /api/v3/sequential/status` payload in four states (populated, idle, unavailable, one-run); prints a JSON snapshot. | `tests/test_part379_ui.py` (18 tests) shells out to it under Node and asserts the snapshot in Python | harness/fixture |
| `scripts/ui_smoke_test.mjs` | Minimal-DOM smoke test: mounts Overview, the status bar, Runs, Review and Settings against a stub API; asserts structure, e.g. exactly one live region in the status bar. | Manual command in the README test list; not pytest-gated | harness/fixture |
| `scripts/ui_contract_test.mjs` | Loads the DOM-free shell modules (registry, router, store, API) in a Node sandbox and asserts their behaviour, including the nine AC modes (the opt-in `swarm_phased` and `swarm_tasktree` included) and three capability rows. | Manual command; observed 69/69 | harness/fixture |
| `scripts/ui_click_audit.mjs` | Mounts all eight surfaces and every sub-view against a stub API and clicks every control, reporting dead controls and bad links. | Manual command; observed 8 surfaces, 0 dead | harness/fixture |
| `scripts/verify_ui_contract.py` | Static source checks over `gui/frontend/` (forbidden syntax, canonical ids, palette literals, focus CSS, hint lengths, surface register, frontend inventory). | Manual command; imported by `tests/test_part379_ui.py::test_ui_contract_still_rejects_a_nine_mode_registry` and related tests | static checker, not a POC |
| `scripts/audit_ui_wiring.py` | Matches the request paths the frontend makes against the live FastAPI route table; proves every UI request has a backend route. | Manual command; observed 47 requests, 0 unbacked | audit harness |
| `scripts/ui_conformance.py` | Regenerates `reports/UI_CONFORMANCE.md` from the specification (a clause is “tested” when its test id appears in `scripts/`); its docstring states that presence is not proof of strength. | Manual command | report generator |
| `mutation_test.py` | Copies the minimum tree the validator reads, applies one mutation per case, and asserts the real `scripts/continuity/validate_spec.py` fails in the named way; a baseline copy must pass all 18 checks first. | Manual (`python3 mutation_test.py`); no pytest wrapper | harness for the continuity gates |

## 2.1 Interaction-local run activity

The Work surface's additive **Run activity** region is product UI, not a POC.
It reuses `state.status.progress`, the event stream and the artefact payload;
the full Summary/Files/Events/Workflow/Agents tabs remain canonical. Its source
test is `tests/test_work_activity_dock.py`; the design note is
`docs/RUN_ACTIVITY_DOCK.md`.

## 2.2 Product-only advisory review (Q14)

`scripts/artifact_review.py` is a product CLI, not a POC tree: it calls the
shared `adverge/decision_core/artifact_qa.py` review with the selected Ollama
backend, marks the result advisory and non-authorizing, and returns a typed
`unavailable`/`unsupported_kind` without inventing a decision. It is gated by
`tests/test_artifact_review.py`. The web/native surfaces are not wired to it
(that is the Q7/Q16/Q22 item).

## 2.3 Agent plan and last-run evidence

The per-mode plan resolver and the Settings → Agents page are product code, not
a POC tree. `adverge/agent_plan.py` resolves one plan per mode; the service
exposes `GET /api/v3/agent-plan` (plans plus the newest run) and
`POST /api/v3/agent-plan` (atomic save of one mode). The read route makes no
model call and reads no credential. `gui/frontend/surfaces/surface-settings.js`
renders the editor and the read-only Last run card; a run recorded before plan
persistence shows "plan was not recorded" rather than a fabricated comparison.
The DOM harness is `tests/agent_plan_dom_harness.mjs`; it mounts the real
surface against a stub payload.

| Surface | What it shows | Gating test |
|---|---|---|
| Settings → Agents editor | roster/health, pool, min/max, preferred, fallback order, sequence, exact preview, warnings, Save/Reset | `tests/test_agent_plan.py::test_agents_page_shows_roster_pool_and_exact_preview`, `tests/test_agent_plan.py::test_draft_edits_do_not_persist_until_save` |
| `GET /api/v3/agent-plan` | plans for every selectable mode plus `last_run`; no model call, no credential read | `tests/test_agent_plan.py::test_get_agent_plan_shape_and_no_model_call` |
| `POST /api/v3/agent-plan` | validate then atomic write of one mode; a refusal leaves the config byte-identical | `tests/test_agent_plan.py::test_post_saves_one_mode_atomically_and_get_reads_it`, `tests/test_agent_plan.py::test_post_refusals_leave_the_config_byte_identical` |
| Last run card | newest `tasks/<id>/result.json` by mtime: task/mode/status, planned `selected`, actual attempts, match/missing/extra, explicit no-plan state | `tests/test_agent_plan_last_run.py::test_last_run_reads_newest_plan_and_attempts`, `tests/test_agent_plan_last_run.py::test_agents_page_renders_last_run_and_empty_state` |

The resolver's contract shape and refusal cases are gated by
`tests/test_agent_plan.py::test_plan_is_the_contract_shape_and_pool_keeps_roster_order`
and `tests/test_agent_plan.py::test_invalid_plans_refuse_before_dispatch`.

## 3. Product modules the map points at

| Product path | What it owns | Primary gate |
|---|---|---|
| `adverge/skeleton/` | Part 364 deterministic structure layer (parse, validate, quality, compliance, lifecycle) | `tests/test_skeleton_structure.py`; Part 364 POC above |
| `adverge/routing/provider_catalog.py` | Curated provider catalog named by Part 365 | `tests/test_part365_provider_endpoints.py`; `tests/test_provider_routing.py` |
| `adverge/runner/chain.py`, `adverge/runner/handoff.py`, `adverge/runner/baseline.py`, `adverge/modes/swarm_sequential.py` | Part 379 `swarm_sequential` runner and its records/handoff; the carry ladder and the finished-chain final gate are Part 419 | `tests/test_part379_chain.py`, `tests/test_part417_carry_ladder.py`, `tests/test_part379_chain.py` |
| `gui/frontend/surfaces/surface-work.js` | The Work surface, including the sequential step list fed by `GET /api/v3/sequential/status` | `tests/test_part379_ui.py`; `scripts/verify_ui_contract.py` |
| `gui/backend/main.py` | FastAPI service: every shell request, including the sequential status route | `tests/test_service.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py`, `tests/test_part379_status.py`; `scripts/audit_ui_wiring.py` |
| `gui/frontend/shell/` | Shell frame, registry, router, focus management, DOM primitives | `tests/test_ui_a11y.py`, `tests/test_part362_design.py`, `scripts/verify_ui_contract.py`, `scripts/ui_contract_test.mjs` |
| `adverge/agent_plan.py`, `gui/backend/main.py` (agent-plan routes), `gui/frontend/surfaces/surface-settings.js` | One plan per mode; read/save routes; read-only Last run planned-vs-actual card | `tests/test_agent_plan.py`, `tests/test_agent_plan_last_run.py` |
| `gui/native/peerforge_native.py` | GTK/WebKit desktop client that loads the same shell | `tests/test_native_client.py` |

The Part 379 tests total **126** across the seven `tests/test_part379_*.py`
files (50 + 18 + 2 + 17 + 11 + 9 + 19), measured with
`pytest --collect-only` on 2026-11-25.

## 3.1 Part 394–397 product gates

The 7-mode UI/capability split, the Batch layer and the invocation lifecycle are
product code, so their evidence is the product suite rather than a new POC
script. Added or repointed in this pass:

| Product module | What it owns | Test |
| --- | --- | --- |
| `adverge/orchestration/capabilities.py` | measured `available`/`integral`, capability rows, legacy deprecation | `tests/test_mode_taxonomy.py`, `tests/test_cli.py` |
| `adverge/modes/registry.py` | `AC_MODES` (seven), `SELECTABLE_MODES`, ten-id dispatch | `tests/test_mode_taxonomy.py`, `tests/test_modes.py` |
| `adverge/orchestration/batch.py` | `BatchRunner`: per-item scope, retry/quarantine, accepted-artifact summary; `INTEGRAL = True` | `tests/test_batch_runner.py` |
| `adverge/orchestration/rsi.py` | `RSIRunner`: per-trial scope/handoff, deterministic composite, accepted improvements, bounded knowledge; `INTEGRAL = True` | `tests/test_rsi_runner.py` |
| `adverge/modes/swarm_rsi.py` | candidate-roster RSI adapter over `run_stage` | `tests/test_health_ops_packages.py` |
| `adverge/orchestration/system.py` | `SystemRunner`: five fixed roles, fresh scope/handoff, artifact-required (`INTEGRAL = True`) | `tests/test_system_runner.py` |
| `adverge/modes/swarm_system.py` | role adapter over `run_stage` | `tests/test_modes.py` |
| `adverge/phases/agent_spawner.py` | `spawn_agent` and `spawn_cli_agent` invocation scopes | `tests/test_invocation_scope.py`, `tests/test_part379_spawn_spike.py` |
| `adverge/runner/invocation.py` | preflight/context/effects/stall/handoff contract | `tests/test_invocation_scope.py` |
| `adverge/runner/mode_handoff.py` | the generic all-mode handoff: start, phase checkpoints, finish, bounded resume; `runner/handoff.py` stays the sequential chain contract | `tests/test_mode_handoff.py`, `tests/test_modes.py` |
| `adverge/runner/chain.py` | sequential commit chain; always writes the best current answer to `final/stage_output.md` | `tests/test_part379_chain.py` |
| `scripts/user_guide_contract.py` | generated user-guide reference: CLI/API/UI/mode/capability inventory with source line and test evidence; drift gate | `tests/test_user_guide_contract.py` |
| `scripts/user_guide_pdf.py` | Markdown and A4 PDF editions; served with the HTML guide at `/docs/user-guide/` and linked from the header; `PART 400` | `tests/test_user_guide_contract.py`, `tests/test_part400_spec.py` |
| `gui/frontend/shell/pf-registry.js`, `scripts/verify_ui_contract.py` | nine AC modes (the opt-in `swarm_phased` and `swarm_tasktree` included) + three capability rows; capability route card | `tests/test_part379_ui.py`, `tests/test_part394_spec.py`, `scripts/ui_contract_test.mjs` |

Parts 394, 395, 396, 397 and 398 name these gates; `tests/test_part394_spec.py`,
`tests/test_part395_spec.py`, `tests/test_part396_spec.py`,
`tests/test_part397_spec.py`, `tests/test_part398_spec.py` and
`tests/test_part399_spec.py` read the Parts' bytes and the modules.

## 3.2 Task-tree coordination, safety, budget and mode-neutral activity (PART 433)

Part 433 is product code plus its tests, with no separate refimpl tree:

| Product module | What it owns | Gating tests |
|---|---|---|
| `adverge/swarm/task_tree.py` | five-table lead/helper task tree, leases, split/land/roll-up, reminders and persistence over `adverge/swarm/blackboard.py` | `tests/test_swarm_task_tree.py` |
| `adverge/integrity/action_monitor.py` | layered `PreSpawnMonitor` + `OfflineMonitor` | `tests/test_action_monitor.py` |
| `adverge/budget/limits.py` | `RunBudget` ceilings and one-shot time-remaining reminders | `tests/test_budget_reminders.py` |
| `adverge/orchestration/task_coordination.py` | default-on existing-mode `TaskTreeRun` adapter and opt-out parsing | `tests/test_task_coordination.py` |
| `adverge/modes/swarm_tasktree.py`, `adverge/agent_plan.py` | selectable Task Tree mode, dynamic lead/helper-N roles and route resolution | `tests/test_swarm_tasktree_mode.py`, `tests/test_tasktree_roles_routing_ui.py` |
| `adverge/observability/run_record.py`, `swarm_map.py`, `swarm_activity.py` | bounded mode-neutral Swarm Activity/Map projections and API routes | `tests/test_swarm_activity.py`, `tests/test_visualization_robustness.py` |
| `gui/frontend/surfaces/surface-settings.js`, `gui/frontend/components/pf-providers.js`, `gui/frontend/surfaces/surface-runs.js` | role/route preview editor, Task Tree role routing column and bounded Swarm Activity panel | `tests/test_tasktree_roles_routing_ui.py`, `tests/test_swarm_activity.py` |

Harnesses/fixtures: `tests/tasktree_roles_dom_harness.mjs` mounts the real Settings
surface for Task Tree role/route/swap checks. See `docs/swarm_tasktree.md` and
`docs/learnings/swarm-team-scaling-learnings.md`; diagrams are Mermaid `flowchart`
in `docs/diagrams/swarm-coordination-safety.mmd` and
`docs/diagrams/swarm-tasktree-role-routing.mmd`.

## 4. Fixtures are not product

No file under `adverge/`, `gui/` or `native/` imports anything from `tests/` or
`design/specs/audits/` (checked with grep on 2026-11-19: no matches). The
standalone POC scripts are run by hand or by a thin pytest wrapper; they never
become an import path for the service. `development/code/pytest.ini` fixes the
product test discovery to `tests/` and excludes `FOUNDATIONS/`, which is why
the Part 364 POC can call `sys.exit` at module import time without breaking the
suite.

## 5. Honest gaps and observed drift

1. **The Part 364 POC is not executed by the suite.** Only `CHK-866` in the
   specification names it; no test runs
   `design/specs/audits/part364_refimpl/test_skeleton.py`. The production
   modules it demonstrates are gated by `tests/test_skeleton_structure.py`, so
   the layer is covered, but the POC script itself can rot unnoticed.
2. **The edit-error script docstring drifted from its output.** The docstring of
   `design/specs/audits/part365_refimpl/test_endpoints.py` says “Ten
   deterministic assertions” and `SUMMARY: 10/10`; the script now emits 11
   assertions and `SUMMARY: 11/11`, and the gated test asserts 11/11. The
   assertion count is evidenced; the stale prose was not edited in this pass
   (outside this task's write scope).
3. **Most Node harnesses are manual.** Only
   `tests/part379_work_dom_harness.mjs` is invoked from pytest; the
   `scripts/ui_*.mjs` checks are README commands whose results are recorded in
   `reports/VERIFICATION_LOG.md`, not collected by the suite.
4. **The static UI verifier's palette failure is fixed.** It failed
   `palette_literals` on a `#2a2f36` border fallback in `shell.css`; the fallback
   is now the canonical `#30363D` and all 35 checks pass (Part 414).
5. **This map is documentation, gated in both directions.**
   `tests/test_docs_claims.py` enforces that every backticked repository path
   in this file resolves and that every `design/specs/audits/*_refimpl/`
   directory is named in this map, so a new POC cannot land unnamed.

## 6. Reproduce

```bash
python3 design/specs/audits/part364_refimpl/test_skeleton.py
python3 design/specs/audits/part365_refimpl/test_endpoints.py .
python3 -m pytest tests/test_part365_provider_endpoints.py tests/test_part379_ui.py \
    tests/test_skeleton_structure.py -q
node tests/part379_work_dom_harness.mjs /tmp/fixtures.json
node scripts/ui_contract_test.mjs
node scripts/ui_smoke_test.mjs
node scripts/ui_click_audit.mjs
python3 scripts/verify_ui_contract.py --json
python3 scripts/audit_ui_wiring.py
python3 mutation_test.py
```

`tests/test_docs_claims.py` fails if a path named in this document stops
existing, so edit the pointer in the same change that moves the file.

## Runtime surface and key security (2026-12)

The live runtime surface (`adverge/orchestration/runtime.py`, event replay, GUI chip) and the secured key store + audit are product code, documented in `docs/ARCHITECTURE.md` and `docs/KEY_SECURITY.md`; diagrams in `docs/diagrams/`. The product tree is the POC; no new `*_refimpl/` tree is added.
