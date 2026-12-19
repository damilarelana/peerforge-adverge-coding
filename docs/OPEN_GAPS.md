## Current state (authoritative, 2026-12-19)
- **Trust-model documentation refinement (2026-12-19):** Refined README and `docs/AI_USE_AND_LIMITATIONS.md` with the kernel-gated commit-boundary framing: human-review/LLM-as-judge/topology limits, trust-model requirement, specification/consistency/soundness/completeness reuse, current shipped deterministic gates and fail-closed Rocq4All proof path, and proposed benchmark measures marked proposed until measured. Targeted docs tests **17 passed**.
- **Build/install (2026-12-19):** deb built from clean `983fa18`, sha256 `c574964749da982585ed237bcf2169ae86a8f1d7cfee0e6095dba9df6bcaf039`; `peerforge-adverge-coding 9.10.95 install ok installed`; `BUILD_INFO.json` = `{"version":"9.10.95","commit":"983fa18","dirty":false}`; service active; release assets uploaded.
- **README narrative/design intent + verification direction (2026-12-19):** Public and workspace READMEs explain the meta-harness design in plain language (separate harness/model routing levers, eight AC modes + Batch/RSI/System capabilities, bounded context/handoff budgets, deterministic verification and scoped Rocq4All formal-proof checks, cost-per-accepted efficiency receipts only when measured, and explicit measured/declared honesty). Added Verification direction: three trust problems, kernel-gated commit-boundary target, current shipped verification/Rocq4All scope, and proposed benchmark measures marked proposed until measured. Documentation-only; targeted docs tests **17 passed**; full suite **2,497 passed, 22 skipped in 298.73s**.
- Source: local `main` clean; GitHub remote `main` tree equals local `HEAD:development/code` after the final push; no source change pending.
- **Build/install (2026-12-19):** `stage_production.py --check` staged 2114 files; deb built from clean `10a87e1`, sha256 `467b7899577cbd099bebcd7c464b72640fc79f14cfef48e92e638a30001460d0`; `peerforge-adverge-coding 9.10.95 install ok installed`; `BUILD_INFO.json` = `{"version":"9.10.95","commit":"10a87e1","dirty":false}`; service active; release artifact refreshed with commit `10a87e1`.
- Installed package: `9.10.95` matches installed files (1,156 files, 0 differences); services/GUI verified.
- Release assets: refreshed once in this closeout; remote SHA-256 digests match local `releases/v9.10.95/` artifacts.
- Next action: none. A rebuild from this unchanged source tree is not a new tracking event; do not reopen commit/push loops. Entries below are historical evidence.

## Rocq4All default service/client fixes + README feature tables (2026-12-18) - CLOSED in checkout

Updated shared client (`/run` token discovery, `/health.authorized`, `wait_ready()`, fail-closed), proof adapter default service checks and deploy/packaging system units (`Wants=/After=peerforge-rocq4all.service`); updated public/workspace README feature tables for Rocq4All default proof kernel/AC-mode adequacy. Targeted proof/config/doc tests: 58 passed; proof adapter accepts real service exports as `proved`.

## Full test-suite verification (2026-12-18) - CLOSED

`python3 -m pytest -q` from `development/code`: **2,497 passed, 22 skipped in 322.24s**; exit 0 after Rocq4All service/client fixes. No failures; existing expected skips. No repo changes.

## Final rebuild/reinstall + GUI verification (2026-12-18) - CLOSED

Rebuilt `9.10.95` from the latest committed tree and reinstalled it; installed files match the rebuilt deb (1,156 files, 0 differences). Refreshed `releases/v9.10.95/` deb, checksum and `RELEASE.json`. GUI verified at `http://127.0.0.1:8765/#/work/swarm_convergence` (Work surface; `AC for utilities` checked, 4 per-utility selects); service restarted; working tree clean.

## Rocq4All installation verification + AC-mode configuration agnosticism (2026-12-18) - CLOSED in checkout

System installation under `/opt/rocq4all` verified: Rocq `9.4+alpha`, OCaml `4.14.2`, opam switch `rocq4all`, Equations/stdlib/micromega dev; Rocq4All source `5a7e2c017a` with 12 local compatibility patches. `/usr/local/bin/rocq4all-checker` accepted `DirectImport.ndjson` (`ACCEPT`, exit 0) and declined a crafted export (`DECLINED`, exit 2). Warm user service `peerforge-rocq4all.service` enabled at `default.target`, active on loopback `127.0.0.1:8796` (`ready=true`, warm ~55.86 ms); cached repeat ~1.3 ms vs direct ~72.42 ms (~53x). Token/state stay under `~/.local/state/peerforge-rocq4all` (0600), not in repos.
AC-mode configuration agnosticism: shipped `formal_proof.generation_mode` default cleared to empty; `proof_adapter` and service/client/cache/verdict read no AC mode, utility mode, provider routing or stage config. Test matrix covers all 11 shipped AC modes with empty, current and `swarm_relay` generation modes -> kernel `proved` (58 targeted proof/config tests passed); real service accepted `DirectImport.ndjson` as `proved`. Installed `config.json` confirms `generation_mode=""` and `provers=["rocq4all"]`; installed deb 1,156 files / 0 differences; prior full suite 2,495 passed, 22 skipped. Coding deb rebuilt/reinstalled and release asset refreshed.

## Default Rocq4All proof kernel + startup dependency (2026-12-18) - CLOSED in checkout

Changed shipped/default `formal_proof.provers` to `["rocq4all"]`; `proof_adapter` now supports exported `.ndjson` artifacts through `adverge/rocq4all_client.py`, rejects unavailable default service fail-closed, and adds kernel blockers on non-accepted exports. Added `tests/test_rocq4all_default.py` (accepted export is a proved kernel receipt); targeted proof/config tests 44 passed; full suite 2,495 passed, 22 skipped. `packaging/systemd/peerforge.service` declares `Wants=/After=peerforge-rocq4all.service`. Added `adverge/rocq4all_client.py`; deb `9.10.95` rebuilt/reinstalled (1,156 files, 0 differences); published to GitHub (remote tree = `HEAD:development/code`, tag `v9.10.95` -> main, one release). Real warm-service proof run: `DirectImport.ndjson` -> `state=proved`, `kernel=rocq4all`, receipt present, cached 0.0 ms. AC-mode configuration agnostic: shipped `formal_proof.generation_mode` now empty; test loops all 11 shipped AC modes with empty/mode/relay generation_mode and asserts proved (targeted tests now 58 passed).

## Rocq4All four-guarantee verification contract lock-in (2026-12-17) - CLOSED
Locked in `design/specs/rocq4all_verification_contract_v1.md`: the four guarantees (Specification, Consistency, Soundness, Completeness), the What-to-do / How-Researcher / How-Developer table, and the qualified truth review of the 12 learnings. Scope clarified: Rocq4All is the default verified local kernel service (Consistency/Soundness/Completeness for its typing judgment); Specification, assumptions and proof-bridge generation remain orchestration/human-owned. Documentation-only; no code/gate/runtime dependency change; memory entry added.

## Adoption-slice rebuild/reinstall + GUI verification (2026-12-17) - CLOSED in checkout

Rebuilt `coding` `9.10.95` from the committed adoption tree, refreshed local `releases/v9.10.95/` artifact/checksum/`RELEASE.json`, and reinstalled. Installed files matched rebuilt deb with **0 differences** (1,155 files). Service restarted; Chromium verified Work GUI (4 per-utility selects present). GitHub snapshot, tag and release assets updated and post-push recipe verified.

## Agent-swarm operations adoption slice (2026-12-17) - CLOSED in checkout

Evaluated agent-orchestration, Infinitary UI, isometric drawing, testing, active-verification and software-factory ideas against existing code/design. Decision record: `design/specs/agent_swarm_operations_adoption_v1.md`.
- Membership returns the object shape the UI expects, persists decisions atomically 0600, stores withdrawals under state root, rejects corrupt/terminal/read-only safely; removed hardcoded provider fallback and schema const; docs updated.
- Property canary runs a real bounded seeded subprocess probe over declared callables or fails closed with explicit skipped/unmeasured reason.
- Proof verification runs in workspace-scoped workdir with app-root guard, passes artifacts/theorem/statement/receipt paths and records timeout/duration/generation metadata; opt-in claim-gated behavior retained.
- Review items are produced at the swarm_reviewer blocking boundary with bounded evidence; validated decisions persist actor/reason/version/timestamp (404/409) and are consumed once at the next run boundary/handoff; Review UI prefers self-contained items.
- Added bounded 2D DOM workflow map in Work → Workflow (24 nodes/40 edges, shape+label status, table fallback, no animation/3D); deterministic stdlib model-based state test; schema/doc overclaims corrected and guide/man regenerated; Verify Before Write in AGENTS. Rejected new surface/DB, isometric/3D, DORA, auto-Lean proof stack, VCR framework. Full suite **2,493 passed, 22 skipped**.

## Full test-suite verification (2026-12-17) - CLOSED in checkout

Full `python3 -m pytest -q` from `development/code` passed with no failures across all five repos: job-search **3,740 passed, 11 skipped** (479s); research **3,772 passed, 5 skipped** (355s); supervisor-prep **6,935 passed, 8 skipped, 28 xfailed** (300s); study-prep **1,527 passed, 2 skipped** (66s); coding **2,479 passed, 22 skipped** (317s). Skips/xfails are existing expected ones and warnings are pre-existing. Tests ran after the final commits on clean trees; no repositories were modified.

## Cross-repo real-LLM evaluation verification (2026-12-17) - CLOSED

Shared provider/harness routing seam verified by the fresh installed job-search `0.2.87` real-LLM evaluation of its six reviewed roles: scores 17/14/13/13/12/11, all receipt files nonzero/`ran=true`/`abstained`/`failure=None`, GUI Control 100% participation with 0 invalid receipts. This repo's own GUI was not separately rescored in this pass; no code or data-location constraints changed.

## README rebuild/reinstall + GUI verification (2026-12-17) - CLOSED in checkout

Rebuilt `coding` `9.10.95` from the committed README-rewrite tree, refreshed local `releases/v9.10.95/` artifact/checksum/`RELEASE.json`, and reinstalled. Installed files matched the rebuilt deb with **0 differences** (1,155 files). Services restarted; Chromium verified the installed GUI including 4 per-utility selects. GitHub snapshot, tag and release assets updated.

## Concise public and architect README rewrite (2026-12-17) - CLOSED in checkout

Rewrote the public code-root README as a concise app-level reference with a 3-column Feature Overview covering all implemented feature groups and no research-literature, learnings-impact or engineering-pattern columns. Replaced the 1,296-line workspace README with a concise local-only architect reference (architecture, feature table, data/privacy boundaries, API/CLI, verify/build/release, required documentation links and AI limits). Updated the README contract in `AGENTS.md` and post-push wording in `HANDOFF.md`; public README stays code-root only and workspace root stays unpublished. Verification: full suite **2,479 passed, 22 skipped**; README/doc tests passed; all previously listed AC/config residuals remain closed with no data-location constraint break.

## Installed deb vs latest source parity (2026-12-17) - CLOSED

Compared installed files against the release deb built from committed source. `coding` differed in `adverge/memory/MEMORY_INDEX.yaml` and `BUILD_INFO.json`; reinstalled `9.10.95` (`dpkg -i`, exit 0), 1,155 files compared, **0 differences**. Services healthy.

## GitHub publication (2026-12-17) - CLOSED

Published all session fixes to the `peerforge-adverge-coding` GitHub repository from a code-rooted snapshot of `HEAD:development/code`: remote `main` is a single root commit (no parents) whose tree equals local `HEAD:development/code`; `v9.10.95` points to remote `main`; exactly one non-draft release exists with `peerforge-adverge-coding_9.10.95_all.deb` and `.sha256`; remote README has the Feature Overview table; docs and excluded-path checks pass after push.

## Final residual rebuild/reinstall + GUI verification (2026-12-17) - CLOSED

All five packages were rebuilt from committed trees and reinstalled: job-search `0.2.87`, research `9.10.118`, supervisor-prep `0.1.84`, study-prep `1.5.104`, coding `9.10.95`. Changed installed files matched their repositories, services were restarted, and Chromium verified all five installed GUIs; coding Work surface showed `AC for utilities` checked with four per-utility mode selects. Temporary study web server was stopped afterward; all five working trees were clean.

## AC chat/phased critic robustness (2026-12-16) - CLOSED in checkout

`adverge/inference/chat.py` retries empty/truncated `finish_reason=length` completions with doubled `max_tokens` (cap 16384); `adverge/modes/swarm_phased.py` raises its reply budget from 2048 to 8192 so reasoning models can finish. Regression test: `tests/test_chat_transport.py::test_an_empty_length_completion_retries_with_a_larger_budget`. Targeted chat/phased tests 14 passed; full suite 2,467 passed, 22 skipped, with pre-existing harness purge audit failures in HANDOFF workspace-path prose.

## AC route-binding + utility scope slice (2026-12-16) - CLOSED in checkout

Plan: `docs/plans/2026-12-16-ac-utility-binding-neutrality.md`.

Implemented in this checkout:
- Removed the `api_backend != "deepseek-v4-flash"` enforcement in `orchestrator/__init__.py::validate_pool` and `subsystems/readiness_gate.py`; route completeness is validated from operator mappings/provider records or declared `api_backend` + `api_base`.
- Added `adverge/routing/ac_routing.py` with mapping-aware route resolution, named failure reasons, mode-plan stage routes, utility routes, and `UTILITY_CALLS` metadata.
- Added `ac_scope`/`utility_modes` semantics to `adverge/stage_modes.py`; query-understanding workflow model and decision-model seam use the utility stage route where configured.
- Removed DeepSeek base/model defaults from `phases/agent_spawner.py` and `membership/store.py`; missing spawn route fails with `route_unavailable`.
- API schema/run validation and Work composer utility toggle (`AC for utilities`) carry `ac_scope`/`utility_modes`.
- Added binding-neutral tests (`tests/test_ac_binding_routing.py`) and updated the backend-route tests.

Resolved (2026-12-16):
- Config defaults cleanup: `adverge/config.json` route fields and opencode command model flag are blank/neutral; `adverge/agents.yaml` matches; `adverge/routing/config.yaml` uses OpenRouter/NVIDIA free routes; tests seed explicit neutral bindings; catalog data untouched.
- `autosim_service.py` / `autosim_client.py` resolve the default AutoSim agent from `AUTOSIM_AGENT` or the operator `pi` binding; no DeepSeek default remains.
- Utility call migration: query understanding and phased-mode audit judge use `ac_routing` stage routes; AutoSim resolution captures the `autosim` stage route; deterministic `planner` stage metadata removed (explore planner makes no model call).
- Live controls: CLI run accepts `--ac-utility`/`--no-ac-utility` and repeatable `--utility-mode STAGE=MODE`; Work composer exposes per-utility stage selects and sends `utility_modes`.

Verification: targeted routing/CLI/GUI/AutoSim suites passed; full suite **2,479 passed, 22 skipped** after generated-reference/man refresh. Final installed package `9.10.95` was rebuilt/reinstalled after the residual slice, matched checkout, and the installed Work GUI was verified.

## Final installed-deb UI/UX, docs, tests and specs verification (2026-12-15) - CLOSED
Installed package verified at version 9.10.95. Chromium route/responsive checks passed across all five installed apps (desktop and 375/768 widths); installed docs and guides contain no stale local-workspace/checkout wording, and shipped READMEs include the Feature Overview table where packaged. Supervisor-prep 0.1.84 fixed the /results favicon 404 and replaced source-checkout terminal commands on installed Home; the user service was restarted and is active. Full Python suites green (research 3,759 passed/5 skipped; coding 2,468/22; job-search 3,715/11; supervisor-prep 6,929/8 skipped/28 xfailed; study-prep 1,519/2); research spec/doc gates 94 passed. No open items from this verification round.

## Feature Overview tables (2026-12-15) - SUPERSEDED by 2026-12-17 concise tables
The 2026-12-15 detailed feature tables were retired on 2026-12-17 and replaced by the concise 3-4 column app-level `Feature Overview (Birds-Eye View)` in public READMEs and concise architect feature sections in workspace READMEs. See the 2026-12-17 README rewrite entry for current state; no active document uses the retired table format.
## Installed-package manual QA round 2 (2026-12-15) - CLOSED
Installed 9.10.117 / 9.10.94 / 0.2.85 / 0.1.81 / 1.5.102 and drove the installed web UIs through Chromium plus CLI/docs smoke checks. Fixed newly found gaps: supervisor run panel now shows friendly launch labels instead of shell scripts, supervisor postinst notice names supervisor-prep.env, Study Prep Guide uses the installed port 5000 instead of Vite :5173, and Job Search Guide no longer references ./start.sh. Regenerated guide/man/PDF editions; rebuilt/released job-search 0.2.86, supervisor-prep 0.1.82, study-prep 1.5.103. No open items from this pass.


## README visual layer and screenshots (2026-12-15) - CLOSED
Added badges, product and user-guide screenshots (`docs/user-guide/images/readme-console.png`, `readme-user-guide.png`), public SVG architecture/workflow diagrams (`readme-architecture.svg`, `readme-workflow.svg`), interface expectations, and HTML/PDF guide links to the public README. The architect root README links the same user guide/interface expectations and adds local-only system-architecture, component-modules and run-sequence SVGs under `design/architecture/`. Verified screenshots contain no private data; targeted doc tests pass.

## Installed-deb UI/UX QA and UI copy sanitation (2026-12-15) - CLOSED
Verified installed packages through their running web UIs, route crawl, responsive breakpoints, and CLI smoke checks; fixed installed-UI wording that referenced local checkout scripts/paths and workspace-settings labels now use generic local-workspace wording. Tests and guide/PDF/man editions regenerated; refreshed packages rebuilt and reinstalled.

## Public docs sanitization and local architect-note removal (2026-12-15) - CLOSED
End-user documentation, diagrams and diagram sources under the application tree were sanitized to describe only the application from its repository-root perspective (no local workspace, specifications, owner-workspace or developer scaffolding); the duplicate local architect-notes file was deleted and the workspace-root architect README remains the only local-only reference. The local/publication boundary constraints were recorded in the workspace agent instructions. Guide editions, man pages, PDFs and reference outputs were regenerated; full suites green (research 3,759; coding 2,468; job-search 3,715; supervisor-prep 6,929; study-prep 1,519).

## Public remote tree correction - code-root only (2026-12-15) - CLOSED
Root cause: publication copied workspace-root paths onto GitHub instead of the tracked `development/code` subtree, exposing `ci/`, `design/`, `production/`, `releases/`, `AGENTS.md`, root `.gitignore`, and the workspace README. Fixed: GitHub `main` is code-rooted; remote root == tracked contents of `development/code`. Workspace root `README.md` restored as the local-only architect reference (no code-tree duplicate); public `development/code/README.md` has code-root-relative source instructions; public `development/code/VERSION` added; `.gitattributes` marks docs/vendor for GitHub Linguist so Rust is surfaced. Public remote history was reset to a clean code-rooted history and old tags/releases removed on 2026-12-15. Verify: remote tree matches `git archive HEAD:development/code`.

## Public README separation and GitHub About metadata (2026-12-15) - SUPERSEDED by remote tree correction
The tracked `README.md` is now the end-user document only (what the product does, install, privacy, AI limits, guide/release links); repository layout, architecture, internal paths and developer commands were removed. The former developer/architect README is kept only at the local workspace root (not published); the code-tree duplicate was deleted. GitHub About description set to "Local-first multi-agent coding pipeline with tests and verification." Internal README assertions in tests read the workspace-root architect README when present (local runs only) and skip on a clean clone. Language audit: GitHub reports Rust (109,235 bytes ≈1.6%) here; zero `.go` source files exist in any of the five repos or their histories.

## Data-location workspace binding implementation (2026-12-15) - CLOSED

Implemented `adverge/workspace.py`, `adverge/cli.py`, `gui/backend/main.py` and the settings surface: workspace binding (`peerforge-workspace/1`, atomic 0600 `workspace.json`, `--workspace` one-shot, no fallback); curated source/task/context roots follow the active workspace while runtime state stays in the state root; marker/gitignore/publish guard and resolver-derived setup notes updated. Verify: `python3 -m pytest -q tests/test_workspace_binding.py tests/test_tree_contract.py tests/test_user_guide_contract.py`; full suite 2,468 passed, 22 skipped. Version 9.10.94; Release assets at `https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.94`.

## Data-location synopsis and diagrams (2026-12-15) - historical baseline (superseded by implementation)

Designer workspace binding (planned, 2026-12-15): installed app uses **Settings → Data workspace → Open design workspace…** to validate `<checkout>/design/data/work` (marker `.peerforge-workspace.json` + writable) and atomically write `${XDG_CONFIG_HOME:-~/.config}/peerforge/workspace.json` (0600; `schema peerforge-workspace/1`, `mode design`, `design_workspace`). CLI `--workspace PATH` is a one-shot override and is not persisted. Precedence: `--workspace` > `workspace.json` mode=design > default user mode. Invalid/unwritable paths show an explicit error naming the path (never silent fallback). Installed services read the same `workspace.json`; an owner-local systemd drop-in adds `ReadWritePaths=<design workspace>` when needed. No account/admin login; external users have no `design/data` or `workspace.json` and always use private user mode. Design workspace writes curated corpus (sources/uploads/profiles/wiki/context) to `design/data/work`; runtime logs/tasks/ledger/provider state stay in the normal owner state root; `design/data/historical` changes only by explicit/checkpoint snapshot; `design/data/seed` only by explicit sanitized promotion. Diagram type added: `classDiagram` in `docs/diagrams/data-location-workspace-binding.mmd`; flowchart LR, sequenceDiagram, stateDiagram-v2 and user-guide SVG updated. Plan-only; no code changed.

Case study (2026-12-15): the seven-source addition attempt (product split, GUI write-layer test, working supervisor-prep Links path vs job-search curated-source gap) is now recorded in README, architecture, user guide and UPLOAD_GUIDE. Diagrams updated: `flowchart LR` in `docs/diagrams/data-locations.mmd`, `sequenceDiagram` in `docs/diagrams/data-location-write-path.mmd`, new `stateDiagram-v2` in `docs/diagrams/data-location-decision.mmd`, and the user-guide SVG/architecture inline figures all include it.

Added the canonical data-location breakdown to `README.md`,
`docs/ARCHITECTURE.md`, `docs/user-guide/index.html`,
`docs/UPLOAD_GUIDE.md`, plus Mermaid sources
`docs/diagrams/data-locations.mmd` (`flowchart LR`) and
`docs/diagrams/data-location-write-path.mmd` (`sequenceDiagram`) and the
user-guide SVG `docs/user-guide/images/data-locations.svg`. Docs-only baseline;
no runtime path changed.

Documented current gaps: shared `setup_notes.py` and `UPLOAD_GUIDE.md` paths
differ from the live `ADVERGE_STATE_DIR` user/native state root and
`/var/lib/peerforge-adverge-coding` service root; `PUBLISHING.md` mixes staging
and user paths; recent handoff blocks do not surface the contract; GUI
uploads/sources do not show the saved path or merge a private user layer over
read-only defaults. Planned optimization (pending): canonical
README/ARCHITECTURE/Guide/setup-note table; setup-note facts tested against the
resolvers; visible saved paths; stale path reconciliation; checkout/installed
end-to-end persistence tests.

Verify: `python3 -m pytest -q tests/test_user_guide_contract.py
tests/test_doc_packaging.py` and guide `--check` scripts.

## Installed package UI QA (2026-12-15) - CLOSED
`peerforge-adverge-coding` 9.10.90 installed and verified through live systemd
service `:8765`: dock labels `overview · home`, `work · swarm_convergence · compose`,
`runs · all · list`, `sources · add`, `settings · appearance`; Theme toggle
dark body `rgb(15, 15, 26)`; 0 external origins; installed guide at
`/docs/user-guide/` contains **Theme, buttons and the progress dock** and the
provider-policy-defaults paragraph (201 features). Initial 9.10.89 QA found
those guide sections missing; fixed in 9.10.90 with
`tests/test_progress_dock_ui.py::test_user_guide_documents_progress_dock_buttons_and_provider_policy`
and full suite **2,455 passed, 22 skipped**. Evidence:
`docs/qa/INSTALLED_DEB_QA_2026-12-15.md`;
screenshot `docs/qa/images/2026-12-15/installed-coding-dark.png`.
Verify: `curl -s http://127.0.0.1:8765/docs/user-guide/ | grep -q "Theme, buttons" && python3 -m pytest -q tests/test_progress_dock_ui.py`.

## Prompt understanding on the workflow model; executor decides AutoSim (2026-12-13)

Closed: understanding ran only on the local classifiers. `phases/decision_models
.classify` now tries `_workflow_classify` first (shared provider store, keyed
records first, opt-in, 30 s), records `harness: "workflow"`, and falls back to
the unchanged local chain on any failure. Verified:
`python3 -m pytest -q tests/test_query_understanding.py tests/test_task_plan.py`
→ 14+ passed.

Closed: delegation to AutoSim was unlinked to the task. `executor` rides
`task_plan.build`; only `simulation` adds the `autosim` step; coverage reports
broker availability. Verified:
`tests/test_task_plan.py::test_a_simulation_task_delegates_one_step_to_autosim`.

Closed (installed QA, 2026-12-13): `peerforge-adverge-coding 9.10.78` is
installed and the payload carries the change (`EXECUTORS` and
`_workflow_classify` in `/opt/peerforge-adverge-coding/adverge/phases/
decision_models.py`, `autosim_step` in `task_plan.py`); the installed console
renders at :8765 with 7/7 agents.

Closed (2026-12-14, policy routing): `_workflow_record` read saved-only
`provider_store.records()`, so an installed state directory with no saved record
skipped the workflow model even when the packaged policy named one. It now
resolves an explicit harness mapping first (`load_mappings`, preferring the
`workflow` harness), then `provider_store.effective_records()` (saved records
plus packaged `config/local_model_policy.json` defaults, keyed records first,
saved before a same-key policy row, active policy engine first among policy
rows), keeping the stored/environment key rules. A saved record wins; an empty
state directory uses the policy-default row; no usable record leaves the local
decision-model chain unchanged. Verified:
`tests/test_provider_policy_routing.py` (4) and
`tests/test_query_understanding.py` (10).

Closed (2026-12-14, console polish): the rail gained the page/view-aware
lower-left progress dock (`section#pf-progress-dock.pf-progress-dock`) inside
`pf-shell.js`/`shell.css`, with measured phase segments, ARIA progressbar only
for a real done/total, Work Starting/Queued, Sources ingest rows, sequential
step status, and the existing runtime-chip payload reused (no new poll).
Button activity adds `:active`, `aria-disabled`, and `aria-busy` spinner states
plus `K.button` `busy`/`ariaDisabled` options. The frontend inventory remains
33 files. Verified: `tests/test_progress_dock_ui.py` (13),
`scripts/verify_ui_contract.py` (34/34), `node scripts/ui_contract_test.mjs`
(69/69), `node scripts/ui_smoke_test.mjs` (30/30), and
`python3 scripts/audit_ui_wiring.py`. Browser QA (1365/390, 0 external origins,
`docs/qa/UI_PROGRESS_DOCK_QA_2026-12-14.md`): page/view labels for overview,
work, runs, sources, settings, quality and not-found; full suite **2,454 passed,
22 skipped**. Version 9.10.89; Release assets at
`https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.89`.

## AutoSim model — workflow by default, explicit pin allowed (2026-12-13)

The housekeeping/`auxiliary` selection stays removed. AutoSim's agent is a
per-run input instead:

- **default `inherit`** — resolved at run start from the workflow `pi` cell and
  frozen into the run record;
- **`model`** — an operator pin (`pi:<provider>/<model>`) stored in the operator
  state dir (`autosim/agent.json`, 0600). It never writes provider records,
  `agents.yaml` or the AC configuration;
- **`disabled`** — runs are refused.

Routes: `GET` / `POST /api/v3/autosim/agent`. Discovery refuses with
`409 agent_unresolved`. An unprobed model is refused unless the operator ticks
**Allow unverified models**; rows come from `provider_store.view_records`, so
AMD/NVIDIA/TokenHarbour models appear without a second catalogue.

Pointing AutoSim at the AC swarm shim remains out of reach: the agent loop needs
tool calls, and prose-only completions make the agent write no files.

Guards: `tests/test_autosim_routes.py` (inherit default, unverified refusal,
disabled refusal, frozen agent).

# Open gaps — coding

## Ante harness (2026-12-12)

`ante` is now the seventh harness everywhere the six were enumerated. Roster,
`agents.yaml`/`config.json`, the provider surfaces and the mode pools derive from
the single roster tuple, so the new entry appears wherever the others do.

Evidence: `ante --output-format json -p …` answered `OK` in ~2 s headless, and the
spawn through this repo's own registry returned `rc=0, out='OK'` (the JSON event
stream is filtered to its `AgentMessage`, so a draft carries the answer, not the
envelope).


**Release 9.10.73 (2026-12-12).** Rebuilt with the design-kit pack stripped of
verbatim third-party harness names, the performance pass, the rich final-output
blocks, the corrected tree-boundary loader and the decision-model read fix.
Byte-pin tests pass in both products. Installed and driven after the rebuild.

## Decision-model reads (2026-12-12) — CLOSED

`parse_answer()` discarded any answer whose domain was outside the product's
closed vocabulary. `decider-2B` names "math" for a proof prompt, so the whole
read (intent, coverage, confidence) was thrown away and every run fell back to
the keyword floor. An unknown domain is now kept under `general` — routing
stays conservative — with the named domain recorded as `domain_unknown`; the
rest of the read is used.

Live: `understand("Prove that the sum of two odd integers is even")` →
`method=decision_model`, `model=decider-2B`, ~0.9 s. Gate:
`tests/test_query_understanding.py::test_an_off_vocabulary_domain_keeps_the_usable_read`.
Package **9.10.73** built, published and installed (`dpkg -i`, rc=0).

## Performance pass (2026-12-12) — CLOSED (code, package, install)

P0 (split the package) was **rejected** by the product owner: one install
package per app is required. The transferable parts of the Ante teardown were
applied where this tree has the pattern.

| state | item | evidence |
|---|---|---|
| **n/a** | P1 window profile: this product has no Tauri window, and its Rust workspace already builds with `lto = "fat"`, `strip = "symbols"`, `codegen-units = 1`; `panic = "unwind"` stays because the ABI boundary catches panics | `development/code/native/rust/Cargo.toml` |
| **closed** | every completion request was sent uncompressed, including large prompts; an Anthropic Messages protocol body above 16 KB is now gzip-compressed, matched on the exact `https://api.anthropic.com/v1/messages` endpoint | `tests/test_chat_transport.py` |
| **closed** | `snapshot_from_events()` re-read the whole `events.jsonl` on every poll; it now replays once and reads only appended bytes, resetting on replacement or truncation | `tests/test_runtime_surface.py` (append, replace, half-written line) |
| **closed** | the SSE idle boundary was already present: 15 s heartbeats in both stream loops; the chat socket timeout is 90 s | `events_stream.HEARTBEAT_SECONDS`; `gui/backend/main.py` |
| **closed** | the package was rebuilt and installed: **9.10.73** (`releases/v9.10.73/peerforge-adverge-coding_9.10.73_all.deb`, `sha256 02fde4b5…`, `dpkg -i` rc=0); the installed payload's `decision_models.py` hashes identical to the source, and the service answers on `:8765` | `dpkg -l peerforge-adverge-coding`; `sha256sum /opt/peerforge-adverge-coding/adverge/phases/decision_models.py`; `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8765/` |

**Deferred:** connection pooling for the chat transport. `urllib` is the only
transport and it honours proxy variables and redirects; replacing it with
`http.client` would change both silently. Compression is the low-risk half.

### Native window QA (2026-12-12)

`peerforge-adverge-coding-gui --url http://127.0.0.1:8765` opened its native
window at 1492x999 and exited 0 on close. The capture showed the header strip
(`queue 0/100`, `spend $0.00`, `agents 6/6`, `health healthy`), the surface rail,
Overview with the collapsed Diagnostics disclosure, the inspector and
`Connection live`. No Tauri window exists in this product; the native shell is
the PyGObject/WebKit wrapper.

## Design kit routing (2026-12-12) — CLOSED

A carousel/flyer or website/landing/portfolio task carries the local design
kit's rules and finish checklist into the run prompt for every mode. The pack
(`adverge/design_kit/`) is a credited copy of Koladele Olaitan's free Unvibe and
Flyer Carousel prompts; the research tree archives the full kit with a study of
the nine portfolio versions. Non-design tasks are unchanged.

| state | item | gate |
|---|---|---|
| **closed** | design intent is detected deterministically; the block is bounded (<= 2600 chars) and application is idempotent | `tests/test_design_kit.py` |
| **closed** | the four data files are byte-pinned identically in both products, so a one-sided edit fails here | `tests/test_design_kit.py::test_the_kit_files_are_the_pinned_copies` |

## Package rebuild (2026-12-11)

`bash scripts/build_deb.sh` rebuilt `releases/work/peerforge-adverge-coding_9.10.70_all.deb`
(77 MB, `sha256 a4a85700…`) and it is published at `releases/v9.10.70/` with
`RELEASE.json` commit `c4bd681`; `sha256sum -c` passes. Installed.

**Native scope.** Coding ships native Rust libraries and CLIs under
`native/rust`; it has no native window. Native-GUI QA therefore does not apply.

**Live QA (2026-12-11).** `python3 -m adverge.cli serve --port 8775` served the
console; `#/overview/home` rendered the run facts, diagnostics, runs table and
inspector. `window.temml` and `window.PFFinalCanvas` are present.
The rebuilt package was purged and reinstalled through `pkexec`; both `dpkg`
calls returned **0**. `peerforge-adverge-coding.service` is active on
`127.0.0.1:8765`; `peerforge-adverge-coding-gui --version` prints `9.10`.
**Installed live QA (2026-12-11):** the installed service rendered
`#/overview/home` with run facts, diagnostics, runs table and inspector; Temml
and the final canvas are loaded. **Full installed audit (2026-12-12):** 1440 and
375 render with no console errors and no horizontal overflow; the installed
service reports `healthy`, `0/100` queue and `6/6` agents. Open configuration
gap: the service reads `/etc/peerforge/secrets.env`, while the operator key file
is `~/.config/peerforge/secrets.env`, so the console reports “Agent mode
offline” until keys are installed where the unit reads them.

> ## RESUME HERE — 2026-12-11 (run activity strip; PRD QA below)
>
> **2026-12-11:** the run strip, four-fact default bands and Diagnostics
> disclosures are recorded in **Run activity strip and default metrics
> (2026-12-11) — CLOSED** below. The two Settings smoke failures named there
> predate this pass and remain open; they are not caused by the run strip.
>
> **PRD:** `design/prd/AGENT_EXECUTABLE_PRD.md`; staged QA receipt in Section 11.
> **Closed 2026-12-10:** `/docs/user-guide/` no longer overflows at 375.
> `scripts/qa_guide_breakpoints.py` passes 375/768/1440.
>
> **Installed:** `peerforge-adverge-coding` 9.10.70 rebuilt from `5855503` and installed 2026-12-11; `releases/work/peerforge-adverge-coding_9.10.70_*.deb`, sha256 `c34574d71217c106356ff051ba2d835b7c04abaaa51470b3bd88157ce0da62a7`.
> **Design context:** `design/prd/HANDOFF_ASSURANCE_PLAN.md` is settled; the CLI pilot exists; run wiring is deferred by decision.
> **2026-12-11:** run-activity strip added under Work's composer and on the Work/Runs detail; default bands reduced to four facts with Diagnostics disclosures. See the first section below.
> **Verify.**
>
>     cd development/code && python3 scripts/qa_guide_breakpoints.py

The repo-level list of what is not closed. Every session updates it (see
`AGENTS.md`, rule 2). Each entry names the gate that closes it; an entry whose
evidence cannot be reproduced is not closed.

## Local memory adoption (2026-12-11) — CLOSED

**Adopted from deja-vu, not the binary.** The existing `SelectiveMemoryLoader`
(Part 37) now reads `adverge/memory/MEMORY_INDEX.yaml`, honours
`state`/`confidence`/`category`, and adds up to six task-relevant notes inside
the 4096-token budget. The orchestrator writes the sanitised
`tasks/<id>/memory_context.txt` at run start; `spawn_agent` and
`spawn_cli_agent` carry that file as a fenced `## Prior work context (repository
memory)` block. No second retrieval pass, no daemon, no harness-log indexing.

**Rejected:** the Go binary, 53-harness transcript indexing, MCP/auto-recall
hooks, SSH sync, blame/restore/TUI/stats, and a second `prior_work` reader that
would bypass the retrieval gate. See `docs/LOCAL_MEMORY.md`.

**Measured.** `python3 -m pytest -q tests/test_selective_memory_loader.py` →
**4 passed** (relevance, category, confidence, superseded, cap, carry once,
fenced, absent no-op); the full suite is re-run after the change.

## Checked-Lean evaluation (2026-12-11) — CLOSED

**Decision.** Adopt the checked-state pattern, reject the Lean IR dependency.
`phases/verify.py` now persists the proof adapter's `state`, `verified`,
`statement_checked`, `statement_matches`, `receipt_present` and `reasons` under
`proof`; `proof_all_passed` is still derived from the adapter's verified state.
A missing receipt remains `unverifiable`, never `proved`.

**Rejected:** Lean IR as a local service in all repos (no Lean artifact in four
of five; no stable local contract; Lean + GF weight), and harness-, interaction-
or workflow-level wrapping (no formal claim is produced there; a second checker
would create two authorities). See `docs/LEAN_IR_EVALUATION.md`.

**Evidence.** `python3 -m pytest -q tests/test_part381_spec.py
tests/test_verify_tristate.py` → **35 passed**; full suite
`python3 -m pytest -q` → **2357 passed, 21 skipped**.

## Mixed final-output content (2026-12-11) — CLOSED

**What.** The final-output canvas renders `card` blocks recursively: each card
can hold paragraphs, Python/other code, a Lean block with `gloss`, and a `math`
block. A math block renders LaTeX to MathML with the vendored Temml renderer
(`gui/shared/temml.min.js`) and keeps the LaTeX source behind a summary. A
Markdown ` ```math ` fence becomes a math block. Without Temml, the block is
labelled LaTeX source, not a fake rendering.

**Mapping.** `tasks/<id>/lean_ir_map.json` maps an artifact path to a readings
page name; `adverge/lean_ir_client.py` attaches that page's text as `gloss` only
to the exact path. Missing mapping or a service outage leaves the source, never
an invented English reading.

**Evidence.** Browser `PFFinalCanvas.open` with three cards: 3 cards, 1 MathML
node, Lean gloss visible, Lean/LaTeX sources closed; research document render:
2 cards, 1 MathML node, Lean gloss visible. Full suite re-run after the change.

## Lean IR service (2026-12-11) — CLOSED

**What.** `scripts/lean_ir_service.py` is a loopback, stdlib-only service over
the upstream Lean IR Tool. It is project-scoped: one `ir.toml`, one `Tables/`,
one compiled Lean project. It warms `reader.py --write --all` and caches
`Readings/*.md` by a content fingerprint, then serves `/health`, `/warm`,
`/pages` and `/page`. It has no arbitrary-Lean endpoint; an unconfigured
project is `not_configured`, never a fabricated reading.

**Why not generic.** The upstream tool does not translate arbitrary Lean text;
it needs the project's own words and tables. A generic HTTP wrapper would have
no project to read. See `docs/LEAN_IR_SERVICE.md`.

**Measured.** Upstream `examples/first` with GF 3.12 and Lean 4.36:
`lake build` passed; `reader.py --write --all` reported **2/2 readings
checked**, 1/1 negative control rejected, 1/1 variant accepted. Service tests:
`python3 -m pytest -q tests/test_lean_ir_service.py` → **5 passed**.

## Formal code rendering (2026-12-11) — CLOSED

**Defect.** A formal deliverable was read as raw text: a `final/proof.lean`
file opened in a `<pre>` with no language, and a Markdown fenced Lean block was
anonymous. The run could prove a theorem and present it like a log fragment.

**Fix.** The shared final-output canvas labels formal code blocks
(`lean`/`lean4` → Lean 4, `coq`/`v` → Coq, `isabelle`/`thy` → Isabelle,
`agda` → Agda, `smt2`/`smt` → SMT-LIB, `tla`/`tlaplus` → TLA+). A deliverable
whose extension is `.lean`, `.v`, `.thy`, `.agda`, `.smt2` or `.tla` is wrapped
as a labelled code block instead of a raw Markdown dump. A formal file written
under `final/` or `work/` is shown beside the answer; it is capped at 64 KiB and
8 files. The canonical `final/stage_output.md` is preferred over mtime, so a
newer proof cannot displace the answer. This is rendering, not translation;
when an English reading is present it leads and the formal source is behind a
closed summary. No English gloss is invented: the IR Tool is not installed as a
service, so no unverified paraphrase is labelled checked.

**Evidence.** `node scripts/ui_smoke_test.mjs` → **30/30**; browser drive
`PFFinalCanvas.open` with a Lean fence → `data-lang="lean"`,
`data-lang-label="Lean 4"`; `python3 -m pytest -q` → **2348 passed, 21
skipped**.

## Settings six-section control (2026-12-11) — CLOSED

**Defect.** Settings exposed seven tabs (`agents` was a seventh section), which
Part 355 §355.4 forbids without a Part edit. The smoke test also failed on
`fetch is not defined` because the connections card used the global `fetch`
instead of the API client.

**Fix.** The section control lists the specified six. The agent-plan editor now
lives under Providers inside a closed `Agent plan` disclosure; `#/settings/agents`
stays a route alias that renders that editor, so an old bookmark does not
dead-end. The connections card reads `ctx.api.get("/connections")`.

**Evidence.** `node scripts/ui_smoke_test.mjs` → **30/30**;
`python3 -m pytest -q` → **2357 passed, 21 skipped**; browser check at
`#/settings/providers`: six scope items, the `Agent plan` disclosure opens, and
the legacy `#/settings/agents` route renders the editor.

## Run activity strip and default metrics (2026-12-11) — CLOSED

**Defect.** Work submitted a run but the composer had no always-visible evidence:
the only feedback was a status badge on a later frame. Runs' detail was the same.
Overview's home band carried eight measures, and Work/Cost carried six/five, so
the run-critical facts competed with ledger and provider diagnostics.

**Closed.** `PF.kit.runActivity` is one renderer used under the Work composer,
at the top of the Work run detail, and in the Runs detail. It reads the existing
status route and event stream and shows a live/idle dot, state word, run id,
elapsed clock, `n/m` phases with the current stage, the final-output row with
**View final output** (`activity-final-view`), and the newest three events.
A submit paints `Starting — waiting for the first event…` before the request
leaves. A run already active on load is read through the same status/stream. The
clock ticks once a second and stops at the terminal state. Default bands are four
facts: Overview (health, queue, spend, reviews), Work run detail (status, phases,
cost, checks), and Cost (tokens, spend, budget, remaining). Provider/key/agent/
storage counts, run tokens/written files, and the cost window count sit behind one
native, collapsed `<details>` labelled **Diagnostics**. The Observability
(Activity) board and the Quality summary are unchanged; no data or route was
deleted.

**Guide.** The narrative source is `docs/user-guide/index.html` (Overview,
Work, Runs). Regenerate the shipped editions with the repo's own scripts; do not
hand-edit them:

    python3 scripts/user_guide_contract.py   # features.json, REFERENCE.md, reference.html
    python3 scripts/user_guide_man.py        # adverge.1
    python3 scripts/user_guide_pdf.py        # USER-GUIDE.md, user-guide.pdf

Shipped guide files: `docs/user-guide/index.html`, `USER-GUIDE.md`,
`user-guide.pdf`, `REFERENCE.md`, `reference.html`, `features.json`, `adverge.1`.
No French edition exists in this repository; Markdown/PDF/man are the applicable
formats.

**Verify.**

    node --check gui/frontend/surfaces/surface-kit.js \
      gui/frontend/surfaces/surface-work.js gui/frontend/surfaces/surface-runs.js \
      gui/frontend/surfaces/surface-overview.js gui/frontend/surfaces/surface-cost.js
    python3 -m pytest -q tests/test_run_activity_strip.py tests/test_work_activity_dock.py \
      tests/test_part374_ledger_chrome.py tests/test_part375_layout.py \
      tests/test_part379_ui.py tests/test_part362_design.py tests/test_part380_plural.py
    python3 scripts/user_guide_contract.py --check
    python3 scripts/user_guide_man.py --check
    python3 scripts/user_guide_pdf.py --check
    python3 scripts/qa_guide_breakpoints.py
    node scripts/ui_smoke_test.mjs   # 28/30; the two Settings failures predate this pass

Resultant: node checks 5/5; full suite **2340 passed, 21 skipped**; guide
generators `--check`
all OK; `qa_guide_breakpoints.py` → 375/768/1440 PASS; PDF 25 pages, A4
(595.92 × 842.88 pts); smoke **28/30** (the two failures are the untouched
Settings providers mount and its section count). `tests/test_run_activity_strip.py`
is the source-level regression for the strip and the four-fact/diagnostics rule.

**Boundary.** No backend "run already active" refusal exists in this build: the
queue accepts concurrent submissions. The composer therefore shows an already
active run and links to it; it does not invent a refusal. Runs' detail starts its
own event stream only for a live/queued run.

## Handoff assurance policy (2026-12-10) — DEFERRED (pilot only)

Plan: `design/prd/HANDOFF_ASSURANCE_PLAN.md`. Applies to generated code applications and maintained tools with a named consumer. One-off scripts are out of scope.

The settled policy is **strong pre-code PRD, partial post-code audit, none for
scripts/no-consumer outputs**. The partial tier is a reconciliation, never a
second PRD. The overlay is **additive, never substitutive**: it cannot waive or
downgrade any existing preflight, test, invariant, harness/sub-agent check,
manual-QA step or repository gate. No specification is generated from code.

**Status:** the pilot CLI exists — `adverge/handoff.py` and
`scripts/handoff.py` (`tier`, `init`, `seal`, `audit`), covered by
`tests/test_handoff.py` (14 tests). It refuses code inputs, seals the manifest,
freezes the PRD and audits evidence/sections. It does **not** generate a PRD or
call a model, and it does **not** wire into a run. Read-only visibility exists:
result/artefacts carry `handoff`, the final reader shows a callout and
`HANDOFF_PRD.md` link, the Plan shows the `handoff` step, and Activity carries
the handoff events. A run flag and opt-in checkbox are deferred by decision until a fresh-application pilot; do not claim them.

**Pilot (2026-12-10):** one partial self-dogfood on the tool itself found a
real audit false positive — a backticked `[inferred]` mention was rejected.
Fixed and covered by `test_audit_allows_backticked_rule_mentions`. Manual
computer-use QA then found the final reader was not receiving the handoff data;
the result/artefacts payloads and reader were wired and verified at 1440 and
375. Full suite **2331 passed / 21 skipped**. Receipt:
`design/prd/HANDOFF_PILOT_LOG.md`.

**Remaining gaps:** no `RECONCILIATION.md` requirement/check; audit does not
validate test names or semantic claims; input firewall is path/suffix based;
`seal` cannot prove code was not read. The next pilot must be a fresh
application with a pre-code strong PRD, not another self-dogfood.

**Verify.**

    python3 -m pytest -q tests/test_handoff.py
    python3 scripts/handoff.py tier --consumer current-user --phase pre-code --intent-complete
    python3 scripts/handoff.py tier --consumer next-agent --phase pre-code --intent-complete

> ## PRIOR — 2026-12-10 (task plan, ArtCraft, SNU/profile)
>
> **This box records the prior pass.** The 2026-12-10 third pass turned the task
> route into a tracked **task plan** (steps, skills/tools/services, coverage,
> evidence-bound status), added the **ArtCraft** deterministic tool catalog and
> MCP bridge, and put the plan on the reader surface. Coding's final-output canvas carries the Plan tab
> The prior pass made a long A2 poster fit one sheet, measured the native
> WebKitGTK print path (4-page A4 PDF) and embedded `.pptx` images. The full
> suite is **2317 passed / 21 skipped**. The prior boxes
> remain history. Decision record: `design/specs/task_understanding_and_artcraft_v1.md`.

## Task plan, ArtCraft, SNU and the Optimization profile (2026-12-10, third pass)

### Closed

| item | evidence |
|---|---|
| task plan and tracking | `adverge/task_plan.py` builds ordered steps from the task route, names required skills/tools/services, measures the declared catalog, computes coverage and writes `tasks/<id>/task_plan.json`; the orchestrator attaches `result["task_plan"]`. `tests/test_task_plan.py` (8) covers stages, failure, missing providers, round-trip, recorded stage ledgers and WordCraft/PdfCraft delivery |
| skills/tools/services catalog | `adverge/task_catalog.json` declares only this product's capabilities; a declared-but-absent provider is a named missing row, never a fallback |
| ArtCraft deterministic tools | `adverge/artcraft.py` + `scripts/artcraft.py`: **17/17 applications installed**, PdfCraft verbs with read/write roots, a stdio MCP `tools/list`/`tools/call` bridge, and WordCraft `convert` |
| deterministic PDF | WordCraft converts the run's final Markdown to PDF; PdfCraft `info` + `check` verifies it. Both uses are recorded on the plan |
| reader surface | shared canvas **Plan** tab; `scripts/qa_task_plan_pane.py` → pass |
| full suite | **2317 passed / 21 skipped** |
| docs | README, ARCHITECTURE, user-guide source + generated Markdown/PDF/man, decision record, Mermaid `flowchart` + ASCII twin, OPEN_GAPS, HANDOFF |

### How to verify

```sh
cd development/code
python3 -m pytest -q tests/test_task_plan.py tests/test_artcraft.py
python3 scripts/task_plan.py show tasks/<id>
python3 scripts/artcraft.py probe
python3 scripts/artcraft.py info docs/user-guide/user-guide.pdf --read-root .
python3 scripts/qa_task_plan_pane.py
python3 -m pytest -q            # 2317 passed / 21 skipped
```

### Boundaries (not defects)

- DesignCraft/DeckCraft/VectorCraft generation remains an explicit `scripts/artcraft.py call`; WordCraft and PdfCraft are automatic.
- **Release closed by decision:** this source pass did not publish or install a `.deb`; a release is a separate explicit action and `dpkg` installation needs root. Packaging tests remain in the suite.

## One-sheet poster fit and the reader readout (2026-12-10, second pass)

### Closed

| item | evidence |
|---|---|
| measured one-sheet poster fit | `tests/test_doc_style.py` → 13 passed + 1 skipped; long fixture `fit 0.863`, one A2 page; 400-paragraph floor 0.55 with the dense warning; short poster no fit style |
| real print pipeline | `python3 scripts/qa_doc_styles.py --out /tmp/qa-coding-fit` → 12/12 PDFs, every poster 1 page |
| strict-CSP stylesheets | `node scripts/build_doc_print_css.mjs` regenerated the 12 `gui/shared/doc-print/*.css`; the four poster stylesheets carry the fit rules |
| pane QA | `python3 scripts/qa_doc_style_pane.py` → pass (menus, pane, style/format switch, print call, `.pptx` and styled-HTML downloads) |
| **native print path** | `scripts/qa_native_print.py`: WebKitGTK printed the same self-contained document through `WebKit2.PrintOperation` to a **4-page A4 PDF**, title present (`pdfinfo` 595 x 842 pts) |
| **image embedding** | `buildPptx` embeds a data-URL image and pane-fetched bytes as `ppt/media/image1.png`; video/animation/SVG remain named. `tests/test_doc_style.py` checks both byte sources |
| full suite | **2317 passed / 21 skipped** |
| docs | README, user-guide source + generated Markdown/PDF/man, decision record, OPEN_GAPS, HANDOFF |

### How to verify

```sh
cd development/code
python3 -m pytest -q tests/test_doc_style.py tests/test_doc_style_static.py
node scripts/build_doc_print_css.mjs
python3 scripts/qa_doc_styles.py --out /tmp/qa-doc-styles
python3 scripts/qa_doc_style_pane.py
python3 scripts/qa_native_print.py --out /tmp/qa-native-print
python3 -m pytest -q            # 2317 passed / 21 skipped
```

### Decisions and boundaries (not defects)

No open defect remains from this pass. Two deliberate boundaries stand:

| boundary | decision | when to revisit |
|---|---|---|
| audio/video/SVG in `.pptx` | **Deferred by decision.** Images are embedded; the other media are named in the deck and the warning says so. No real deck has needed them. | add the relationship and a test when a deck does |
| installed `.deb` | **Closed 2026-12-10.** The package was rebuilt and installed; see RESUME HERE for the artifact and hash. | run `bash scripts/build_deb.sh` and `bash scripts/release_deb.sh --no-build`, then install as root, when a release is wanted |

## Document styles and the docked preview (2026-12-10)

Four grounded design presets — Generic (authored), Claude (observed community
tokens), GLM and Kimi (inferred; design presets) — are rendered across three
formats: A4 document, A2 poster and 16:9 slides. The final-output reader's Save, Print and PDF controls
are menus; **Preview** opens a pane inside the same dialog, not a second modal.
The pane renders the same self-contained HTML the print path receives. Slides
also download as an editable `.pptx`; images are embedded (closed in the second
pass above), while video/animation/SVG are named and counted.

### Closed

| item | evidence |
|---|---|
| 4 styles × 3 formats, safe rendering | `tests/test_doc_style.py` → 10 passed + 1 skipped (11 passed with python-pptx); 12/12 HTML combinations, page geometry, escaping, `javascript:` rejection, SVG sanitisation, WCAG contrast |
| real print pipeline | `PYTHONPATH=/tmp/pptxlib python3 scripts/qa_doc_styles.py --out /tmp/qa-doc-styles` → 12/12 PDFs; A4 `594.96 × 841.92 pts`, A2 `1191.12 × 1684.08 pts`, 16:9 `960 × 540 pts`; every title present |
| Save / Print / PDF menus + Preview | `scripts/qa_doc_style_pane.py` → pass in every shared-canvas product (menus, pane, style/format switch, print call, `.pptx` and styled-HTML downloads, Escape, close) |
| editable `.pptx` | `tests/test_doc_style.py` unzips and XML-parses every part, then opens the deck with python-pptx 1.0.2 (11/11 in each repo) |
| docs | README, user-guide source, generated Markdown/PDF, man page, Mermaid `flowchart` and ASCII twin, decision record |
| coding's strict CSP | the preview links generated same-origin CSS (`gui/shared/doc-print/`) instead of an inline `<style>`; `tests/test_doc_style_static.py` regenerates every combination and compares the bytes; the live console preview has one stylesheet and the cover font is Inter, not Times |
| vendor purge audit | style engine and decision record are exact-path definition files (their vendor names are presets, not harnesses); the test/QA lines that name the preset carry `design preset; allowlisted`; `harness_purge_audit.py --quiet` → 0; `control_plane_manifest.py --check` → PASS |

### How to verify

```sh
cd development/code
python3 -m pytest -q tests/test_doc_style.py tests/test_final_output_canvas.py
PYTHONPATH=/tmp/pptxlib python3 -m pytest -q tests/test_doc_style.py
python3 scripts/qa_doc_styles.py --out /tmp/qa-doc-styles
python3 scripts/qa_doc_style_pane.py
python3 scripts/harness_purge_audit.py --quiet
python3 scripts/control_plane_manifest.py --check
```

### Boundaries (maintenance notes)

None of these is an open defect; each is a deliberate boundary or a note for a
future maintainer.

| boundary | note | when to revisit |
|---|---|---|
| presets are approximations | no official vendor style guide exists | update a preset if a vendor publishes one; keep the grounding label honest |
| audit exemption | one exact path per file; a new file cannot inherit it | revisit if the purge audit's scope changes |
| `color-mix()` active tab | the border and ink still mark the state where `color-mix` is unsupported | no action unless a supported engine lacks it |
| CSS `@page` margin boxes | Chromium honours them; another renderer may not | use a renderer that does, or add page numbers in a post-pass |
| installed `.deb` | **Closed 2026-12-10.** The package was rebuilt and installed; see RESUME HERE for the artifact and hash. | run the build/release commands and install as root when a release is wanted |

The poster-stress, other-console, native-print and image-embedding rows that
stood here are **CLOSED in the 2026-12-10 second-pass section above** (measured
one-sheet fit; supervisor/job-search/study driven; WebKitGTK printed a 4-page
A4 PDF; `.pptx` images embedded).



## Magnitude pattern adoption (2026-12-08)

The six measured P4 rows are now a read-only **Hardware envelope** on the
Connections surface. One projection, `adverge/hardware_envelope.present()`,
serves the API and the UI; a missing or invalid row carries its reason and is
never shown as `$0`. The design decision and the two Mermaid diagram types are
in `design/specs/magnitude_pattern_adoption_v1.md`; the source diagram is
`docs/diagrams/hardware_envelope.mmd`.

| state | item | gate |
|---|---|---|
| **closed** | hardware envelope: six rows, unit `output-token`, source/date, refusal path, no key value | `tests/test_hardware_envelope.py` + the repo's connections test |
| **closed** | documentation: README, architecture section, user guide source and generated Markdown/PDF/man | regenerate scripts, `test_user_guide_contract.py` |
| **closed** | native dialogs: zero `confirm`/`alert`/`prompt` call sites remain; one in-DOM dialog primitive serves confirm, prompt and alert | `tests/test_run_contract.py` / the repo's UI test scans the frontend; `pf-dialog`/`DialogHost` |
| **closed** | one run-lifecycle vocabulary: canonical states, aliases, terminal/active/cancellable/retryable facts, and a read-only `/api/v3/run-contract` | `adverge/run_contract.py` + `tests/test_run_contract.py`; coding, supervisor and study status reads carry `lifecycle`/`terminal`/`cancellable` |
| **closed** | skeleton geometry: the hardware table's loading state occupies the final table geometry with `aria-busy` and a status line | `docs/qa` screenshot and the Connections source |


All rows are closed. No deferred interaction/state pattern from this slice
remains open.

## Verification spine (2026-12-09)

**Adopted.** Three deterministic gates and one fail-closed fix. None adds a
runtime dependency; none changes a successful product path. The decision record
with the seven-perspective evaluation and the rejected patterns is
`design/specs/verification_spine_adoption_v1.md`.

| item | evidence |
|---|---|
| engine import-graph gate | `adverge/architecture/cycle_detector.py` + `tests/test_architecture_engine.py`; `adverge/` has **0** module-scope cycles across 838 modules, and the scan must read more than 20 (non-vacuity) |
| contract properties | `tests/property/test_contract_properties.py`: 15 tests, 250 seeded trials over the lifecycle matrix and the envelope arithmetic |
| bounded mutation probe | `scripts/gate_mutation.py` + `tests/test_gate_mutation.py`: 3/3 registered mutations caught, control passed; the receipt names the commit and each exit code |
| fail-closed presentation | `hardware_envelope.present()` is total for a missing, unreadable or non-JSON table; the three new module tests ; the console's Connections read calls `present()` directly, so the module gate covers the route |
| terminal-final sentence | `run_contract.transition_allowed` now states that a terminal state is final in both directions; the code already did this, the sentence did not |
| task-kind preflight on every mode | `run_pipeline` calls `task_kind.preflight` once per run, before the mode dispatcher; `task_kind.json` + `task_route`; refusal only on `task_kind.preflight: "refuse"` |

**Closed in this pass.**

| gap | evidence |
|---|---|
| a configured-but-unreadable recipe table made `present()` raise, so a mistyped `PEERFORGE_HARDWARE_RECIPE_TABLE` could 500 the Connections read | `test_the_presentation_refuses_a_table_that_is_not_json`, `test_the_presentation_refuses_a_table_that_is_missing`, `test_the_presentation_reads_a_broken_environment_table_without_raising` |
| the cycle detector counted deferred imports and `from package import submodule` as cycles | `is_function_local` and module-set resolution in `cycle_detector.py`; pinned by `test_a_deferred_import_is_not_a_cycle`, `test_a_package_import_of_its_own_submodule_is_not_a_self_loop`, `test_absolute_imports_resolve_against_the_package_root` |
| `transition_allowed`'s docstring was weaker than its code (terminal -> terminal is refused) | the docstring in the five byte-identical copies; `test_the_transition_matrix_is_fail_closed` asserts the full 12 x 12 matrix |
| the task-kind preflight ran in no mode; only the route plan did | `run_pipeline` calls `task_kind.preflight` once per run, before the dispatcher; `task_kind.json` + `task_route`; only `task_kind.preflight: "refuse"` blocks. `tests/test_route_plan.py::test_run_pipeline_calls_the_common_preflight_before_the_dispatcher` |

**Found and left open.**

None. The 86 `unsafe` sites are all C-ABI boundary code (raw pointers, `from_raw_parts`, `extern "C"`); Anneal's alpha profile does not model FFI, so they remain covered by `clippy`, `cargo test` and `cargo-deny` as before. This is a scope boundary, not a new gap.

**Decision, not a gap.** Lean 4/Coq proofs (Anneal itself), TLA+/Z3, full
mutation testing, whole-tree `mypy`, dead-code deletion, a new Rust/Go runtime,
event sourcing and a second receipt format were evaluated and rejected with
reasons in `design/specs/verification_spine_adoption_v1.md`. Do not reopen them
without a measured defect; "more rigour" is not a defect.

**How to verify.**

```bash
cd development/code
python3 -m pytest -q tests/test_architecture_engine.py tests/property/test_contract_properties.py tests/test_gate_mutation.py tests/test_hardware_envelope.py tests/test_run_contract.py tests/test_route_plan.py
python3 scripts/gate_mutation.py --text
```


## Structure and suite

**Closed (2026-12-06).** The four-root migration is complete and measured.

| item | evidence |
|---|---|
| checkout root | `design/ development/ production/ releases/` plus `.git .github .gitignore README.md VERSION` |
| symlinks at the root | none |
| test harness | `development/code/pytest.ini`, bootstrap in `development/code/tests/conftest.py` |
| suite | **2240 passed / 20 skipped** from `development/code` (2026-12-09, after the verification spine) |
| trust plane | `control_plane_manifest.py --check` PASS, 18 files, anchor head |
| package | `releases/work/peerforge-adverge-coding_9.10.70_*.deb` built 2026-12-11 from `5855503`; sha256 `c34574d71217c106356ff051ba2d835b7c04abaaa51470b3bd88157ce0da62a7`; **installed** 2026-12-10 |

## Closed 2026-12-07 — the loopback audit and the P4 contract

| item | evidence |
|---|---|
| loopback audit | the table under **Loopback key UX** below |
| P4 derivation and data | `adverge/hardware_envelope.py` + `adverge/hardware_recipe_table.json` + `tests/test_hardware_envelope.py` (29 tests). Six tiers validate; the RTX PRO 6000 rows are corrected to ×¼/×½/×1 (24/48/96 GB) from the reference's misread ×1/×2/×4. Rows are transcribed from `hanxiao/low-budget-high-performance` `catalog.json` @ `1a9add0` (measured 2026-12-01..05), with GCE SKU, price mode, region and observed date. `--validate` green; a derived row carries `"unit": "output-token"`; `--run-cost LEDGER --tier T` prices output tokens by stage from a call ledger |

## Open

Nothing. The two code/data rows that were open here — the surface dialogs plus a
UI-started run, and P4's data — are closed with the evidence below.

## Closed 2026-12-08 — dialogs, a live run, and two defects it found

| item | evidence |
|---|---|
| surface dialogs | `10-help-drawer.png` (modal), `11-provider-delete.png`, `12-source-delete.png`, `13-settings-clear.png`; the exact browser confirm strings are in `dialog-evidence.json`. Review's inline confirm was not armed because both runs left the queue empty; it is conditional, not skipped |
| an AC run started from the UI, in http mode | `14-run-live.png` / `15-runs-live.png`: `b93ed12b-964b-4a24-9586-8f5b53590eab` **completed**, 718 input / 914 output tokens, `$0.00035644`, `final/stage_output.md` 533 B, 1/2 checks (the failure is `assertions_not_removed` unmeasured on a first round plus `cyclomatic_complexity` without radon; pytest/mypy/ruff/coverage/canary/dead-code passed). Earlier `4ddfa054…`: 718/1,224 tokens, $0.00044324, 1,444 B, 1/2 |
| staging dropped the `adverge/ledger` code package | `scripts/stage_production.py` treated every `ledger/` as run state, so a staged run died with `ModuleNotFoundError: No module named 'adverge.ledger'`. It now keeps a ledger directory that carries `__init__.py` and removes only runtime `*.jsonl`/`*.db` files. The same stager variant is fixed in job-search, supervisor-prep and study-prep; research's variant removes the runtime JSONL only |
| Work stayed `NO OUTPUT FILE` for a completed run | `gui/frontend/surfaces/surface-work.js`: the one terminal artefact reload sat inside `if (!state.artefacts)`, so an artefact list captured mid-run blocked it. It now reloads once on every terminal state; pinned by `tests/test_part371_deliverable.py::test_a_finished_run_reloads_its_files_even_after_an_earlier_read` |

The AC-mode matrix is closed (§134, six of six, 5.4–53 s). The old open row is
removed; the measured table stays below.

**Closed 2026-12-07 (this pass).**

| item | evidence |
|---|---|
| the console's offline engine state | the work surface now names the variable that is actually missing: a ready provider → `ADVERGE_AGENT_MODE=http`, none ready → the first missing `api_key_env` names, from `GET /api/v3/agents` → `providers {ready,total,missing_keys}`. Presence facts only; no key value. 8 tests in `tests/test_part371_engine_readiness.py` |
| the register-vs-spec conflict | Part 340's declared test path carried a purged vendor segment. Renamed to `tests/test_part340_scion.py` in **both** live spec copies (5 occurrences each, archive byte-identical), `scripts/declared_not_built.py` regenerated, and `scripts/harness_purge_audit.py` now reports **0 active identifiers** (it failed at HEAD on the HANDOFF's prose). A spec change; the register is regenerable again |

**Next session:** the queue is empty. P1/P2/P3, the loopback audit, P4's
derivation and data, the console's engine-readiness message, the
register-vs-spec rename, the nine-surface matrix and the dialogs/live run are
closed — do not reopen them. P5 is research-only; P6 is research-only. A future
change must start from a spec item, not from this register.

## Loopback key UX — audit (2026-12-07)

| console | loopback browser | headless client | non-loopback peer | enforced in |
|---|---|---|---|---|
| **coding** | **no hand-copied key**: the page holds an HttpOnly `pf_console_session` cookie, issued only to a loopback client, and `require_api_key` accepts it in place of the bearer | `Authorization: Bearer <ADVERGE_API_KEY>`; when the env var is unset the server mints one and writes it 0600 to `<ADVERGE_STATE_DIR>/api_key` | the session cookie is never issued off-loopback, so a remote visitor gets the page but not an authenticated session; the bearer key remains the boundary | `gui/backend/main.py` — `require_api_key()`, `_issue_session()`, `_client_is_loopback()` |

Consequences kept deliberately:

* **Two accepted credentials, one secret.** The session cookie is a random token
  the server trades for the key it already holds; no key material is serialised
  into the HTML or the JS. `require_api_key` compares server-side in both cases.
* **`SameSite=Strict` and a 12-hour TTL** bound the session; nothing about it
  widens the remote case.
* **The shim inherits this exactly.** `POST /api/v3/chat/completions` is inside
  the same key dependency as every other route; there is no shim-only
  credential.

## Notes that are not gaps

* `native/rust` builds `pf-cli`; its request line used to omit the `/api/v3`
prefix, so every `pf-cli get` returned 404 and the Python CLI silently fell
back to HTTP. Fixed and covered by 7 Rust unit tests.
* The Tauri window (`native-gui/window`) is a build target, not a shipped
binary here; the Python TUI on the same API is the tested native surface.

## Folder contract (added 2026-12-06)

`AGENTS.md` now carries the folder contract: what each of the four roots owns,
that specification edits go only to the live spec under `design/specs/`, that
implementation edits go only to `development/code/`, that QA runs a live copy
staged under `production/`, that a `.deb` is built only after QA + all
documentation + this file + the handoff, and that built packages live only in
`releases/`.

The rules are the contract even where this repository does not yet satisfy them
mechanically — the gaps are listed below so the next agent closes them instead of
working around them.

### Conformance

| rule | state |
|---|---|
| a. four roots | **conforms** |
| b. spec edits only in `design/specs/` | **conforms** — `peerforge-adverge-v9.10-spec.md` |
| c. code edits only in `development/code/` | **conforms** |
| d. QA on a staged copy | **conforms** — `python3 scripts/stage_production.py --check` |
| e. build only after QA + docs + gaps + handoff | policy, recorded in `AGENTS.md` |
| f. packages only in `releases/` | **conforms** — `releases/work/` and `releases/v<version>/` |

## AC matrix measured (2026-12-06)

All six modes were run from `development/code` against the same one-sentence
prompt, each with a hard 420 s bound, with the console service on :8765.

| mode | wall | result |
|---|---|---|
| `swarm_solo` | 5.4 s | pipeline completed; **final gate rejected** the generated code (`pytest`/`ruff`) |
| `swarm_relay` | 9 s | pipeline completed through `S0_VERIFY_R1`; final gate rejected the generated code (`coverage_branch`, `coverage_line`, `pytest`, `ruff_exit`) |
| `swarm_sidekick` | 11 s | completed, `FINAL_OUTPUT completed` |
| `swarm_verifier` | 13 s | completed, `FINAL_OUTPUT completed` |
| `swarm_convergence` | 27 s | completed, `FINAL_OUTPUT completed` |
| `swarm_sequential` | 53 s | ran; `no_improvement`, exit 1 — **and it did write `final/stage_output.md`** (8 793 B). The earlier "no final output" was a measurement error: the chain recorded under the checkout root, and I looked under `development/code/tasks`. |

Six of six execute. Two of them stop at the quality gate rather than at a path,
which is the gate working: the task's own `pytest`/`ruff`/coverage states are
`failed` on the produced module.

**CLI wart, same class as research's:** `adverge run --mode swarm_sequential
--sequence pi hermes "<task>"` exits 2 with `E_SEQ_EMPTY` because `--sequence`
takes `nargs='+'` and swallows the positional description. Passing the
description **before** the options works:

    adverge run "<task>" --mode swarm_sequential --sequence pi hermes --wait


## Sequential self-healing (fixed 2026-12-06)

`swarm_sequential` exists to raise quality by lengthening the chain, not to
require every harness to succeed. Three behaviours were wrong and are now pinned
by `tests/test_sequential_self_healing.py`:

| case | before | now |
|---|---|---|
| the last step fails | the failed step's report was published as the deliverable | the last **non-failed** step is published |
| every step fails | `no_improvement` + a "final" made of error text | `failed`, and **no** `final/stage_output.md` |
| a mid-chain step fails | (already continued) | unchanged, and asserted |

Two further defects came out of the same run:

* the chain, the dispatcher and the CLI each resolved a relative `tasks` base
  against the git toplevel, so a real run recorded at the four-root checkout
  while the tests (a temporary repo) stayed isolated. All three now resolve it
  against the application root, and the CLI follows the layout: `development/code/
  tasks` in the four-root checkout, `tasks/` in a plain repo.
* `--sequence` takes `nargs="+"` and swallowed the positional description, so
  `run --mode swarm_sequential --sequence pi hermes "<task>"` exited
  `E_SEQ_EMPTY`. `--task` gives the description an unambiguous home and a missing
  description now names the reason.

Measured after the fix: a live chain records under `development/code/tasks/…`,
writes `final/stage_output.md`, and leaves no `tasks/` at the checkout root.

## Sequential chain and local engines (2026-12-06)

`swarm_sequential` is a chain that does not collapse. The deliverable is the
chain's answer, produced by a **promoted** step — never a "winning harness",
because no harness competes. Implemented in all five repositories:

| behaviour | rule |
|---|---|
| context | each step receives the prompt plus the output of every earlier step that answered |
| a step fails | it is skipped; the next step runs on the context accumulated so far |
| last step fails | the last usable step is promoted (`reason: last usable step`) |
| nothing accepted, but a harness answered | its **report** is published, never its commit |
| every step failed | status `failed`, and **no** `final/stage_output.md` |
| step owns the chain tip | promoted with `reason: chain tip` |

`result.winner` is `null`; `result.promoted` carries the step, agent, harness,
ref, commit and reason. `apply`, the status payload, the bus schema, the CLI, the
console routes and the runs list read `promoted` and fall back to `winner` for
records written before the rename.

**Tasks root.** A relative `tasks` base is application-relative, not
checkout-relative: a chain records under `development/code/tasks`, never at the
four-root root. The dispatcher, the chain and the CLI all resolve it the same way.

**CLI.** `--sequence` takes `nargs="+"` and consumes the positional description,
so `--task` exists and the empty-task error names the reason.

**Local engines.** `magnitude` is a fifth engine beside `ollama`, `llamacpp`,
`vllm` and `strata` (`http://127.0.0.1:10100/inference`, `MAGNITUDE_BASE_URL`,
kind `openai`), in `scripts/local_engine_selection.py` (identical in all five) and
in `adverge/routing/local_discovery.py` / the provider catalog where this
repository carries them.

**Diagram.** assets/diagrams/sequential_chain.mmd documents the chain: promotion, the skip, and the
all-failed exit.

**Measured at this commit:** 2098 passed / 20 skipped (43e9d9f).

## 2026-12-07 — the refusal path and the retest

The abort/refusal path had one residual `result.winner` write for a chain that
aborted after accepted work. It now writes `result.promoted` only, and
`test_an_abort_after_accepted_work_still_names_the_promoted_step` pins it:
`winner` null, `promoted.step` 1, reason `chain tip`.

The suite was re-run after the change: **2098 passed / 20 skipped**. The AC matrix
remains closed for this repository; the GUI matrix and P2–P6 remain open.

## 2026-12-07 — GUI upload and composer submit

Server `python3 -m uvicorn gui.backend.main:app --port 8765`, Chromium via
Playwright. The full record is `docs/qa/2026-12-07/GUI_QA.md`.

* **Upload:** `Sources → Add → Files → Add 1 reference` posted
  `POST /api/v3/sources/files`; the row is `coding-source.md · file ·
  READY`. Evidence: `docs/qa/2026-12-07/gui-upload.png`.
* **Composer submit:** `Work → Swarm · Solo → Submit task` posted
  `POST /api/v3/run` (200) and created
  `0a6f7b78-08f9-4a57-ad97-177e04ba1c67`. The run is `FAILED` with outcome
  `placeholder` because the console said `Engine offline — no model is called`.
  The submit path is verified; the offline provider state is open #2. Evidence:
  `docs/qa/2026-12-07/gui-run.png`.

## 2026-12-07 — P2/P3 delivered: the shim and the Connections panel

`gui/backend/main.py` now serves `GET /api/v3/models` and `POST
/api/v3/chat/completions` over the same provider seam the runner uses, with
`Depends(require_api_key)` on the completion call. The response is the OpenAI
`chat.completion` envelope; usage is normalised to `prompt_tokens`,
`completion_tokens` and `total_tokens`. This is a direct model call, not an AC
run: it writes no chain and does not claim a gate ran.

`GET /api/v3/connections` feeds the **Connections** panel at the top of
Settings → Providers. The shell's closed frontend inventory forbids a 34th file
and the surface cap forbids an eighth Settings sub-view, so the panel lives on
the existing Providers route rather than as a standalone page. It shows the shim
base URL, one model dropdown, the command `agents.yaml` declares for each
harness, and the three config paths. The tree has **0 provider records**, so the
dropdown says `No model is configured`; it does not invent one. The harness rows
still show their routed model and command.

Evidence: `docs/qa/2026-12-07/CONNECTIONS_QA.md` and `connections-panel.png`.
Tests: `tests/test_connections_shim.py` (8 cases: model rows, envelope, usage
normalisation, 401 without a key, unknown model, the page read, and the panel
wiring). Suite: **2105 passed / 20 skipped**.

P4–P6 remain (P4 blocked on the external recipe data, P5 deferred, P6 a
measurement design).

## Manual QA pass across the five repositories (2026-12-08)

**Goal.** Drive the five live consoles from `production/`, fix what the drive
found, and leave every register, guide and package in step.

### Closed

| gap | what was wrong | fix | evidence |
|---|---|---|---|
| the local API key was written inside the application tree | `lifespan` defaulted to `Path(os.environ.get("ADVERGE_STATE_DIR", "ledger"))`; a user run wrote `ledger/api_key` in the checkout (and `/opt/.../ledger/api_key` on an installed package — root-owned, but still a credential in the working directory) | the default is now `secrets_store.state_dir()` (outside every checkout); the packaged unit sets `ADVERGE_STATE_DIR=/var/lib/peerforge-adverge-coding` and adds it to `ReadWritePaths` | `gui/backend/main.py`; `deploy/peerforge.service`; the deb gate still finds no key material (`dpkg-deb -c` grep) |
| the run's final output had no reader | the run page named `final/stage_output.md` and the checks, but nothing opened the file; the deliverable read kept only 4 000 characters for placeholder detection and the manifest's document row carried no text | the deliverable and the manifest document row carry the text (cap 256 KiB, `truncated`), and Work offers **View final output** in the dock, the status row and the delivered section; a dialog with Download .md, Copy and Close, auto-opened once per terminal task with a real output | `tests/test_final_output_viewer.py` (4), `tests/test_part371_deliverable.py` (28); live: solo `add` run, auto-open at 4 s, 538 B text, Download/Copy/Esc |
| a finished run kept reading RUNNING / "no output file" | `RUN_STATE_EVENTS` named `run_completed` but the engine emits `run_finished`; the last re-read was the FINAL_OUTPUT `graph_transition`, sent before the task row was written. Measured on a solo run: the API said `completed` and the deliverable `ok, final/stage_output.md 538 B`, while the run page read RUNNING 4/5 and NO OUTPUT FILE | `run_finished` (and the terminal family) is in the list; the surface paints the terminal word, reloads artefacts, and re-reads at 600 ms and 2.4 s | live: `/api/v3/status/<id>` → completed, `/api/v3/run/<id>/artefacts` → `state: ok, path: final/stage_output.md`; `tests/test_part377_run_state_refresh.py` (3) pins the list and both retries |
| Guide was a dead end | `/docs/user-guide/` is a static page with no console chrome | print-hidden "← Back to the console" link; the editions were regenerated | `docs/user-guide/index.html`; `user_guide_contract.py`, `user_guide_man.py`, `user_guide_pdf.py` |

### Measured live

* Service `python3 -m adverge.cli serve` on `:8765`; Overview, Work, Sources,
  Review, Runs, Quality, Cost, Settings all rendered with no low-contrast text
  and only canonical type sizes (9/10/11/13/18).
* A solo run (`Write a Python function add(a, b)…`) completed in **3 s**,
  cost **$0.0001**, 759 tokens; `final/stage_output.md` 538 B; the draft had
  the function and three tests. The GTK/WebKit native window rendered the same
  console and the completed run in the Runs list.
* The AC matrix stands (§ *AC matrix measured 2026-12-06*): solo 5.4 s →
  convergence 27 s, and convergence changed the outcome from a rejected final
  gate to `FINAL_OUTPUT completed`.

### Found and left open

No product gap remains in this slice. Two host notes, recorded so a later
reader does not mistake them for defects:

* a *user* `adverge serve` with `ADVERGE_STATE_DIR` unset keeps its key under
  `~/.config/peerforge/state/peerforge-adverge-coding` (outside every tree,
  0600) — the documented default;
* the native shell needs GTK/WebKit (`gi`); the harness venv does not ship it,
  while the packaged launcher uses `/usr/bin/python3`, which does on this host.

### How to verify

    cd development/code
    python3 -m pytest -q tests/test_part377_run_state_refresh.py
    python3 -m pytest -q                              # 2180 passed / 20 skipped
    python3 scripts/user_guide_contract.py --check
    python3 scripts/user_guide_man.py --check
    python3 scripts/user_guide_pdf.py --check
    python3 scripts/control_plane_manifest.py --check

## Final-output canvas and route plan (2026-12-08)

| state | item | gate |
|---|---|---|
| **closed** | the final-output reader shows rich content (text/Markdown/heading/list/table/code/figure/image/video/animation), media inside the answer, a coupled media viewer, per-item save, whole-document save (`.md`/`.html`/`.json`) and Print / PDF. Source: `gui/shared/pf-final-canvas.js` + `.css` (outside the closed frontend inventory, served at `/gui/shared/`, self-registers its stylesheet) | `tests/test_final_output_canvas.py` |
| **closed** | the pipeline strip (complete / running-with-blink / inactive / failed / stopped), the terminal event log (LIVE/IDLE, stage filter, metrics) and the findings/activity/gaps three-pane section are in the reader. Source: `gui/frontend/surfaces/surface-work.js` `finalCanvasModel()` | same test |
| **closed** | a deterministic route plan names the domain, intent, applicable sources and work-pattern stages; an out-of-domain prompt gets **no** declared source and a sentence naming the mismatch. Source: `adverge/phases/route_plan.py` | `tests/test_route_plan.py` |
| **closed** | the shared canvas cannot drift from the plain reader: every shell that can open a result loads `pf-final-canvas.js`, and the reader calls `PFFinalCanvas.open` first; the plain dialog is reachable only when that module failed to load | `tests/test_final_output_canvas.py::test_every_shell_loads_the_canvas`; `::test_the_final_output_reader_uses_the_canvas` |
| **closed** | every mode now carries a route record: `query_understanding` calls `route_plan.plan` in `run_pipeline` and writes it beside the task. Only the *refusal* preflight (`task_kind.preflight`) remains sequential | `tests/test_query_understanding.py`; `grep -n "query_understanding" adverge/orchestrator.py` |
| **boundary** | native Print/PDF is not automatable in this harness: the canvas calls `global.print()` and WebKitGTK 4.1 exposes `WebView.do_print_` as the dialog handler, so the code path is the browser's; the GTK modal needs one human click. The browser path is driven | `gui/shared/pf-final-canvas.js` print action; WebKit2 4.1 introspection |
| **closed** | the coding specification now carries PART 427 for the canvas and the task route (INV-5809..5812, CHK-1133..1136); the archive is byte-identical and the gate/baselines moved | `python3 -m pytest -q tests/test_part379_spec.py tests/test_spec_gate.py`; `grep -n "PART 427" design/specs/peerforge-adverge-v9.10-spec.md` |

### How to verify

    cd development/code
    python3 -m pytest -q tests/test_route_plan.py tests/test_final_output_canvas.py
    python3 -m pytest -q                       # 2173 passed / 20 skipped
    python3 scripts/user_guide_contract.py --check
    python3 scripts/user_guide_man.py --check
    python3 scripts/user_guide_pdf.py --check

## Removed hosted models and first-party medicine (2026-12-08)

| state | item | gate |
|---|---|---|
| **closed** | `google/gemma-4-31b-it:free` (and `pplx-decider-v1.3:free`) are removed from the shared policy, the free pool, the client and every default; the five policy copies are byte-identical at SHA `4687715c…`, the shared manifest is rebuilt and validates clean | `tests/test_no_removed_models.py`, `tests/test_part385_spec.py`, `scripts/shared_artefact.py check` |
| **closed** | `augment.route` withholds the medical family unless the task context carries medical evidence or names it; a bare or physics context selects only `openalex`/`deepseek_search` | `tests/test_research_capability.py::test_the_medical_family_needs_evidence_or_an_explicit_selection` |
| **closed** | the specification records both changes in PART 428 (INV-5813..5815, CHK-1137..1139); archive byte-identical, gate and baselines moved | `tests/test_part379_spec.py`, `tests/test_spec_gate.py` |
| **closed** | the manifests validate clean after the 2026-12-12 pass; the rebuild command stays the only writer of a shared artefact | `python3 scripts/shared_artefact.py check --manifest config/shared_manifest.json` → `shared artefact: clean` |

## Query understanding in every product (2026-12-08)

| state | item | gate |
|---|---|---|
| **closed** | every run reads the prompt locally before a mode dispatches: `adverge/phases/query_understanding.py` + `decision_models.py` (deterministic keyword floor, `decider-2B`, `minicpm`, `d1-2B` binary subject probe, local only) | `tests/test_query_understanding.py` (5) |
| **closed** | the run records `query_understanding.json` and the result carries `query_understanding` (subject, intent, brief, sources, stages, decision, probe) | `run_pipeline`; `tests/test_query_understanding.py` |
| **closed** | the subject vocabulary and keyword floor are declared in `adverge/config.json` → `query_understanding.domains` / `subject_keywords`; a positive keyword subject is not overruled by a model | same file |
| **boundary** | the subject vocabulary is product-scoped by design (this product's `general` is the conservative floor for a math prompt); extending it is a product decision, not a defect | live sample: "Prove that the sum of two odd integers is even" → subject `general`, intent `explanation` |
| **closed** | the ranked chain answers without monkeypatches on this host: `decider-2B` returned a valid read in ~0.9 s; an off-vocabulary domain no longer discards it (kept under `general`, recorded as `domain_unknown`) | live `understand()` → `method=decision_model`, `model=decider-2B`; `tests/test_query_understanding.py::test_an_off_vocabulary_domain_keeps_the_usable_read` |

## Efficiency gate (2026-12-09)

**Closed.** `adverge/efficiency_receipt.py` + `scripts/efficiency_receipt.py` +
`tests/test_efficiency_receipt.py` join the existing call ledger, final output
and quality verdict into `efficiency.json`; `--baseline` compares two receipts
behind a quality gate. 8 tests; no runtime import, route or UI change. Contract:
`docs/EFFICIENCY_GATE.md`; decision record:
`design/specs/efficiency_gate_adoption_v1.md`.

**Boundaries (not claims).** No human attention minutes; `first_read_chars` is a
character count. No provider prefix-cache hit/miss data, no capability-reuse
counter (leverage is `not_measured`), and no statistical non-inferiority claim;
the paired comparison is descriptive.

**Verify.** `cd development/code && python3 -m pytest -q tests/test_efficiency_receipt.py`
and `python3 scripts/efficiency_receipt.py tasks/<id> [--baseline tasks/<other>]`.

## Program artifact readiness (2026-12-09)

**Closed.** `adverge/program_artifact.py` + `scripts/program_artifact.py` +
`tests/test_program_artifact.py` validate a readable program/simulation
artifact without executing it: source hash/entrypoint, equation-to-line ranges,
unit-labelled parameters, assumptions, held-out split, persistence baseline,
validation/test metrics, lineage, and declared execution evidence. 10 tests;
no runtime import, route or UI change. Contract: `docs/PROGRAM_ARTIFACT.md`;
decision record: `design/specs/program_artifact_adoption_v1.md`.

**Rejected.** AutoSim's program-search loop, candidate execution, sandbox, KB
and viewer: no physical datasets, no trusted evaluator with hidden targets, no
kernel sandbox, and no product surface that asks for a simulator. They were not
copied; the gate only checks an artifact's evidence, not its execution.

**Verify.** `cd development/code && python3 -m pytest -q tests/test_program_artifact.py`
and `python3 scripts/program_artifact.py validate artifacts/<id> --require-ready`.

## Installed-package QA (2026-12-09)

Installed **9.10.68** exposed two defects in the packaged app: the native client
and service could not open `tasks.db` because task state was hard-coded under
the root-owned `/opt` tree; the service's read-only preflight also reported 18
declared trust files as “unmeasured” because `verify_control_plane` omitted the
`blocked` list. Source fixed in `fcfd2bc`; the focused tests pass and the full
suite is **2240 passed / 20 skipped**.

`releases/v9.10.69/peerforge-adverge-coding_9.10.69_all.deb` (sha256
`81a24126413f10b33b1a6cb440d0aaf6cdb33b2687fbed779f9ddb713c8b45a9`) is built
and **not installed**. The fixed source native client opened at port 8767 and
served HTTP 200; the installed 9.10.68 package remains broken until the 9.10.69
`.deb` is installed. Reinstall requires root.

## AutoSim warm broker (2026-12-09)

**Closed (source).** `adverge/autosim_service.py` + `scripts/autosim_service.py` +
`tests/test_autosim_service.py`: token-gated loopback broker, explicit Pi model,
no auto-run, headless viewer lifecycle. 5 tests; contract:
`docs/AUTOSIM_SERVICE.md`.

**Boundary.** The `scripts/autosim_task.py` handoff writes a normal task/final-output report with a clickable viewer link. Packaging and a GUI trigger remain; the viewer starts on request because AutoSim refuses an empty run directory.

## AutoSim integration (2026-12-09, coding) — CLOSED in source

**Decision.** One system broker on the host, owned by the research package
(`/opt/peerforge-autosim`, `/var/lib/peerforge-autosim`, `:8795`, user
`peerforge`). Coding ships the console seam only; a second unit was removed
because it would compete for the port and duplicate the runtime. Record:
`docs/plans/2026-12-09-autosim-integration.md`.

| item | evidence |
|---|---|
| client | `adverge/autosim_client.py` — available vs ready, token resolution (system path first), app name → `<repo>/autosim` with root re-check, no token in a payload. `tests/test_autosim_client.py` |
| routes | `gui/backend/main.py` — `GET /api/v3/autosim/status`, `POST /api/v3/autosim/discover`, `POST /api/v3/autosim/viewer`, `POST /api/v3/autosim/handoff` (mutations behind `require_api_key`); reads never start a search. `tests/test_autosim_routes.py` |
| card | Settings → Connections → Program discovery (`surface-settings.js`); the form is hidden until the broker is ready, the viewer opens in a separate window, a completed run writes to Runs, which reads `final/stage_output.md` |
| broker code | `adverge/autosim_service.py` + `tests/test_autosim_service.py` carry the same contract (per-run KB directories, persisted bounded run list, viewer stopped on completion) for a user-run broker |
| handoff | `adverge/autosim_task.py` writes `result.json` + `final/stage_output.md` (+ `report.json` sidecar); `POST /api/v3/autosim/handoff` writes it under `TASKS_DIR` and refuses a run that is not complete |
| unit | `deploy/peerforge.service` exports `PEERFORGE_AUTOSIM_APPS=/var/lib/peerforge/autosim/apps`; `packaging/systemd/peerforge-autosim.service` removed |

**Installed and verified (2026-12-10).** `peerforge-adverge-coding 9.10.70`
(sha256 `0b6e306b…`, built from `b825cbf`) is installed and the service is
active on `:8765`. Measured:

* `GET http://127.0.0.1:8765/api/v3/autosim/status` → `available: true`,
  `ready: true`, `token_source: "system broker"`, app `damped-wave` at
  `/var/lib/peerforge/autosim/apps/damped-wave/autosim`;
* the Settings → Connections card renders the broker line, the form and the run
  list — screenshot `docs/qa/2026-12-10-autosim/coding-settings-connections.png`;
* **Write to Library** wrote `autosim-run-5d12a045` under this console's
  `TASKS_DIR`, and `GET /api/v3/result/autosim-run-5d12a045` returns the report
  (`# Program discovery … [Open the full AutoSim viewer](http://127.0.0.1:8780/)`).

**Housekeeping (2026-12-10).** `docs/ARCHITECTURE.md` now describes the shared
broker and this console's seam (client, FastAPI routes, Settings → Connections
card, task handoff) and references `docs/diagrams/autosim-discovery.mmd` — a
Mermaid `sequenceDiagram` with the trust boundary marked. The staged live QA was
run on the final tree: a fake runtime + user broker drove status → discover →
viewer → handoff → `/api/v3/result/<id>`, 14/14 checks.

**Not a gap.** The broker/runtime is the research package's; if it is absent the
card says `available: false` with the token path and `docs/AUTOSIM_SERVICE.md`,
never a dead button.

**Stage command corrected (2026-12-10).** `AGENTS.md` told a session to
`cp -a development/code production/code`; that copies `tasks/` (the operator's
2.6 GB run history) and timed out mid-copy. The staging command is now
build-shaped (rsync excluding `tasks`, `workspace`, `references`, caches), and a
true staged dry run was done: 14/14 checks against a fake runtime. A future
`scripts/stage_production.py` must make the same exclusions.

**Verify.**

    cd development/code
    python3 -m pytest -q tests/test_autosim_service.py tests/test_autosim_task.py \
        tests/test_autosim_client.py tests/test_autosim_routes.py
    curl -s http://127.0.0.1:8795/health
    curl -s -H 'Authorization: Bearer <key>' http://127.0.0.1:8765/api/v3/autosim/status

## Rich final-output content (2026-12-12)

**Closed — formatting, diagram and chart patterns render in the canvas.**
The answer file's Markdown can now carry `mermaid` flowcharts, `chart` JSON
(seven types rendered as inline SVG; any other type as a named table), `stats`
cards and `timeline` rails, plus `> [!warning]` callouts. One parser feeds the
canvas and the document engine; the Markdown, HTML and PDF exports carry the same
content. Catalogue: `design/specs/final_output_content_patterns_v1.md`;
gate: `tests/test_rich_output_blocks.py`.

**Boundaries, not defects.**
- Mermaid is client-side; a printed edition carries the source with a caption.
- The other ~50 chart types in the specification's gallery fall back to a data
  table with a caption naming the type.
- The console CSP now reads `style-src 'self' 'unsafe-inline'` (Mermaid's SVG
  carries an inline style). `script-src` stays `'self'`; no inline script was
  added. Same policy as job-search and supervisor-prep.
- This product has no in-repo final-answer prompt; the recorded answer file is
  the source. A fence it does not carry renders nothing new.

**Verify.**

    cd development/code
    python3 -m pytest -q tests/test_rich_output_blocks.py tests/test_doc_style.py tests/test_doc_style_static.py tests/test_final_output_canvas.py
    python3 -m pytest -q            # full suite

## Package state (2026-12-12, end of session)

**All five packages are installed from the rebuilt artifacts.** After a purge,
they were reinstalled for live QA: research 9.10.89, coding 9.10.73, job-search
0.2.65, supervisor 0.1.62, study 1.5.71 (`dpkg -i`, rc=0). Research and coding
were driven in the installed console; see each handoff for what rendered.

## UI copy: anti-verbosity pass (2026-12-12)

Trimmed helper notes on the eight surface files and the settings panel: each `Note` is
one sentence naming the next action, not a list of every consequence.

- `gui/frontend/surfaces/surface-*.js`, `shell/pf-shell.js`, `components/pf-providers.js`
- Four tests that pinned the old strings updated to the new contract
  (`test_connections_shim.py`, `test_part379_ui.py`, `test_final_output_canvas.py`,
  `settings_sanitize_dom_harness.mjs`).

Verify: `cd development/code && python3 -m pytest -q` → **2384 passed, 21 skipped**.

### Rebuild after the UI-copy pass (2026-12-12, later)

`releases/v9.10.73/peerforge-adverge-coding_9.10.73_all.deb` rebuilt from commit
`7cadcf9` (`sha256 c0d8cf37…`) and installed (rc=0). Installed
`surface-overview.js` carries "Several agents, best verified result."; the old bullet list
is absent. `peerforge-adverge-coding.service` active.

### UI copy + guide annotations (2026-12-12)

Eight help-drawer paragraphs and the Settings boundary string cut to one or two clauses; all
8 guide figures / 24 labels rewritten and moved to the margins (pins + red arrows, body 9 px).
Suite: **2384 passed, 21 skipped**. Artifact rebuilt at the same version.
Rebuilt at 9.10.73 from `aaaa2bc2`: `releases/v9.10.73/peerforge-adverge-coding_9.10.73_all.deb`,
`sha256 00b21b6b…`. Not reinstalled.

## Lifecycle cycle — purge, rebuild, install, live QA (2026-12-12)

`dpkg --purge` of all five packages → rc=0. Rebuilt from the committed trees, then
`dpkg -i` of the five work artifacts → rc=0. Installed: `peerforge-adverge-coding 9.10.73`;
`releases/work` sha256 prefix `b516ae529180`.

Live QA on the installed payload: Overview lede `What can run, is running, needs you.`; help-drawer paragraphs cut.
`peerforge-adverge-coding.service` active; `http://127.0.0.1:8765/#/overview/home` → 200.

No open item; nothing regressed in the installed surface.
### Final artifact (9.10.75)

Published `releases/v9.10.75/` with its `.sha256` and `RELEASE.json`; installed and live-checked. The harness surfaces serve `ante` as the seventh roster entry.


### Closed (2026-12-13): providers reported 0 on a fresh state

`provider_store.policy_records()` derives rows from the packaged `config/local_model_policy.json`; `effective_records()` merges them under saved records (saved wins by id; a cloud row needs its key variable). Read paths use the effective rows, write paths keep `records()`. Evidence: `ADVERGE_STATE_DIR=/tmp/empty python3 -c "from adverge.routing import provider_store as p; print(len(p.records()), len(p.effective_records()))"` -> `0 6`; the console names each row `source: policy`.

### Closed (2026-12-13): documentation that must not ship had no gate

`scripts/check_docs.py` runs on the staged payload beside `check_secrets.py` and
refuses a build that carries an internal document (`OPEN_GAPS.md`, `HANDOFF.md`,
`ARCHITECTURE.md`, `AGENTS.md`, `GEMINI.md`), a shipped document naming the build
machine (absolute developer home/media path, build user or host), or a shipped
documentation page that reaches off the machine (remote `src`, remote stylesheet
import, embedded foreign document). Verify: `python3 scripts/check_docs.py
--staged <payload>` -> `clean`. Covered by `tests/test_doc_packaging.py`.

### Closed (2026-12-13): the build scrub derives the host roots

`build_deb.sh` (supervisor: `packaging/build_deb.py`) derives its scrub roots from
the machine instead of naming a maintainer: `$HOME` / `Path.home()`, the workspace
holding the sibling checkouts (`dirname` of the script's own repo root), and - when
the workspace lives on a removable mount - that mount root (`/media/<user>` or
`/mnt/<user>`). Verify: `grep -c "/home/user" <build script>` -> `0`; covered by
`tests/test_doc_packaging.py::test_the_build_derives_host_paths_instead_of_hardcoding_them`.

### Live QA (2026-12-13, installed) - coding

Web `:8765` 200: `Overview · home`, `HEALTH healthy`, `AGENTS 7/7`, `RUN idle`,
inspector live. `Settings -> Providers` lists **4 provider records** with real
models (`local · llamacpp`, `minicpm5-2b:q4 · ollama`, `lfm2.5-thinking:1.2b ·
ollama`, `inkling-2-mini-sq-10 · strata`), so a fresh install is not an empty
matrix.

### Closed (2026-12-13): released package was built from a dirty tree

9.10.81 was built before its commit and stamped `dirty: true`. Rebuilt from the
committed tree as **9.10.82**:
`{"version": "9.10.82", "commit": "b820a92", "dirty": false}`. Rule recorded:
build after the commit the package should name. Verify:
`cat /opt/peerforge-adverge-coding/BUILD_INFO.json`.

## Closeout (2026-12-13) — nothing open

No code, packaging, documentation, UI or evidence defect is open in this
repository. The six items carried across the family — sequential not measured
end to end, the final-answer policy, job-search's parsed-résumé file, job-search's
optional extras, the binary index naming the wrapper, and key rotation — are each
closed with evidence or stated as an accepted boundary or operator act in
`peerforge-adverge-research/development/code/docs/OPEN_GAPS.md` → *Closeout
(2026-12-13)*. Two of them are the operator's, not engineering's: rotating keys
that already left the machine, and choosing to spend on a measured sequential run.

### Closed (2026-12-14): published to GitHub

`https://github.com/damilarelana/peerforge-adverge-coding` — private, default
branch `main`.

| check | evidence |
|---|---|
| history | 430 dated commits preserved from `~/Desktop/backup/software-apps`, private material removed, plus one commit carrying this tree |
| leaking blobs | 0 — `git cat-file --batch-all-objects` scan for identity and host paths |
| forbidden paths | 0 — no `misc/`, `*.pdf`, `*.deb`, `node_modules`, `target/`, corpora |
| remote tip at publication | matched the local tip then; later engine work is a separate commit on the published tree (see below) |

External CI is intentionally not enabled: the checkout and published tree carry
no `.github/workflows/`; the workflow definitions are parked under `ci/workflows/`
for reference only.

Closed (2026-12-14): GitHub account settings verified — all five repository
main commits resolve to the repository owner's GitHub account via the API
(verified email linked), and the public contribution graph includes the five private repos
(GraphQL: 3,188 private-repo contributions; public calendar total 3,193;
2026-12-14 level 2), so "include private contributions" is already enabled.

## Local inference engines (2026-12-14) — CLOSED

Magnitude and Strata now match the local-llm briefs (`~/.local/share/local-llm/`):
Magnitude `http://127.0.0.1:10100/inference/v1` (Qwen4 35B-A3B IQ2_S, 262,144
context), Strata `http://127.0.0.1:8080/v1` (`qwen4-35b-a3b-compact`, 32,768);
llama.cpp moved to 8081 and `scripts/gpu_lease.py` treats 8080 and 10100 as
`heavy`. `scripts/local_engine.py` runs the arbiter's `use`/`ensure` before a
session's first request (30 min cache, exit 2 lock retry) and applies the briefs'
failure actions; `adverge/inference/chat.py` calls it for engine endpoints.
Verify: `python3 -m pytest -q tests/test_local_engine.py tests/test_chat_local_engine.py`
and `curl -s http://127.0.0.1:10100/inference/v1/models`. Suite: 2,437 passed, 22 skipped.

Release assets (2026-12-14) — CLOSED: `peerforge-adverge-coding_9.10.87_all.deb`
+ `.sha256` uploaded at
`https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.87`.
Published `main` carries the engine change at separate commit `3c5995c` (local
history stays separate from the rewritten published history); register-only
clarifications ride as follow-up commits.
External CI remains intentionally disabled: the checkout and published tree have
no `.github/workflows/`; definitions stay parked under `ci/workflows/` as reference.

## Local CI relocation, release tooling and arbiter boot context (2026-12-15) — CLOSED

- Local `.github/workflows/` (2 files) moved to `ci/workflows/`; `.github` is gone
  at the checkout root, `ci` replaces it in `tests/test_root_surface.py`, and
  `tests/test_part389_spec.py` resolves `ci/workflows/rust-nightly.yml`. External
  CI remains disabled (0 workflows on GitHub).
- `scripts/release_assets.sh` is excluded from the `.deb` staging tree and docs
  say so (`PUBLISHING.md`, `setup_notes.py`). It remains source-checkout-only for
  maintainers and is the only script calling `gh`.
- Local-llm boot/arbiter context recorded in README and ARCHITECTURE: the enabled
  `local-llm.service` runs `local-llm boot` for the engine on record (default
  `magnitude`); `magnitude-qwen4.service` and `strata-qwen4.service` are installed
  disabled; `local-llm use` holds a flock on `~/.local/share/local-llm/lock`.
  `scripts/local_engine.py` docstring updated; behaviour unchanged. Version 9.10.88.
- Verified: rebuilt debs contain 0 `release_assets.sh`; `check_docs` clean; suite
  2,437 passed, 22 skipped; Release assets uploaded at
  `https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.88`.
