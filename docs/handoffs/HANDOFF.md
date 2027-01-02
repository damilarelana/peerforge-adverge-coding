## 2026-12-31 — Adversarial review and suite hardening

- **Goal:** fix the coding repo's shadowed pipeline module, bring the frontend
  back inside the closed 33-file inventory, and clear stale contract tests.
- **Tasks completed:** moved `adverge/pipeline.py` to `adverge/pipeline/stage.py`
  and exported `run` from the package; added `adverge/pipeline.py` to
  `PACKAGE_WINS`; moved `data-clean-panel.{js,css}` to `gui/shared/` with
  self-registered CSS (outside the closed frontend inventory); fixed plural
  copy and converted Data clean CSS to canonical tokens; updated desktop icon,
  lifespan-wrapper, runtime task-root and Part 362 tests; regenerated guide
  artifacts/man/PDF; recorded display-brand UI status in `brand-renaming.md`.
- **Verification:** targeted failure set **87 passed**; full suite **2854
  passed, 22 skipped** (`pytest -q`).
- **Package closeout (2026-12-31):** rebuilt `9.10.95`, reinstalled from this
  commit, refreshed release assets, published the code-rooted snapshot/tag, and
  verified `misc/verify_release_sync.py` `ALL_OK=True`.
- **How to resume:** read `OPEN_GAPS.md` top entry; run `pytest -q` from
  `development/code`; regenerate guide artifacts with
  `python3 scripts/user_guide_contract.py`, `user_guide_man.py`,
  `user_guide_pdf.py`.

## 2026-12-30 — Deep computer-use QA pass

- **Goal:** deepen the QA surface across every coding tab, provider view, source
  type tab and help drawer.
- **Tasks completed:** Playwright deep pass over 41 hash routes; provider
  Providers/Routing/Checks tabs and `Run preflight`; source Files/Images/Links/
  Text tabs; Data clean folder buttons; Help topics and overflow checks.
- **Evidence:** `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_2026-12-30.md`; 41/41 routes
  clean; 0 console/page/HTTP errors; no defects.
- **In progress:** none.
- **Pending:** none; destructive submissions, approvals and data clean remain
  boundary items.
- **How to resume:** read the 2026-12-30 ledger; rerun `npx playwright` probes
  against `http://127.0.0.1:8765` before changing settings providers.

## 2026-12-29 — Exhaustive manual QA / computer-use protocol (ADOPTED; pass executed 2026-12-29)

- **Goal:** stop UI/UX, TUI, web, native and CLI defects escaping to live usage
  by making interactive control-by-control QA a release gate.
- **Tasks completed:** added the mandatory contract to `AGENTS.md` §d and the
  repo-specific scope/requirements to `OPEN_GAPS.md`; requires a control-coverage
  ledger at `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_<YYYY-MM-DD>.md` covering every
  button, link, dropdown, tooltip, pane/drag border, modal/pop-up, toggle, page,
  view, pointer/keyboard event, resize, loading/empty/error state, TUI/CLI/native/
  web surface. Route crawls, screenshots and `--once` snapshots do not count.
- **Status:** pass executed 2026-12-29; ledger at
  `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_2026-12-29.md` — PASS with boundary register
  (41/41 hash routes, provider views, responsive widths, native launch/resize,
  CLI/TUI snapshots; 0 defects reproduced).
- **Pending:** no code fix required; retain boundary register for destructive live
  actions and viewer-internal controls.
- **How to resume:** read `AGENTS.md` §d and the top of `OPEN_GAPS.md`; enumerate
  controls from DOM/accessibility tree + TUI source + CLI help + desktop entries;
  execute and record evidence; update `OPEN_GAPS.md`.

## 2026-12-29 — Icon family rollout + package closeout

- **Goal:** install the final Ṣètò mark across current-name packaging, docs and architecture paths without implementing the paused rename, then refresh the release.
- **Tasks completed:** added `design/branding/icons/seto.svg`, `packaging/debian/peerforge-adverge-coding.svg`, README icon (`docs/user-guide/images/readme-icon.svg`) and `ARCHITECTURE.md` note; marked the rename plan READY PENDING OWNER APPROVAL.
- **Evidence:** targeted tests passed; package `9.10.95` rebuilt from this docs commit, reinstalled (`BUILD_INFO.json` `dirty:false` and commit matches HEAD), release snapshot/tag/assets refreshed, workspace `misc/verify_release_sync.py` `ALL_OK=True`. System desktop entries use the absolute hicolor icon path so stale user-local icon copies cannot shadow the packaged icon. Current `peerforge-adverge-coding`/desktop names unchanged.
- **In progress:** none.
- **Pending:** none; implementation of the paused rename awaits owner approval.
- **How to resume:** read `docs/OPEN_GAPS.md`; verify installed `/opt/peerforge-adverge-coding/BUILD_INFO.json`, then run `python3 ../../../misc/verify_release_sync.py`.
- **Follow-up (2026-12-29):** `gui/native/peerforge_native.py` now defaults `WEBKIT_DISABLE_DMABUF_RENDERER=1` to avoid GTK/WebKit `EGL_NOT_INITIALIZED` abort; installed package launched `PeerForge Adverge Coding` window verified via `wmctrl`; publish pending final install commit.

## 2026-12-29 — Data clean action error body fix

- **Goal:** make Data clean action validation errors readable in the browser surface.
- **Tasks completed:** changed coding Data clean action endpoints to return `JSONResponse` with the manager error body; rebuilt/reinstalled/re-published the package.
- **Evidence:** 22 targeted tests passed; browser preview invalid and valid prune inputs behave correctly on the installed service.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** open `#/settings/data-clean` → Actions → Preview with empty directories and check the inline error text.

## 2026-12-28 — Data clean consolidation actions

- **Goal:** consolidate legacy cleanup scripts into the single Data clean surface.
- **Tasks completed:** added action registry, `data-clean/actions` routes, prune-unneeded/retention actions and ledger category; shared panel Actions tab with typed confirmation.
- **Evidence:** targeted Python/UI tests and preview smoke tests passed.
- **How to resume:** open Data clean → Actions; run `python3 -m pytest -q tests/test_data_clean.py`.

## 2026-12-28 — Data clean Settings section

- **Goal:** add a dedicated Settings surface that deletes old run data, exports, caches and generated artifacts with confirmation and a 30-day recoverable trash window.
- **Tasks completed:** added shared `adverge/data_clean.py`; exposed `/api/v3/data-clean` routes in `gui/backend/main.py`; added the Data clean section and shared panel (`gui/frontend/data-clean-panel.js`, `data-clean-panel.css`, `surface-settings.js`); added boot-time expiry; added `tests/test_data_clean.py`.
- **Evidence:** coding targeted suite **39 passed**; user-guide artifacts regenerated.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** open `#/settings/data-clean`; run the coding targeted suite above.
## 2026-12-28 — Systemd inline-comment env loading repair

- **Goal:** stop systemd `EnvironmentFile` trailing `# comment` text from silently turning boolean flags like `USE_VLLM` off in Python entry points.
- **Tasks completed:** repaired polluted existing env values in `secrets_store.load_env_file` when the parsed product env file carries the clean assignment; added a regression test in `tests/test_secret_hygiene.py`.
- **Evidence:** `python3 -m pytest -q tests/test_secret_hygiene.py` **10 passed, 1 skipped**.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** run the secret hygiene test above; this shared fix is present in all five repos.

## 2026-12-28 — Shell resize boundaries and state-root task paths

- **Goal:** make the coding shell panes adjustable and align task writes with the GUI state root.
- **Tasks completed:** added persisted rail/inspector resizers with double-click reset and narrow-screen hide; wrapped rail labels; routed mode/phases/subsystems task dirs through `tasks_dir()`; updated UI test and regenerated the control-plane manifest.
- **Evidence:** UI suite **62 passed**; JS syntax checked; manifest written.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** drag the shell boundaries in the coding GUI; run the UI suite and manifest check after commit.

## 2026-12-28 — Evidence-bound gate receipts, anti-vacuity harness and claim provenance ledger

- **Goal:** harden the existing adversarial/verification gates with evidence-bound receipts and anti-vacuity tests, and add provenance-closed claim records plus receipt-bound retractions without replacing existing modes.
- **Tasks completed:** added shared `adverge/adversarial/evidence.py` and wired `evidence_receipts`/`evidence_bound` into `apply_workflow_gate`; Strategy Lead re-validates receipt logs and holds on tampering; added `tests/test_gate_anti_vacuity.py`; added shared `adverge/pipeline/provenance_ledger.py`, attached `claim_ledger` to strategy acceptance and repair lineages, and recorded rejected-stage retractions with structured reason codes; updated adversarial/literature docs across all five repos.
- **Evidence:** coding targeted + doc gates **132 passed, 1 skipped**; manifests PASS.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** read the latest `OPEN_GAPS.md` entry; run `python3 -m pytest -q tests/test_gate_anti_vacuity.py tests/test_provenance_ledger.py` plus the targeted gate suites.
- **Traps:** evidence receipts are additive and legacy synthetic gate receipts without `evidence_receipts` still work; never accept a retraction without a valid receipt or free-form causal narrative; repair retractions are scoped candidate kills, not proof of global impossibility.

## 2026-12-28 — Repository-memory and tracker housekeeping

- **Goal:** keep AGENTS housekeeping current after the strategy-status feature: accurate status headings and curated memory.
- **Tasks completed:** updated stale auto-provisioning/package status headings in `OPEN_GAPS.md` and `HANDOFF.md`; appended the accepted two-lead/verification decision to `adverge/memory/MEMORY_INDEX.yaml`.
- **Evidence:** memory YAML parses; targeted doc/memory/root suites and `scripts/control_plane_manifest.py --check` pass.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** read the latest `OPEN_GAPS.md` entry; run the targeted doc/memory suite and `python3 scripts/control_plane_manifest.py --check`.
- **Traps:** historical dated entries retain their pre-closeout wording; the current top entries and the workspace release gate are authoritative.

## 2026-12-28 — Strategy Lead status in CLI and TUI

- **Goal:** expose the installed two-lead backend without adding writes: CLI and TUI read-only inspection of charter, decision, mailbox, gate/evidence/final state and repair lineage.
- **Tasks completed:** added shared `adverge/pipeline/strategy_status.py`; wired `coding strategy` / `adverge strategy` and coding TUI `--strategy-task-dir`/`--strategy-task-id`, including the legacy wrapper dispatch; refreshed generated feature reference and man page; updated README, ARCHITECTURE and adversarial docs.
- **Evidence:** targeted TUI/CLI/doc tests **72 passed, 1 skipped**; control-plane manifest PASS.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** read the latest `OPEN_GAPS.md` entry; run `python3 -m pytest -q tests/test_strategy_status.py tests/test_tui.py tests/test_cli.py tests/test_doc_style.py tests/test_doc_packaging.py tests/test_user_guide_contract.py`.
- **Traps:** the panel is read-only and reports unavailable when no task artifacts exist; launcher and CLI TUI paths must both forward the strategy options; no publication approval is added by the panel.

## 2026-12-27 — Slide-grammar architecture, system and workflow diagrams

- **Goal:** replace dashboard card grids with an OpenStriker-style explanatory slide grammar while preserving every existing component and AC mode; show two leads, existing gate, stacked math-scoped verification, stage-owned repair and published/withheld outcomes.
- **Tasks completed:** rebuilt `docs/user-guide/images/readme-architecture.svg` (1600×900), `design/architecture/system-architecture.svg` (1600×900) and `docs/user-guide/images/readme-workflow.svg` (1600×820); simplified `docs/diagrams/adversarial-code-review.mmd`; updated README alt text, ARCHITECTURE notes, AGENTS visual contract and trackers. Existing components are listed in full below each slide; no AC mode or component was renamed or removed.
- **Evidence:** SVG XML parses; Chromium render checked; targeted doc/guide/diagram tests **31 passed, 1 skipped**; control-plane manifest PASS.
- **In progress:** none.
- **Pending:** none.
- **How to resume:** read the latest `OPEN_GAPS.md` entry; inspect the three SVGs and rerun `tests/test_doc_style.py tests/test_user_guide_contract.py tests/test_doc_packaging.py`.
- **Traps:** keep existing components visible; public README must not reference `design/architecture`.

## 2026-12-27 — Executable final verification, referee receipts and repair return for all gate findings

- **Goal:** stack OpenStriker's executable math verification and hostile/blind review onto the existing adversarial pipeline without a parallel route; non-math stays pass-through. Close the repair-return gap for content and verification findings.
- **Tasks completed:** added shared `adverge/pipeline/final_verification.py` (Python dual-mode replay with RLIMIT_AS/timeout/JSON-float guard, Lean build + `#print axioms` allowlist, Hostile Striker + Blind Referee receipt validation, prompt/isolated-input helpers); content evidence now runs inside `apply_workflow_gate` as well as publication approval; deterministic `content_evidence`, `formal_*` and `final_verification` findings route to the owning `revise` stage through `repair.py`; `strategy_lead` enforces the final-verification receipt; empty/stub file-backed artifacts become blocked gate receipts; diagrams/SVGs/docs/README/AGENTS/trackers updated across all five repositories.
- **Evidence:** coding targeted + doc gates **109 passed, 1 skipped**; sibling propagation performed; manifests PASS; SVG XML parses.
- **In progress:** none.
- **Pending:** commit all five, rebuild/reinstall/publish, run workspace `misc/verify_release_sync.py` to `ALL_OK=True`.
- **How to resume:** read the latest `OPEN_GAPS.md` entry; run `python3 -m pytest -q tests/test_final_verification.py tests/test_formal_strictness.py tests/test_pipeline_gate_repair.py tests/test_strategy_lead.py tests/test_literature_repair.py`.
- **Traps:** `final_verification` is math-scoped and fails closed when Hostile Striker/Blind Referee receipts are missing; Lean build requires a Lake project and requires `Audit.lean` by default; non-math work never invokes replay/referee code; deterministic security/process/path findings still escalate instead of entering repair.

## 2026-12-27 — Substantive evidence publication gate

- **Goal:** stop publishing empty, stub or no-research artifacts while allowing documented negative results and code/data outputs with concrete evidence.
- **Tasks completed:** added shared `adverge/pipeline/substantive_evidence.py` called inside `strategy_lead.apply_strategy_lead`; holds `SUBSTANTIVE_EVIDENCE_HOLD` on missing/stub/no-evidence content; records metrics and configurable thresholds; updated tests, docs/diagrams/README/AGENTS/trackers; propagated to all five repos.
- **Evidence:** coding selected suite **64 passed, 1 skipped**; manifest PASS.
- **In progress:** none.
- **Pending:** commit all five, rebuild/reinstall/publish, run workspace `misc/verify_release_sync.py` to `ALL_OK=True`.
- **How to resume:** read the new `OPEN_GAPS.md` entry; run `python3 -m pytest -q tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py`.
- **Traps:** gate is static/deterministic (not semantic research judgment); documented negative results with citations and media files pass; config/env opt-outs exist.

## 2026-12-27 — Publication outcome diagrams and no-result guard

- **Goal:** make withheld/killed/unpublished outcomes explicit in the two-lead diagrams and fail closed on PASS receipts without a verified non-empty artifact.
- **Tasks completed:** published-vs-withheld branches in Mermaid and SVGs; `_verify_artifact` rejects missing SHA-256 and empty artifacts; new regressions; docs/trackers updated.
- **Evidence:** selected suite **58 passed, 1 skipped**; all SVG XML parses.
- **In progress:** none.
- **Pending:** commit, rebuild/install/publish, workspace gate.
- **How to resume:** run `python3 -m pytest -q tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py tests/test_doc_style.py tests/test_user_guide_contract.py`.
- **Traps:** missing/empty artifact guard only, not semantic research-quality classification; keep `RELEASE_GATE_PASSED` distinct from `PUBLISHED`.

## 2026-12-27 — Strategic Co-Lead charter/mailbox lifecycle and diagram correction

- **Goal:** make the Strategic Co-Lead present throughout the run via a pre-dispatch charter and file mailbox, not only at terminal approval.
- **Tasks completed:** charter/mailbox helpers and pipeline wiring in all five repos; gate-block mailbox event; diagram/SVG/doc updates; tests.
- **Evidence:** targeted suite **91 passed, 1 skipped**; manifest PASS.
- **In progress:** none.
- **Pending:** commit, rebuild/install/publish, workspace gate.
- **How to resume:** run `python3 -m pytest -q tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_formal_strictness.py`.
- **Traps:** deterministic bookkeeping only; do not overwrite the research synthesis-specific `gate_repair.py`.

## 2026-12-27 — Formal strictness, strategy lead, and diagram restyle

- **Goal:** combine math-scoped strictness into the same gate receipt (non-math pass-through), separate promotion approval, and apply the OpenStriker-style diagram layout.
- **Tasks completed:** shared `formal_strictness.py`, `strategy_lead.py`, exact artifact-byte hash, review markdown section, tests, docs/AGENTS/README/mermaid, and restyled architecture SVGs with Strategy lead/Formal strictness cards.
- **Evidence:** targeted suite **90 passed, 1 skipped**; manifest PASS.
- **In progress:** none.
- **Pending:** commit, rebuild/install/publish, workspace gate.
- **How to resume:** run `python3 -m pytest -q tests/test_formal_strictness.py tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py`.
- **Traps:** formal strictness is static only; strategy lead requires exact artifact bytes matching the gate receipt; do not overwrite the sibling `gate_repair.py` with research's synthesis-specific file.

## 2026-12-27 — Automatic gate→owning-stage repair wired into `run_pipeline`

- **Goal:** wire the same automatic gate→owning-stage repair into coding's `run_pipeline` without whole-document rewrites or oscillation.
- **Tasks completed:** added `adverge/pipeline/gate_repair.py` + `stage_owner.py`; wired `run_pipeline` to re-enter the owning `revise` stage (`phases/model_revise.py`) with the original final artifact and structured tickets, re-gate in bounded rounds, restore the best revision and preserve fail-closed blocks; workflow artifact discovery includes `final/stage_output.md`; docs/diagrams/AGENTS/trackers updated; new `tests/test_pipeline_gate_repair.py`.
- **Evidence:** `tests/test_pipeline_gate_repair.py` → 3 passed; targeted literature/adversarial/pipeline doc/manifest checks PASS.
- **In progress:** none.
- **Pending:** rebuild/reinstall/publish and workspace release gate.
- **How to resume:** `cd development/code && python3 -m pytest -q tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py tests/test_literature_repair.py`.

## 2026-12-27 — Shared repair routing options + workflow artifact metadata

- **Goal:** propagate the pipeline gate-repair support shared by all five repos (`route_adversarial_report(default_stage=, stage_map=)` and reviewed-artifact metadata in workflow receipts) and keep this repo's run loop fail-closed.
- **Tasks completed:** updated shared `adverge/literature/repair.py`, `adverge/adversarial/workflow.py`, shared repair tests, docs/AGENTS/trackers.
- **Evidence:** targeted suites **77 passed, 1 skipped**; manifest PASS.
- **In progress:** none.
- **Pending:** rebuild/reinstall/publish this repo's deb and snapshot; run workspace `misc/verify_release_sync.py` to `ALL_OK=True`.
- **How to resume:** read the OPEN_GAPS entry above; run `python3 -m pytest -q tests/test_literature_repair.py tests/test_adversarial_review.py`; rebuild with `bash scripts/build_deb.sh`.

## 2026-12-27 — Shared stage-scoped repair + citation audit reliability

- **Goal:** make repair a stage-scoped option-1 re-entry (owning stage receives canonical upstream, its original output, structured problems/fixes; untouched stages preserved; one lineage; anti-oscillation) and fix citation/adversarial reliability bugs behind false `UNVERIFIED` references and missing lane verdicts.
- **Tasks completed:** shared `adverge/literature/repair.py`; citation audit author/Crossref/network/missing-metadata fixes (`metadata.py`, `parsers.py`); adversarial invalid-JSON retries (`providers.py`, `review.py`); tests/docs/AGENTS propagation; research benchmark rewritten to staged repair.
- **Evidence:** `tests/test_literature_citations.py tests/test_literature_repair.py tests/test_literature_datasets.py tests/test_adversarial_review.py` → **57 passed**; manifest PASS; research benchmark v21/v20 (refs 3/5→5/5 CORRECT, integrity 3/6→6/6, blocking 9→3→0, v20 3/3 lanes both passes 9→3→1).
- **In progress:** none.
- **Pending:** rebuild/reinstall/publish this repo's deb and snapshot; run workspace `misc/verify_release_sync.py` to `ALL_OK=True`.
- **How to resume:** read the new `docs/OPEN_GAPS.md` entry; run the tests above; rebuild with `bash scripts/build_deb.sh` and publish.

## 2026-12-27 — Correctness-stage reliability fixes

- **Goal:** fix the shared literature/adversarial correctness-stage defects exposed by the quality benchmark so references verify correctly and every critic lane returns valid JSON.
- **Tasks completed:** `adverge/literature/parsers.py` (venue-based resource classification, DOI-label/annotation stripping, heading cutoff, author-year/trailing-year/mid-year styles, colon volume:pages); `adverge/literature/metadata.py` (title-search fallback on DOI mismatch; mismatched DOI no longer outranks title-matching candidate); `adverge/adversarial/providers.py` (truncated lane retry 2600→16384 in chat and direct transports); regression tests; `docs/literature_provenance.md`, `docs/adversarial_code_review.md`, AGENTS.md updated.
- **Evidence:** `tests/test_literature_citations.py tests/test_literature_datasets.py tests/test_adversarial_review.py` → **39 passed**; manifest PASS. Research benchmark v8 showed lanes 3/3 in every pass and improved reference/integrity metrics (1→2→4 real refs CORRECT; blocking 8→8→6).
- **In progress:** none.
- **Pending:** rebuild/reinstall/publish the final evidence commit (system sudo password required); run workspace `python3 misc/verify_release_sync.py` to `ALL_OK=True`.
- **How to resume:** read the new `docs/OPEN_GAPS.md` entry; run the three test files above; rebuild with `bash scripts/build_deb.sh` and publish.

## 2026-12-26 — Default-enabled auto-provisioning policy

- **Goal:** make coding installs auto-provision the complete pinned workflow toolchain without user opt-in.
- **Tasks completed:** full five-tool provisioning unit; OS library Depends; docs/architecture/diagram/AGENTS updated. Tests **73 passed, 1 skipped**; manifest PASS.
- **Build evidence:** commit `e32976ac33`; built `releases/work/peerforge-adverge-coding_9.10.95_amd64.deb`, embedded `BUILD_INFO.json` `e32976a dirty:false`; checks clean.
- **In progress:** none.
- **Pending:** reinstall the built deb (system sudo password required), publish, run workspace gate.
- **How to resume:** read top `docs/OPEN_GAPS.md`; rebuild `bash scripts/build_deb.sh`.

## 2026-12-26 — Feature overview table compaction

- **Goal:** make both feature tables fit A4 width with one-line rows while keeping every feature represented.
- **Done:** rewrote both 19-row tables with concise names/descriptions/locations; max row 75 chars, table width 76 chars. Docs tests **26 passed**.
- **In progress:** none.
- **Build/install evidence:** commit `9ff7b83` built/installed clean (`dirty:false`); service active.
- **Pending:** publish final evidence commit and run workspace gate.
- **How to resume:** read `docs/OPEN_GAPS.md` top entry; rerun `python3 -m pytest -q tests/test_doc_packaging.py tests/test_docs_claims.py tests/test_root_surface.py`.

## 2026-12-26 — Pinned Playwright/Chromium auto-provision + system requirements docs

- **Goal:** give nominal-user coding installs pinned Playwright/Chromium without developer-machine access while documenting system/data requirements and manual fallback.
- **Tasks completed:** provisioner/unit/wiring/Depends + `adverge/toolchain.py`; README/installation guide/DEPENDENCIES/ARCHITECTURE/AGENTS/diagram updated; targeted tests **36 passed, 4 skipped**; SVG raster smoke passed with shared Chromium.
- **Build/install evidence:** commit `ca666e9` deb built/installed clean (`BUILD_INFO.json` `ca666e9 dirty:false`); toolchain provision unit enabled and exited 0; final evidence commit is rebuilt/reinstalled and published at closeout.
- **How to resume:** `python3 -m pytest -q tests/test_toolchain_provision.py tests/test_deb_self_contained.py tests/test_doc_packaging.py tests/test_user_guide_contract.py tests/test_advisory_svg.py`; rebuild with `bash scripts/build_deb.sh`.
## 2026-12-26 — Shared AutoSim/Rocq4All auto-provision wiring (build/install verified; publication verified)

- **Build/install evidence:** commit `3fd21c4`; installed `BUILD_INFO.json` `3fd21c4 dirty:false`.

- **Goal:** connect coding to default-enabled auto-provisioned shared services without duplicating runtimes.
- **Tasks completed:** `Recommends: peerforge-adverge`; postinst enables/starts present shared units; docs updated. Verification: packaging/docs suite **43 passed, 4 skipped**.
- **How to resume:** rebuild `bash scripts/build_deb.sh`; verify Recommends; publish and run gate.

## 2026-12-26 — Documentation, tracker and git-remote closeout (DONE; published)

- **Goal:** make sure every documentation/plan/tracker/architecture/diagram/README/AGENTS.md location and each repository remote captures the nominal-user adversarial gate, packaging/state-root fixes and provider credential fix.
- **Tasks completed:** audited and updated both READMEs, `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/DEPENDENCIES.md`, `docs/SERVICE_AUDIT.md`, `docs/adversarial_code_review.md` (state-root examples), Mermaid sources, architect/public architecture SVGs and trackers. Verification: targeted docs/diagram/guide tests, SVG XML parse, manifest PASS. Rebuilt/reinstalled from this docs commit, published code-rooted snapshot/tag/release assets, and ran workspace `misc/verify_release_sync.py` read-only (`ALL_OK=True`).
- **In progress:** none.
- **Pending:** none.
- **How to resume:** read the top `docs/OPEN_GAPS.md` entry; run `cd development/code && python3 -m pytest -q tests/test_adversarial_review.py tests/test_deploy_unit.py tests/test_state_root_is_writable.py tests/test_deb_self_contained.py tests/test_doc_packaging.py tests/test_doc_style.py tests/test_user_guide_contract.py`; run workspace `python3 misc/verify_release_sync.py`.

## 2026-12-26 — Adversarial provider credentials/routing fixed (DONE locally; publication verified)

- **Goal:** make adversarial review reliably invoke the configured provider with credentials in a nominal-user install.
- **Tasks completed:** stable product slug; mapping/saved/active-policy route priority; stored credential env-name lookup + secrets env loading; multi-route fallback; loopback JSON-mode handling and compatibility retry; regression tests and docs. Verification: targeted **80 passed, 1 skipped**; manifest PASS; installed `9.10.95` route selection picks configured `deepseek`/`deepseek-flash`; installed wrapper loopback run sent 3 authenticated requests and exited 0; service active with `/api/v3/health` HTTP 200.
- **In progress:** none.
- **Published:** final rebuild/reinstall from the docs commit completed; installed `BUILD_INFO.json` commit `448256b`, `dirty:false`; release snapshot/tag/assets published; workspace `misc/verify_release_sync.py` returned `ALL_OK=True`.
- **How to resume:** current status verified; original rebuild command was `bash scripts/build_deb.sh`, stage `releases/v9.10.95/`, reinstall, publish `scripts/release_assets.sh 9.10.95`, run workspace `misc/verify_release_sync.py`; keep manifest green.

## 2026-12-26 — Residual packaging/data-location audit closed (DONE locally; publication verified)

- **Goal:** make coding's installed `/opt` tree genuinely read-only and move all runtime state under the service state root.
- **Tasks completed:** removed `/opt` state paths from the unit/postinst; added `adverge/state_paths.py` and routed orchestrator/CLI/GUI/ledger/knowledge/memory paths to `$ADVERGE_STATE_DIR` in installed/service mode; updated `docs/SERVICE_AUDIT.md`; added marker/checkout regression tests. Verification: affected **102 passed, 4 skipped**; packaging/state **89 passed, 3 skipped**; modes/state **85 passed**; manifest PASS.
- **In progress:** none.
- **Pending:** final rebuild/reinstall from this commit, release publication, and read-only `misc/verify_release_sync.py` (`ALL_OK=True`).
- **How to resume:** rebuild `bash scripts/build_deb.sh`, stage `releases/v9.10.95/`, reinstall, publish `scripts/release_assets.sh 9.10.95`, run workspace `misc/verify_release_sync.py`.

## 2026-12-26 — Nominal-user adversarial gate + historical packaging audit (DONE locally; publication verified)

- **Goal:** make adversarial review a packaged, provider-configured nominal-user feature wired into the workflow while preserving the single-deb/self-contained and data-location contracts.
- **Tasks completed:** audited historical packaging contract; added `providers.py`, `workflow.py`, packaged `docs/adversarial_contract.md`, `coding-adversarial`/`pf-coding-adversarial`/`coding adversarial`, orchestrator wiring, README/architecture/dependency/user-guide/diagram updates, and tests. Verification: **102 passed, 1 skipped**; manifest PASS; built/installed `9.10.95` from `a56ba70540` (`BUILD_INFO` `a56ba70`, `dirty:false`); wrappers/help/deterministic run verified; service active; `/api/v3/health` HTTP **200**.
- **In progress:** none.
- **Pending:** final rebuild/reinstall from evidence commit, publication, read-only `misc/verify_release_sync.py` (`ALL_OK=True`). Residual gap: unit/postinst still grant writable `/opt/peerforge-adverge-coding` subpaths, conflicting with the read-only install-tree rule; not changed in this pass.
- **How to resume:** rebuild `bash scripts/build_deb.sh`, stage `releases/v9.10.95/` deb+sha256+`RELEASE.json`, reinstall, publish `scripts/release_assets.sh 9.10.95`, run workspace `misc/verify_release_sync.py`.

## 2026-12-26 — Documentation/diagram closeout + installed build (DONE locally; publication verified)

- **Goal:** close documentation, README and architecture diagram/diagram-type obligations for the literature-provenance and adversarial-code-review features, then verify the installed package before publishing.
- **Tasks completed:** added `docs/diagrams/adversarial-code-review.mmd` (`flowchart LR`) and linked it from `docs/ARCHITECTURE.md`; added Literature provenance and Adversarial code review panels to architect and public architecture SVGs; updated README alt text/local diagram links; cleaned public adversarial doc wording. Verification: targeted suite **59 passed, 1 skipped**; manifest PASS; SVG XML OK. Rebuilt/reinstalled `9.10.95`; installed `BUILD_INFO.json` commit `ca9f297`, `dirty:false`; service active; `/api/v3/health` HTTP **200**.
- **In progress:** none.
- **Pending:** final rebuild/reinstall from this evidence commit, snapshot/tag/release asset publication, then read-only `misc/verify_release_sync.py` (`ALL_OK=True`).
- **How to resume:** rebuild with `bash scripts/build_deb.sh`, stage `releases/v9.10.95/` deb+sha256+`RELEASE.json`, reinstall, publish with `scripts/release_assets.sh 9.10.95`, then run workspace `misc/verify_release_sync.py`.

## 2026-12-25 — Closeout (installed QA + release sync)

**Goal.** Close the deep QA session with installed package verification and
release publication.

**Tasks completed.** Installed `.deb` rebuilt/reinstalled (`BUILD_INFO.json`
matches HEAD; service active); installed Agent Plan config saves now use the
seeded writable overlay; verified installed Task Tree deep link, native
selftest, TUI/CLI and guide checks. Final snapshot/tag/release assets published
and post-push gate run read-only.

**Pending.** None. **How to resume.** Run workspace
`misc/verify_release_sync.py`; read `docs/qa/360_MANUAL_QA_2026-12-25_DEEP.md`.

## 2026-12-25 — Deep 360 manual QA round 2 (DONE locally; push/release pending)

**Goal.** Exercise every coding web/native/TUI/CLI surface from a staged copy
and close interaction defects found after AC-mode/UI additions.

**Tasks completed.**
- Wrote `docs/qa/360_MANUAL_QA_2026-12-25_DEEP.md`; updated `docs/OPEN_GAPS.md`.
- Fixed router `?mode=` preservation for `#/settings/agents`, verified
  `Plan agents` opens Task Tree with lead/helper roles; fixed TUI Ctrl-C
  traceback (clean exit 0); fixed mode-contract expected ids; corrected
  "Eight AC modes" copy, help example and README map wording.
- Verified route crawl + edge routes, responsive 375/768/1440, topology and
  Task Tree editor (team size/swap/routes), Runs Graph Swarm Activity, native
  GTK window, TUI `--once`/PTY, launcher/doctor/no-TTY.

**In progress.** Nothing. **Pending.** Rebuild/reinstall/push/release deferred
until explicit confirmation.

**How to resume.** Read `docs/qa/360_MANUAL_QA_2026-12-25_DEEP.md`; run
`cd development/code && node scripts/ui_contract_test.mjs && python3 -m pytest
-q tests/test_tui_features.py tests/test_agent_plan.py
tests/test_tasktree_roles_routing_ui.py` and `PYTHONPATH=. python3
scripts/check_mode_contract.py`.

---
## 2026-12-25 — 360-degree manual QA and working-record/spec housekeeping (DONE locally; push/release pending)

**Goal.** Verify coding's web/native/TUI/CLI surfaces and edge cases from a
staged copy, then fold completed working records into the live v9.10 spec and
hide them in `design/specs/archive/`.

**Tasks completed.**
- Wrote `docs/qa/360_MANUAL_QA_2026-12-25.md`; updated `docs/OPEN_GAPS.md`.
- Full suite **2726 passed, 22 skipped**; staged copy **2166 files**; guide
  contract/man/PDF, check_docs, breakpoints, doc-style and task-plan pane QA
  pass; browser crawl across all hash surfaces + guide zero overflow / zero
  console errors; inspector close, theme toggle, Task Tree Work view, Swarm
  Activity empty-state and provider settings observed.
- Native GTK window **PeerForge Adverge Coding** viewable 1492×999; TUI
  `--once` and PTY `/help`; launcher version/help/doctor/no-TTY pass.
- Folded the 10 implemented records into live **PART 434**
  (`INV-5844..5853`, `CHK-1163..1172`; next free 435/5854/1173), archived them
  under `design/specs/archive/`, synced the byte-identical archive, refreshed
  spec-gate baselines and cursor tests, added AGENTS lifecycle rule. Fixed
  `test_inventory` by removing two dangling path backticks from the embedded
  record copies (archive originals preserved).

**In progress.** Nothing.

**Pending.** None for this QA/housekeeping pass. Push/release/rebuild/install
remain deferred pending explicit owner confirmation.

**How to resume.**
```
cd development/code
python3 -m pytest -q
python3 scripts/spec/resync_complete.py --check
python3 scripts/user_guide_contract.py --check
python3 scripts/control_plane_manifest.py --check
```
Read `docs/qa/360_MANUAL_QA_2026-12-25.md`, the 2026-12-25 OPEN_GAPS entry,
and `design/specs/archive/README.md`. Trap: `test_inventory.py` scans backticked
`adverge/...py` paths in the spec, so do not introduce dangling path backticks
in new Parts; archive files are provenance and the live/archive spec must stay
byte-identical.

---
## 2026-12-24 — Contextual inspector, borderless state words, pulsing step dot (DONE locally; push/release pending)

- **Goal:** propagate the research-console UI change to coding: right inspector
  contextual/closable and width-reclaiming with per-browser persistence and
  cleared stale detail; state badges borderless colour-only; active process
  step marked by a pulsing dot with no "NEXT" label.
- **Done:** `gui/frontend/shell/pf-shell.js` close button (`✕`, `Close inspector`)
  + `closeInspector`/`openInspector`/storage `pf-inspector-closed`, clear on
  close, same-route refresh stays closed, route change/new selection reopens;
  `gui/frontend/shell/shell.css` borderless `.pf-badge`/`.pf-prov`, close button,
  `.pf-stage[data-state="current"]::before` and `.pf-region__dot` pulse with
  reduced-motion off; `surface-kit.js` `K.badge` `data-status` + `K.region`
  `pulse`; `surface-overview.js` next region pulse instead of `NEXT`; spec
  Part 362/349 text synced with archive; READMEs/ARCHITECTURE/UI_UX_PROVENANCE/
  ui-ux-patterns/user guide + generated reference/man/PDF/Markdown updated; new
  `tests/test_console_inspector_ui.py`; `test_part362_design.py` badge pin updated.
- **Evidence:** targeted suites `test_part362_design.py`, `test_part375_layout.py`,
  `test_qa_rc_p2.py`, `test_design_kit.py`, `test_ui_a11y.py`,
  `test_progress_dock_ui.py`, `test_part391_console_closure.py`, spec gates →
  **128 passed**; new `test_console_inspector_ui.py` **4 passed**; full suite
  **2677 passed, 22 skipped** (only `test_spec_gate.py` baseline digest failed,
  then fixed by refreshing the two baseline JSON summary/sha256/line fields →
  `test_spec_gate.py` **7 passed**); `scripts/control_plane_manifest.py --check`
  PASS (18 files).
- **Pending:** local deb build/install (no publish, no push); after explicit
  user confirmation run workspace `misc/verify_release_sync.py` to
  `ALL_OK=True`.
- **Resume:** read this entry, `gui/frontend/shell/pf-shell.js` inspector block,
  `tests/test_console_inspector_ui.py`. Persistence key `pf-inspector-closed`;
  archived spec must stay byte-identical to live.

**Parallel paths topology (complete + mesh branch/reconciliation) — DONE (2026-12-22):**
added `parallel_paths` to shared `adverge/swarm/topology.py` (every present
member duplicated with current state into branch A `complete` and branch B
`mesh`; branches do not cross-critique; original member reconciles its own
draft once from both branches' objections and revised outputs; no cross-agent
merge engine). `docs/SWARM_TOPOLOGIES.md` contrasts it with `federated`
(integrated superset) and documents config; `ARCHITECTURE.md` and the flowchart
include it. `tests/test_swarm_topology.py` → **9 passed**.

**Federated topology and abstraction hierarchy — DONE (2026-12-22):** added
`federated` (complete across sub-groups + mesh inside sub-groups) to the shared
`adverge/swarm/topology.py` (all five repos byte-identical) with deterministic
subgroup partition (`subgroups` / `subgroup_size` / `subgroup_count`, default
balanced ~ceil(sqrt(n))); `critique_pairs` / `visible_peers` / `critics_for` /
`topology_graph` support it; `docs/SWARM_TOPOLOGIES.md` documents the
orchestration → topology → interaction-protocol hierarchy and AC-mode
dependency table; new Mermaid `flowchart` diagram
`docs/diagrams/swarm-topology-protocol-orchestration.mmd` linked from
`docs/ARCHITECTURE.md`. `swarm_convergence` keeps its full pipeline, stays
selectable in the UI/UX mode selector, default topology remains `mesh`;
`federated` is opt-in per run/phase. `tests/test_swarm_topology.py`: **8
passed**.

**Swarm topologies and shared stream — DONE (2026-12-22):** wired
`adverge/phases/model_critique.py` to filter critic visibility by the shared
topology module and run critics in parallel when allowed;
`adverge/modes/_common.py` records topology + stream summary. Tests **74
passed** (topology unit + stage/critique/integrity suites). No benchmark claim.

**Guide accessibility and NUL cleanup — DONE (2026-12-21):** added a skip link
and focusable main landmark to `docs/user-guide/index.html` and the generated
reference template; regenerated `reference.html`; stripped 1,717 trailing NUL
bytes from `docs/user-guide/index.html` (it had been treated as binary by
`grep`). Added `tests/test_ui_skip_links.py`. Targeted tests **13 passed**;
`user_guide_contract.py --check` clean.

**Flow strip link semantics — DONE (2026-12-21):** flow stages no longer
override links with `role="listitem"`; the strip is a labelled group.
`test_qa_rc_p2.py` + `test_part362_design.py` → 53 passed.

**Provider model icon button accessible names — DONE (2026-12-21):** reorder and
default-star glyph buttons now have descriptive `aria-label`s. `test_qa_rc_p2.py`
→ 13 passed.

**Shared canvas and doc-style tab semantics — DONE (2026-12-21):** coding's
`pf-final-canvas.js` and `pf-doc-style.js` tabs now use roving `tabindex` and
Arrow/Home/End navigation; doc-style drops invalid `aria-pressed`. Tests: 21
passed, 1 skipped.

**Tab keyboard semantics — DONE (2026-12-21):** shared sub-nav, providers,
workspace, Quality research, Settings section and Settings advanced tab
controls now use roving `tabindex` and Arrow/Home/End movement. Tests:
**104 passed**.

**UI/UX evidence-first review — DONE low-risk (2026-12-21):** per-surface scope
recorded in `docs/ui-ux-patterns.md`; confirmed existing skip link, focus-visible
rings, reduced-motion guards and text status cells. No UI code changed.
Deferred: sample banner, reference-only blast-radius graph; rootless dpkg matrix
added below; true clean-VM CI is disabled by repository policy.

**Install-matrix verification — DONE rootless (2026-12-21):** re-ran the existing
`scripts/test_install_rootless.sh` (real `dpkg --root` install + purge in a user
namespace) against the built package. **PASS**: image-install branch taken,
payload paths present, `/opt` and state removed on purge. True clean-VM CI
remains unavailable because repository CI is intentionally disabled.

## Post-push verification (MANDATORY)

After every push to GitHub, verify the remote before declaring the session done and record the evidence in `HANDOFF.md`/`OPEN_GAPS.md`:

- Remote `main` is one clean root commit (`parents` is empty) whose tree SHA equals local `git rev-parse HEAD:development/code`.
- The full remote file tree is code-rooted and exposes no workspace-only or excluded paths: `ci/`, `design/`, `development/`, `production/`, `releases/`, top-level `local/`, `AGENTS.md`, `agents.yaml`, `agents.example.yaml`, root `.gitignore`, `.pre-commit-hooks.yaml`, `GEMINI.md`, `ARCHITECT_NOTES`, `MagicMock`, `node_modules`, `.claude/`, `.hermes/`. Nested application-project `.gitignore` files under `client/`/`server/` are code files, not workspace ignores.
- Exactly one release tag exists and its ref points to remote `main`; exactly one release exists, is non-draft, and has its expected assets.
- Remote `README.md` contains `## Feature Overview (Birds-Eye View)` with the concise 3-4 column app-level table; remote docs include `docs/ARCHITECTURE.md`, `docs/UPLOAD_GUIDE.md` and `docs/setup-notes.md`.
- Local `main` is clean (`git status --porcelain` empty).

Single-repo verification recipe (set `slug` to this repo's `<owner>/<repo>` slug):

```bash
slug=<owner>/<repo>
local_tree=$(git rev-parse HEAD:development/code)
main_sha=$(gh api "repos/$slug/commits/main" --jq .sha)
remote_tree=$(gh api "repos/$slug/commits/main" --jq .commit.tree.sha)
parents=$(gh api "repos/$slug/commits/main" --jq '.parents|length')
test "$local_tree" = "$remote_tree" && test "$parents" = 0
tag=$(gh api "repos/$slug/tags" --jq '.[0].name')
test "$(gh api "repos/$slug/git/ref/tags/$tag" --jq .object.sha)" = "$main_sha"
test "$(gh api "repos/$slug/tags" --jq 'length')" = 1
test "$(gh api "repos/$slug/releases" --jq 'length')" = 1
gh api "repos/$slug/releases/tags/$tag" --jq '.draft == false and (.assets|length > 0)' | grep -q true
files=$(gh api "repos/$slug/git/trees/$main_sha?recursive=1" --jq '.tree[]|select(.type=="blob")|.path')
! printf '%s\n' "$files" | grep -qE '^(ci/|design/|development/|production/|releases/|local/|AGENTS\.md$|agents\.yaml$|agents\.example\.yaml$|\.gitignore$|\.pre-commit-hooks\.yaml$|GEMINI\.md$)|ARCHITECT_NOTES|MagicMock|node_modules|(^|/)\.claude/|(^|/)\.hermes/'
gh api -H 'Accept: application/vnd.github.raw' "repos/$slug/contents/README.md" | grep -q '^## Feature Overview (Birds-Eye View)$'
for doc in ARCHITECTURE UPLOAD_GUIDE setup-notes; do gh api "repos/$slug/contents/docs/$doc.md" >/dev/null; done
test -z "$(git status --porcelain)"
```

**Latest (2026-12-15, final installed-deb verification + housekeeping).** Installed package verified at 9.10.95; Chromium UI route/responsive checks, installed docs scan, full test suites and research spec/doc gates are green; supervisor-prep 0.1.84 fix installed and service active; no open verification gaps. Resume by reading development/code/docs/OPEN_GAPS.md and this file, then run the full suite before new changes.

**Historical (2026-12-15, feature overview tables — SUPERSEDED by 2026-12-17 concise 3-4 column tables).** Earlier README feature tables were replaced by the 2026-12-17 concise 3-4 column app-level `Feature Overview (Birds-Eye View)` in public READMEs and concise architect feature sections in workspace READMEs; no active document uses the retired table format. Verify with: `grep -n '^## Feature Overview (Birds-Eye View)$' README.md development/code/README.md` from each repo root.
**Latest (2026-12-15, installed-package manual QA round 2).**
Installed 9.10.117 / 9.10.94 / 0.2.85 / 0.1.81 / 1.5.102 and drove all installed UIs through Chromium + CLI/docs smoke. Fixed supervisor run-label/postinst env-name, Study Prep Guide :5173, and Job Search Guide ./start.sh; rebuilt/released job-search 0.2.86, supervisor-prep 0.1.82, study-prep 1.5.103; research npm package @damilarelana/peerforge-adverge-research@9.10.117 published to GitHub Packages.

# Handoff — coding
**Dependency packaging remediation — DONE locally (2026-12-21):** bundled the
pinned Python closure in `/opt/peerforge-adverge-coding/site-packages`, removed
distro fastapi/uvicorn `Depends`, wired `PYTHONPATH` in all launchers and the
systemd unit, removed the postinst `pip install` fallback, changed the package
to `Architecture: amd64` (compiled `pydantic-core`), and updated the verifier to
check imports with bundled site-packages. Built
`/tmp/pf-coding-debs/peerforge-adverge-coding_9.10.95_amd64.deb` (79M):
`verify_deb.sh` **RESULT: PASS**; targeted package tests **34 passed, 3 skipped**.
Not published; resume by checking OPEN_GAPS.

**Dependency install hardening (2026-12-21):** `scripts/install.sh` now stages a
world-readable `.deb` and uses `apt-get install -y` (dpkg only as explicit
fallback); maintainer scripts are regression-tested clean. Targeted tests
**24 passed, 3 skipped**. Not published.

**Planning (2026-12-21, brand renaming — v9.10 → v10.0; coding brand **Ṣètò** updated 2026-12-29) — PAUSED BY OWNER; NOT IMPLEMENTED:**
Owner paused implementation until the new Yoruba names become intuitive during development
(2026-12-21T18:12:56Z); **not abandoned**; do not implement until explicitly resumed.

**Brand update (2026-12-29):** coding display brand changed to **Ṣètò** / `seto` (`ṣètò` =
arrange / organize; related noun `ìṣètò`, as in `ìṣètò kọ̀mpúta` = computer programming),
superseding **Àjọṣe-Ẹ̀rọ** / `ajose-ero`; owner chose the direct word and declined coined
derivatives (`Akọdùẹ̀rọ`/`akoduero`). Plan, `docs/OPEN_GAPS.md`, live tracker, and archived
guide (`misc/archives/brand-renaming/brand-renaming-v5.md` +
`versions/brand-renaming-v5.md`) updated; no code or identifiers renamed; status remains
PAUSED.

**Live master tracker:** `misc/archives/brand-renaming/brand-renaming-v5.md` (aggregate status, final mapping, D1–D9, open items; planning only).

**Icon rollout / approval readiness (2026-12-29):** final icon mark installed under current-name paths (`design/branding/icons/seto.svg`; `packaging/debian/peerforge-adverge-coding.svg`; README/ARCHITECTURE icon notes); no identifiers renamed; plan READY PENDING OWNER APPROVAL; sole remaining gate is owner approval to proceed.

**Timestamped rationale / legal-safety record (2026-12-21T01:54:24Z / 02:54:24+01:00 WAT; coding update 2026-12-29):** **Ṣètò** chosen 2026-12-29 (`ṣètò` = arrange / organize / set in order; related noun `ìṣètò`, as in `ìṣètò kọ̀mpúta` = computer programming). Known collisions: ISETO Corporation (Japanese systems-development/data-processing company, `iseto.co.jp`), `iseto.com`, `iseto.africa`, iSeto; ASCII `seto` npm/PyPI/App Store/GitHub collisions, `seto.com`/`.ai`/`.app`/`.io` used (`.dev` free); owner accepted the ISETO conflict and deferred it (2026-12-29). Old `Odù`/`odu` rejected (Old Dominion University ODU trademark/acronyms, Android “Odù”/“Odù Journey”, Ax3 “Odù”, npm `@artale/pi-odu`); `Àjọṣe-Ìṣirò` rejected (Isiro AI/maths apps); `Àjọṣe-Odù` retains Odù conflicts; 2026-12-21 compound `Àjọṣe-Ẹ̀rọ`/`ajose-ero` superseded. Planning record only, **not legal advice or trademark clearance**; no registrability/common-law/company-registry/app-store/trademark search performed; Yoruba etymology is not trademark priority; legal clearance before public/commercial launch.

1. **Goal.** Finalize whether `peerforge-adverge-coding` can become **Ṣètò**
   (`seto`) as the v9.10 → v10.0 breaking brand change, with evidence and zero regression.
2. **Tasks completed.** Wrote `design/specs/brand-renaming.md` (mapping/codepoints, measured
   inventory, contract classes, compatibility strategy, full v9.10→v10.0 spec transition,
   collision audit, edge-case/QA matrix with the two benign `IMO` exceptions, rollback); added
   the OPEN entry to `docs/OPEN_GAPS.md`. Revised 2026-12-21 (final brand set): recorded the
   brand/identifier split (accent brand, ASCII terminal identifier), replaced Odù/odu with the
   coding brand, refreshed collision evidence, and decided D1–D9 in §11. Revised 2026-12-29:
   coding brand changed to **Ṣètò**/`seto` (`ṣètò` = arrange/organize; related noun `ìṣètò`,
   as in `ìṣètò kọ̀mpúta` = computer programming), superseding `Àjọṣe-Ẹ̀rọ`/`ajose-ero`;
   updated plan, `OPEN_GAPS.md`, tracker, and `brand-renaming-v5.md` (+ versions copy;
   v3/v4 untouched as history). No code, package, service, test, guide, diagram, or spec file
   renamed.
3. **Tasks in progress.** None implemented; D1–D9 are decided in the plan (§11); awaiting
   explicit implementation go-ahead.
4. **Tasks pending.** After explicit implementation go-ahead: namespace freeze (D1); compatibility layer (env/cookie
   fallback, state fallback, transitional deb/unit/CLI aliases; launchd id frozen per D8);
   UI/TUI/CLI/native/desktop/docs/guides/diagrams; new `seto_v10.0-spec.md` + byte-identical
   archive + spec_gate/continuity/reports/`test_part*_spec.py` updates (D4); version `10.0.0`
   incl. control template + Rust workspace alignment (D5); regenerate guide/man/PDF +
   screenshots; tests/edge cases; build/install; workspace lockstep (`misc/verify_release_sync.py`,
   sibling paths, `AGENTS.md`).
5. **How to resume.** Read `design/specs/brand-renaming.md` and the brand section of
   `docs/OPEN_GAPS.md`. Live spec: `design/specs/peerforge-adverge-v9.10-spec.md` +
   byte-identical archive; `spec_gate.json` `expected_max_part: 431` vs measured PART 432;
   continuity scripts under `scripts/continuity/`. Decisions D1–D9 are recorded; do not start
   implementation without explicit go-ahead.
   Verification baseline: `cd development/code && python3 -m pytest -q
   tests/test_spec_gate.py tests/test_part379_spec.py tests/test_doc_packaging.py
   tests/test_root_surface.py tests/test_user_guide_contract.py` and
   `python3 scripts/control_plane_manifest.py --check`.


**Ante-inspired TUI primitives and operator comfort (2026-12-20):** Added stdlib `adverge/tui_views/primitives.py` and `session.py`, integrated readline/multiline/paste composer, numbered approvals/permission modes + redacted preview/reject feedback, TUI session journal lifecycle, `/context`/transcript/fullscreen/OSC52/attention/debounced render/bounded subprocess helpers; spec PART 432 appended and archive/registry cursor synced; tests 120 passed. Dormant status-line/compression/version helpers were removed to avoid optional dead code. Packages rebuilt and installed from this clean HEAD; `BUILD_INFO` matches; final publication will push this clean HEAD and verify remote tree/tags/assets/RELEASE metadata read-only.

**TUI-first launcher closeout (2026-12-20):** Canonical `coding`/`pf-coding` launcher and `Coding (GUI)`/`Coding (TUI)` desktop entries installed; TTY default launch, flags, `--doctor`, and spec PART 431 verified at clean HEAD `41f31ab`. Launcher/native/packaging/spec/guide tests passed. Final publication will push this clean HEAD and verify remote tree/tags/assets read-only.

**TUI-first launcher and desktop icons (2026-12-20):** Implemented PART 431 (`coding` / `pf-coding`, TTY TUI default, loopback autostart/reuse, explicit GUI/web/serve/service/no-start/doctor/once modes, `Coding (GUI)`/`Coding (TUI)` desktop entries and packaging). Targeted launcher/native/packaging/spec/guide tests **96 passed, 4 skipped**.

**TUI comprehensive feature audit (2026-12-20):** Added `tests/test_tui_features.py` (34 tests: surfaces, composer/plan/run/lock, Sources list/detail/text/links/multipart upload/pattern promote/delete/sanitation, Review queue/detail/decisions/result advisory, Runs detail/membership/artefacts/SSE cookie+fallback/timeout/dedup/queue drops, Quality/Cost/Settings, provider overlay keys/writes/hidden prompt/redaction, local engines, harness mappings, help/palette/inspector/filter, real-curses SIGWINCH/KEY_RESIZE/Unicode/non-TTY, `--once`, launcher template+installed entry, and an ephemeral loopback server for bearer/cookie/multipart/SSE/named HTTP refusals). Fixed and regression-tested: genuine arrow-key codes 258–261; sanitation `p` toggle; filtered row selection/detail/stop synchronization; stale cross-run/source/review detail; SSE 401 cookie fallback; SSE queue drop accounting; named route-error rendering; typed quality inspector sections; Review-detail advisory result review; Runs membership read/render; help `q`; SSE 401/403 unavailable wording. Verification: TUI trio **101 passed**; broader targeted run **265 passed, 3 skipped**; source and installed launcher `--once` service-less + safe live :8765 reads rc 0 no ANSI. Docs/guide references regenerated. Honest boundaries: single-line composer; bulk review, source multi-file batch and source metadata edit not TUI-wired; live 15 req/s soak not run; no build/install/commit/push.

**Installed headless auth fallback (2026-12-20):** Added loopback `pf_console_session` cookie fallback in `adverge/cli.py` (bearer env/key-file first; retry once on 401 for loopback only; memory-only cookie, no key read/print). Verified against the installed coding service (`ADVERGE_API_BASE=http://127.0.0.1:8765/api/v3`) with `tui --once` and regression test `test_cli_loopback_401_falls_back_to_console_session_cookie`.

**TUI write-path follow-up (2026-12-20):** Closed the three previously recorded TUI boundaries using existing routes: Sources `l` links (`POST /sources/links`), `u` multipart file upload (`POST /sources/files` via new `cli.api_post_multipart`, ≤10 MB local read, no temp file), source-detail `Tab`/`t` pattern promote (`POST /sources/{id}/patterns/{pid}/promote`); Runs `v` advisory review (`POST /result/{task_id}/review`) + explicit acknowledge/dismiss (`POST /result/{task_id}/review/decision`) with `/result/{task_id}` artifacts in the artefacts tab; Settings `e` local-engine selection (`POST /settings/providers/local-engines/use`, resolved from discovery engine/model/base_url/context_window). All confirm, name refusals (422/401/404/409/unavailable/unknown engine/unreported model), disable writes on `auth_error`, and keep provider-overlay key precedence. Docs updated (README, CAPABILITIES, ARCHITECTURE, providers, OPEN_GAPS). Verification: TUI/CLI set **133 passed** (`test_tui_plan.py` + `test_tui.py` **62 passed**); local-engine/advisory tests **13 passed**; docs/guide/spec checks **51 passed**; combined targeted run **197 passed**; PTY smoke help+quit exit 0. Generated user-guide editions refreshed. No build/install/commit/push.

**TUI design plan implemented (2026-12-20):** `adverge/tui.py` + `adverge/tui_views/{model,panes}.py` now implement the reviewed coding TUI plan additively: all 8 surfaces with composer/plan/confirm-run, Work lock, live SSE events with polling fallback, run/agent/artefact tabs, review decisions, quality/cost/settings drill-downs, read-only sanitation, preserved provider overlay precedence, `S` stop scope + confirmation, filter/help/palette/Tab suggestions/drawer/Unicode/80×24, non-loopback refusal and bearer key resolution (`ADVERGE_API_KEY` → 0600 state key file; 401 `auth_required` names source, never secret). Docs updated (README, CAPABILITIES, ARCHITECTURE, providers, workspace README, OPEN_GAPS). Verification: `python3 -m pytest -q tests/test_tui_plan.py tests/test_tui.py tests/test_provider_routing.py::test_tui_fetch_saves_the_list_on_the_record tests/test_provider_routing.py::test_tui_select_prompt_writes_the_subsets tests/test_part362_design.py tests/test_sanitize_cli.py tests/test_cli.py` → **121 passed**; service-less `adverge tui --once --width 120 --height 40` → exit 0, 40 lines, no ANSI; PTY smoke (help + quit) → exit 0. Remaining boundaries in `OPEN_GAPS.md` (result advisory review cards, source file/link upload + pattern promote, local-engine use write not wired; no live 15 req/s soak; no build/install/push).

**TUI design plan integrated into spec (2026-12-20):** Appended design-only **PART 430** to `design/specs/peerforge-adverge-v9.10-spec.md`, synced `design/specs/archive/peerforge-adverge-v9.10-spec.md` byte-identically, updated `tests/spec/test_registry_cursor.py` for the new cursor (PART 431 / INV-5823 / CHK-1143), and verified targeted spec tests **27 passed**. No TUI implementation or package change.

**Final push closeout (2026-12-20):** Packages rebuilt/installed from this closeout HEAD; installed `BUILD_INFO.json` matches `HEAD` (`dirty:false`); local release artifacts refreshed; remote `main` root tree equals local `HEAD:development/code`; release asset digests match local files; one tag/release; no forbidden paths; worktrees clean. Post-push verification is read-only (no post-push commit).

**TUI implementation built, installed, and manually QA'd (2026-12-20):** Clean HEAD `059d697`; installed package matches HEAD (`dirty:false`); installed `peerforge-adverge-coding --tui --once` renders live data via cookie fallback; PTY all-surface/help/palette/provider-overlay navigation exits 0; Chromium route sweep error-free; final TUI suite **63 passed**.

**TUI plan review (2026-12-20):** Corrected `design/specs/archive/tui-design-plan.md` for auth/401 and key-source handling, provider-overlay key precedence, SSE deadline/heartbeat fallback, exact provider/review/run routes, and terminal/security edge cases. Planning only; no TUI implementation or release.

**Planning (2026-12-20, TUI design plan):** Added `design/specs/archive/tui-design-plan.md` for extending `adverge/tui.py` while preserving its existing eight surfaces, `--once` snapshots, provider writes, and engine boundaries. Status is design only; no code, build, reinstall, or push.

**Latest (2026-12-20, documentation/diagram closeout):** Updated workspace and public feature tables, architecture SVGs, Mermaid diagram sources (Mermaid `flowchart TD`/`flowchart LR`), data-location note, current plan tracking note, and AGENTS.md feature-change closeout checklist. Verification before build: targeted context/sequential/docs suite **112 passed**; control-plane manifest PASS. Next: rebuild/reinstall/push as requested in this session.

**Latest (2026-12-20, SGF-inspired long-context field stack):** Added the shared `adverge/runner/context_field.py` and optional field parameters/helpers in shared `context_plan.py`. Coding wires the field into `phases/agent_spawner.spawn_agent` (config/query threaded from generate/critique/revise/canary) and sequential `chain._apply_context_plan`, enabled by additive `context_field` config; existing behavior is unchanged when `use_field` is false. Documentation updated for coding and the three sibling products; shared context_plan remains byte-identical across all five. Verification after commit: targeted context/sequential-chain/docs suite **112 passed**; `control_plane_manifest.py --check` PASS. No build/reinstall/push performed in this turn.

**Latest (2026-12-19, trust-model documentation refinement):** Refined README and `docs/AI_USE_AND_LIMITATIONS.md` with the kernel-gated commit-boundary framing: three reliability limits, trust-model requirement, specification/consistency/soundness/completeness reuse, current deterministic verification and fail-closed Rocq4All proof path, and proposed benchmark measures explicitly unmeasured. Targeted docs tests **17 passed**. **Build/install:** deb built from clean `983fa18`, sha256 `c574964749da982585ed237bcf2169ae86a8f1d7cfee0e6095dba9df6bcaf039`; installed `9.10.95`; `BUILD_INFO.json` commit `983fa18`, dirty false; service active; release assets uploaded. **Next:** publish snapshot and verify remote tree/tag/assets.

**Latest (2026-12-19, README narrative/design intent + verification direction):** Public and workspace READMEs now explain the local meta-harness in plain language: separate harness/model routing levers; eight selectable AC modes plus Batch/RSI/System capabilities; bounded context/handoff budgets; deterministic verification with scoped Rocq4All formal-proof checks; cost-per-accepted/delivered efficiency receipts only when usage, pricing and acceptance are measured; and explicit measured-vs-declared observability. Added Verification direction: three trust problems, kernel-gated commit-boundary target, current shipped verification/Rocq4All scope, and proposed benchmark measures marked proposed until measured. Documentation-only; targeted docs tests **17 passed** (`test_docs_claims.py`, `test_ai_disclosure.py`, `test_foundations_diagrams.py`); full suite **2,497 passed, 22 skipped in 298.73s**. **Build/install:** `stage_production.py --check` staged 2114 files; deb built from clean `10a87e1`, sha256 `467b7899577cbd099bebcd7c464b72640fc79f14cfef48e92e638a30001460d0`; `peerforge-adverge-coding 9.10.95 install ok installed`; `BUILD_INFO.json` = `{"version":"9.10.95","commit":"10a87e1","dirty":false}`; service active; release artifact refreshed. **Next:** publish updated snapshot/release assets and verify remote tree equality.

**Current state (authoritative, 2026-12-18):** Source clean and GitHub remote `main` matches `HEAD:development/code`; installed `9.10.95` matches rebuilt deb (1,156 files, 0 differences); GUI verified; release assets refreshed and remote digests match local; **next action: none**. Older `**Latest` entries below are historical evidence, not current tasks.

**Latest (2026-12-18, full test suite after Rocq4All service/client fixes):** **2,497 passed, 22 skipped in 322.24s**; exit 0.

**Latest (2026-12-18, Rocq4All client/service fixes + feature tables):** Shared client now discovers `/run` token, verifies token via `/health.authorized`, supports `wait_ready()` and fails closed; real service export accepted as `proved`; deploy and packaging system units depend on `peerforge-rocq4all.service`; public/workspace README feature tables updated. Targeted proof/config/doc tests 58 passed.

**Latest (2026-12-18, full test suite green):** Full suite **2,497 passed, 22 skipped in 324.92s**; exit 0; no failures.

**Latest (2026-12-18, final rebuild/reinstall + GUI verification):** Rebuilt/reinstalled `9.10.95`; installed files 1,156 / 0 differences; release artifacts/checksum/`RELEASE.json` refreshed; Work GUI verified with `AC for utilities` checked and 4 utility selects; tree clean.

**Latest (2026-12-18, Rocq4All installation verification + AC-mode agnosticism):** `/opt/rocq4all` toolchain/starter verified (`9.4+alpha`, OCaml 4.14.2, 12 compatibility patches; `ACCEPT` fixture, `DECLINED` crafted export). `peerforge-rocq4all.service` active on `127.0.0.1:8796` (`ready=true`, warm ~55.86 ms; cached ~1.3 ms vs direct ~72.42 ms). Shipped `formal_proof.generation_mode` is empty; all 11 AC modes × generation-mode matrix pass (58 targeted proof/config tests); real service accepted `DirectImport.ndjson` as `proved`; installed deb 1,156 files / 0 differences; coding deb and release asset refreshed. Service/client/cache/verdict are AC-mode agnostic; contract updated.

**Latest (2026-12-18, Rocq4All default proof backend):** Default formal-proof prover is `rocq4all`; proof adapter routes `.ndjson` artifacts through the default warm service at `127.0.0.1:8796` and fails closed when unavailable. Added client module, default-integration tests (44 targeted proof/config tests passed; full suite 2,495 passed, 22 skipped), and startup dependency in `packaging/systemd/peerforge.service`. Deb `9.10.95` rebuilt/reinstalled (1,156 files, 0 differences); published to GitHub (tag `v9.10.95` -> main, one release). Real service proof run accepted `DirectImport.ndjson` as `proved` with kernel receipt. AC-mode-configuration agnostic verified across all 11 shipped AC modes; `formal_proof.generation_mode` default cleared to empty.

**Rocq4All verification contract (2026-12-17):** Locked in `design/specs/archive/rocq4all_verification_contract_v1.md` with the four-guarantee table and truth-qualified learnings; documentation-only. Scope clarified: default local verified kernel checker service; Specification/assumptions/proof bridge remain orchestration/human-owned.
**Latest (2026-12-17, adoption rebuild/reinstall + GUI verification).** Rebuilt `9.10.95`; refreshed release artifact/checksum/`RELEASE.json`; reinstalled; installed files matched rebuilt deb (1,155 files, 0 differences); Work GUI verified (4 per-utility selects); GitHub snapshot/tag/release assets updated.
**Latest (2026-12-17, agent-swarm operations adoption slice).** Membership schema/state/withdrawal truthfulness; real bounded property canary; proof workdir/artifact/timing/ROI metadata; review queue producer/validated decisions/boundary consumption; bounded 2D Work workflow map; schema/docs cleanup and guide regen; model-based transition test; Verify Before Write in AGENTS; decision record `agent_swarm_operations_adoption_v1.md`. Full suite **2,493 passed, 22 skipped**.
**Publication (2026-12-17):** all session fixes pushed to the `peerforge-adverge-coding` GitHub repository as a code-rooted root commit touching `HEAD:development/code`; `v9.10.95` retagged and release assets replaced; post-push recipe verified (one tag points main, one non-draft release with deb + sha256, excluded paths absent). Installed parity checked: `9.10.95` reinstalled, 1,155 files / 0 differences vs committed build.
> Historical entries are append-only. The Current state block at the top of this handoff is authoritative; older `**Latest` entries and "Still open/next repo" lines below are historical and superseded.

**Latest (2026-12-17, full test-suite verification).** Full suite green after final commits: coding **2,479 passed, 22 skipped** (317s); job-search 3,740 passed, 11 skipped; research 3,772 passed, 5 skipped; supervisor-prep 6,935 passed, 8 skipped, 28 xfailed; study-prep 1,527 passed, 2 skipped. No failures; trees clean.

**Latest (2026-12-17, cross-repo real-LLM evaluation verification).** Shared provider/harness routing verified through installed job-search `0.2.87` evaluation of six roles: nonzero scores 17/14/13/13/12/11, all receipts valid (`ran=true`, `abstained`, no failures), Control 100% participation/0 invalid. No separate rescore of this repo's GUI in this pass.

**Latest (2026-12-17, README rebuild/reinstall + GUI verification).** Rebuilt `9.10.95` from the README-rewrite tree; refreshed local release artifact/checksum/`RELEASE.json`; reinstalled; installed files matched rebuilt deb (1,155 files, 0 differences); Chromium verified GUI including 4 per-utility selects. GitHub snapshot/tag/release assets updated.

**Latest (2026-12-17, README rewrite + residual audit).** Public README shortened to a 3-column Feature Overview covering all feature groups; workspace README replaced with a concise architect reference; AGENTS/README contract and post-push recipe updated; required docs links preserved. Residual audit: all previously listed AC/config items closed; no constraint break. Full suite **2,479 passed, 22 skipped**.

**Latest (2026-12-17, final residual rebuild + GUI verification).**
Done: rebuilt/reinstalled all five packages (coding `9.10.95`); installed files matched checkouts; services restarted; Chromium verified all five GUIs including coding Work `AC for utilities` checked with four per-utility mode selects. Temporary study web server stopped after verification. All repo trees clean.

**Latest (2026-12-16, remaining AC residuals closed).** AutoSim defaults follow env/operator `pi` binding; removed dead planner stage metadata; phased-mode judge routes through `audit`; CLI exposes `--ac-utility`/`--no-ac-utility`/`--utility-mode`; Work composer exposes per-utility stage selects and sends `utility_modes`. Targeted tests passed; full suite **2,479 passed, 22 skipped** after generated-doc refresh.

**Latest (2026-12-16, binding-neutral config defaults).**
Done: cleared shipped agent route fields and opencode `--model` flag in `adverge/config.json` and `adverge/agents.yaml`; updated `adverge/routing/config.yaml` to free OpenRouter/NVIDIA routes; updated offline tests/doctor/invariant tests to seed explicit neutral bindings; refreshed generated guide reference; DeepSeek catalogs and operator mappings untouched. Verification: targeted config/routing/CLI tests passed; full suite **2,476 passed, 22 skipped** after fixing the three config-driven failures.

**Latest (2026-12-16, AC route-binding + utility scope slice).**
Done: removed `deepseek-v4-flash` canonical backend refusals from `validate_pool` and `readiness_gate`; added `adverge/routing/ac_routing.py` (operator mappings/provider records or declared route, named reasons, mode/utility resolution); stage_modes utility scope (`OFF -> swarm_solo`, `ON -> utility override/global`); removed spawner/membership vendor defaults; wired query-understanding utility route; API schema + Work composer `AC for utilities` toggle carry `ac_scope`/`utility_modes`; added binding-neutral tests.
Verification: targeted routing/provider/mode tests passed (99 passed); full suite **2,476 passed, 22 skipped** after generated-reference/man refresh. Installed verification (2026-12-16): rebuilt/reinstalled coding deb 9.10.95; installed `/opt/peerforge-adverge-coding` files match checkout; service restarted; Work GUI shows `AC for utilities (query understanding, planner, audit)` checked and API schema advertises `ac_scope`/`utility_modes`.
Still open: config/routing DeepSeek example defaults, autosim defaults, planner/audit migration, CLI utility flags and per-utility editor. Coding deb is installed; remaining work is cleanup of those residual defaults and call sites.

**Latest (2026-12-16, AC chat/phased critic robustness).**
Done: `adverge/inference/chat.py` retries empty/truncated `finish_reason=length` completions with doubled `max_tokens` (cap 16384); `adverge/modes/swarm_phased.py` reply budget raised 2048→8192. Added `tests/test_chat_transport.py::test_an_empty_length_completion_retries_with_a_larger_budget`; targeted chat/phased tests 14 passed.
Still open: AC utility plan remains at plan-only; no operator bindings changed.

**Latest (2026-12-16, AC utility & binding-neutral model-call plan).**
Goal: all model calls resolve through selected AC mode → mode pool/roles → harness → `harness_mappings.json` → provider/model; keep the current all-DeepSeek binding valid and untouched; remove the repo's canonical `deepseek-v4-flash` enforcement and add utility scope.

Done:
- Created `docs/plans/2026-12-16-ac-utility-binding-neutrality.md` with full context, invariants, current audit, steps, acceptance matrix, and verification commands.
- Added the matching OPEN entry to `docs/OPEN_GAPS.md`.
- No code behavior changed in this planning turn.

In progress: none.

Pending: replace `api_backend != deepseek-v4-flash` refusals with resolved-route validation; add binding resolver using `provider_store`; add `ac_scope.utility`/`utility_modes` toggle and register model-call stages; clean agents/config/routing defaults; add fake-binding tests.

How to resume: from `development/code`, read the plan and `OPEN_GAPS.md`, run `python3 -m pytest -q` to record baseline, then start with the resolver and enforcement removal. Preserve operator state and the current mapping.

**Latest (2026-12-15, README visual layer and screenshots).**
Added badges, product/user-guide screenshots, public architecture/workflow SVGs and HTML/PDF guide links to the public README; architect README carries richer local-only design/architecture SVGs and interface expectations. Screenshots verified private-data-free.

**Latest (2026-12-15, installed-deb UI/UX QA and UI copy sanitation).**
Verified installed packages through running UIs, route crawl, responsive breakpoints, and CLI smoke checks; fixed installed-UI wording (checkout scripts/paths, workspace settings, script-only hints) and refreshed packages/docs/tests/specs. Prior entry remains below.


**Latest (2026-12-15, public docs sanitization and architect-note removal).**
Public end-user docs/diagrams under the application tree were sanitized to the code-root application perspective (no local workspace/spec/owner-workspace scaffolding); the duplicate local architect-notes file was deleted; workspace-root architect README remains local-only. Boundary constraints recorded in workspace agent instructions. Guide/man/PDF/reference editions regenerated; full suites green.

**Prior (2026-12-15, code-root public tree correction).**
GitHub `main` publishes only tracked files from `development/code` at repository root; workspace `design/`, `production/`, `releases/`, `ci/`, `AGENTS.md`, `.gitignore`, root README are excluded. Restored root `README.md`; public `development/code/README.md`; copied `VERSION` into code root; added `.gitattributes` for docs/vendor and sharp Rust detection. Previous README/About entry is superseded.

**Prior (2026-12-15, public README + About metadata).**
Public `README.md` is end-user only; former architect README lives only at the local workspace root (not published); code-tree duplicate deleted. GitHub About description set. Internal README tests read the workspace-root architect README when present (local runs only) and skip on a clean clone. Language audit: Rust is reported by GitHub (109,235 bytes); no Go source exists in the repos.

**Prior (2026-12-15, data-location workspace binding implementation).**
Implemented the data-location workspace binding across `adverge/workspace.py`, CLI/backend/settings UI, active-root routing, marker/gitignore/guard and resolver-derived setup notes; docs, guides and diagrams updated. Full suite 2,468 passed, 22 skipped. Version 9.10.94; Release assets at `https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.94`.

**Prior (2026-12-15, data-location synopsis and diagrams — docs only).**
Designer workspace binding documented (2026-12-15): **Settings → Data workspace → Open design workspace…** validates `<checkout>/design/data/work` and persists `~/.config/peerforge/workspace.json` (0600, `schema peerforge-workspace/1`, `mode design`, `design_workspace`); CLI `--workspace PATH` is a one-shot override. Precedence: `--workspace` > `workspace.json` mode=design > user mode; no account/admin login; invalid/unwritable path errors explicitly with no fallback. Curated corpus goes to `design/data/work`; runtime state stays outside; historical snapshots and seed promotion are explicit actions. Added Mermaid `classDiagram` `docs/diagrams/data-location-workspace-binding.mmd`; README/ARCHITECTURE/user-guide/UPLOAD_GUIDE/SVG synced. No code changed.
Case study added: the seven-source addition attempt and GUI write-layer test are in README/architecture/Guide/UPLOAD_GUIDE; still docs-only, no code changes.
Added the canonical data-location breakdown to `README.md`,
`docs/ARCHITECTURE.md`, the user guide and `docs/UPLOAD_GUIDE.md`, with Mermaid
`flowchart LR` + `sequenceDiagram` sources in `docs/diagrams/` and the
user-guide SVG. No runtime code or path changed; current gaps and planned
optimization are at the top of `OPEN_GAPS.md`.

**Latest (2026-12-14, progress dock + workflow provider policy).** The shell
now mounts a page/view-aware `section#pf-progress-dock.pf-progress-dock` in the
lower-left rail (`pf-shell.js` + `shell.css`, no new frontend file; inventory
still 33). It always names the page/view, says `No active task` when idle, and
renders phase segments/done-total only from real `/tasks`, `/status/{id}`,
`/sequential/status`, ingest-row, or runtime-chip payloads; Work reports
Starting/Queued through `ctx.dock`, Sources reports commit rows, and the ARIA
progressbar exists only with a real done/total. Button polish adds
`:active`, `aria-disabled`, and `aria-busy` spinner states plus `K.button`
`busy`/`ariaDisabled`. Prompt understanding's `_workflow_record` now resolves
saved records, explicit harness mappings, and packaged policy defaults
(`provider_store.effective_records()`), with no usable record keeping the local
chain fallback; `docs/OPEN_GAPS.md` records both closures. Verified:
`tests/test_progress_dock_ui.py`, `tests/test_provider_policy_routing.py`,
`tests/test_query_understanding.py`, `scripts/verify_ui_contract.py`,
`node scripts/ui_contract_test.mjs`, `node scripts/ui_smoke_test.mjs`,
`python3 scripts/audit_ui_wiring.py`. Browser QA (1365/390, 0 external origins,
`docs/qa/UI_PROGRESS_DOCK_QA_2026-12-14.md`): overview/work/runs/sources/
settings/quality/not-found labels; full suite **2,455 passed, 22 skipped**.
Version 9.10.90; Release assets at
`https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.90`.
Installed QA (`docs/qa/INSTALLED_DEB_QA_2026-12-15.md`): installed 9.10.90
service `:8765` verified dock labels on overview/work/runs/sources/settings,
dark theme `rgb(15, 15, 26)`, 0 external origins, and guide updated with
**Theme, buttons and the progress dock** plus the provider-policy paragraph
(201 features).

**Prior (2026-12-15, CI parked, release tool excluded, boot context).** Local
`.github/workflows/` moved to `ci/workflows/`; the root `ci` entry replaces
`.github` in `tests/test_root_surface.py` and the workflow pin resolves
`ci/workflows/`. External CI stays intentionally disabled. `scripts/release_assets.sh`
is removed from the `.deb` staging tree (maintainer-only, source checkout only)
and the publishing/setup notes say so. Local-llm boot context is in `README.md`
and `docs/ARCHITECTURE.md`: `local-llm.service` runs `local-llm boot` for the
engine on record (default `magnitude`); `magnitude-qwen4.service` and
`strata-qwen4.service` are installed disabled; `local-llm use` holds a flock on
`~/.local/share/local-llm/lock`. Version 9.10.88; Release assets uploaded at
`https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.88`.
Suite: 2,437 passed, 22 skipped.

**Prior (2026-12-14, local engines).** Aligned Magnitude and Strata with the
local-llm briefs (`~/.local/share/local-llm/`): Magnitude
`http://127.0.0.1:10100/inference/v1` (Qwen4 35B-A3B IQ2_S, 262,144 context),
Strata `http://127.0.0.1:8080/v1` (`qwen4-35b-a3b-compact`, 32,768), llama.cpp
moved to 8081. `scripts/local_engine.py` runs `local-llm use`/`ensure` before a
session's first request (30 min cache, exit 2 lock retry) and the briefs' failure
actions; `adverge/inference/chat.py` calls it for engine endpoints.
`scripts/gpu_lease.py` marks 8080 and 10100 `heavy`. Version 9.10.87; Release
assets uploaded:
`https://github.com/damilarelana/peerforge-adverge-coding/releases/tag/v9.10.87`.
Suite: 2,437 passed, 22 skipped. External CI is intentionally not enabled: no
`.github/workflows/` on the published tree.

**Prior (2026-12-14, published).** Private repository:
`https://github.com/damilarelana/peerforge-adverge-coding`.

History is the pre-publication backup (`~/Desktop/backup/software-apps`)
rewritten: 430 dated commits with private material removed and builder
paths/identities rewritten, plus one commit carrying this tree. Verified after
upload: remote tip equals local tip; 0 leaking blobs and 0 forbidden paths
anywhere in history.

The CI definitions ship under `ci/workflows/`; external CI is intentionally
disabled (no `.github/workflows/` on the published tree). Move that directory
back only if CI is later wanted and the token has the `workflow` scope.

Closed (2026-12-14): GitHub account settings verified — main commits resolve to
the repository owner's account and the public contribution calendar includes the private
repos (3,193 total; 2026-12-14 level 2), so verified email and "include private
contributions" are already satisfied.


**Latest (2026-12-13, clean build stamp).** Rebuilt from the committed tree as
**9.10.82**: `BUILD_INFO.json` now reads `dirty:false` — 9.10.81 had been built
before its commit. Payload otherwise unchanged, so no behaviour moved; the rule
recorded in OPEN_GAPS is "build after the commit the package should name".
Suite 2,402.

**Prior (2026-12-13, live QA on the installed apps).** `:8765` 200, `HEALTH
healthy`, `AGENTS 7/7`; `Settings -> Providers` shows **4 provider records** with
real models, so the fresh install is not an empty matrix. Recorded: the released
package was built from a dirty tree (`BUILD_INFO.json` `dirty: true`); payload
otherwise identical to the committed tree.

**Prior (2026-12-13, portable scrub + cache gate).** The build scrub no longer
names a maintainer: roots derive from `$HOME`, the workspace holding the sibling
checkouts (`dirname` of the script's repo root), and a removable mount root when
the workspace lives on one. New: `check_docs.py` refuses a payload containing a
runtime cache (`.cache`, `__pycache__`, `.git`). Verified: the build script has
zero `/home/user` literals; rebuilt payload byte-identical apart from the commit
stamp; suite 2,402.

**Prior (2026-12-13, documentation packaging gate).** `scripts/check_docs.py`
runs on the staged payload beside `check_secrets.py` and refuses a build that
carries an internal document, names the build machine in a shipped page, or
ships documentation that reaches off the machine. No leak was found here; the
gate is preventive. Covered by `tests/test_doc_packaging.py` (8 tests). Policy:
`docs/ARCHITECTURE.md` → *Documentation packaging: what ships*.

**Artifact (2026-12-13, docs).** Published `releases/v9.10.81/` (sha256 `87a9403427917f32…`) and installed `9.10.81`; `peerforge-adverge-coding` active. Carries the README paragraph, the ARCHITECTURE section with its `flowchart LR`, and the regenerated features.json / REFERENCE.md / reference.html / `adverge.1` / USER-GUIDE.md / PDF.

**Latest (2026-12-13, providers).** A fresh installed state reported
`0 provider records` because the seam read the state store only. The seam now
carries `POLICY_FILE`, `policy_records()`, `effective_records()`,
`effective_record()` and `view_effective_records()`: rows derive from the
packaged `config/local_model_policy.json` (6 on this machine — `amd`,
`llamacpp`, `ollama`, `openrouter`, `strata`, `vllm`), a saved record wins by
id, and a cloud row appears only when its key variable is set.
`harness_status()` and the console's `_provider_rows()` read the effective
rows; write paths keep `records()`/`record()` so a packaged default is never
overwritten. Verify with:

    ADVERGE_STATE_DIR=/tmp/empty python3 -c \
      "from adverge.routing import provider_store as p; print(len(p.records()), len(p.effective_records()))"

**Prior (2026-12-13, later).** Prompt understanding asks the **workflow model
first** (`query_understanding.use_workflow_model`, opt-in, 30 s cap), resolved
through the shared provider store in the same order the phased judge uses; the
unchanged local chain is the fallback and every attempt records
`harness: "workflow"`. The classifier answers a bounded **`executor`**
(`research|simulation|code|writing`); `task_plan.build` records it and, only for
`simulation`, adds one `autosim` step between routing and verification
(`plan.autosim`). The plan carries `plan.task.brief`. Version 9.10.78.

**Latest (2026-12-13).** AutoSim's agent is per-run: default `inherit` (resolved
from the workflow `pi` cell at run start, frozen into the run record), explicit
`pi:<provider>/<model>` pin (AutoSim only), or `disabled`. `GET`/`POST
/api/v3/autosim/agent`; discovery refuses with `409 agent_unresolved`;
unverified models need an explicit override. README, guide editions and man page
regenerated.

The resume point. Written for an agent with no memory of the session that wrote
it. Update it every session (see `AGENTS.md`, rule 3).

## Rich final-output content (2026-12-12)

### Goal
The v9.10 specification names formatting, diagram and chart patterns for the
output documents. The canvas rendered prose, tables, code and math but no
diagram, chart, stat card or timeline.

### Done
- `gui/shared/pf-doc-style.js`: fence parsing, chart SVG (seven types), callout
  tones, document rendering; the static print CSS was regenerated.
- `gui/shared/pf-final-canvas.js`: chart, Mermaid, stats and timeline rendering;
  lazy Mermaid loader; exports carry the same content (chart as SVG, diagram as
  source + caption).
- Vendored `gui/shared/mermaid.min.js` + `mermaid.NOTICE`.
- CSP: `style-src 'self' 'unsafe-inline'`; `script-src` unchanged.
- Catalogue: `design/specs/archive/final_output_content_patterns_v1.md`.
- Guide bullet and all editions regenerated (reference, PDF, Markdown, man).

### Measured
- Browser: canvas opened with a line chart SVG, 3 stat cards, 2 timeline rows,
  a Mermaid flowchart and a warn callout; legend squares and labels are distinct.
- `tests/test_rich_output_blocks.py` (7) and the doc-style gates; full suite
  2,383 passed / 21 skipped.


### Installed live QA (2026-12-12)

Installed **9.10.73** from `releases/v9.10.73/`. The installed console at
`http://127.0.0.1:8765/` opened the shared canvas with:

- **previous patterns** — Temml math with LaTeX source, Python code, Lean 4
  gloss + source disclosure, a table and an inline SVG figure;
- **new patterns** — a line chart with legend, stat cards, a timeline, a Mermaid
  flowchart and a warn callout.

The Save / Print / PDF menus listed all four presets for Document, Poster and
Slides; **Preview** docked the style pane with the preset and format selectors
and a rendered cover. `/gui/shared/mermaid.min.js` served **200, 3,572,661
bytes**.

### Native window QA (2026-12-12)

`peerforge-adverge-coding-gui --url http://127.0.0.1:8765` opened a 1492x999
native window and exited **0** on close. The capture showed the header strip
(queue, spend, agents, health), the surface rail, Overview with the collapsed
Diagnostics disclosure, the inspector, and `Connection live`. Installed
**9.10.73** (`dpkg -l`, rc=0).

## Decision-model reads (2026-12-12)

`parse_answer()` discarded an answer whose domain was outside the product's
closed vocabulary; `decider-2B` names "math" for a proof prompt, so the whole
read was lost and every run used the keyword floor. An unknown domain is now
kept under `general` (routing stays conservative), recorded as
`domain_unknown`; intent/coverage/confidence are used. Live `understand()` →
`method=decision_model`, `model=decider-2B`, ~0.9 s. Gate:
`tests/test_query_understanding.py::test_an_off_vocabulary_domain_keeps_the_usable_read`.

### Pending
- None for this change; the residual register is in `OPEN_GAPS.md`.

### Verify
    cd development/code
    python3 -m pytest -q tests/test_rich_output_blocks.py tests/test_doc_style.py tests/test_doc_style_static.py tests/test_final_output_canvas.py
    python3 -m pytest -q

## Performance pass (2026-12-12)

Goal: take the transferable Ante lessons without splitting the package (P0
rejected). Done:

- **P2 compression.** `adverge/inference/chat.py` gzips a Messages body above
  16 KB for the Anthropic protocol endpoint; other endpoints are byte-identical.
  Gate: `tests/test_chat_transport.py`.
- **P3 incremental replay.** `snapshot_from_events()` replays a log once, then
  reads only appended bytes; replacement/truncation resets. Gate:
  `tests/test_runtime_surface.py` (three new cases).
- **P4** was already implemented (15 s SSE heartbeats; 90 s chat timeout).
- **P1** does not apply: no Tauri window here, and the Rust workspace already
  builds with fat LTO, stripped symbols and one codegen unit.

**Not done:** package rebuild/install (still 9.10.71). Pooling deferred because
`urllib` honours proxies and redirects and replacing it would change both.

## Design kit routing (2026-12-12)

Design tasks (carousel/flyer, website/landing/portfolio) get a bounded skill
block appended at ingress (`adverge/orchestrator/__init__.py` ->
`adverge/design_kit.loader.apply_to_task`). Pack: `adverge/design_kit/`
(rules.json, UNVIBE.md, FLYER_CAROUSEL.md, carousel-template.html), credit
Koladele Olaitan. Canonical archive lives in the research tree under
`design/data/design-kit/`. Gate: `tests/test_design_kit.py` (13 passed).

**Packages (2026-12-12, end of session).** All five sibling packages were
purged (`dpkg --purge`) and rebuilt, then **installed for live QA**: research
**9.10.89**, coding **9.10.73**, job-search **0.2.65**, supervisor **0.1.62**,
study **1.5.71** (`dpkg -i`, rc=0). Install with
`sudo dpkg -i releases/v9.10.73/peerforge-adverge-coding_9.10.73_*.deb` and
restart the unit.

## Package rebuild (2026-12-11)

`releases/work/peerforge-adverge-coding_9.10.70_all.deb` (77 MB,
`sha256 a4a85700…`) rebuilt from `c4bd681` and published at
`releases/v9.10.70/`; `sha256sum -c` passes. Installed. Coding has native
Rust libraries/CLIs but no native window, so native-GUI QA does not apply.

**Live QA.** `adverge.cli serve --port 8775` served `#/overview/home`; run facts,
diagnostics, runs table and inspector rendered, and `window.temml` /
`window.PFFinalCanvas` are present.

**Install.** Purged and reinstalled through `pkexec`; both `dpkg` calls returned
**0**. The coding service is active on `:8765`; the installed GUI reports
`9.10`. Installed `#/overview/home` rendered run facts, diagnostics, runs table
and inspector. **Full audit:** 1440/375 clean, no console errors; service
healthy, queue 0/100, agents 6/6. Open config gap: the unit reads
`/etc/peerforge/secrets.env`, not the operator file under `~/.config`, so the
console reports agent mode offline until keys are placed there.

The `## Mixed final-output content (2026-12-11)`, `## Lean IR service
(2026-12-11)`, `## Formal code rendering (2026-12-11)`, `## Checked-Lean
evaluation (2026-12-11)`, `## Settings six-section control (2026-12-11)` and
`## Local memory adoption (2026-12-11)` sections plus
`## Latest session — Run activity strip and default metrics (2026-12-11)` are
the current resume point. The first `## Pending`, the `## AutoSim console seam` section and the
verification-spine section are also current; the dated sections below are the
record.

## Checked-Lean evaluation (2026-12-11)

**Decision.** The Lean IR tool is not installed as a sidecar. Adopt only its
checked-state discipline: `phases/verify.py` now persists the proof adapter's
`state`, `verified`, `statement_checked`, `statement_matches`,
`receipt_present` and `reasons` under `proof`; `proof_all_passed` remains the
derived compatibility field.

**Why not the tool.** Four repos have no Lean artifact; coding has Lean fixtures
but the tool has no stable local service contract and would add Lean + GF to
every install. Harness-, interaction- and workflow-level wrapping were rejected
because none of them produces a formal claim, and a second checker would create
two authorities. Details: `docs/LEAN_IR_EVALUATION.md`.

**Evidence.** `tests/test_part381_spec.py` + `tests/test_verify_tristate.py` →
**35 passed**; full suite **2357 passed, 21 skipped**.

## Mixed final-output content (2026-12-11)

Cards render recursively: code, Lean with a `gloss`, and `math`. A `math` block
uses the vendored Temml renderer to produce MathML and keeps the LaTeX source in
a closed summary; without Temml it shows labelled LaTeX source. A Markdown
` ```math ` fence becomes a math block.

`tasks/<id>/lean_ir_map.json` maps an artifact path to a readings page;
`adverge/lean_ir_client.py` attaches the page text as `gloss` only to that exact
path. No mapping or a service outage leaves the source.

**Evidence.** Browser mixed canvas: 3 cards, 1 MathML node, Lean gloss visible,
Lean/LaTeX sources closed. Full suite is re-run after this change.

## Lean IR service (2026-12-11)

`scripts/lean_ir_service.py` is a loopback, stdlib-only service over the upstream
Lean IR Tool. It is project-scoped (one `ir.toml`, `Tables/`, compiled Lean
project), warms `reader.py --write --all`, caches `Readings/*.md` by a content
fingerprint, and serves `/health`, `/warm`, `/pages`, `/page`. It has no
arbitrary-Lean endpoint; no project is `not_configured`.

**Why.** The upstream tool cannot translate arbitrary Lean text; it needs the
project's own words and tables. The service removes repeated cold starts for a
configured project without inventing a reading.

**Evidence.** Upstream `examples/first` with GF 3.12 + Lean 4.36: `lake build`
passed; `reader.py --write --all` → **2/2 readings checked**, negative control
1/1 rejected, variant 1/1 accepted. `python3 -m pytest -q
tests/test_lean_ir_service.py` → **5 passed**. Full suite is re-run after this
change.

## Formal code rendering (2026-12-11)

**Done.** The final-output canvas labels formal code: `lean`/`lean4` → Lean 4,
`coq`/`v` → Coq, `isabelle`/`thy` → Isabelle, `agda` → Agda, `smt2`/`smt` →
SMT-LIB, `tla`/`tlaplus` → TLA+. A deliverable whose extension is `.lean`,
`.v`, `.thy`, `.agda`, `.smt2` or `.tla` is rendered as a labelled code block,
not a raw Markdown dump. Formal files under `final/` or `work/` are shown beside
the answer (64 KiB/8-file bounds); `final/stage_output.md` still wins over mtime,
so a newer proof cannot displace the answer. The label is a reading aid, not a
translation: when an English reading is present it leads and the source is
behind a summary; the IR Tool is not installed as a service, so no unverified
gloss is claimed.

**Evidence.** Browser `PFFinalCanvas.open` with a Lean fence →
`data-lang="lean"`, `data-lang-label="Lean 4"`; `node
scripts/ui_smoke_test.mjs` → 30/30; full suite **2357 passed, 21 skipped**.

## Settings six-section control (2026-12-11)

**Goal.** Close the two Settings smoke failures without weakening the
specification. Part 355 §355.4 fixes six sections; a seventh requires a Part
edit, so the section control cannot simply grow.

**Done.** The `agents` tab is no longer a section. Its editor is a closed
`Agent plan` disclosure under Providers, and `#/settings/agents` remains a route
alias that renders the editor. The connections card uses
`ctx.api.get("/connections")` instead of global `fetch`; the registry keeps
`agents` only as the alias the router needs.

**Evidence.** `node scripts/ui_smoke_test.mjs` → **30/30**;
`python3 -m pytest -q` → **2357 passed, 21 skipped**. Browser: six scope items,
the disclosure opens, and the old route renders the editor.

## Local memory adoption (2026-12-11)

**Adopted from deja-vu, not the binary.** `SelectiveMemoryLoader` now reads
`adverge/memory/MEMORY_INDEX.yaml` (state, confidence, category, up to six
notes) inside the existing 4096-token budget. The orchestrator writes
`memory_context.txt`; `spawn_agent` and `spawn_cli_agent` carry it as a fenced
`## Prior work context (repository memory)` block. No second retrieval pass.
The adopt/reject table is `docs/LOCAL_MEMORY.md`.

**Rejected:** the Go binary, 53-harness transcript indexing, runtime MCP/hooks,
SSH sync, blame/restore/TUI/stats, and a second `prior_work` reader that would
bypass the retrieval gate.

**Verification.** `tests/test_selective_memory_loader.py` passes (relevance,
category, confidence, superseded, cap, carry once, fenced, absent no-op). The
full suite is re-run after the change.

## Latest session — Run activity strip and default metrics (2026-12-11)

### Goal

Give a run start or open one always-visible evidence strip in the same frame, and
stop the default bands from carrying ledger/provider diagnostics beside the four
facts an operator acts on.

### Done

- **One renderer.** `PF.kit.runActivity` + `runActivityModel` in
  `gui/frontend/surfaces/surface-kit.js`: live/idle dot, state word, run id,
  elapsed clock (`data-run-clock`), `n/m` phases with the current stage, and the
  newest three events. `PF.kit.updateRunClocks(host)` ticks the clock once a
  second from the same status fact.
- **Work.** The strip is directly under the composer (`composerActivity()`) and
  at the top of the run detail (`activityDock()`). A submit sets
  `state.starting`/`startingAt` and paints `Starting — waiting for the first
  event…` before `ctx.api.submit`. A run already active on load is read through
  the existing status route and event stream.
- **Runs.** The detail mounts the same strip; a live/queued run starts its own
  event stream and re-reads the status route on run/phase events. It settles in
  place when there is no terminal event.
- **Metrics.** Overview keeps health/queue/spend/reviews; Work's run band keeps
  status/phases/cost/checks; Cost keeps tokens/spend/budget/remaining. The
  remaining counts are in one collapsed native `<details>` labelled
  **Diagnostics**. Activity (observability) and the Quality summary are unchanged.
- **CSS.** Token-only additions in `shell/shell.css` for the strip states, clock,
  and diagnostics; the existing global reduced-motion rules cover the one pulse.
- **Guide.** The narrative source `docs/user-guide/index.html` now describes the
  strip (Work/Runs) and the four-fact + Diagnostics default. Regenerated the
  shipped editions with the repo's scripts: `USER-GUIDE.md`, `user-guide.pdf`
  (25 pages, A4), `REFERENCE.md`, `reference.html`, `features.json`, `adverge.1`.
  No French edition exists in this repository.

### Verification

```sh
cd development/code
node --check gui/frontend/surfaces/surface-kit.js gui/frontend/surfaces/surface-work.js \
  gui/frontend/surfaces/surface-runs.js gui/frontend/surfaces/surface-overview.js \
  gui/frontend/surfaces/surface-cost.js
python3 -m pytest -q tests/test_run_activity_strip.py tests/test_work_activity_dock.py \
  tests/test_part374_ledger_chrome.py tests/test_part375_layout.py \
  tests/test_part379_ui.py tests/test_part362_design.py tests/test_part380_plural.py
python3 scripts/user_guide_contract.py --check
python3 scripts/user_guide_man.py --check
python3 scripts/user_guide_pdf.py --check
python3 scripts/qa_guide_breakpoints.py
node scripts/ui_smoke_test.mjs
```

Regeneration (source → shipped):

```sh
python3 scripts/user_guide_contract.py
python3 scripts/user_guide_man.py
python3 scripts/user_guide_pdf.py
```

Results: `node --check` 8/8; full suite **2357 passed, 21 skipped**; all three guide generators
`--check` OK; `qa_guide_breakpoints.py` 375/768/1440 PASS; PDF 25 pages, A4
(595.92 × 842.88 pts); UI smoke **30/30**. The two former Settings failures are
closed: connections reads `ctx.api.get("/connections")`, and the control lists
the specified six sections with the agent-plan editor under Providers.

### Pending / boundaries

- No backend "run already active" refusal exists; the queue accepts concurrent
  submissions, so the composer shows and links the active run instead of
  inventing a refusal.
- Runs' strip shows the event tail only while it has a stream; a terminal run
  says the tail is on the Work run page.
- No `.deb` was rebuilt; a release is a separate explicit action.

## Latest session — Handoff assurance policy (2026-12-10)

### Goal

Settle the context for future handoff-grade work before any implementation:
when a generated output deserves a PRD, when it does not, and how to keep the
new assurance layer from weakening the verification already in place. The
trigger was the five-way QA/PRD/spec audit, which found real defects but would
become noise if applied to every script.

### Tasks completed

- Wrote `design/prd/HANDOFF_ASSURANCE_PLAN.md`: strong pre-code PRD, partial
  post-code audit (not a second PRD), none for scripts/no-consumer outputs.
- Added the “additive, never substitutive” rule: the overlay cannot waive,
  replace or downgrade any existing check, including sub-output/sub-agent
  checks.
- Linked the plan from the PRD and registered it as OPEN in `docs/OPEN_GAPS.md`.
- **Pilot implemented:** `adverge/handoff.py` + `scripts/handoff.py` (`tier`,
  `init`, `seal`, `audit`) and `tests/test_handoff.py` (14 tests). It refuses
  code/source inputs, seals the manifest, freezes the PRD and audits evidence/
  sections.
- The pilot does **not** generate a PRD with a model and has no run flag or
  opt-in checkbox. No new mode, no new dependency, no `.deb`.
- Sequential-chain source behaviour: five fake-harness tests pass. The live
  multi-step provider hang is accepted as a host/provider limitation, not a
  source defect. The 275 declared-not-built paths remain an inventory, not
  release blockers.
- **Read-only visibility:** result/artefacts carry `handoff`, the final reader
  shows a Handoff callout and `HANDOFF_PRD.md` link, the Plan shows the
  `handoff` step, and Activity carries the handoff events.
- **Pilot exercised once** (partial self-dogfood): `design/prd/HANDOFF_PILOT_LOG.md`.
  It found a real audit false positive — a backticked `[inferred]` mention was
  rejected as unresolved. Manual computer-use QA then found the final reader
  was not receiving the handoff data (it read only the artefacts payload); the
  result/artefacts payloads and reader were wired. Verified at 1440 and 375:
  callout, Open-file link, Plan row and Activity events. Full suite:
  **2331 passed / 21 skipped**.

### Tasks in progress

None. This is a documentation/design session.

### Tasks pending

None for handoff. The run flag/opt-in checkbox is deferred by decision until a
fresh-application pilot; the default remains no PRD for one-off outputs and no
generated specification.

### How to resume

Read `design/prd/HANDOFF_ASSURANCE_PLAN.md` first, then PRD §10.1 and
`docs/OPEN_GAPS.md`. The CLI pilot and read-only visibility exist; there is
**no** run flag or opt-in checkbox yet. Run `python3 -m pytest -q tests/test_handoff.py`
(14 tests) and read `design/prd/HANDOFF_PILOT_LOG.md`. Try
`python3 scripts/handoff.py tier --consumer next-agent --phase pre-code
--intent-complete`. The existing verification stack remains mandatory regardless
of tier.

## Latest session — Agent-Executable PRD and staged manual QA (2026-12-10)

### Goal

Write a per-repo PRD that an agent can execute without guessing, then use it to
run the manual QA the repository's `AGENTS.md` requires from a staged copy.

### Tasks completed

- Authored `design/prd/AGENT_EXECUTABLE_PRD.md`: protocol, exact API/run/
  queue/auth contracts, UI state matrix, budgets, Gherkin, scorecard,
  milestones, reproduction and gap register.
- Ran `scripts/stage_production.py --check`: 1962 files.
- Drove the staged FastAPI server: health/modes/schema 200; no-key run 401;
  empty body 422; a probe run reached `winner_selected`, `/api/v3/result/<id>`
  returned output, 2 artifacts and a non-empty `task_plan`; shell routes were
  375-clean; native print 4 pages A4. **Fix pass:** `qa_guide_breakpoints.py` passes the guide at 375/768/1440.
- Full suite: **2317 passed / 21 skipped**.

### Tasks in progress

None.

### Tasks pending

- **Installed:** `peerforge-adverge-coding` 9.10.70 rebuilt from `5855503` and installed 2026-12-11; `releases/work/peerforge-adverge-coding_9.10.70_*.deb`, sha256 `c34574d71217c106356ff051ba2d835b7c04abaaa51470b3bd88157ce0da62a7`.

### How to resume

Read `design/prd/AGENT_EXECUTABLE_PRD.md`, then this file and
`docs/OPEN_GAPS.md`. Suite: `cd development/code && python3 -m pytest -q`.
Stage: `python3 scripts/stage_production.py --check`; serve:
`ADVERGE_API_KEY=... python3 -m adverge.cli serve --port 8766`.

## Latest session — task plan, ArtCraft, SNU and the optimization profile (2026-12-10)

### Goal

The task route described what the prompt meant but not the work the run would do.
This session turned it into a tracked plan, named the skills/tools/services each
step needs, measured the installed pool, and put the locally installed ArtCraft
deterministic suite to work. It also added SNU and the Optimization Bootcamp
profile signal to coding's search/matching inputs.

### Tasks completed

| task | evidence |
|---|---|
| plan engine | `adverge/task_plan.py`: ordered steps from the route, required skills/tools/services, measured catalog (`adverge/task_catalog.json`), coverage, evidence-bound tracking; `tasks/<id>/task_plan.json` + `result["task_plan"]` |
| tracking rules | a stage uses a recorded per-stage ledger when present, else `stages_completed`; `verify` only after a verifier ran; skills of completed steps are used, tools/services only on their own result; `not_observed` is named |
| ArtCraft adapter | `adverge/artcraft.py`: 17 apps measured; PdfCraft allowlisted verbs with roots; stdio MCP `tools/list`/`tools/call` |
| ArtCraft CLI | `scripts/artcraft.py`: probe, info, text, check, audit, render, combine, tools, call |
| PDF generation and verification | WordCraft converts the final Markdown to PDF; PdfCraft `info` + `check` verifies it. Measured 25-page user guide and MCP `doc_open` |
| reader surface | shared canvas **Plan** tab; research route-details block; `qa_task_plan_pane.py` pass |
| SNU / profile | The plan is wired into this reader; the optimization/SNU slices are in the sibling repos that own them. |
| full suite | **2317 passed / 21 skipped** |
| docs | README, user-guide source + generated Markdown/PDF/man, architecture, decision record, Mermaid `flowchart` + ASCII twin, OPEN_GAPS, HANDOFF |

### In progress

None. The tree is clean and the suite is green.

### Pending

1. None from this pass. DesignCraft/DeckCraft/VectorCraft remain explicit-call tools; WordCraft and PdfCraft are automatic. A `.deb` release/install is a separate explicit action, not an open defect.

### How to resume

```sh
cd development/code
python3 -m pytest -q tests/test_task_plan.py tests/test_artcraft.py
python3 scripts/task_plan.py show tasks/<id>
python3 scripts/artcraft.py probe
python3 scripts/artcraft.py info docs/user-guide/user-guide.pdf --read-root .
python3 scripts/qa_task_plan_pane.py        # canvas products
python3 -m pytest -q                        # 2317 passed / 21 skipped
```

Read, in this order: `design/specs/archive/task_understanding_and_artcraft_v1.md`,
`adverge/task_plan.py`, `adverge/task_catalog.json`, `adverge/artcraft.py`, the
orchestrator's task-plan block, and the reader's Plan tab. Traps: the plan is
evidence, not a gate; a declared-but-absent provider must stay a missing row; a
completed mode is not proof that `verify` ran; ArtCraft processes are one-call
and terminated; paths are confined to the roots given.

## Latest session — one-sheet poster fit and the reader readout (2026-12-10)

### Goal

A long report printed as an A2 poster spilled to a second sheet; the reader
warned but did not fix it. This session made the poster fit one sheet in the
shared engine and rebuilt the generated print stylesheets that coding's strict
CSP serves.

### Tasks completed

| task | evidence |
|---|---|
| measured poster fit | `gui/shared/pf-doc-style.js`: builder estimate seeds `--poster-fit` (calibrated 0.80, target 564 mm); the pane binary-searches the largest measured fit (floor 0.55) and names the scale in the status |
| poster geometry | `tests/test_doc_style.py` → 13 passed + 1 skipped; long fixture `fit 0.863`; 400-paragraph floor 0.55; short poster no fit style |
| strict-CSP CSS | `node scripts/build_doc_print_css.mjs` rewrote 12 stylesheets; the four poster files carry the fit rules |
| real print path | `python3 scripts/qa_doc_styles.py --out /tmp/qa-coding-fit` → 12/12 PDFs, every poster 1 page |
| pane QA | `python3 scripts/qa_doc_style_pane.py` → pass |
| **native print** | `scripts/qa_native_print.py` → WebKitGTK printed the document to a 4-page A4 PDF with the title |
| **image embedding** | `buildPptx` embeds data-URL and pane-fetched images as `ppt/media/image1.png`; video/animation/SVG remain named |
| full suite | **2302 passed / 21 skipped** |
| docs | README, user-guide source + generated Markdown/PDF/man, decision record, OPEN_GAPS, HANDOFF |

### In progress

None. The tree is clean and the suite is green.

### Pending

1. Keep the style presets honest; no vendor style guide exists to re-ground them.
2. Audio/video/SVG embedding in `.pptx`: images are embedded; the other media stay named unless a real deck needs them.
3. Rebuild and install the `.deb` only if a release is wanted; this pass is source-only.

### How to resume

```sh
cd development/code
python3 -m pytest -q tests/test_doc_style.py tests/test_doc_style_static.py
node scripts/build_doc_print_css.mjs
python3 scripts/qa_doc_styles.py --out /tmp/qa-doc-styles
python3 scripts/qa_doc_style_pane.py
python3 scripts/qa_native_print.py --out /tmp/qa-native-print
python3 -m pytest -q                      # 2302 passed / 21 skipped
```

Read, in this order: `design/specs/archive/document_style_and_ui_adoption_v1.md`
(sections 5.2, 7, 9.3 and 11), `gui/shared/pf-doc-style.js` (`posterFitFor`,
`fitPoster`, `measure`), and `scripts/build_doc_print_css.mjs`. Traps: the
strict CSP serves the generated stylesheets, not the engine's inline CSS, so
regenerate after any engine CSS change; the builder's estimate is multiplied by
0.80 before the linear fit; the pane measures at 1 first so it can raise a
conservative fit.

## Latest session — document styles and the docked preview (2026-12-10)

> **Superseded in part.** The poster-stress item, the console drives, native
> print and image embedding were closed by the second-pass section above;
> audio/video/SVG `.pptx` media, the presets and the `.deb` still stand.

### Goal

The final-output reader could save Markdown/HTML/JSON and print, but every
product printed the same plain reader. The request was a GLM/Kimi-style side
view: four vendor-shaped design presets (generic, Claude, GLM, Kimi) across
three formats (A4 document, A2 poster, 16:9 slides), with Save/Print/PDF as
menus and a preview before anything is saved. The design constraint was the
product's own **one-overlay** canon, so the preview is a pane inside the
existing final-output dialog, not a second modal. The presets are design
tokens, not vendor harnesses: Claude is an observed design preset; GLM and Kimi
are inferred design presets; Generic is authored. The decision record is
`design/specs/archive/document_style_and_ui_adoption_v1.md`.

### Tasks completed

| task | evidence |
|---|---|
| shared engine `pf-doc-style.{js,css}` | 4 styles × 3 formats; safe markdown, `safeUrl`, SVG sanitiser, WCAG-checked tokens, CSS `@page` page numbers |
| shared canvas integration | Save / Print / PDF menus + Preview button; docked pane; the old flat controls remain when the engine is absent |
| editable `.pptx` | stdlib ZIP + OpenXML; text editable, media named and warned |
| tests | `tests/test_doc_style.py` + `tests/doc_style_harness.mjs`; 10 passed + 1 skipped (11 with python-pptx) in every repo |
| coding's strict CSP | `gui/shared/doc-print/` (12 generated stylesheets), `scripts/build_doc_print_css.mjs`, `tests/test_doc_style_static.py`; the live console preview loads one stylesheet and the cover uses Inter, not the browser default |
| live QA | `scripts/qa_doc_styles.py` 12/12 PDFs; `scripts/qa_doc_style_pane.py` pass in all four shared-canvas products |
| docs | README, user guide source + generated Markdown/PDF, man page, Mermaid `flowchart` + ASCII twin, decision record |
| full suite | **2299 passed / 21 skipped** |
| audit | purge audit 0; control-plane manifest PASS after reseal |

### In progress

None. The tree is clean and every suite is green.

### Pending

1. Drive the native-shell print path (the browser path is measured).
2. Embed media in the `.pptx` if a real deck needs it; the current warning is explicit.
3. Curate poster content or add a measured auto-fit for one-sheet posters.
4. Drive supervisor, job-search and study through their final-output modal (coding was driven live for the CSP; research's modal was driven live).
5. Keep the style presets honest: update the grounding label if a vendor publishes a guide.
6. Rebuild and install the `.deb` only if a release is wanted; this pass is source-only and the installed package predates it.

### How to resume

```sh
cd development/code
python3 -m pytest -q tests/test_doc_style.py tests/test_final_output_canvas.py
PYTHONPATH=/tmp/pptxlib python3 -m pytest -q tests/test_doc_style.py
python3 scripts/qa_doc_styles.py --out /tmp/qa-doc-styles
python3 scripts/qa_doc_style_pane.py
```

Read, in this order: `design/specs/archive/document_style_and_ui_adoption_v1.md`,
`gui/shared/pf-doc-style.js`, the canvas, and the user-guide
final-output section. Traps: the pane is not a modal (do not add a second
overlay); the style engine's `@page` sizes are explicit mm (the A2 keyword
falls back to Letter in Chromium); the vendor audit exemptions are exact paths,
not directories; the `.pptx` writer does not embed media.

## Goal and motivation

Keep this repository correct and usable across the four-root layout: one
directory per concern (`design/` specs and audits, `development/` source,
`production/` staging, `releases/` artifacts), with the test harness beside the
suite and no path resolved by the caller's working directory. The motivation is
that the previous layout named the application tree and the repository with the
same word, so a wrong path was invisible until it was run from somewhere else.

## Tasks completed

| task | evidence |
|---|---|
| four-root layout | root is `design/ development/ production/ releases/` plus `.git .github .gitignore README.md VERSION` |
| suite harness moved beside the suite | `cd development/code && pytest` → **2286 passed / 20 skipped** (2026-12-09, after the AutoSim console seam) |
| **AutoSim console seam** (2026-12-09) | `adverge/autosim_client.py`, four FastAPI routes in `gui/backend/main.py`, the Program discovery card in `surface-settings.js`, the task handoff; the shared broker is the research package's. `tests/test_autosim_client.py`, `tests/test_autosim_routes.py` (+ service/task) |
| root de-coupled from application paths | `tests/test_root_surface.py` (allowlist, no symlink, no historical name, no root harness) |
| control plane resealed | `--check` PASS, 18 files |
| **P4 derivation + data** (2026-12-08) | `adverge/hardware_envelope.py` + `adverge/hardware_recipe_table.json`, 32 tests: six tiers validate from `hanxiao/low-budget-high-performance` `catalog.json` @ `1a9add0`; $/M is derived, the unit is `output-token`, `--run-cost` prices a ledger; the RTX PRO 6000 ids are ×¼/×½/×1 |
| **Magnitude pattern slice** (2026-12-08) | `design/specs/archive/magnitude_pattern_adoption_v1.md` + `docs/diagrams/hardware_envelope.mmd`: Hardware envelope on Settings → Providers → Connections; `present()` is the only projection; unknown is not zero | `tests/test_hardware_envelope.py` (32), `tests/test_connections_shim.py` |
| **Magnitude interaction/state slice** (2026-12-08) | in-DOM dialogs replace every native confirm/alert/prompt; `adverge/run_contract.py` + `/api/v3/run-contract`; skeleton geometry on the hardware table | zero-native-dialog UI test, `tests/test_run_contract.py` |
| loopback key audit (2026-12-07) | the table in `OPEN_GAPS.md` § *Loopback key UX* |
| **surface matrix** (2026-12-07) | 9 screenshots in `docs/qa/2026-12-07-gui-matrix/coding/` (every surface module + the router fallback) and `tests/test_gui_matrix_manifest.py`, which fails when a surface has no shot |
| **engine-readiness message** (2026-12-07) | `GET /api/v3/agents` → `providers {ready,total,missing_keys}` (presence only); the work surface's Engine row names `ADVERGE_AGENT_MODE=http` when a provider is ready and the missing `api_key_env` when none is. 8 tests in `tests/test_part371_engine_readiness.py` |
| **register regenerable** (2026-12-07) | Part 340's declared test renamed to `tests/test_part340_scion.py` in both live spec copies (5 occurrences, archive byte-identical); `declared_not_built.py` regenerated (1,174 declared / 888 built / 6 absent); `harness_purge_audit.py` → **PASS, 0 active identifiers**; `CAPABILITIES.md` counts updated |
| **P4's data** (2026-12-08) | `adverge/hardware_recipe_table.json` transcribed from `hanxiao/low-budget-high-performance` `catalog.json` @ `1a9add0` (measured 2026-12-01..05); `--validate` green for all six; unit is `output-token`; `--run-cost` prices a ledger by stage; the RTX PRO 6000 ids are corrected to ×¼/×½/×1 |
| **surface dialogs and a UI-started run** (2026-12-08) | `docs/qa/2026-12-07-gui-matrix/coding/` rows 10–15: help drawer, provider/source/settings confirmations, and a live `swarm_solo` run in http mode (`b93ed12b…`: 718/914 tokens, $0.00035644, real final, 1/2 checks). `dialog-evidence.json` carries the exact confirm strings; `drive_matrix.py` is the committed driver |
| **two defects the live run found** (2026-12-08) | staging kept every `ledger/` out of the staged tree, including the `adverge/ledger` package → `ModuleNotFoundError`; Work's terminal artefact reload was nested inside `if (!state.artefacts)` → `NO OUTPUT FILE` for a completed run. Both fixed and pinned (`test_part371_deliverable.py::test_a_finished_run_reloads_its_files_even_after_an_earlier_read`) |
| package rebuilt after the last change | `releases/work/peerforge-adverge-coding_9.10.70_*.deb` built 2026-12-11 from `5855503`; sha256 `c34574d71217c106356ff051ba2d835b7c04abaaa51470b3bd88157ce0da62a7`; **installed** 2026-12-10 |

* `native/rust` builds `pf-cli`; its request line used to omit the `/api/v3`
prefix, so every `pf-cli get` returned 404 and the Python CLI silently fell
back to HTTP. Fixed and covered by 7 Rust unit tests.
* The Tauri window (`native-gui/window`) is a build target, not a shipped
binary here; the Python TUI on the same API is the tested native surface.

## Program artifact readiness (2026-12-09)

**Completed.** `adverge/program_artifact.py` and `scripts/program_artifact.py`
validate a readable program/simulation artifact — source hash/entrypoint,
equation-to-line ranges, unit-labelled parameters, assumptions, held-out split,
baseline/test metrics, lineage and declared execution evidence — without ever
executing or importing the candidate. 10 tests; no runtime path, route or UI
change. The final canvas already renders code/table/text; the receipt is a
sidecar. Decision record: `design/specs/archive/program_artifact_adoption_v1.md`;
contract: `docs/PROGRAM_ARTIFACT.md`.

**Pending.** None. AutoSim's program-search loop, candidate execution and
sandbox are rejected in the record: there are no physical datasets, no trusted
evaluator holding hidden targets and no kernel sandbox. They were not copied.

**Verify.** `cd development/code && python3 -m pytest -q tests/test_program_artifact.py`
and `python3 scripts/program_artifact.py validate artifacts/<id> --require-ready`.
The current full suite is **2240 passed / 20 skipped**.


## Efficiency gate (2026-12-09)

**Completed.** `adverge/efficiency_receipt.py` and `scripts/efficiency_receipt.py` read the existing
call ledger, result, final output and quality verdict; they write `efficiency.json`
only on request and compare a candidate with a baseline behind a quality gate.
8 tests; no runtime import, route or UI change. Decision record:
`design/specs/archive/efficiency_gate_adoption_v1.md`; contract: `docs/EFFICIENCY_GATE.md`.

**Pending.** None. The source's Tool Search/PTC, prefix-cache, compaction,
coordinator, perception, skills/plugins and model-pairing mechanisms are rejected
in the record because this repository has no matching surface; they were not copied.

**Verify.** `cd development/code && python3 -m pytest -q tests/test_efficiency_receipt.py`
and `python3 scripts/efficiency_receipt.py tasks/<id> [--baseline tasks/<other>]`.
The current full suite is **2240 passed / 20 skipped**.


## Latest session — verification spine (2026-12-09)

**Goal.** Evaluate the two sources the operator named — the poteto list of
concrete agent-engineering techniques and Google's Anneal (`google/anneal`,
`anneal.rs`: formal verification and optimisation of Rust in Lean 4) — against
what this repository already has, and adopt only what closes a real gap without
changing a working path. The evaluation, its seven perspectives and the rejected
patterns are `design/specs/archive/verification_spine_adoption_v1.md`; the register entry
is `docs/OPEN_GAPS.md` § *Verification spine (2026-12-09)*.

The attached image (the BrenBuilds/Neon after/before table) was examined after
the first pass: tests/ 1,645 -> 250, test lines 26,103 -> 4,790, dead legacy LOC
7,400 -> 0. Its ratios are rejected as targets in the record; the direction
(behaviour and safety over implementation-detail tests, no dead code) is what
this slice implements.

**Completed.**

| change | evidence |
|---|---|
| engine import-graph gate | `adverge/architecture/cycle_detector.py` + `tests/test_architecture_engine.py`; **0** module-scope cycles across 838 modules, and the scan must read more than 20. Deferred and `if TYPE_CHECKING:` imports are excluded; `from pkg import submodule` resolves to the submodule |
| contract properties | `tests/property/test_contract_properties.py`: 15 tests, 250 seeded trials over the lifecycle matrix and the envelope arithmetic |
| bounded mutation probe | `scripts/gate_mutation.py` + `tests/test_gate_mutation.py`: 3/3 registered mutations caught, control passed; the receipt names the commit and each exit code |
| fail-closed hardware read | `hardware_envelope.present()` carries the refusal for a missing, unreadable or non-JSON table; three module tests |
| terminal-final sentence | `run_contract.transition_allowed` states that a terminal state is final in both directions; the code already did this, the docstring did not. Behaviour unchanged; the five copies remain byte-identical |
| task-kind preflight on every mode | `run_pipeline` calls `task_kind.preflight` once, before the dispatcher; writes `task_kind.json`; carries `task_route` in the result. Advisory by default; `task_kind.preflight: "refuse"` is the only blocking config. `tests/test_route_plan.py` |
| guide evidence | The user-guide reference was regenerated with the whole-word matcher. |
| docs | `design/specs/archive/verification_spine_adoption_v1.md`, `docs/ARCHITECTURE.md` § *Verification spine*, `README.md`, `docs/OPEN_GAPS.md` |

**In progress.** Nothing. The tree is clean at this handoff.

**Pending.** None. The 86 `unsafe` Rust sites are FFI-boundary code and remain covered by `clippy`/`cargo test`/`cargo-deny`, not by Anneal.

**How to resume.**

```bash
cd development/code
python3 -m pytest -q                               # expect 2240 passed / 20 skipped
python3 scripts/control_plane_manifest.py --check  # expect 18 files, anchor head
python3 -m pytest -q tests/test_architecture_engine.py tests/property/test_contract_properties.py tests/test_gate_mutation.py
python3 scripts/gate_mutation.py --text
git -C .. status --porcelain                       # expect empty
```

Traps: the mutation probe copies `adverge/` to a temporary directory and never
edits the working tree; it asserts the imported package is the copy. The cycle
gate scopes to `adverge/` — `scripts/`, `src/` and the console trees are entry
points, not the engine graph. A new mutation entry needs a fixture-free test that
fails without the fix; the probe reports a drifted token instead of skipping it.
The guide reference is generated: run `python3 scripts/user_guide_contract.py` after any surface change; do not hand-edit the three artifacts.

## Latest session — manual QA across the five repositories (2026-12-08)

**Goal.** Drive the live consoles from `production/`, fix what the drive found,
and leave the registers, guides and package in step.

**Completed.**

| change | evidence |
|---|---|
| the local API key is written outside the application tree (`state_dir()`; the unit sets `/var/lib/peerforge-adverge-coding`) | `gui/backend/main.py`, `deploy/peerforge.service`; `dpkg-deb -c` finds no key file |
| a finished run updates in place: `run_finished` is a run-state event, artefacts reload, two delayed re-reads | `tests/test_part377_run_state_refresh.py` (3); live solo run: API `completed`, `final/stage_output.md` 538 B, 3 s, $0.0001 |
| the Guide has a back link; the three editions regenerated | `docs/user-guide/index.html`; `user_guide_*_ --check` |
| the final output has a reader: text on the deliverable + manifest, **View final output** in three places, a dialog with Download/Copy/Close, auto-open once per task | `tests/test_final_output_viewer.py`, `tests/test_part371_deliverable.py`; live solo run auto-opened |

**In progress.** Nothing. The QA slice is complete and the tree is clean.

**Pending.** Nothing in the slice; the two host notes (the venv lacks `gi`; a
user `adverge serve` keeps its key in the XDG state dir) are recorded as notes,
not gaps.

**How to resume.**

    cd development/code
    python3 -m pytest -q                    # 2180 passed / 20 skipped
    python3 scripts/control_plane_manifest.py --check
    python3 scripts/stage_production.py --check
    git -C .. status --porcelain            # empty

## Installed-package QA (2026-12-09)

Installed **9.10.68** showed the installed native client/service failing on a
root-owned `tasks.db` path and a trust preflight that omitted `blocked` files.
Fixed in `fcfd2bc`; full suite **2240 passed / 20 skipped**. The fixed
`9.10.69` package is built at
`releases/v9.10.69/peerforge-adverge-coding_9.10.69_all.deb` with sha256
`81a24126413f10b33b1a6cb440d0aaf6cdb33b2687fbed779f9ddb713c8b45a9` and is
**not installed**; reinstall needs root.

## AutoSim console seam (2026-12-09)

**Completed.** Coding now uses the host's one system broker (installed by the
research package: `/opt/peerforge-autosim`, `/var/lib/peerforge-autosim`, `:8795`,
user `peerforge`) and ships only the console seam:

* `adverge/autosim_client.py` — availability vs readiness, token resolution
  (system path first), application-name resolution, no token in a payload;
* four FastAPI routes in `gui/backend/main.py` under `/api/v3/autosim/*`
  (mutations behind `require_api_key`; a read never starts a search);
* the **Program discovery** card in Settings → Connections
  (`surface-settings.js`): form hidden until ready, paid-run warning, run list,
  separate-window viewer, **Write to Library**;
* `adverge/autosim_task.py` writes `result.json`, `final/stage_output.md`,
  `report.json` and `autosim.json`; `/api/v3/result/<task_id>` already reads the
  Markdown, so a completed run appears in Runs;
* `deploy/peerforge.service` exports
  `PEERFORGE_AUTOSIM_APPS=/var/lib/peerforge/autosim/apps`;
  `packaging/systemd/peerforge-autosim.service` was **removed** — a second unit
  would compete for `:8795` and duplicate the runtime.

**Why no provisioner here.** The runtime is provisioned once by
`research: scripts/autosim_provision.py`; coding's `--check` equivalent is the
broker's `/health` and the card's readiness line.

**Release and installed QA.** `VERSION` is 9.10.70; the package is built,
published under `releases/v9.10.70/` (sha256 `0b6e306b…`), and installed on
2026-12-10. The service is active on `:8765`; `GET /api/v3/autosim/status` →
`available: true`, `ready: true`, `token_source: "system broker"`, the shared
`damped-wave` app. The card renders (screenshot
`docs/qa/2026-12-10-autosim/coding-settings-connections.png`), **Write to
Library** wrote `autosim-run-5d12a045`, and `GET /api/v3/result/autosim-run-5d12a045`
returns the report with the viewer link.

**Housekeeping (2026-12-10):** the architecture document and a new Mermaid
`sequenceDiagram` (`docs/diagrams/autosim-discovery.mmd`) describe the shared
broker and the seam; re-staged `production/` (build-shaped: runtime trees only)
and drove the staged copy against a fake runtime — 14/14 checks.

**Verify.** `cd development/code && python3 -m pytest -q tests/test_autosim_*`
and `curl -s http://127.0.0.1:8795/health`.

## In progress

Nothing. The tree is clean and the suite is green at this handoff.

## Pending

The dialogs, the UI-started run and P4's data are closed with the evidence
above. The Magnitude interaction/state rows are also closed: zero native
dialogs, one run contract with a read-only route, and skeleton geometry on the
hardware table. P5/P6 are not coding work.

**Closed in this pass.** The console's offline state is no longer a sentence
that sends the operator to the wrong variable: the Engine row distinguishes "a
provider is ready, set `ADVERGE_AGENT_MODE=http`" from "no provider key — set
<NAME>" using a presence-only readiness read. The register-vs-spec conflict is
resolved by a spec rename (both copies), so `declared_not_built.py` can be
regenerated and `harness_purge_audit.py` passes.

## Next session — no open work

The plan's Step 7/8 rows are closed here. Coding remains the reference
implementation for the shim (`gui/backend/main.py` plus
`tests/test_connections_shim.py`). If a new session starts, read this file and
`OPEN_GAPS.md`; start from a spec item, not from the old plan's queue.

Re-run the live UI evidence with:

    python3 scripts/stage_production.py --check
    cd production/code
    ADVERGE_STATE_DIR=/tmp/coding-qa-state ADVERGE_AGENT_MODE=http \
      ADVERGE_LEDGER_DIR=/tmp/coding-qa-state/ledger \
      python3 -m uvicorn gui.backend.main:app --host 127.0.0.1 --port 8765
    python3 docs/qa/2026-12-07-gui-matrix/coding/drive_matrix.py --all --live-run

## Traps this session cost time on

* **`docs/declared_not_built.json` is generated, but its counts are gated from
  two directions.** `scripts/declared_not_built.py --check` fails on a *stale*
  entry (a declared path that now exists), `tests/test_docs_claims.py` fails when
  `built_as_named + not_built != declared_paths` or when `docs/CAPABILITIES.md`
  states different numbers, and `scripts/harness_purge_audit.py` fails when the
  register carries a purged vendor token anywhere in its text.
* **The register is regenerable now.** The live spec's Part 340 used to declare
  a test path carrying a purged vendor segment, so a full regeneration wrote
  that path into the register and the purge audit failed on it. Both spec copies
  now declare `tests/test_part340_scion.py` (same file, renamed; a spec change),
  `scripts/declared_not_built.py` was regenerated from it, and
  `scripts/harness_purge_audit.py` reports **0 active identifiers**. Do not
  reintroduce the vendor segment in a declared path.
* **`scripts/user_guide_contract.py` / `_man` / `_pdf` are all gates.** Adding a
  file under `tests/` changes the declared-vs-built register; adding a route
  changes the reference, the man page and the PDF.

## How to resume

    cd development/code
    python3 -m pytest -q                  # expect 2159 passed / 20 skipped
    python3 scripts/control_plane_manifest.py --check   # expect the HEAD anchor
    git -C .. status --porcelain          # expect empty

Read `AGENTS.md` first, then this file, then `docs/OPEN_GAPS.md`. The traps that
cost time in the migration are in the repository's register; the short version:

* run pytest from `development/code`, never from the checkout root (a stray run
  creates `.pytest_cache` at the root, which `test_root_surface.py` fails on);
* a module gets one root — `app_root()` for shipped files, `checkout_root()` for
  the repository;
* never edit a specification-fenced fixture; run it from a scratch root that
  exposes both trees.

## Latest session — sequential chain semantics (2026-12-06)

**Goal.** `swarm_sequential` lengthens a chain to raise quality; it is not a
contest between harnesses. The session removed the false "winner" claim and made
the chain survive a failed step.

**Completed.**

| change | where |
|---|---|
| `result.winner` is `null`; `result.promoted` carries step / agent / ref / commit / reason | `adverge/runner/chain.py` |
| a failed step is skipped; the last usable step is promoted | same |
| every step failed → status `failed`, no `final/stage_output.md` | same |
| a relative `tasks` base is application-relative (chain, dispatcher, CLI) | `chain.py`, `orchestrator`, `cli.py` |
| `--task`, because `--sequence` consumes the positional description | CLI |
| `magnitude` as a fifth local engine | `scripts/local_engine_selection.py` (+ discovery/catalog where present) |
| diagram of the chain | `assets/diagrams/sequential_chain.mmd` |

**In progress.** Nothing; the tree is clean at this handoff.

**Pending.** The AC matrix in the repositories that have not run it, a file upload
and a composer submit driven through the UI, and the P2–P6 proposals in the
research register.

**How to resume.**

    cd development/code
    python3 -m pytest -q                      # expect 2098 passed / 20 skipped
    python3 scripts/control_plane_manifest.py --check
    git -C .. status --porcelain              # expect empty

Read `AGENTS.md` first (folder contract + session protocol), then this file, then
`docs/OPEN_GAPS.md`. The chain's rules are in the "Sequential chain and local
engines" section there; the code comments in `_answer_step` and `_finalise` state
the promotion rules and why a failed step is never promoted.

**Measured at this commit:** 2097 passed / 20 skipped (eaa27d2).

## Latest session — the refusal path and the retest (2026-12-07)

**Goal.** Remove the last write that called an aborted chain's accepted step a
`winner`, and re-establish the suite count after the chain changes.

**Completed.** `_refusal_result` now writes `result.promoted` for an abort after
accepted work, never `result.winner`; coding's self-healing file gained the
abort-after-work test. The full suite is **2098 passed / 20 skipped**.

**In progress.** Nothing; the tree is clean.

**Pending.** The full GUI matrix and the console's offline provider state; P2–P6.
The AC matrix is closed.

**How to resume.**

    cd development/code
    python3 -m pytest -q                      # expect 2098 passed / 20 skipped
    python3 scripts/control_plane_manifest.py --check
    git -C .. status --porcelain              # expect empty

**Measured at this commit:** 2098 passed / 20 skipped (43e9d9f).

## Latest session — P2/P3: the shim and the Connections panel (2026-12-07)

**Goal.** Make the console connectable: an OpenAI-compatible endpoint and one
screen that shows the model, the declared command per harness and the shim URL.

**Completed.** `GET /api/v3/models` and `POST /api/v3/chat/completions` over the
provider seam, auth-gated on the completion call and normalised to the OpenAI
envelope. `GET /api/v3/connections` feeds the Connections panel on Settings →
Providers (the closed frontend inventory and the 7-sub surface cap forbid a new
file or tab). The tree has no provider record, so the panel says `No model is
configured` rather than inventing one; the harness commands and config paths are
still shown. Tests: `tests/test_connections_shim.py`; suite **2105 / 20**.

**In progress.** Nothing; the tree is clean.

**Pending.** P4–P6; the full GUI matrix; the console's offline provider state
(OPEN_GAPS open #2).

**How to resume.**

    cd development/code
    python3 -m pytest -q                      # expect 2105 passed / 20 skipped
    python3 scripts/control_plane_manifest.py --check
    git -C .. status --porcelain              # expect empty

**Measured at this commit:** 2105 passed / 20 skipped.

## 2026-12-08 — final-output canvas and the route plan

**Goal.** The four products' final-output reader was a plain `<pre>` with
Download/Copy: no media, no coupled viewer, no per-item save, no print, no
pipeline strip, no terminal log, no findings/activity/gaps panes. And a run
needed a recorded answer to "what kind of task is this, which of *our* sources
apply?" so a prompt outside the product's domain does not get the whole
catalogue applied to it.

**Done.** The shared `pf-final-canvas` (rich content, inline media, coupled
viewer with per-item save, md/html/json save, print, pipeline strip, terminal
log with LIVE/IDLE, three-pane tabs) is wired into `gui/frontend/surfaces/surface-work.js` `finalCanvasModel()`, with the
old dialog kept as the fallback. `adverge/phases/route_plan.py` writes the route record and is
attached to `task_kind.preflight`/`record`; out-of-domain returns no sources.
Diagrams: `assets/diagrams/final_output_canvas.*` and `prompt_routing.*`.

**In progress.** Nothing.

**Done (later 2026-12-08).** PART 427 records the canvas and the task route in
the live spec (archive byte-identical, gate and baselines moved); the canvas
header now says it is one design copied, not a runtime dependency; print was
driven in Chromium (answer present, app chrome hidden).

**Pending (audited 2026-12-09).** The preflight is done for every mode; the
native-shell print is a host smoke test, not a product gap (the reference modal
was proven by the 2026-12-08 Chrome PDF); the old dialog is the deliberate
fallback, not a merge target (the four canvas copies are byte-identical). The one
remaining item is the routing gold set, still four cases.

**How to resume.**

    cd development/code
    python3 -m pytest -q tests/test_route_plan.py tests/test_final_output_canvas.py
    python3 -m pytest -q                       # expect 2180 passed / 20 skipped
    git status --porcelain                     # expect empty

## 2026-12-08 — removed hosted model, local-only routing

**Done.** `google/gemma-4-31b-it:free` and `pplx-decider-v1.3:free` are removed
from the shared policy, the free pool, provider defaults, scripts, client and
docs. The five `local_model_policy.json` copies are byte-identical at SHA
`4687715c…`; `config/shared_manifest.json` was rebuilt from the research tree and
validates clean. A per-repository gate scans the shipped surfaces
(`tests/test_no_removed_models.py`). Version: 9.10.65.

**Pending.** A future shared-artefact edit must rebuild the manifest with
`scripts/shared_artefact.py build` in research, never hand-edit it.

**How to resume.**

    cd development/code
    python3 -m pytest -q tests/test_no_removed_models.py
    python3 scripts/shared_artefact.py check --manifest config/shared_manifest.json

## 2026-12-08 — query understanding in this product

**Done.** `adverge/phases/query_understanding.py` + `decision_models.py` read
every prompt before a mode dispatches: deterministic subject keywords, the
ranked local chain (`decider-2B`, `minicpm5-2b:q4`), the binary `d1-2B --ask`
subject probe, and a search brief. The run writes
`tasks/<id>/query_understanding.json` and returns `query_understanding` in its
result. No cloud decision model. `tests/test_query_understanding.py` (5); the
suite disables the models with `PEERFORGE_QUERY_UNDERSTANDING=off` so it never
depends on a host Ollama.

**Closed (2026-12-21).** Short subject keywords now match whole words plus
simple plurals; longer keywords keep prefix-stem matching. Added the missing
`business` keywords and language/software vocabulary.
`tests/test_query_understanding.py` → 13 passed.

## UI copy pass (2026-12-12)

Trimmed surface notes and provider/settings tooltips; updated four tests that pinned the
old strings. Suite: **2384 passed, 21 skipped**. Nothing open.

**Update:** rebuilt at the same version after the UI-copy pass and installed (`dpkg -i` rc=0); installed payload verified by grep.

**Update 2:** copy + annotation pass. Eight help-drawer paragraphs and the Settings boundary
string cut; all 8 figures (24 labels) rewritten and moved to the margins (pins + red arrows,
9 px). Suite **2384 passed, 21 skipped**. Artifact rebuilt at the same version.

**Update 3 — purge/install + installed QA.** Purged all five, rebuilt, reinstalled
(`peerforge-adverge-coding 9.10.73`, `sha256 b516ae529180`). Installed app QA: Overview lede `What can run, is running, needs you.`; help-drawer paragraphs cut. Services: `peerforge-adverge-coding.service` active; `http://127.0.0.1:8765/#/overview/home` → 200.
## Ante harness (2026-12-12)

`ante` is the seventh harness in the pool. The roster tuple, `agents.yaml`,
`config.json`, the provider surfaces and the AC mode pools all include it, so no
surface lists six while another lists seven.

`ante --output-format json -p …` answered `OK` headless in ~2 s; the adapter
filters the JSON event stream to its `AgentMessage` so the draft is the answer,
not the envelope.



## Final state (2026-12-13)

| check | result |
|---|---|
| version | `9.10.82` — installed equals the newest published `releases/v*`, checksum verified |
| build stamp | `BUILD_INFO.json` `dirty:false` naming the commit the artifact was built from |
| suite | 2,402 passed, 22 skipped |
| register | `OPEN_GAPS.md` → *Closeout (2026-12-13)*: nothing open; six carried items closed with evidence, accepted, or stated as the operator's act |
| live QA | installed app re-driven on 2026-12-13 — row below |
| installed surface | `:8765` 200; `Overview · home`, build stamp `b820a92` `dirty:false` |

## Query-understanding keyword floor hardening (2026-12-21)

Short keywords (≤4 chars) now match whole words plus simple plurals; longer
keywords keep prefix-stem matching. Added `business` keywords and software
language vocabulary. `tests/test_query_understanding.py` → 13 passed.

## Swarm topology controls and parallel-path reconciliation (2026-12-22)

`parallel_paths` duplicates the full roster into branch A (`complete`) and
branch B (`mesh`) with branch-isolated critique/revision and same-member
reconciliation. Web composer, `adverge run --topology`, and the TUI composer
(topology focus field) carry/validate it. Tests: topology 9 passed; coding
mode suites 22 passed; coding TUI suites 106 passed.

## Dynamic control accessible names (2026-12-22)

`K.button` accepts `ariaLabel`; provider, routing, AutoSim, recipe-copy and
review/withdraw controls now carry context-aware names. UI/design/invariant
suite: 134 passed.

## Swarm scaling literature learnings (2026-12-22)

Added shared `adverge/swarm/scaling.py` (Ord power-law scaling and guidance)
and bounded `SwarmStream.read_since` cursor reads; documented meta-harness
boundaries. `tests/test_swarm_scaling.py`: 5 passed. Added shared
`adverge/swarm/blackboard.py` primitive and tests; decision: PhasePlan engines
  do not poll it by default (separate opt-in adapter if needed).
## Housekeeping, manual QA and full-suite closeout (2026-12-22)
Staged production copy verified (2138 files); Chromium manual QA selected `parallel_paths` in the Work composer topology selector; TUI/CLI snapshots passed. Fixed benchmark containment, activity-strip assertion, spec baselines/gate, SPEC_TIP and generated guides. Full suite: **2669 passed, 22 skipped**.
## TUI auto-resume and reconnect (2026-12-22)
Persist `composer_topology`/`selected_run_id`/`selected_run_status`; checkpoint changed state every 0.25s; auto-reattach active run stream after startup or service recovery; include fields in session replay. Regressions added; TUI suites **108 passed**.
## Engine auto-restart (2026-12-22)
Durable queue recovery requeues queued/running rows on service startup with `resume_from_handoff` (bounded 3 attempts), and `_run()` retries failed/error/exception results in-process with the same bound; schema migration adds `restart_count`. Tests: queue/lifespan/progress/TUI suites **137 passed**; full suite **2673 passed, 22 skipped**.
## Native prompt-first TUI redesign (2026-12-22)
Replaced the rail/focus/inspector renderer with the shared transcript-first shell, persistent bottom composer, compact header/footer and on-demand `Details` drawer; kept session auto-resume, stream reattach, queue auto-restart and all API boundaries. Updated design plan, help legend, READMEs and tests. **158 passed** across TUI/launcher suites; full suite **2673 passed, 22 skipped**.
## Prompt ownership and shared command grammar (2026-12-22)
Interactive coding TUI now enables prompt mode on a real TTY; typing from any surface switches to Work and composes immediately, `/` palette exposes common slash commands, `?` opens help, `:` opens palette, Ctrl-C exits. Shared prompt command catalog/parser/hint added; legacy shortcuts remain for non-TTY/fake and secondary paths. New prompt-mode test; TUI/packaging suites **123 passed**; full suite **2674 passed, 22 skipped**.


## Task-tree coordination, layered action monitor, budget reminders and mode-neutral Swarm Activity (2026-12-24)

**Goal.** Bring the coding harness the multi-agent team-scaling study improvements ported to the research sibling: five-table task-tree primitive, layered pre-spawn/offline action monitor, operator-armed time-remaining reminders, default-on existing-mode coordination with explicit opt-out, selectable `swarm_tasktree` mode over coding roster/routes/agent plan, role/route UI, mode-neutral Swarm Activity/Map and TUI/status awareness. Never copy/hardcode a study model/provider/harness name; use neutral "multi-agent team-scaling study" wording.

**Completed.**
- Core modules added: `adverge/swarm/task_tree.py`, `adverge/integrity/action_monitor.py`, `adverge/budget/limits.py`, `adverge/orchestration/task_coordination.py`, `adverge/observability/run_record.py`, `swarm_map.py`, `swarm_activity.py`; `adverge/membership/hook.py` gained atomic `write_blocked`/`read_blocked`.
- Wired: monitor into `adverge/phases/agent_spawner.py` (HTTP/offline + CLI spawn; config validated before spawn; team block writes `.blocked.json`) and task-tree mode; `RunBudget` + `TIME REMAINING` into task-tree mode and `swarm_phased`; `TaskTreeRun` into `swarm_convergence`, `swarm_phased`, `PatternRunner`, `PhaseRunner` (default-on; opt-out `coordination: false` or `{"task_tree": false}`; honest failure notes/releases; `coordination/board.json`); result.json saved by convergence/phased/tasktree.
- `swarm_tasktree` AC mode added in `adverge/modes/swarm_tasktree.py`, `modes/aliases.py`, `modes/registry.py`, `modes/__init__.py`, `orchestrator/__init__.py`, `subsystems/task_calibrator.py`, `adverge/config.json`, `config.schema.json`, backend `MODE_INFO`, `pf-registry.js`, composer/help/TUI. `adverge/agent_plan.py` resolves dynamic `lead` + `helper-1..N` roles, validates roles/save atomically, and returns Task Tree routes; mode refuses unrouted harnesses before board creation; explicit `lead`/`helpers`/`agents` compatibility retained; status/stop/cancel/resume and generic terminal result statuses (`parked`->blocked, `exhausted`->partial) handled via `run_contract`, backend status/result/stop, queue `has_result`.
- UI/API: `GET /api/v3/agent-plan` carries `routes`/`task_tree`; harness-status/routing/mappings carry `task_tree_roles`/`task_tree`; Settings Agents shows team size, lead/helper selects with two-slot swap, per-role route preview; Providers routing table has Task Tree role column/link; Runs Graph has bounded Swarm Activity panel; routes `/api/v3/runs/swarm-activity`, `/api/v3/runs/swarm-map`, `/api/v3/observability/swarm-activity`; no secrets exposed; no innerHTML.
- TUI: task-tree lane from status/result, mode-phase line from mode plan flags, generic terminal statuses for stop/recovery, composer recognises mode.
- Docs/diagrams/guides/spec/manifest: updated both READMEs, ARCHITECTURE, MODE_NAMING, SWARM_TOPOLOGIES, AGENT_PLAN, USER-RUNBOOK, POC_MAP, harness_trust, modes; added `docs/swarm_tasktree.md`, neutral `docs/learnings/swarm-team-scaling-learnings.md`, two Mermaid `flowchart` `.mmd` diagrams; updated architect SVGs and public `readme-architecture.svg` (also fixed pre-existing malformed attribute, XML now validates); regenerated guide contract/man/PDF with coding scripts; appended spec **PART 433** (`INV-5834..5843`, `CHK-1154..1162`, next free PART 434 / INV-5844 / CHK-1163) with archive byte-identical, `scripts/spec/resync_complete.py` added, `SPEC_TIP`/`spec_gate.json`/baseline JSONs updated.
- Tests: added `test_swarm_task_tree.py`, `test_action_monitor.py`, `test_budget_reminders.py`, `test_task_coordination.py`, `test_swarm_tasktree_mode.py`, `test_tasktree_roles_routing_ui.py` (+ DOM harness), `test_swarm_activity.py`, `test_visualization_robustness.py`, `test_part433_spec.py`; updated mode-count/registry/API tests.

**Measured evidence (commit `ce9c01f`; docs closeout follows on `main`).**
- Focused batches: new suites **16 passed** (`task_tree`/`action_monitor`/`budget`), **5 passed** (`task_coordination`), **8 passed** (`swarm_tasktree_mode`), **6 passed** (`tasktree_roles_routing_ui`), **6 passed** (`swarm_activity`), **3 passed** (`visualization_robustness`), **4 passed** (`part433_spec`); modes/stage/plural/harness-trust/skeleton regression **144 passed**; TUI+agent-plan+new suites **180 passed**.
- Full suite after code + generated guides: `cd development/code && python3 -m pytest -q` -> **2726 passed, 22 skipped in 262.28s**.
- Guides: `python3 scripts/user_guide_contract.py --check && python3 scripts/user_guide_man.py --check && python3 scripts/user_guide_pdf.py --check` -> clean.
- Spec: `python3 scripts/spec/resync_complete.py --check` -> archive synced; `cmp` live/archive -> identical; `tests/test_spec_gate.py` -> 7 passed; `tests/test_part433_spec.py` -> 4 passed.
- UI contract: `python3 scripts/verify_ui_contract.py --strict` -> all PASS.
- Control plane: `python3 scripts/control_plane_manifest.py --write` after code commit then amended; `--check` -> PASS (18 files, anchor head).
- Neutral wording: no study model/provider/harness name configured or hardcoded in new code/docs/tests; neutral multi-agent team-scaling study wording used.

**In progress.** Nothing; worktree clean. Code+manifest commit `ce9c01f`; docs closeout commit on `main` after the OPEN_GAPS/HANDOFF update.

**Pending / boundaries.** No external CLI tool inspection beyond prompt/argv; helper calls sequential; existing-mode coordination observational/default-on with opt-out; coding has no French guide edition / complete-copy fence table (checked; archive-sync script added); no push, rebuild, release, install, tag or remote change performed.

**How to resume.**
```bash
cd development/code
python3 -m pytest -q                    # expect 2726 passed, 22 skipped
python3 scripts/control_plane_manifest.py --check
python3 scripts/spec/resync_complete.py --check
python3 scripts/user_guide_contract.py --check && python3 scripts/user_guide_man.py --check && python3 scripts/user_guide_pdf.py --check
git status --porcelain                  # expect empty
```
Read first: `docs/swarm_tasktree.md`, `docs/learnings/swarm-team-scaling-learnings.md`, `docs/ARCHITECTURE.md`, `docs/OPEN_GAPS.md`, `docs/handoffs/HANDOFF.md`. Traps: `scripts/control_plane_manifest.py --write` must run after a commit and then be amended (manifest is anchored to HEAD); do not add a new frontend JS file (closed 33-file inventory); do not edit the live spec without syncing the archive (use `scripts/spec/resync_complete.py`) and updating `docs/SPEC_TIP.md` + spec-gate baselines.

## Literature provenance (2026-12-26)

- **Goal:** add citation verification and provenance-verified benchmark/eval dataset curation to the coding app.
- **Done:** portable `adverge/literature/` package (citation audit, schema-first dataset curation, guarded fetch, bounded state store, shared JSON/base64 handlers); local CLI `literature`; authenticated `/api/v3/literature/*` API routes; docs/README/ARCHITECTURE/AGENTS updates; tests `test_literature_citations.py`, `test_literature_datasets.py`, `test_literature_integration.py` pass.
- **In progress:** none.
- **Pending:** dedicated console UI panel if operators want a browser picker; optional live metadata/model judge QA (requires network/configured provider).
- **Resume:** run the three literature test files in `development/code`; read `docs/literature_provenance.md` and `gui/backend/literature_routes.py`; state root resolves via `ADVERGE_STATE_DIR` or `PF_LITERATURE_ROOT`.

## Adversarial code review (2026-12-26)

- **Goal:** adopt the ASDLC adversarial-code-review pattern as a fail-closed spec/diff gate while retaining existing critique/reviewer/orchestration/topology machinery.
- **Done:** portable `adverge/adversarial/` (contract extraction + deterministic negation/path/test/size checks, parallel read-only critic lanes, moderator dedupe, provenance separation, harness-neutral `--critic lane=COMMAND`), `adverge adversarial` CLI + `scripts/adversarial_review.py`, portable `critic` skill, docs/README/ARCHITECTURE/AGENTS updates; `tests/test_adversarial_review.py` 10 passed.
- **In progress:** none.
- **Pending:** run the gate with real configured harnesses/model providers if desired; no live harness call was made in tests.
- **Resume:** read `docs/adversarial_code_review.md`; run `python3 -m pytest -q tests/test_adversarial_review.py`; install skill with `adverge adversarial --install-skill` (user-level `~/.agents/skills/critic/SKILL.md`, no sudo).

### System-wide install and hardening follow-up (2026-12-26)

- Installed `/usr/local/bin/peerforge-adversarial`, `/usr/local/lib/peerforge-adversarial/`, `/usr/local/share/agents/skills/critic/SKILL.md`; shared `~/.agents/skills/critic` symlink and Hermes external dir point to the system skill. No autosim daemon adopted (stateless CLI median cold start **0.059 s**).
- Fixed partial-lane/empty-FAIL fail-closed behavior, Markdown contract fallback, literature state-root fallback (`default_user_state_root` + `secrets_store.state_dir`) and upload-cap refusal; coding deb now ships both feature docs.
- Verified: adversarial **12 passed**, literature integration **4 passed**, system CLI from all five repos, manifests PASS, worktrees clean.

## Neutral GUI pass + tooltip copy cleanup (2026-12-28)

1. **Goal.** Reduce console text bloat and adopt the neutral graphite/single-accent visual system without changing routes, controls or payloads.
2. **Completed here.** Updated `shell.css` tokens and appended flat surface/spacing/sentence-case overrides; purpose and subtitle prose is hidden visually and supplied as titles; overview orientation bullets shortened; palette tests updated. Targeted UI/doc suite **138 passed, 1 skipped**; manifest PASS.
3. **In progress.** Package refresh for all five repos.
4. **Pending.** Rebuild/reinstall/publish coding, update snapshot/tag/release, rerun workspace `misc/verify_release_sync.py`.
5. **How to resume.** Run the targeted command above, commit docs, build with `bash scripts/build_deb.sh`, publish, and run the workspace gate. Keep the monospace data face and 3px radius contract from `tests/test_part362_design.py`.

## Pill/label clipping audit (2026-12-30)

- **DEF-CODING-001** — `.pf-insp__key` `read`/`write` collapsed to 0px at 1440px and dock context lacked a tooltip; inspector grid now reserves key width and dock context sets `title`.
- QA ledger: `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_2026-12-30.md`.

## Heading de-duplication (2026-12-30, live follow-up)

1. **Goal.** Remove repeated selected left-rail labels from page headings, eyebrows and the header crumb.
2. **Completed.** DEF-CODING-002: added descriptive `headline` per surface; page h1 uses it; eyebrow suppressed when sub-view tabs exist; header crumb removed from header composition. Live Playwright verified headings across overview/work/sources/settings; design/a11y tests pass except two pre-existing Part 362 failures.
3. **In progress.** None.
4. **Pending.** Rebuild/reinstall/publish coding and run the five-repo gate.
5. **Resume.** Open `/#/overview/home`, `/#/work/swarm_convergence`, `/#/sources/library`, `/#/settings/providers`; run `python3 -m pytest -q tests/test_part362_design.py tests/test_ui_a11y.py`; rebuild/publish.

## Cross-repo AC mode integrity audit (2027-01-01)

1. **Goal.** Verify every AC mode actually runs its declared workflow across the five repos without vacuous verification or shortcut paths.
2. **Completed.** Coding commit `a8c2e8cd29`: real HTTP transport resolves automatically when a provider is configured (units set `ADVERGE_AGENT_MODE=auto`); `swarm_verifier` performs a real verifier call and records it; tasktree runs independent content verification before ACCEPT; failed verification can no longer report `winner_selected`; sequential baseline staging respects ignored paths; phased records concrete spawn failures.
3. **Evidence.** Focused regression suite 112 passed; control-plane manifest PASS; 9-mode matrix completed with verifier `accepted`, tasktree `ACCEPT`, phased `completed`, reviewer honestly `failed` on verification, sequential `no_improvement` with two steps.
4. **Residual.** Package closeout completed (see below); host-installed coding unit now carries the rebuilt environment.
5. **Resume.** Read this section and `OPEN_GAPS.md`; run `python3 -m pytest -q tests/test_mode_verification_regressions.py tests/test_baseline_stage.py tests/test_part379_chain.py tests/test_swarm_tasktree_mode.py tests/test_ams_phased_mode.py`; then package closeout.

## Package closeout (2027-01-01)

- **Completed.** Rebuilt and installed coding `9.10.95` from clean HEAD; `/opt/peerforge-adverge-coding/BUILD_INFO.json` matches HEAD with `dirty:false`; local release assets refreshed and published as a code-rooted snapshot/tag/release; workspace gate passed `ALL_OK=True`.
- **Verify:** `cat /opt/peerforge-adverge-coding/BUILD_INFO.json`; `python3 misc/verify_release_sync.py` (from the workspace root).

## All AC modes matrix + sequential evidence fixes (2027-01-02)

1. **Goal.** Make all 9 coding AC modes complete with honest, reproducible verification evidence and no gate bypasses.
2. **Tasks completed.** Fixed `verification_passed` for Python, finish-reason retry in agent spawner, explicit task paths in generate, best passing draft retention, no-tools tasktree prompt and verifier bound, coverage output, convergence stage extraction, winner-only adversarial scope, gate repair skip for chain modes, chain verifier stdout/final cumulative deliverable, and post-negation clause token extraction in the adversarial contract parser. Evidence: `tests/test_part379_chain.py` 59 passed; `tests/test_adversarial_review.py` 23 passed; matrix all 9 modes completed on installed builds, including sequential on final `210a7e7` (232.6 s).
3. **Tasks in progress.** None.
4. **Tasks pending.** Package rebuild/install/publish and five-repo gate are executed after this documentation commit; no feature code pending.
5. **How to resume.** `cd development/code && python3 -m pytest -q tests/test_part379_chain.py tests/test_adversarial_review.py`; `python3 scripts/control_plane_manifest.py --check`; `bash scripts/build_deb.sh`; install, refresh release assets/snapshot, then run `python3 misc/verify_release_sync.py` from the workspace root. Read `OPEN_GAPS.md` and keep the restrictive contract negation fixtures green before editing the adversarial parser.

## Real-work validation: existing repository feature (2027-01-02)

1. **Goal.** Validate that the coding product can modify a real existing multi-module repository and pass independent acceptance checks, not just generate toy functions.
2. **Tasks completed.** Fixed CLI-option handling in adversarial negation extraction and diff-hunk rendering for modified baseline files in sequential deliverables. Built a realistic `tasklog` repository fixture with existing models/store/CLI/tests and requested an `export` subcommand; the installed `swarm_sequential` chain completed in 398.4 s, the promoted branch passed **26 hidden acceptance tests** (`pytest`), strict `mypy` and `ruff`; focused product tests **84 passed**; manifest PASS.
3. **Tasks in progress.** None.
4. **Tasks pending.** Final docs commit, package rebuild/install/publish, and five-repo gate run follow this documentation commit; no feature code pending.
5. **How to resume.** `cd development/code && python3 -m pytest -q tests/test_adversarial_review.py tests/test_part379_chain.py`; rebuild/install/publish and run `python3 misc/verify_release_sync.py` from the workspace root. Keep the CLI-flag negation and diff-hunk regressions in place when editing review materialization.
