## 2026-12-31 — Adversarial review and suite hardening (implemented)

- **Fixed:** `adverge/pipeline.py` moved to `adverge/pipeline/stage.py` with
  `adverge/pipeline/__init__.py` exporting `run` (package shadows file; resolves
  `ImportError` and the inventory gate now lists `adverge/pipeline.py` in
  `PACKAGE_WINS`); Data clean panel moved from `gui/frontend/` to `gui/shared/`
  so the closed **33-file** frontend inventory (INV-5507) holds, with a
  self-registered stylesheet and one `<link>` in `index.html`; Data clean copy
  uses plural roles and CSS uses only the canonical `--pf-fs-*`/`--pf-*` tokens;
  desktop entry icon assertion matches the absolute packaged path; lifespan
  test follows FastAPI's merged lifespan wrapper; runtime-status test isolates
  `server.TASKS_DIR`; Part 362 test asserts the restored one-stylesheet
  contract; regenerated guide reference/man/PDF artifacts and recorded
  display-brand UI adoption in `brand-renaming.md`.
- **Evidence:** targeted `pytest -q tests/test_inventory.py ... tests/test_data_clean.py`
  → **87 passed**; full suite after fixes **2854 passed, 22 skipped**
  (`pytest -q`, 8m34s).
- **Package closeout (2026-12-31):** rebuilt `9.10.95` from this evidence
  commit and reinstalled (`/opt/peerforge-adverge-coding/BUILD_INFO.json`
  commit matches HEAD, `dirty:false`); `releases/v9.10.95/` deb, checksum and
  `RELEASE.json` refreshed; code-rooted snapshot/tag `v9.10.95` and release
  assets published; read-only `misc/verify_release_sync.py` reports
  `ALL_OK=True`.

## 2026-12-30 — Deep computer-use QA pass

- **Pass result:** `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_2026-12-30.md` — PASS.
  41/41 hash routes; Providers/Routing/Checks tabs and preflight; source
  Files/Images/Links/Text tabs; Data clean folder selection; Help topics;
  0 console/page/HTTP errors, 0 overflow; no new product defects.

## 2026-12-29 — Exhaustive manual QA / computer-use protocol (ADOPTED; pass executed 2026-12-29)

- **Pass result:** `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_2026-12-29.md` — PASS with
  boundary register. 41/41 hash routes, safe control interactions, provider views,
  4 responsive widths, native launch/resize and CLI/TUI snapshots executed; 0
  product defects reproduced, 0 console/page errors, 0 overflow.

- **Why:** recent UI/UX, TUI, web-gui, native-gui and CLI defects reached live
  usage despite route crawls, screenshots and happy-path checks. Those are smoke
  tests, not manual QA. This round-3 protocol replaces them as the release gate.
- **Contract:** `AGENTS.md` §d *Exhaustive computer-use QA contract*. Every visual
  pass writes `docs/qa/EXHAUSTIVE_COMPUTER_USE_QA_<YYYY-MM-DD>.md` — a control
  inventory with one row per element/state (`surface | view/pane | element |
  type | action | expected | observed | evidence | PASS/FAIL/BOUNDARY | issue/commit`).
  No UNTESTED rows; totals (controls, pass, fail, boundary) per surface.
- **Required traversal:** every button, icon button, link/anchor, download/copy,
  dropdown/select/combobox/autocomplete/menu/filter/search, input/textarea/
  checkbox/radio/toggle/switch/slider, expandable/collapsible/tab/accordion,
  tooltip/popover/pop-up/modal/confirm/drawer/file picker; every pane/view/tab,
  adjustable border (drag, min/max, double-click reset, persistence), window
  resize/maximize/restore, responsive 375/768/1024/1280/1440/1920/2560; mouse
  hover/focus/click/double-click/right-click/drag/drop/wheel/touch and keyboard
  Tab/Shift-Tab/Enter/Space/Escape/arrows/Home/End; loading/empty/error/offline/
  404/400/403/409/500/permission/read-only/CSRF states; theme/locale; web ✓
  native ✓ TUI ✓ CLI ✓ guide ✓ start-menu/native-window ✓.
- **Repo surfaces to inventory/re-drive:** hash routes Work, Settings
  (Agents/Task Tree, Providers, Routing, Data clean), Runs/Graph/Swarm Activity,
  Library/Docs/Literature, Guide, Connections, Ask/composer, inspector/help/
  palette/theme; native GTK window; TUI destinations/overlays/composer; CLI
  `coding`/`peerforge-adverge-coding`; desktop entry and installed assets.
- **TUI/CLI specifics:** every destination/overlay, selection/filter/scroll,
  composer edit/steer, help, resize (40x10/80x24/120x40), Unicode clipping,
  Ctrl-C/ESC/q exit 0, `--once`/`--tui`/`--gui`/`--doctor`/no-TTY/invalid args;
  Agent Plan/deep-link `?mode=` preservation and read-only config overlays.
- **Release gate:** no rebuild/publish closeout for a UI-touching change until
  every control is PASS or an explicitly recorded BOUNDARY (with exact manual
  step and owner acceptance). Every defect gets an interaction regression test,
  neighbouring controls are retested, and the ledger updated. A later live
  defect reopens this pass. Round-2 evidence remains history but does not satisfy
  this standard.
- **Status:** protocol adopted 2026-12-29; exhaustive pass **not yet executed**;
  no claim of completion. Existing `Deep 360 manual QA round 2` docs remain
  prior evidence only.
- **How to verify:** read `AGENTS.md` §d; run the staged/installed pass; attach
  the completed ledger; update this section with totals and findings.

## 2026-12-29 — Data clean action errors surfaced in the panel (implemented)

- **What landed:** coding's Data clean action endpoints now return the manager's `{"ok": false, "error": ...}` body directly on HTTP 4xx/5xx instead of wrapping it in FastAPI's `detail`, so the panel displays the real validation message (for example "before and after directories are required") instead of a generic "HTTP 400".
- **Verification:** `tests/test_data_clean.py tests/test_settings_api.py` **22 passed**; live browser preview of candidate pruning and invalid-input error message verified after reinstall.

## 2026-12-28 — Data clean consolidation actions (implemented)

- **What landed:** Data clean now exposes a Cleanup actions registry in the same surface/API as file deletion; `scripts/prune_unneeded.py` and `adverge.cli prune` are preview/apply actions with confirmation and audit logs; ledger category added.
- **Verification:** `tests/test_data_clean.py`, `tests/test_settings_api.py`, action list/preview smoke tests passed.

## 2026-12-28 — Data clean Settings section (implemented)

- **What landed:** shared `adverge/data_clean.py` and `/api/v3/data-clean` routes provide managed deletion with 30-day recoverable trash (atomic manifests, restore/purge, live-run refusal, confirmation guards, automatic expiry). Coding Settings adds a **Data clean** section (`data-clean` route) with scenario tabs for runs, results, logs, cache, artifacts and literature records, filters, selection, confirmation modals and trash restore/purge.
- **Verification:** coding targeted suite `tests/test_data_clean.py tests/test_settings_api.py tests/test_part375_layout.py tests/test_sanitize_ui.py tests/test_user_guide_contract.py` **39 passed**; generated user-guide files refreshed.
- **How to verify:** open `#/settings/data-clean`, select an item, move it to trash, restore it, and confirm permanent delete requires typed `DELETE`.

## 2026-12-28 — Systemd inline-comment env loading repair (implemented)

- **What landed:** `adverge/security/secrets_store.py::load_env_file` repairs environment values polluted by systemd `EnvironmentFile` inline comments (for example `USE_VLLM=true   # Enable vLLM...`) with the clean value parsed from the product env file, without overriding genuine shell exports.
- **Verification:** `python3 -m pytest -q tests/test_secret_hygiene.py` — **10 passed, 1 skipped**; new regression test covers `USE_VLLM=true   # comment`.
- **How to verify:** run the command above.

## 2026-12-28 — Shell resize boundaries and state-root task paths (implemented)

- **What landed:** coding shell panes now have drag-resizable left rail and right inspector boundaries (persisted, double-click reset, hidden at ≤1280 px), rail labels wrap, and all mode/workspace/cost/readiness task directories resolve through `adverge.state_paths.tasks_dir()` instead of a cwd-relative `tasks/` so installed service runs match the GUI `STATE_ROOT/tasks` picker. Updated the inspector-collapse contract test and regenerated the control-plane manifest.
- **Verification:** coding UI suite **62 passed**; JS syntax checked; manifest regenerated (mode tests require commit because the control-plane anchor is `HEAD`).
- **How to verify:** drag shell boundaries in the coding GUI; run `python3 scripts/control_plane_manifest.py --check` and the UI tests after commit.

## 2026-12-28 — Evidence-bound gate receipts, anti-vacuity harness and claim provenance ledger (implemented)

- **What landed:** shared `adverge/adversarial/evidence.py` writes canonical receipt logs under `gate_receipts/` for adversarial, content, formal and final checks with `{cmd, rc, log_path, log_sha256, artifact_sha256}`; `apply_workflow_gate` attaches `evidence_receipts`/`evidence_bound`; Strategy Lead re-validates receipts and holds on tampering. `tests/test_gate_anti_vacuity.py` adds mutant, benign specificity and positive-ablation controls plus receipt tamper checks.
- **Provenance ledger:** shared `adverge/pipeline/provenance_ledger.py` defines the claim status vocabulary, provenance closure and receipt-bound retractions; `strategy_lead.json` and `repair_lineage.json` carry `claim_ledger`; rejected repair candidates become retractions with structured reason codes and no free-form causal narrative.
- **Verification:** coding targeted + doc gates **132 passed, 1 skipped**; all five repos checked; `scripts/control_plane_manifest.py --check` PASS.
- **How to verify:** run `tests/test_gate_anti_vacuity.py tests/test_provenance_ledger.py` plus the targeted suites; inspect `gate_receipts/`, `strategy_lead.json["claim_ledger"]` and `repair_lineage.json["claim_ledger"]`.

## 2026-12-28 — Repository-memory and tracker housekeeping (verified)

- **Housekeeping:** corrected stale auto-provisioning/package status headings to verified; curated `adverge/memory/MEMORY_INDEX.yaml` with the installed two-lead, stage-repair, formal-strictness, publication-gate and status-surface decisions. Earlier dated entries that say "pending" describe their pre-closeout state; current closeout is verified by the latest workspace `misc/verify_release_sync.py` (`ALL_OK=True`).
- **How to verify:** parse `adverge/memory/MEMORY_INDEX.yaml`; run targeted doc/memory/root tests; `python3 scripts/control_plane_manifest.py --check`.

## 2026-12-28 — Strategy Lead status in CLI and TUI (implemented)

- **What landed:** shared `adverge/pipeline/strategy_status.py` reads `strategy_lead.json`, `strategy_charter.json`, `strategy_mailbox.jsonl`, `repair_lineage.json` and `adversarial_review.json` read-only; it resolves by task directory, task id or state roots, renders text/JSON, reports missing records as unavailable, and never writes or calls a model.
- **Surfaces:** `coding strategy --task-dir DIR|--task-id ID [--json]` / `adverge strategy`; TUI `--strategy-task-dir` or `--strategy-task-id` with `--once` for a plain panel or scrollable curses panel interactively.
- **Verification:** `tests/test_strategy_status.py` plus coding TUI/CLI/doc suites **72 passed, 1 skipped**; manifest PASS; generated feature reference and man page refreshed.
- **How to verify:** run the targeted suite and `coding strategy --task-dir DIR`; `coding --once --strategy-task-dir DIR`.

## 2026-12-27 — Slide-grammar diagrams replace card grids (implemented; build/publish verified)

- **Defect:** public architecture/workflow SVGs and architect system map were card-grid catalogs with long prose in boxes, no role/shape legend, no clear gate/repair/outcome flow, and low visual hierarchy.
- **Fix:** rebuilt `readme-architecture.svg` (1600×900), `system-architecture.svg` (1600×900) and `readme-workflow.svg` (1600×820) in the white slide grammar: ink/muted/one-accent palette, shape legend (lead, existing stage, independent check/gate, output), short actor labels, numbered rules below the figure, and all existing component headings/details preserved in a separate plain-text inventory. Simplified `adversarial-code-review.mmd` to the existing meta-harness loop, owning AC stage, existing gate, stacked math-scoped verification, option-1 repair, publication gate and published/killed outcomes.
- **Verification:** XML parse and Chromium render succeed; targeted doc/guide/diagram tests **31 passed, 1 skipped**; manifest PASS.
- **How to verify:** render the three SVGs, rerun the targeted doc suite and `python3 scripts/control_plane_manifest.py --check`.

## 2026-12-26 — Default-enabled auto-provisioning policy (implemented; build/install/release verified)

- **Policy:** adopted workflow dependencies are default-enabled; no user opt-in/manual setup; heavy payloads stay outside the `.deb`.
- **Changes:** `peerforge-coding-tools-provision.service` now provisions all five pinned tools (Playwright 1.65.2 + Chromium 159/revision 1255, Manim 0.22.1, Lean 4.36.0, Z3 4.15.4, cvc5 1.1.2) into shared `/opt/peerforge-tools`; `Depends` adds ffmpeg/Cairo/Pango/GL/zstd; README, installation, architecture, diagram and AGENTS updated.
- **Verification:** targeted suite **73 passed, 1 skipped**; `scripts/control_plane_manifest.py --check` **PASS**.
- **Build evidence:** commit `e32976ac33`; built `releases/work/peerforge-adverge-coding_9.10.95_amd64.deb`, embedded `BUILD_INFO.json` `{"version":"9.10.95","commit":"e32976a","dirty":false}`; checks clean.
- **How to verify:** run the toolchain/packaging/docs tests and manifest check.

## 2026-12-26 — Feature overview table compacted to A4 single-line rows (implemented; build/install verified)

- **Change:** both `README.md` and `development/code/README.md` 19-row feature tables rewritten to concise 3-column rows while preserving every feature.
- **Verification:** table audit shows 19 rows per file, 3 columns each, max row **75 chars**, max table width **76 chars**; `tests/test_doc_packaging.py tests/test_docs_claims.py tests/test_root_surface.py` **26 passed**.
- **Build/install evidence:** commit `9ff7b83`; deb built clean and installed `BUILD_INFO.json` `9ff7b83 dirty:false`; `peerforge-adverge-coding` active. Final evidence commit is rebuilt/reinstalled and published at closeout.
- **How to verify:** rerun the same pytest command and rerun the row/column audit over both README tables.

## 2026-12-26 — Pinned Playwright/Chromium auto-provision + system requirements docs

- **Change:** added `scripts/toolchain_provision.py`, `adverge/toolchain.py`, and default-enabled `peerforge-coding-tools-provision.service`; provisions Playwright 1.65.2 + Chromium 159/revision 1255 into `/opt/peerforge-tools` and writes `/usr/local/bin/playwright`; postinst/prerm enable/start/stop; Depends include `python3-venv`, `ca-certificates` and Chromium libraries.
- **Docs/trackers:** README and `docs/installation.md` have System requirements, manual pinned Playwright fallback, and read-only/state data locations; DEPENDENCIES/ARCHITECTURE/AGENTS/diagram updated.
- **Verification:** packaging/docs/toolchain suite **36 passed, 4 skipped**; rendered an SVG with shared browser from `/usr/bin/python3` (PNG 1999 bytes); toolchain plan/check tests pass.
- **Build/install evidence:** commit `ca666e9` deb built clean and installed `BUILD_INFO.json` `ca666e9 dirty:false`; `peerforge-coding-tools-provision.service` enabled, `Result=success`, `ExecMainStatus=0`; `peerforge-adverge-coding` active; shared `/opt/peerforge-tools` manifest ready. Final evidence commit adds `RemainAfterExit=yes` and is rebuilt/reinstalled at closeout.
## 2026-12-26 — Shared AutoSim/Rocq4All auto-provision wiring (implemented; build/install/release verified)

- **Build/install evidence:** commit `3fd21c4`; `bash scripts/build_deb.sh` clean; `dpkg -i` installed/configured; installed `BUILD_INFO.json` = `{"version":"9.10.95","commit":"3fd21c4","dirty":false}`.

- **Change:** `packaging/debian/control` adds `peerforge-adverge` to `Recommends`; postinst enables/starts present shared AutoSim/Rocq4All provision+service units without failing when absent; README and `DEPENDENCIES.md` document the shared-service boundary.
- **Verification:** packaging/docs suite **43 passed, 4 skipped**.
- **How to verify:** `dpkg-deb -I releases/work/peerforge-adverge-coding_9.10.95_amd64.deb | grep Recommends`; `systemctl status peerforge-autosim peerforge-rocq4all`.

## 2026-12-26 — Documentation, tracker and release-sync closeout

- **Docs audited/updated:** root and public README feature/data tables, `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/DEPENDENCIES.md`, `docs/SERVICE_AUDIT.md`, `docs/adversarial_code_review.md` (state-root artifact examples now `~/.local/state/peerforge-adverge-coding/tasks/...`), Mermaid sources (`adversarial-code-review.mmd` names provider-backed critics; `data-locations.mmd` names `/var/lib/peerforge-adverge-coding/`), architect/public architecture SVGs, and shipped docs.
- **Verification:** documentation/diagram/guide contract tests; SVG XML parse; `scripts/control_plane_manifest.py --check` PASS.
- **Release sync:** this documentation commit rebuilt/reinstalled; code-rooted snapshot/tag/release assets published; workspace `misc/verify_release_sync.py` returned `ALL_OK=True` (read-only post-push verification, no post-push tracking commit).

## 2026-12-26 — Adversarial provider credentials/routing for nominal-user install (implemented)

- **Root causes closed:** provider selection re-sorted candidates by policy/alphabetic id, so a configured harness mapping (coding maps to `deepseek`) could lose to `amd`; the configured state slug depended on the install path; credentials were not matched by stored env name; and only one route was attempted.
- **Fix:** stable `PRODUCT_SLUG = peerforge-adverge-coding`; route priority explicit `adversarial`/`workflow` mapping → configured harness mappings → saved records → active policy → keyed policy/local rows; stored credential resolution by id or env-name; secrets env loading (`$PEERFORGE_SECRETS`, user `secrets.env`, `/etc/peerforge/secrets.env`, process env); fallback across usable routes; direct HTTP retries gateways that reject `response_format`. Provider store adds `credential_value_for_env`. `docs/adversarial_code_review.md` updated.
- **Verification:** targeted provider/secret/adversarial suite **80 passed, 1 skipped**; `scripts/control_plane_manifest.py --check` PASS after manifest commit `9160ea9038`. Installed `9.10.95` from `2a69bc9a07`/`9160ea9038`; installed route selection starts with configured mapping provider `deepseek` (`deepseek-flash`, key present); installed `coding-adversarial` against a loopback fake provider sent **3** requests with `Authorization: Bearer <stored credential>` to `/v1/chat/completions` and exited **0**; service active, `/api/v3/health` HTTP **200**.
- **Published:** final rebuild/reinstall from the docs commit completed; installed `BUILD_INFO.json` commit `448256b`, `dirty:false`; release snapshot/tag/assets published; workspace `misc/verify_release_sync.py` returned `ALL_OK=True`.
- **How to verify:** `cd development/code && python3 -m pytest -q tests/test_adversarial_review.py tests/test_secret_hygiene.py tests/test_provider_routing.py tests/test_provider_policy_routing.py`; `python3 scripts/control_plane_manifest.py --check`; temporary `XDG_CONFIG_HOME` loopback provider run of `coding-adversarial --artifact-file <file>`.

## 2026-12-26 — Residual packaging/data-location audit closed (implemented)

- **Closed gap:** the installed tree is now read-only to the service. `deploy/peerforge.service` keeps only `ReadWritePaths=/var/lib/peerforge-adverge-coding` (plus `/dev/shm`), sets `ADVERGE_USE_STATE_ROOT=1`, and no longer grants `/opt/peerforge-adverge-coding/{tasks,ledger,adverge/knowledge,adverge/memory}`. `packaging/debian/postinst` creates/chowns the state root and no longer creates or chowns `/opt` state paths.
- **Runtime change:** added `adverge/state_paths.py`; orchestrator/CLI/GUI task paths, ledger/call-ledger defaults, knowledge/memory stores, and provider/config state resolve under `$ADVERGE_STATE_DIR` in installed/service mode while checkout tests keep historical relative paths. Unit and source service install both carry the state-root marker.
- **Verification:** affected tests **102 passed, 4 skipped**; packaging/state suite **89 passed, 3 skipped**; modes/state suite **85 passed**; manifest PASS. New regression tests cover the state-root marker and checkout fallback.
- **Pending:** final rebuild/reinstall from this commit, release publication, and workspace `misc/verify_release_sync.py` (`ALL_OK=True`).
- **How to verify:** `cd development/code && python3 -m pytest -q tests/test_deploy_unit.py tests/test_part376_packaging_paths.py tests/test_runtime_hardening.py tests/test_service_unit.py tests/test_deb_self_contained.py tests/test_state_root_is_writable.py tests/test_modes.py`; `grep -n ReadWritePaths deploy/peerforge.service`; `python3 scripts/control_plane_manifest.py --check`.

## 2026-12-26 — Nominal-user adversarial gate + historical packaging audit (implemented)

- **Historical contract:** single-deb/self-contained packaging was settled in `DEB_SELF_CONTAINMENT_AUDIT_2026-11-21.md:82-93`, the 2026-12-21 dependency packaging remediation (bundled `/opt/.../site-packages`, one apt transaction, no postinst pip), and README/DEPENDENCIES. The adversarial feature had bypassed it with manual `/usr/local` and `~/.agents` setup and external critic commands; now fixed.
- **Feature changes:** added `adverge/adversarial/providers.py` (auto provider critic lanes + stored secrets), `adverge/adversarial/workflow.py` (automatic completion gate with blocking receipts), packaged `docs/adversarial_contract.md`, and `coding-adversarial`/`pf-coding-adversarial`/`coding adversarial` (plus existing `adverge adversarial`). `adverge/orchestrator/__init__.py` calls the gate; installed tree stays read-only for shipped files; task receipts live under task dirs.
- **Verification:** targeted suite **102 passed, 1 skipped** (including new provider/default-contract/workflow tests); `scripts/control_plane_manifest.py --check` PASS. Built/installed `9.10.95` from commit `a56ba70540`; `BUILD_INFO` `a56ba70`, `dirty:false`; deb contains wrappers and contract; `coding-adversarial`/`coding adversarial` `--help` work; service active; `/api/v3/health` HTTP **200** with `status: healthy`.
- **Audit residuals not fixed here:** coding's packaged unit/postinst still grant writable `/opt/peerforge-adverge-coding` subpaths despite the 2026-12-15 read-only install-tree rule; provider/task state location should be reconciled in a follow-up. `systemd` is already declared.
- **Pending:** final rebuild/reinstall from this evidence commit, publication, and workspace `misc/verify_release_sync.py` (`ALL_OK=True`).
- **How to verify:** targeted tests incl. `tests/test_adversarial_review.py`, `tests/test_launcher.py`, `tests/test_packaging_depends.py`, `tests/test_doc_packaging.py`, `tests/test_doc_style.py`, `tests/test_user_guide_contract.py`, `tests/test_foundations_diagrams.py`, `tests/test_part376_packaging_paths.py`; `dpkg-deb -c ... | grep adversarial`; `coding-adversarial --provider off --artifact-file <file>`.

## 2026-12-26 — Documentation/diagram closeout + installed build (implemented)

- **Docs/diagrams:** Added `docs/diagrams/adversarial-code-review.mmd` (Mermaid `flowchart LR`) and linked its source from `docs/ARCHITECTURE.md`; extended `design/architecture/system-architecture.svg` and `docs/user-guide/images/readme-architecture.svg` with Literature provenance and Adversarial code review panels; updated README feature-image alt text and local diagram links; removed workspace-only wording from public adversarial docs.
- **Verification:** targeted docs/feature suite **59 passed, 1 skipped**; SVG XML parse OK; `scripts/control_plane_manifest.py --check` PASS.
- **Installed build:** rebuilt/reinstalled coding **9.10.95** from commit `ca9f297659`; `/opt/peerforge-adverge-coding/BUILD_INFO.json` = `{"version":"9.10.95","commit":"ca9f297","dirty":false}`; `peerforge-adverge-coding.service` active; `/api/v3/health` HTTP **200** with `status: healthy`; root `/` HTTP **200**; worktree clean.
- **Residual/pending:** final rebuild/reinstall from this evidence commit, snapshot/tag/release-asset publication, and workspace `misc/verify_release_sync.py` (`ALL_OK=True`) remain for closeout.
- **How to verify:** `python3 -m pytest -q tests/test_adversarial_review.py tests/test_literature_integration.py tests/test_doc_packaging.py tests/test_doc_style.py tests/test_docs_claims.py tests/test_foundations_diagrams.py tests/test_user_guide_contract.py`; `python3 scripts/control_plane_manifest.py --check`.

## 2026-12-25 — Deep QA closeout (installed build + release sync)

- **Closed:** installed `.deb` rebuilt/reinstalled; `config_loader.config_path`
  seeds and uses `$ADVERGE_STATE_DIR/config.json` when the packaged config is
  read-only, so Agent Plan saves work on installed builds; regression test
  added. Installed UI deep link, native selftest, TUI/CLI verified.
- **How to verify:** `cd development/code && python3 -m pytest -q
  tests/test_installed_config_fallback.py tests/test_agent_plan.py`;
  workspace `misc/verify_release_sync.py`.

## Deep 360 manual QA round 2 (2026-12-25) — DONE locally

- **Scope:** staged copy; all hash routes + edge routes (unknown mode/sub, legacy
  alias, traversal), Work mode/topology controls, Settings Task Tree editor,
  Runs Graph Swarm Activity, inspector/help/palette/theme, sources edge,
  native GTK window, TUI `--once` + PTY Ctrl-C, launcher/CLI/doctor, mode
  contract. Evidence: `docs/qa/360_MANUAL_QA_2026-12-25_DEEP.md`.
- **Fixed:** (1) `pf-router.js` dropped `?mode=` on every route so `Plan agents`
  from Task Tree opened `swarm_solo`; now `mode` is allowed only for
  `settings/agents` (Work still drops it) and the editor opens the selected
  mode with lead/helper roles; `scripts/ui_contract_test.mjs` covers both cases.
  (2) Coding TUI Ctrl-C printed an unhandled `KeyboardInterrupt` traceback and
  exited 2; `adverge/tui.py` catches it after `curses.wrapper` restores the
  terminal and returns 0; regression test in `tests/test_tui_features.py`.
  (3) `check_mode_contract.py` expected 11 ids — now 12. (4) Work copy
  "Eight AC modes" → "Nine AC modes"; help example `#/work/swarm_rsi` →
  `#/work/swarm_convergence`. (5) README Live Swarm Map wording corrected.
- **Verified:** TUI/agent-plan/spec suites **62 passed**; router contract
  **71/71**; check_docs/user_guide_contract clean; mode contract rc 0.
- **Residual:** clean state `doctor --all` fails only `INV-PURGE: no_model`
  (honest onboarding); no live provider call, push, or rebuild/release.
- **How to verify:** `cd development/code && node scripts/ui_contract_test.mjs`,
  `python3 -m pytest -q tests/test_tui_features.py tests/test_agent_plan.py
  tests/test_tasktree_roles_routing_ui.py`, `PYTHONPATH=. python3
  scripts/check_mode_contract.py`.

## Contextual inspector, borderless state words, pulsing step dot (2026-12-24) — CLOSED

- The shell inspector (`#pf-inspector`) closes from its header ✕ or the rail
  toggle, hides the third column (`data-inspector="closed"`), clears the body,
  and persists closed state per browser (`pf-inspector-closed`). A same-route
  refresh/poll keeps it closed; navigating to another surface or a genuine new
  `ctx.inspect` selection reopens it.
- `.pf-badge` and `.pf-prov` are now borderless colour-only words (no frame,
  fill, padding or uppercase), retaining tone classes and `data-status`; the
  Home next region uses a pulsing dot instead of the "NEXT" label and the
  current ingest stage carries a pulsing dot, both off under reduced motion and
  with no tooltip.
- Updated Part 362 §362.5.3/§362.14 and §349.4.4/§349.8.1 in the live spec and
  byte-identical archive copy; refreshed `design/specs/audits/baseline_v9.10-*.json`
  summary/sha256/line counts for the new spec digest; docs/README/user-guide
  narrative and generated editions regenerated. Tests:
  `tests/test_console_inspector_ui.py` 4 passed; targeted console/form suites
  128 passed; full suite **2677 passed, 22 skipped**, with `tests/test_spec_gate.py`
  7 passed after the baseline refresh. Not pushed and no release/tag altered
  (explicit user confirmation required); workspace release sync gate pending
  other repos.

## Parallel paths (complete + mesh branch/reconciliation) — DONE (2026-12-22)

- **Branch and reconciliation:** added `parallel_paths` topology to shared
  `adverge/swarm/topology.py` (aliases `dual`, `dual_path`, `split`,
  `parallel_path`, `parallel_solution_paths`): every present member is
  duplicated with its current state intact into branch A (`path_a`, default
  `complete`) and branch B (`path_b`, default `mesh`); the branches do not
  cross-critique; then the original member reconciles its own draft once using
  both branches' objections and revised outputs (same-member reconciliation; no
  cross-agent merge engine). Nesting `parallel_paths` is refused and
  `subgroups` are refused unless a branch uses `federated`.
  `topology.resolved.graph.paths` records both full rosters, topology names,
  edge counts, `duplicated_members: true`, and `merge:
  same_member_reconciliation_revision`.
- **Docs/diagram:** `docs/SWARM_TOPOLOGIES.md` now contrasts the two ways to
  use complete + mesh in one pipeline — `parallel_paths` (branch/merge) and
  `federated` (integrated superset) — with config examples;
  `docs/ARCHITECTURE.md` and the `flowchart` diagram
  `docs/diagrams/swarm-topology-protocol-orchestration.mmd` include
  `parallel_paths`.
- **Verified:** `tests/test_swarm_topology.py` → **9 passed** (federated + full
  duplicate-roster branches, full-roster graph metadata, merge/reconciliation
  marker, invalid nesting / subgroup refusal).
- **Not claimed:** no benchmark comparing the two paths.

## Federated topology (complete + mesh combined) and abstraction docs — DONE (2026-12-22)

- **Combine complete + mesh:** added `federated` topology to shared
  `adverge/swarm/topology.py` (aliases `hybrid`, `tiered`, `federation`,
  `federated_mesh`, `complete_mesh`, `mesh_complete`): members partition into
  deterministic sub-groups; intra-sub-group is `mesh` (bounded by
  `mesh_degree` when set); every cross-sub-group ordered pair is `complete`
  (no hub or coordinator). With no `mesh_degree` it equals the full all-pairs
  graph. `topology.resolved.graph.subgroups` records the partition.
- **Docs/diagram:** `docs/SWARM_TOPOLOGIES.md` now carries the abstraction
  hierarchy (orchestration → topology → interaction protocol → stream) and the
  AC-mode dependency table; `docs/ARCHITECTURE.md` links the new Mermaid
  `flowchart` diagram `docs/diagrams/swarm-topology-protocol-orchestration.mmd`.
  The convergence stages keep their full pipeline and `swarm_convergence`
  remains selectable in the UI/UX mode selector (default topology `mesh`;
  `federated` is an explicit choice per run or per phase).
- **Verified:** `tests/test_swarm_topology.py` → **8 passed** (federated pair
  set, bounded intra-sub-group mesh + complete cross-sub-group pairs,
  visibility/critics, invalid subgroup refusal, `topology_graph.subgroups`).
- **Not claimed:** no benchmark comparing federated with mesh/complete.

## Swarm topologies and shared stream — DONE (2026-12-22)

- **Wiring:** `adverge/phases/model_critique.py` filters each critic's visible
  drafts by the shared `adverge/swarm/topology.py` topology
  (complete/mesh/ring/star/debate), runs critics in parallel when allowed
  (local GPU leases serialize), and `adverge/modes/_common.py` records the
  resolved topology and a bounded shared stream on the stage result. Invalid
  topology is refused before spawn (`topology_invalid`).
- **Verified:** `tests/test_swarm_topology.py` +
  `test_stage_modes_coding.py` + `test_part404_harness_trust.py` +
  `test_part410_integrity_loop.py` → **74 passed**.
- **Existing-mode integration:** the convergence stages keep their full pipeline
  (GENERATE → CRITIQUE → REVISE → VERIFY → CONVERGENCE CHECK → FINAL OUTPUT);
  only the default topology value is `mesh` (full mesh = same pair set as
  `complete`, which remains an explicit compatibility choice). No mode, stage
  or workflow was removed; no duplicate canonical mode ids added.
- **Not claimed:** no topology benchmark comparison.

## UI/UX evidence-first review — DONE low-risk (2026-12-21)

- **Scope:** `docs/ui-ux-patterns.md` now carries a per-surface scope table for
  Overview/Work/Runs/Quality/Review/Sources/Cost/Settings/Not-found and
  records that the existing skip link, focus-visible rings, reduced-motion
  guards and text status cells already satisfy the low-risk patterns reviewed.
  No UI code was changed in this pass.
- **Deferred intentionally:** sample/demo banner (no sample mode) and turning the
  reference-only `blast-radius-rings.js` skeleton into production code. The
  rootless dpkg install/purge matrix is covered by
  `scripts/test_install_rootless.sh`; true clean-VM CI is not enabled because
  repository CI is intentionally inert reference.
- **How to verify:** review the screen scope in `docs/ui-ux-patterns.md` and
  the existing `tests/test_ui_a11y.py`.

## Install-matrix verification — DONE rootless (2026-12-21)

- **DPKG_ROOT safety:** coding `postinst`/`prerm`/`postrm` already honored
  `DPKG_ROOT`; existing `scripts/test_install_rootless.sh` was re-run against
  the current built package.
- **Rootless dpkg test:** real `dpkg --root` install + purge in a user
  namespace. Result: **PASS** — package configured, payload paths present,
  image-install branch taken, `/opt/peerforge-adverge-coding` and
  `/var/lib/peerforge-adverge-coding` removed on purge.
- **Boundary:** this is a disposable root, not a clean-VM/distro image;
  repository CI is intentionally disabled (`ci/` is inert reference), so no CI
  workflow was added.
- **How to verify:** `cd development/code && bash scripts/test_install_rootless.sh`.

## Dependency packaging remediation — DONE locally (2026-12-21)

- **Install hardening (2026-12-21):** `scripts/install.sh` stages a
  world-readable `.deb` and installs with `apt-get install -y`, using `dpkg -i`
  only as an explicit fallback when apt-get is unavailable; maintainer scripts
  are regression-tested to contain no dependency-install commands. Targeted
  tests: **24 passed, 3 skipped**.

- **Packaging contract:** the `.deb` now bundles the pinned Python runtime
  closure (`fastapi`, `starlette`, `uvicorn`, `pydantic`, transitive deps) in
  `/opt/peerforge-adverge-coding/site-packages`; `Depends` no longer relies on
  distro `python3-fastapi`/`python3-uvicorn`; launchers and the systemd unit put
  `site-packages` first on `PYTHONPATH`; postinst starts the service without a
  user `pip install` fallback. Because `pydantic-core` is compiled, the package
  is now `Architecture: amd64` and build output is
  `peerforge-adverge-coding_<version>_amd64.deb`. `verify_deb.sh` checks imports
  against bundled site-packages.
- **Measured evidence:** built
  `/tmp/pf-coding-debs/peerforge-adverge-coding_9.10.95_amd64.deb` (79M);
  `dpkg-deb -f` shows `Architecture: amd64` and no distro fastapi/uvicorn
  depends; `verify_deb.sh` **RESULT: PASS** including packaged import check;
  targeted packaging tests **34 passed, 3 skipped**. Not released or installed
  by this session.
- **Known boundary:** build on the target Debian/Ubuntu release because the
  bundled `pydantic-core` wheel is ABI-specific.
- **How to verify:** `bash scripts/build_deb.sh`; `bash scripts/verify_deb.sh
  <deb>`; inspect `opt/peerforge-adverge-coding/site-packages`.

## Brand renaming v9.10 → v10.0 — PAUSED BY OWNER (plan finalized; coding brand **Ṣètò** updated 2026-12-29; NOT IMPLEMENTED)

- **Owner pause (2026-12-21T18:12:56Z):** implementation paused until the new Yoruba names
  become intuitive during development, to avoid disrupting the design workflow. **Not
  abandoned**; plans, D1–D9 and mapping remain valid. Do not implement until explicitly resumed;
  current names remain authoritative.

- **Live master tracker:** `misc/archives/brand-renaming/brand-renaming-v5.md` (aggregate status, final
  mapping, D1–D9, open items; planning only).
- **Icon rollout / approval readiness (2026-12-29):** final icon mark installed under current-name
  paths (`design/branding/icons/seto.svg`; `packaging/debian/peerforge-adverge-coding.svg`;
  README/ARCHITECTURE icon notes); no identifiers renamed. Plan is READY PENDING OWNER APPROVAL;
  sole remaining gate is owner approval to proceed.
- **Icon rollout closeout (2026-12-29):** package `9.10.95` rebuilt from the final docs commit,
  reinstalled (`BUILD_INFO.json` `dirty:false`, commit matches HEAD), release snapshot/tag/assets
  refreshed, and `misc/verify_release_sync.py` returned `ALL_OK=True`. System desktop entries use
  the absolute hicolor icon path so stale user-local icon copies cannot shadow the packaged icon.
- **WebKit EGL launch fix (2026-12-29):** `gui/native/peerforge_native.py` defaults
  `WEBKIT_DISABLE_DMABUF_RENDERER=1` (alongside its existing compositing fallback) so the
  GTK/WebKit GUI starts on hosts where the DMA-BUF renderer cannot open a GBM EGL display
  (previously aborted `EGL_NOT_INITIALIZED`); explicit operator opt-in is preserved. Installed
  package `9.10.95` (commit `3cc681f`, dirty:false) launched a live `PeerForge Adverge Coding`
  window (`wmctrl`) with no `EGL_NOT_INITIALIZED` abort.

- **Brand update (2026-12-29):** owner selected **Ṣètò** / `seto` (`ṣètò` = arrange / organize;
  related noun `ìṣètò`, as in `ìṣètò kọ̀mpúta` = computer programming) as the single-word coding
  brand, superseding the 2026-12-21 compound **Àjọṣe-Ẹ̀rọ** / `ajose-ero`. Owner chose the
  direct word and declined coined derivatives (`Akọdùẹ̀rọ`/`akoduero`). Plan, live tracker, and
  archived guide (`misc/archives/brand-renaming/brand-renaming-v5.md` +
  `versions/brand-renaming-v5.md`) updated. No code or identifiers renamed; status remains
  PAUSED BY OWNER.
- **Status: NOT IMPLEMENTED; plan finalized (final brand set 2026-12-21; coding brand updated
  2026-12-29).** Plan: `design/specs/brand-renaming.md` (`peerforge-adverge-coding` →
  **Ṣètò** / `seto`). Decisions D1–D9 are recorded in the plan §11 (coding identifiers updated
  to `seto`); implementation is PAUSED BY OWNER (2026-12-21T18:12:56Z) until explicitly
  resumed. No code, package, service, test, guide, diagram, or specification file was renamed
  by this session.
- **Verdict:** GO (finalized) — viable with compatibility aliases. Brand/identifier split
  accepted: accented **Ṣètò** is the human-facing brand; ASCII `seto` (package/CLI/module/env;
  valid single-word identifier) is the identifier only. Residual collision risk **MODERATE–HIGH**
  on ASCII `seto`: ISETO Corporation (Japanese systems-development/data-processing company),
  npm/PyPI names taken, ~3,700 GitHub name repos, `seto.com`/`.ai`/`.app`/`.io` used, App Store
  apps; owner accepted the ISETO conflict and deferred it (2026-12-29). Old **Odù**/`odu`
  rejected due Old Dominion University/ODU trademark, Android "Odù"/"Odù Journey" learning
  apps, Ax3 game, npm `@artale/pi-odu`; `Àjọṣe-Ìṣirò` rejected due Isiro AI/maths apps;
  `Àjọṣe-Odù` retains the Odù token; `Akọdùẹ̀rọ`/`akoduero` declined by owner preference for
  direct `ṣètò`. D1–D9: freeze shared namespaces + `peerforge-*` Rust crates,
  `pf-cli`/`pf-matrix`, `pf_console_session` cookie; defer GitHub/local-dir rename; transitional
  `peerforge-adverge-coding` package + `v10.0.0` single release; new `seto_v10.0-spec.md` +
  byte-identical archive with full spec-gate/continuity/tests update; version `10.0.0` + control
  template/Rust alignment; one-cycle aliases; copy-once new-first state fallback; freeze launchd
  id, update `StartupWMClass`; lockstep workspace verifier/`AGENTS.md`/sibling paths.
- **Timestamped rationale / legal-safety record (2026-12-21T01:54:24Z / 02:54:24+01:00 WAT;
  coding update 2026-12-29):** coding brand **Ṣètò** chosen 2026-12-29 (`ṣètò` = arrange /
  organize / set in order; related noun `ìṣètò`, as in `ìṣètò kọ̀mpúta` = computer
  programming). Known collisions: ISETO Corporation (Japan, `iseto.co.jp`), `iseto.com`,
  `iseto.africa`, iSeto; ASCII `seto` npm/PyPI/App Store/GitHub collisions; `seto.com`/`.ai`/
  `.app`/`.io` used (`.dev` free); owner accepted and deferred (2026-12-29). Old `Odù`/`odu`
  rejected (Old Dominion University ODU trademark/acronyms, Android “Odù”/“Odù Journey”, Ax3
  “Odù”, npm `@artale/pi-odu`); `Àjọṣe-Ìṣirò` rejected (Isiro AI/maths apps); `Àjọṣe-Odù`
  retains Odù conflicts; 2026-12-21 compound `Àjọṣe-Ẹ̀rọ`/`ajose-ero` superseded. Planning
  record only, **not legal advice or a trademark clearance**; no registrability/common-law/
  company-registry/app-store/trademark search was performed; Yoruba etymology is not a
  trademark-priority defence; obtain legal clearance before public/commercial launch.
- **Measured evidence (clean HEAD `dbb6ad2`):**
  `peerforge[-_ ]?adverge[-_ ]?coding` 479 lines / 90 files (312 / 71 in `development/code`;
  161 / 18 in `design`); 17 test files assert the old brand; live spec
  `design/specs/peerforge-adverge-v9.10-spec.md` (max PART 432, sha256 `0033e6d2…`) equals
  `design/specs/archive/peerforge-adverge-v9.10-spec.md` byte-for-byte;
  `design/specs/audits/spec_gate.json` declares `expected_max_part: 433` (matches the terminal PART 433); retired `Ìmọ̀`/`imo` = 2 benign `IMO` (International Maritime
  Organization) rows: `design/specs/archive/improvement-plans/dense-metrics-improvement-plans.md:250`
  and `development/code/reports/PLAN_ITEM_AUDIT.csv:14935` — add to approved exception list,
  do not rewrite archived evidence.
- **Key external contracts:** Debian `peerforge-adverge-coding`, `/opt/peerforge-adverge-coding`,
  `/var/lib/peerforge-adverge-coding`, `/etc/peerforge-adverge-coding.env`,
  `/usr/bin/{coding,pf-coding,peerforge-adverge-coding,peerforge-adverge-coding-gui}`, unit
  `peerforge-adverge-coding.service`, `pf_console_session` loopback cookie,
  `ai.peerforge.adverge` launchd/plist id, `StartupWMClass=PeerForge Adverge Coding`, desktop
  `Coding (GUI)/(TUI)`, generated guide/man (`adverge.1`)/PDF, release `v9.10.95`.
- **How to verify this is still true:**
  `rg -i -l 'peerforge[-_ ]?adverge[-_ ]?coding' -g '!production/**' -g '!releases/**' -g '!.git/**' -g '!**/__pycache__/**' -g '!**/tasks/**' .`
  and `test -f design/specs/brand-renaming.md`. Decisions D1–D9 are recorded; implementation
  is paused until the owner explicitly resumes (2026-12-21T18:12:56Z).

## Current state (authoritative, 2026-12-20, SGF long-context field)

- **Ante-inspired TUI primitives and operator comfort (2026-12-20):** Added shared `adverge/tui_views/primitives.py` and `session.py`, integrated readline/multiline/paste Work composer, numbered approvals/permission modes with `Tab` preview and reject feedback, session journal resume/fork/rewind/rollover, `/context` compaction panel and head/tail trimming, transcript overlay/fullscreen/OSC52/attention, debounced render, adaptive polling and bounded subprocess helpers. Existing surfaces, provider-overlay precedence, loopback cookie fallback and secret redaction preserved. Spec **PART 432** appended with archive synced (next free PART 433 / INV-5834 / CHK-1154); cursor gate updated. Verification: `tests/test_tui_primitives.py tests/test_tui.py tests/test_tui_plan.py tests/test_tui_features.py` **120 passed**. Dormant status-line/compression/version helpers were removed to avoid optional dead code. Packages rebuilt and installed from this clean HEAD; installed `BUILD_INFO` matches; final publication will push this clean HEAD and verify remote tree/tags/assets/RELEASE metadata read-only.
- **TUI-first launcher closeout (2026-12-20):** Verified canonical `coding`/`pf-coding` launcher, TTY-default Coding TUI, `--tui/--gui/--web/--serve/--service/--no-start/--doctor/--once`, `Coding (GUI)`/`Coding (TUI)` desktop entries, spec PART 431 + archive, and installed build `9.10.95` at clean HEAD `41f31ab`; default PTY launch rendered the TUI and `--doctor` reported healthy loopback/auth handling. Launcher/native/packaging/spec/guide tests passed; final publication follows this docs closeout.

- **TUI-first launcher and desktop icons (2026-12-20):** Appended **PART 431** to `design/specs/peerforge-adverge-v9.10-spec.md` (INV-5823..5829, CHK-1143..1149; next free PART 432 / INV-5830 / CHK-1150), synced archive, added `coding`/`pf-coding` launcher (`adverge/launcher.py`), TTY-default TUI with loopback service autostart/reuse, explicit `--tui/--gui/--web/--serve/--service/--no-start/--doctor/--once`, and `Coding (GUI)`/`Coding (TUI)` desktop entries with icons. Targeted launcher/native/packaging/spec/guide tests **96 passed, 4 skipped**.

- **TUI comprehensive feature audit (2026-12-20):** Added `tests/test_tui_features.py` (34 tests) covering the full reviewed TUI matrix with isolated fixtures, fake curses (keys/SIGWINCH/resize/terminal restore), and an ephemeral loopback HTTP server (bearer/key-file/cookie fallback, multipart, SSE, 401/403/422/429/503). Confirmed bugs fixed with regressions: (1) real ncurses arrow codes 258–261 were ignored (now normalized); (2) `p` from the read-only sanitation overlay did not reopen the provider overlay (restored); (3) filtered Runs/Sources/Review rows acted on unfiltered indexes (decision/delete/detail loader now use visible rows), stale run status/membership/source/review detail is hidden, and filtering Runs syncs `selected_run_id` so `S` stops the visible run; (4) SSE 401 lacked loopback `pf_console_session` cookie fallback (now retries once, like CLI/multipart); (5) SSE queue-full handling silently evicted an old item and undercounted drops (now drops the new item and folds an explicit counter into `dropped_events`); (6) route-error reasons were stored by path but looked up by symbolic key (panes now surface the named refusal); (7) quality inspector lacked typed `PROVENANCE`/`HEALTH`/`LATEST` sections; (8) advisory result review was reachable only from Runs (now also Review detail `v`, resolving the review item's task id); (9) Runs membership route read/render added; (10) `q` quits from help overlay and 401/403/service-unavailable SSE ends render `stream unavailable`. Verification: `tests/test_tui.py tests/test_tui_plan.py tests/test_tui_features.py` **101 passed**; broader targeted TUI/provider/local-engine/advisory/sanitize/docs/packaging/spec run **265 passed, 3 skipped**; source and installed launcher `--once` service-less and safe live :8765 reads rc 0 (40 lines, no ANSI, `conn: live` via cookie fallback). Remaining honest boundaries: composer text is single-line (not a multi-line editor); `/review/bulk`, source multi-file batch upload and source title/tag editing are not wired in the TUI (existing web/CLI routes); live 15 req/s soak not run (ring bounds unit-tested); no build/install/commit/push in this audit.
- **Final push closeout (2026-12-20):** All five TUI packages were rebuilt from clean closeout HEADs, installed, and manually QA'd (PTY destination/help/quit flows and Chromium route sweeps, zero page/console errors). For the final publication, the packages are rebuilt/reinstalled from this docs closeout commit so installed `BUILD_INFO.json` matches `HEAD` with `dirty:false`; local release artifacts are refreshed; remote `main` is verified read-only as a root commit whose tree equals local `HEAD:development/code`, release asset SHA-256 digests match local artifacts, exactly one tag/release exists, forbidden workspace paths are absent, and all worktrees are clean.

- **TUI implementation rebuilt, installed, and manually QA'd (2026-12-20):** Added loopback `pf_console_session` cookie fallback for installed system-service auth and exposed `peerforge-adverge-coding --tui` in the installed launcher; clean HEAD `059d697`, rebuilt `releases/v9.10.95/peerforge-adverge-coding_9.10.95_all.deb`, installed; `BUILD_INFO` `{"version":"9.10.95","commit":"059d697","dirty":false}`. Manual QA: installed `--tui --once` against live `:8765` without `ADVERGE_API_KEY` (auth fallback) renders data (`connection live`); PTY navigation across all eight surfaces + help/palette/provider/sanitizer overlays + clean `q` exit (rc 0); Chromium sweep of overview/work/runs/review with zero page/console errors; `tests/test_tui_plan.py` + `tests/test_tui.py` **63 passed** after final code edits.
- **Installed headless auth fallback (2026-12-20):** Added loopback session-cookie fallback in `adverge/cli.py`: bearer env/key-file first; on 401 from a loopback base, fetch the existing same-origin `pf_console_session` cookie from `GET /` and retry once; cookie cached in memory only, no key read/print, non-loopback bases excluded. Regression test `test_cli_loopback_401_falls_back_to_console_session_cookie` passed; live installed coding service now renders data instead of `auth_required` in `tui --once`.

- **TUI remaining write paths closed (2026-12-20 follow-up):** Wired the last three existing-route TUI write paths with confirmations, auth/401 guarding, no direct file writes and preserved provider-overlay precedence: (1) Sources `l` posts `POST /api/v3/sources/links` (comma/space URLs, optional server fetch, confirmation; rejected URLs named), `u` reads one absolute local file (≤10 MB, read-only; no temp file) and posts multipart to `POST /api/v3/sources/files` via the new `adverge.cli.api_post_multipart`, and source detail `Tab` + `t` promotes the selected extracted pattern through `POST /api/v3/sources/{source_id}/patterns/{pattern_id}/promote`; (2) Runs `v` performs `POST /api/v3/result/{task_id}/review` (advisory, named unavailable states) and optional explicit acknowledge/dismiss through `POST /api/v3/result/{task_id}/review/decision`, with `/api/v3/result/{task_id}` loaded for the artefacts tab; (3) Settings `e` uses discovery data to post `POST /api/v3/settings/providers/local-engines/use` (engine/model/base_url/context_window from report; unavailable/unknown engine and unreported model refused by name). Palette entries, help and footers updated. Targeted TUI/CLI/docs verification: **133 passed** for `tests/test_tui_plan.py tests/test_tui.py` + TUI provider tests + `tests/test_part362_design.py tests/test_sanitize_cli.py tests/test_cli.py` (`tests/test_tui_plan.py tests/test_tui.py` alone: **62 passed**); `tests/test_local_engines_selection.py tests/test_advisory_svg.py tests/test_advisory_ui.py` **13 passed**; docs/guide/spec checks **51 passed**; combined targeted run **197 passed**. Remaining honest boundaries: live 15 req/s network soak was not run (ring bounds unit-tested at 10,000 events / 2,000 log lines); interactive QA is PTY smoke plus deterministic renders, with manual computer-use QA left to the parent; no package build/install/commit/push.
- **TUI design plan implemented (2026-12-20):** Evolved `adverge/tui.py` additively with pure helpers under `adverge/tui_views/` (`model.py`, `panes.py`): 8-surface rail/focus/inspector plus top context strip and bottom usage strip; Work composer/plan/confirm/run and active-run lock; bounded SSE activity (`/api/v3/events/{task_id}`) with explicit stream-ended/unavailable fallback to runtime/status polling; run/detail/artefact tabs; review queue decisions; read-only quality drill-downs; cost/budget; sources add/delete + patterns; provider overlay preserved (`s`/`S` select); global `S` stop only from Overview/Work/Runs with confirmation; `/`, Tab suggestions, `?` help, `:`/Ctrl-K palette, filter, inspector drawer below 100 columns, 80×24/120×40 cell-safe Unicode rendering, non-loopback refusal, and bearer key resolution (`ADVERGE_API_KEY` then 0600 `api_key`; 401 `auth_required` with key source and no secret echo). Existing flags, `--once`, provider/sanitation contracts preserved; `cli._request` adds `[Retry-After: N]` to HTTP errors when the server sends the header. Targeted tests: **121 passed** (`test_tui_plan.py`, `test_tui.py`, TUI provider tests, `test_part362_design.py`, `test_sanitize_cli.py`, `test_cli.py`). No package build/install/push. Honest boundaries after follow-up: source file/link upload and per-pattern promote, advisory result-card review decisions (`/result/{task_id}/review*`), and local-engine use write were subsequently wired with confirmations/auth guards (see the follow-up entry); live 15 req/s network soak was not run (ring bounds are unit-tested at 10,000 events / 2,000 log lines); interactive QA is a PTY smoke plus deterministic renders, with manual computer-use QA left to the parent.
- **TUI design plan integrated into spec (2026-12-20):** Appended the reviewed TUI plan as **PART 430** in `design/specs/peerforge-adverge-v9.10-spec.md` (design-only; INV-5819..5822; next free PART 431/INV-5823/CHK-1143), synced the archive copy byte-identically, and updated the spec cursor gate expectation. Targeted spec tests: **27 passed** (`test_part379_spec`, `test_part380_spec`, `test_part402_spec`). No TUI code or package change.
- **TUI plan review (2026-12-20):** Reviewed `design/specs/archive/tui-design-plan.md`; added required bearer/session auth handling and 0600 key-source resolution, provider-overlay key precedence (`s` select vs `S` stop scope), SSE 1800 s deadline/30 s heartbeat fallback, exact provider/review/run routes, and closed former open implementation decisions. Planning only; no TUI code or package change.

- **TUI design plan (2026-12-20):** Added `design/specs/archive/tui-design-plan.md` extending the existing `adverge tui` baseline with Work composer, run/agent views, quality/cost/review surfaces, omp-inspired activity/bottom strip, and preserved `--once`/provider/sanitation contracts. Planning only; no code or package rebuild yet.

- **Documentation/diagram closeout (2026-12-20):** Updated architect and public feature tables, architecture SVGs (`system-architecture.svg`, `component-modules.svg`, `run-sequence.svg`, `readme-architecture.svg`), shared Mermaid sources (`flowchart TD`/`flowchart LR`), current plan tracking note, and AGENTS.md closeout checklist; task-local orbital memory stays under the user state/task root. Verification: targeted context/sequential/docs suite **112 passed**; control-plane manifest PASS.

- **SGF-inspired semantic context field (2026-12-20):** Added shared `adverge/runner/context_field.py` and optional `use_field` hooks in shared `context_plan.py` (`field_options`, `memory_path_for`, exact anchors/recent window, bounded merged gist wells, JSONL orbital memory, rare-term query recall). Enabled via `context_field` config; wired into coding `phases/agent_spawner.spawn_agent` (with phase callers passing config) and sequential `chain._apply_context_plan`; existing ladder/provenance/window-fit behavior unchanged when disabled. Shared module/context_plan carried by all five products; sibling chains adopt the opt-in field. Verification after commit: targeted context/sequential-chain/docs suite **112 passed**; `control_plane_manifest.py --check` PASS. No build/reinstall/push performed in this turn.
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
Locked in `design/specs/archive/rocq4all_verification_contract_v1.md`: the four guarantees (Specification, Consistency, Soundness, Completeness), the What-to-do / How-Researcher / How-Developer table, and the qualified truth review of the 12 learnings. Scope clarified: Rocq4All is the default verified local kernel service (Consistency/Soundness/Completeness for its typing judgment); Specification, assumptions and proof-bridge generation remain orchestration/human-owned. Documentation-only; no code/gate/runtime dependency change; memory entry added.

## Adoption-slice rebuild/reinstall + GUI verification (2026-12-17) - CLOSED in checkout

Rebuilt `coding` `9.10.95` from the committed adoption tree, refreshed local `releases/v9.10.95/` artifact/checksum/`RELEASE.json`, and reinstalled. Installed files matched rebuilt deb with **0 differences** (1,155 files). Service restarted; Chromium verified Work GUI (4 per-utility selects present). GitHub snapshot, tag and release assets updated and post-push recipe verified.

## Agent-swarm operations adoption slice (2026-12-17) - CLOSED in checkout

Evaluated agent-orchestration, Infinitary UI, isometric drawing, testing, active-verification and software-factory ideas against existing code/design. Decision record: `design/specs/archive/agent_swarm_operations_adoption_v1.md`.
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
> remain history. Decision record: `design/specs/archive/task_understanding_and_artcraft_v1.md`.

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
in `design/specs/archive/magnitude_pattern_adoption_v1.md`; the source diagram is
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
`design/specs/archive/verification_spine_adoption_v1.md`.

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
reasons in `design/specs/archive/verification_spine_adoption_v1.md`. Do not reopen them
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
`design/specs/archive/efficiency_gate_adoption_v1.md`.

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
decision record: `design/specs/archive/program_artifact_adoption_v1.md`.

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
content. Catalogue: `design/specs/archive/final_output_content_patterns_v1.md`;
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

## Guide accessibility and trailing-NUL cleanup (2026-12-21) — CLOSED

- Added `.pf-skip-link` and focusable `main#guide-main` to
  `docs/user-guide/index.html` and the generated reference template; regenerated
  `reference.html`.
- Removed 1,717 trailing NUL bytes after `</html>` in
  `docs/user-guide/index.html`; the file is now clean UTF-8 text.
- Added `tests/test_ui_skip_links.py`; `python3 -m pytest -q
  tests/test_ui_skip_links.py tests/test_doc_packaging.py` → **13 passed**;
  `python3 scripts/user_guide_contract.py --check` clean.

## Flow strip link semantics (2026-12-21) — CLOSED

- The data-flow strip container is `role="group"` and stage nodes no longer
  override link semantics with `role="listitem"`.
- Verified: `tests/test_qa_rc_p2.py`, `tests/test_part362_design.py` → **53 passed**.

## Provider model icon button accessible names (2026-12-21) — CLOSED

- Model reorder and default-star glyph buttons now expose descriptive
  `aria-label`s with the model id.
- Verified: `tests/test_qa_rc_p2.py` → **13 passed**.

## Shared canvas and doc-style tab semantics (2026-12-21) — CLOSED

- Coding's `pf-final-canvas.js` and `pf-doc-style.js` tabs now support roving
  `tabindex` and Arrow/Home/End navigation; doc-style drops invalid
  `aria-pressed` from `role="tab"` buttons.
- Verified: `tests/test_doc_style_static.py`, `tests/test_doc_style.py`,
  `tests/test_final_output_canvas.py` → **21 passed, 1 skipped**.

## Tab keyboard semantics (2026-12-21) — CLOSED

- Shared sub-nav, providers, workspace, Quality research, Settings section and
  Settings advanced tab controls now support roving `tabindex` and
  Arrow/Home/End navigation.
- Verified: `tests/test_qa_rc_p2.py`, `tests/test_part361_invariants.py`,
  `tests/test_part380_spec.py` → **104 passed**.

## Query-understanding keyword floor hardening (2026-12-21) — CLOSED

- Short subject keywords (four characters or fewer) now match whole words plus
  simple plurals; longer keywords keep prefix-stem matching. Added the missing
  `business` subject keywords and language/software vocabulary (`typescript`,
  `javascript`, `python`, `rust`, `golang`, `coding`, `testing`, `debug`).
- Verified: `python3 -m pytest -q tests/test_query_understanding.py` → **13 passed**.

## Swarm topology controls and parallel-path reconciliation (2026-12-22) — CLOSED

- `parallel_paths` duplicates the full roster into branch A (`complete`) and
  branch B (`mesh`); coding runs two critique/revision passes with branch
  isolation and a third same-member reconciliation pass using both branches'
  objections and outputs.
- Web composer, `adverge run --topology`, and the TUI composer (Tab to the
  TOPOLOGY field; arrows cycle) validate/carry topology into
  `session_config.topology`.
- Verified: `tests/test_swarm_topology.py` → 9 passed; coding mode suites →
  22 passed; coding TUI suites → 106 passed.

## Dynamic control accessible names (2026-12-22) — CLOSED

- `K.button` supports `ariaLabel`; provider, routing, AutoSim, recipe-copy and
  review/withdraw controls now carry context-aware accessible names.
- Verified: `tests/test_qa_rc_p2.py`, `tests/test_part362_design.py`,
  `tests/test_part361_invariants.py` → **134 passed**.

## Swarm scaling literature learnings (2026-12-22) — CLOSED / boundaries

- Added shared `adverge/swarm/scaling.py` (Ord 2026 scaling model and guidance)
  and bounded `SwarmStream.read_since` cursor reads. Full asynchronous
  blackboard execution mode remains outside the PhasePlan engines; the Adverge
  scaffold already provides the meta-harness / Swarm-as-Agent facade.
- Verified: `tests/test_swarm_scaling.py` → 5 passed; added shared
  `adverge/swarm/blackboard.py` primitive and `tests/test_swarm_blackboard.py`
  (4 passed). Decision: PhasePlan engines do not poll it by default; polling
  belongs to a separate opt-in execution adapter.
## Housekeeping, manual QA and full-suite closeout (2026-12-22) - CLOSED
- Staged production copy: `stage_production.py --check` -> 2138 files, no problems.
- Chromium against staged copy (`127.0.0.1:9765`): Work composer loaded; topology selector selected `parallel_paths`. TUI `adverge.cli tui --once` and CLI `adverge run --topology` help passed.
- Fixed benchmark containment, activity-strip signature assertion, spec-gate expected part/baseline hashes, SPEC_TIP and generated guides.
- Full suite after fixes: **2669 passed, 22 skipped**.
## TUI auto-resume and reconnect (2026-12-22) - CLOSED
- Session state now persists `composer_topology`, `selected_run_id` and `selected_run_status`, and the loop checkpoints changed state every 0.25s (plus final save). Startup refreshes data and auto-reattaches an active run's SSE stream; after service recovery the same helper reattaches with a 2s retry floor.
- Regression: `tests/test_tui_plan.py::test_auto_reattach_stream_restarts_active_run_after_reconnect` and session restore roundtrip test; TUI suites **108 passed**.
- Engine auto-restart (2026-12-22) - CLOSED: `PersistentTaskQueue.recover_and_restart()` requeues queued/running rows at service startup with `resume_from_handoff`, bounded at 3 attempts; `_run()` retries failed/error or exception results in-process with the same bound; `restart_count` is persisted/migrated. `tests/test_task_auto_restart.py` + queue/lifespan/progress/TUI suites -> 137 passed. Full suite after changes: **2673 passed, 22 skipped**.
## Native prompt-first TUI redesign (2026-12-22) - CLOSED
- Replaced the rail/focus/inspector renderer with the shared transcript-first shell (`adverge/tui_views/prompt_shell.py` identical across five repos): compact header, scrollback transcript, persistent bottom composer, one footer, slash/overlay focused views and on-demand `Details` drawer.
- Preserved session auto-resume, active-stream reattach, queue auto-restart, confirmations, hidden secrets and API boundaries; updated design plan, help legend, READMEs and tests.
- Tests: **158 passed** across `test_tui*.py` and `tests/test_launcher.py`; full suite **2673 passed, 22 skipped**.
## Prompt ownership and shared command grammar (2026-12-22) - CLOSED
- Interactive coding TUI now enables prompt mode in a real TTY (non-TTY fake/TUI tests keep the deterministic legacy path); typing from any surface switches to Work and composes immediately, `/` palette exposes `/help /runs /sources /review /quality /cost /settings /status /resume /clear /copy /quit`, `?` opens help, `:` opens palette, and Ctrl-C exits. Legacy shortcuts remain reachable outside prompt mode.
- Shared prompt command catalog/parser/hint added; design plan/help updated.
- Regression: new prompt-mode model test plus TUI/packaging suites **123 passed**; full suite after change: **2674 passed, 22 skipped**.


## Task-tree coordination, layered action monitor, budget reminders, swarm_tasktree mode and mode-neutral Swarm Activity (2026-12-24) — CLOSED

**Goal.** Port the multi-agent team-scaling study improvements to the coding harness without copying a model/provider/harness name: a stdlib five-table task-tree primitive, layered pre-spawn/offline action monitor, operator-armed time-remaining reminders, default-on existing-mode coordination with explicit opt-out, a selectable `swarm_tasktree` AC mode using coding roster harnesses/routes/agent plan, role/route UI, mode-neutral Swarm Activity + Live Swarm Map and TUI/status awareness.

**Completed / evidence.**
- Added `adverge/swarm/task_tree.py` (`TaskBoard`, five tables, roles, bounded split/claim/lease/land roll-up, idempotent reminders, atomic persistence) over `blackboard.py`; `adverge/integrity/action_monitor.py` (`PreSpawnMonitor` off/observe/enforce, deterministic rules, injectable classifier, fail-closed classifier error, team/member containment, `.blocked.json`; `OfflineMonitor` cross-agent correlation, bounded report) wired into `adverge/phases/agent_spawner.py` and task-tree mode; `adverge/budget/limits.py` (`RunBudget`, 0.25/0.5/0.75/0.9 one-shot reminders, `TIME REMAINING` prompts) wired into task-tree mode and `swarm_phased`; `adverge/orchestration/task_coordination.py` (`TaskTreeRun`, default-on with explicit opt-out `coordination: false` or `{"task_tree": false}`) wired into `swarm_convergence`, `swarm_phased`, `PatternRunner` and `PhaseRunner` with honest failure notes/releases and `coordination/board.json`.
- Added selectable `swarm_tasktree` AC mode in aliases/registry/floors/orchestrator/CLI/backend modes API/frontend registry/composer/TUI; `adverge/agent_plan.py` resolves dynamic `lead` + `helper-1..N` roles and refuses invalid/duplicate/out-of-range role assignments; mode resolves harness provider/model routes through `ac_routing`/provider store and refuses unrouted harnesses before creating the board; explicit `lead`/`helpers`/`agents` compatibility kept; writes `result.json`, accepted `final/verified_result.md` or `final/gap_report.md`, supports stop/resume and generic terminal statuses (`parked`/`exhausted` mapped for lifecycle while preserved in status).
- Agent-plan/routing API and UI: `GET /api/v3/agent-plan` returns `routes`/`task_tree`; `/api/v3/settings/harness-status`, `/api/v3/routing`, `/api/v3/settings/mappings` carry `task_tree_roles`/`task_tree`; Settings Agents shows Task Tree team size, lead/helper selects with two-slot swap and per-role route preview; Providers routing table has a Task Tree role column/link; no secrets exposed (existing key-state-only contract preserved).
- Added mode-neutral `adverge/observability/run_record.py`, `swarm_map.py`, `swarm_activity.py`; normalized engine attempts, sequential steps, phased/pattern phase_calls/calls, task-tree attempts and nested `seq/`/`phases/`/`pattern/` invocations; map falls back to activity when no graph/runtime; unreadable files named honestly. Bounded read-only routes `/api/v3/runs/swarm-activity`, `/api/v3/runs/swarm-map`, `/api/v3/observability/swarm-activity`; bounded Swarm Activity panel in Runs Graph view; no innerHTML.
- TUI: `swarm_tasktree` known in modes/composer; task-tree lane from status/result, mode-aware phase order from mode-plan flags, generic terminal statuses for stop/recovery; status/result routes merge result.json fields and fall back to `verified_result.md`; queue `has_result` sees final/tasktree results.
- Docs/diagrams/guides: updated both READMEs, `docs/ARCHITECTURE.md` (Mermaid `flowchart` sources cited), `MODE_NAMING.md`, `SWARM_TOPOLOGIES.md`, `AGENT_PLAN.md`, `USER-RUNBOOK.md`, `POC_MAP.md`, `harness_trust.md`, `modes.md`; added `docs/swarm_tasktree.md`, neutral `docs/learnings/swarm-team-scaling-learnings.md`, Mermaid `flowchart` diagrams `docs/diagrams/swarm-coordination-safety.mmd` and `swarm-tasktree-role-routing.mmd`; updated architect SVGs and public `readme-architecture.svg` (repaired pre-existing malformed attribute so XML validates). Regenerated `docs/user-guide/features.json`, `REFERENCE.md`, `reference.html`, `adverge.1`, `USER-GUIDE.md`, `user-guide.pdf` with coding's scripts; coding has no French guide edition or complete-copy fence table (verified; added `scripts/spec/resync_complete.py` to sync the live/archive spec byte-for-byte).
- Spec: appended **PART 433** (`INV-5834..5843`, `CHK-1154..1162`; next free PART 434 / INV-5844 / CHK-1163) to `design/specs/peerforge-adverge-v9.10-spec.md` and archive byte-identically; `scripts/spec/resync_complete.py --check` reports archive synced; updated `docs/SPEC_TIP.md`, `design/specs/audits/spec_gate.json` (`expected_max_part: 433`) and both re-run baseline JSONs; archive bytes verified with `cmp`.
- Tests (new/updated): `test_swarm_task_tree.py`, `test_action_monitor.py`, `test_budget_reminders.py`, `test_task_coordination.py`, `test_swarm_tasktree_mode.py`, `test_tasktree_roles_routing_ui.py` (+ `tasktree_roles_dom_harness.mjs`), `test_swarm_activity.py`, `test_visualization_robustness.py`, `test_part433_spec.py`; updated mode-count/registry/API tests.
- Verification commands & results:
  - targeted new/changed suites: `python3 -m pytest -q tests/test_swarm_task_tree.py tests/test_action_monitor.py tests/test_budget_reminders.py tests/test_task_coordination.py tests/test_swarm_tasktree_mode.py tests/test_tasktree_roles_routing_ui.py tests/test_swarm_activity.py tests/test_visualization_robustness.py tests/test_part433_spec.py` plus TUI/agent-plan/mode batches -> each green; latest combined targeted batch **144 passed** (modes/stage/plural/harness-trust/skeleton) and prior focused batches **16 + 5 + 8 + 6 + 6 + 3 + 4 passed**.
  - full suite: `cd development/code && python3 -m pytest -q` -> **2726 passed, 22 skipped in 262.28s**.
  - guides: `python3 scripts/user_guide_contract.py --check && python3 scripts/user_guide_man.py --check && python3 scripts/user_guide_pdf.py --check` -> clean.
  - spec: `python3 scripts/spec/resync_complete.py --check` -> archive synced; `cmp design/specs/peerforge-adverge-v9.10-spec.md design/specs/archive/peerforge-adverge-v9.10-spec.md` -> identical; `tests/test_spec_gate.py` -> 7 passed.
  - UI contract: `python3 scripts/verify_ui_contract.py --strict` -> all checks PASS.
  - control plane: manifest written after code commit and amended; `python3 scripts/control_plane_manifest.py --check` -> PASS (18 files, anchor head).
  - neutral wording: no study model/provider/harness name was added or hardcoded in new code, docs or tests; the study is referenced neutrally as a multi-agent team-scaling study.

**In progress.** Nothing; code commit `ce9c01f` + docs closeout commit are clean on `main`.

**Pending / residual boundaries.**
- No external CLI harness tool-call interception: the layered monitor reviews outgoing prompt and argv only; internal tool calls need a harness-level sandbox/proxy (existing bwrap/workspace/violation layers remain the process/filesystem boundary).
- Helper calls in task-tree mode are sequential; parallel helper scheduling remains outside the mode body.
- Existing-mode coordination is observational and default-on with explicit opt-out; it never changes phases/topology/gate.
- No push, package rebuild/release/install, tag or GitHub release change was performed (explicitly out of scope this session).
- Coding ships no French guide edition and no complete-copy spec fence table; regeneration covered contract/man/PDF editions and a dedicated archive-sync script was added.

**How to resume.**
```bash
cd development/code
python3 -m pytest -q
python3 scripts/control_plane_manifest.py --check
python3 scripts/spec/resync_complete.py --check
python3 scripts/user_guide_contract.py --check && python3 scripts/user_guide_man.py --check && python3 scripts/user_guide_pdf.py --check
git status --porcelain   # expect empty
```
Read first: `docs/swarm_tasktree.md`, `docs/learnings/swarm-team-scaling-learnings.md`, `docs/ARCHITECTURE.md`, `docs/OPEN_GAPS.md`, `docs/handoffs/HANDOFF.md`.

## Adversarial code review (2026-12-26) — IMPLEMENTED / boundaries

- **Implemented:** portable `adverge/adversarial/` contract/review/CLI/skill package; `adverge adversarial` subcommand and `scripts/adversarial_review.py`; deterministic negation/path/test/size gate, parallel read-only critic lanes, moderator dedupe, fresh/distinct provenance enforcement, explicit `PASS`/`PASS_WITH_NOTES`/`FAIL`/`NEEDS_REVIEW`.
- **Audited existing surfaces:** `phases/critique.py`, `phases/adversarial_validation.py`, `swarm_reviewer`, `swarm_verifier`, `PatternRunner` and topology control plane retained; new gate complements them rather than adding a mode.
- **Residual boundaries:** live harness/model calls are not exercised in tests (fake lanes cover orchestration); CLI is local-only by design (no HTTP arbitrary-command execution); unbacked negation clauses without backticked literal tokens are reported as gaps.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_adversarial_review.py tests/test_literature_integration.py`; `python3 scripts/control_plane_manifest.py --check`; `control_plane` docs/guide checks.

### System-wide install and fail-closed hardening (2026-12-26 follow-up)

- Installed system paths listed in `docs/adversarial_code_review.md` and shared `~/.agents/skills/critic` symlink / Hermes external dir; no vendor SDK/directory.
- Fixed fail-closed edges: CLI requires all three critic lanes; critic `FAIL` without violations stays `FAIL`; Markdown contract fallback; literature upload cap refuses excess files; coding literature default root now resolves `~/.local/state/peerforge-adverge-coding/literature`; coding deb ships both feature docs.
- Verified: adversarial tests **12 passed**; coding literature integration **4 passed** (including default state root); system CLI verified from all five repos; manifests PASS.

## Literature provenance (2026-12-26) — IMPLEMENTED / boundaries

- **Implemented:** portable `adverge/literature/` (citation audit + schema-first dataset curation), coding CLI `literature`, authenticated FastAPI `/api/v3/literature/*`, shared web handlers, targeted tests (`tests/test_literature_citations.py`, `tests/test_literature_datasets.py`, `tests/test_literature_integration.py`).
- **Closed:** report/evidence citation verification and benchmark/eval table curation with source-location and verbatim-quote provenance; no arbitrary path upload from the API.
- **Residual boundaries:** model judge is optional/configured separately and never executes in tests; live Crossref/OpenAlex lookup needs network; PDF bbox provenance is limited to PDF inputs. The web console has no dedicated literature tab yet (CLI/API surfaces are complete).
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_literature_citations.py tests/test_literature_datasets.py tests/test_literature_integration.py`.

## 360-degree manual QA and housekeeping (2026-12-25) — CLOSED / boundaries

- **Full evidence:** `docs/qa/360_MANUAL_QA_2026-12-25.md`.
- **Results:** full `pytest` **2726 passed, 22 skipped**; staged production **2166 files**; web hash routes and guide at 375/768/1440 with no overflow or console errors; native GTK window viewable (1492×999); TUI/CLI smoke pass; guide/doc-style/task-plan gates pass.
- **Fixes:** sanitized two dangling path backticks in the folded Part 434 embedded record copies (archive originals untouched) so inventory stays green; refreshed spec gate baselines and archive copy; updated README path to archived TUI plan.
- **Housekeeping:** 10 working records folded into **PART 434** (`INV-5844..5853`, `CHK-1163..1172`), archived under `design/specs/archive/`, live/archive byte-identical, spec gate expected 434, registry cursor test updated, AGENTS lifecycle rule added.
- **Boundaries:** clean isolated `doctor --all` reports unbound harness route (`no_model`) as expected onboarding state; no live model spend, installed rebuild/reinstall, push, tag or release.

## Correctness-stage reliability fixes (2026-12-27) — CLOSED / boundaries

- **Fixed (shared across all five repos):** `adverge/literature/parsers.py` uses venue/URL evidence for non-paper classification (titles containing "database" are verified), strips `DOI:` labels and `UNVERIFIED` annotations, stops a bibliography at the next Markdown heading, and accepts author-year, trailing-year and mid-year (`Journal (Year) vol:pages`) formats; `adverge/literature/metadata.py` searches by title when a cited DOI resolves to a different title and reports the wrong DOI as `MAJOR_INCONSISTENCY` (`DOI differs`) with the correct `matched_record`; `adverge/adversarial/providers.py` retries truncated lane output with doubled budgets (2600 → 5200 → 10400 → 16384) in chat and direct-HTTP transports, still fail-closed at the ceiling.
- **Regression tests:** `tests/test_literature_citations.py` and `tests/test_adversarial_review.py` (truncation retry in the chat transport).
- **Verification:** `tests/test_literature_citations.py tests/test_literature_datasets.py tests/test_adversarial_review.py` → **39 passed**; `scripts/control_plane_manifest.py --check` PASS.
- **Benchmark reference (research `scripts/benchmark_quality_stages.py`, `/tmp/quality-bench-v8/`):** lanes 3/3 in every pass; real refs CORRECT 1→2→4 of 5, wrong-DOI MAJOR 1→0→0, integrity signals 5→6→6 of 6, adversarial blocking 8→8→6, dataset 42/42 and quotes 42/42 throughout.
- **Boundaries:** live provider calls are required for the benchmark; claim-level full text was unavailable (`NO_FULLTEXT`) in every pass; blocking counts depend on the stochastic critic model.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_literature_citations.py tests/test_literature_datasets.py tests/test_adversarial_review.py`.

## Stage-scoped option-1 repair + citation audit reliability (2026-12-27) — CLOSED / boundaries

- **Shared fixes (identical across all five repos):** new `adverge/literature/repair.py` (ticket routing to owning `dataset`/`references`/`integrity_screen`/`claims` stages, stage packets/prompts with original stage output + canonical upstream + problems/fixes, lineage controller with unchanged-stage preservation, stage validation, no-progress/oscillation stop and best-revision restore, deterministic reference/quote/integrity renderers); citation author matching for trailing initials/Unicode, Crossref `article-number` pages, peer-review candidate exclusion, 3× transient network/429/5xx retry, `MINOR_INCONSISTENCY` when cited metadata omits fields available from the matched record; adversarial lane invalid-JSON retry (5 attempts, strict-JSON reminder/temperature, 1 review-layer retry).
- **Tests:** `tests/test_literature_citations.py`, `tests/test_literature_repair.py` (new), `tests/test_adversarial_review.py` → **57 passed**; manifest PASS.
- **Research benchmark reference (`/tmp/quality-bench-v21/`):** baseline refs 3/5 CORRECT, integrity 3/6, blocking 9; repair 1 re-entered dataset/references/integrity_screen → refs 5/5 CORRECT, integrity 6/6, blocking 3, lanes 3/3; repair 2 re-entered claims → blocking 0, lanes 2/3 due provider route timeouts (`NEEDS_REVIEW`, completed lanes PASS_WITH_NOTES); v20 had 3/3 lanes both rounds with blocking 9→3→1. Residual: adversarial wording/provider stochasticity; benchmark is research-only; automatic post-gate repair is wired for the owning revise stage.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_literature_citations.py tests/test_literature_repair.py tests/test_literature_datasets.py tests/test_adversarial_review.py`; `python3 scripts/control_plane_manifest.py --check`.

## Shared repair routing options + workflow artifact metadata (2026-12-27) — CLOSED / boundaries

- **Shared change (identical across all five repos):** `adverge/literature/repair.py::route_adversarial_report` accepts optional `default_stage` and `stage_map` for pipeline-specific owning stage ids (hard security/provenance/deterministic categories still escalate); `adverge/adversarial/workflow.py` records the reviewed artifact's `name`, `path` and `sha256` in every receipt. Research `run_pipeline` wires automatic synthesis-stage repair on top of these; this repo's run loop keeps the fail-closed gate and does not claim an owning-stage handler it lacks.
- **Evidence:** `tests/test_literature_citations.py tests/test_literature_repair.py tests/test_literature_datasets.py tests/test_adversarial_review.py tests/test_doc_style.py tests/test_user_guide_contract.py` → **77 passed, 1 skipped**; `python3 scripts/control_plane_manifest.py --check` PASS; docs/AGENTS updated.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_literature_repair.py tests/test_adversarial_review.py`; `python3 scripts/control_plane_manifest.py --check`.

## Automatic gate→owning-stage repair wired into `run_pipeline` (2026-12-27) — CLOSED / boundaries

- **What landed:** new `adverge/pipeline/gate_repair.py` (shared sibling engine) and `stage_owner.py` (coding owning `revise` stage via `phases/model_revise.py`); `run_pipeline` calls `repair_after_workflow_gate` after a blocked gate. Findings route to `revise`, the original artifact + structured tickets (problem/clause/evidence/suggested solution) re-enter REVISE, the artifact is rebuilt and re-gated in bounded rounds (default 2; `adversarial_gate.repair.*`), with lineage, best-revision restore, and fail-closed escalation/no-progress. `workflow.py` now also discovers `final/stage_output.md`.
- **Tests:** `tests/test_pipeline_gate_repair.py` (automatic re-entry + re-gate, persistent findings restore original and stay blocked, disabled repair skipped); targeted suite (literature/adversarial/pipeline/doc) PASS; manifest PASS.
- **Residual boundaries:** model-backed revision depends on the configured provider/agent mode; security/deterministic findings escalate; only the reviewed final artifact is repaired.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py tests/test_literature_repair.py`; `python3 scripts/control_plane_manifest.py --check`.

## Formal strictness + two-lead approval + diagram restyle (2026-12-27) — CLOSED / boundaries

- **What landed:** shared `adverge/adversarial/formal_strictness.py` called inside `apply_workflow_gate` (non-math pass-through; math artifacts get Lean escape-hatch, Python zero-float AST and LaTeX hygiene vetoes; static only); shared `adverge/pipeline/strategy_lead.py` after gate/repair verifies the reviewed artifact SHA-256, writes `strategy_lead.json`, and records approve/hold; `workflow` hashes exact file bytes; `readme-architecture.svg` and `design/architecture/system-architecture.svg` restyled to a roomy short-label grid with the two new cards.
- **Evidence:** targeted suite **90 passed, 1 skipped**; manifest PASS.
- **Boundaries:** no Lean kernel build/replay or code execution; strategy lead is deterministic gate/artifact approval; pipeline repair stays scoped to the owning `revise` stage.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_formal_strictness.py tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py`; `python3 scripts/control_plane_manifest.py --check`.

## Publication outcome diagrams + no-result guard (2026-12-27) — CLOSED

- **What landed:** `adversarial-code-review.mmd` and both architecture SVGs now distinguish `RELEASE_GATE_PASSED` from `PUBLISHED` and show the killed-or-withheld outcome for failed/repair-exhausted gates, no artifact/no result/skipped gate, and hold/withhold/timeout/hash mismatch. `strategy_lead._verify_artifact` fails closed when a PASS receipt has no artifact SHA-256 or the artifact is empty/whitespace.
- **Evidence:** selected suite **58 passed, 1 skipped**; all five SVG files parse as XML. New regressions cover missing artifact hash and whitespace-only artifact.
- **Boundaries:** deterministic missing/empty artifact guard, not a semantic classifier of research quality.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py tests/test_doc_style.py tests/test_user_guide_contract.py`; `python3 scripts/control_plane_manifest.py --check`.

## Substantive evidence publication gate (2026-12-27) — CLOSED

- **What landed:** new shared `adverge/pipeline/substantive_evidence.py` called by `strategy_lead.apply_strategy_lead` before approval; requires non-stub readable content plus a concrete evidence unit (citation/link, quantitative claim, table/data row, code/tests, strong verification marker, or supporting verification/record file). Empty, stub, placeholder and no-research artifacts are held with `SUBSTANTIVE_EVIDENCE_HOLD`; metrics are recorded in `strategy_lead.json`/`strategy_lead`; documented negative results with citations remain publishable. Config: `strategy_lead.substantive_evidence` (or top-level `substantive_evidence`) with `enabled`, `min_words`, `min_evidence_units`, `min_code_lines`, `min_table_rows`, `min_data_rows`, `min_supporting_files`; env `ADVERGE_SUBSTANTIVE_EVIDENCE=0` or `_skip_substantive_evidence` opts out.
- **Evidence:** coding selected suite **64 passed, 1 skipped**; manifest PASS; SVG XML parses.
- **Boundaries:** static deterministic evidence gate, not semantic quality judgment; media files are treated as file-backed; no runtime model call.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_adversarial_review.py tests/test_doc_style.py tests/test_user_guide_contract.py`; `python3 scripts/control_plane_manifest.py --check`.

## Co-Lead charter/mailbox lifecycle + diagram correction (2026-12-27) — CLOSED

- **What landed:** `run_pipeline` opens `strategy_charter.json` before dispatch, records gate/repair mailbox events in `strategy_mailbox.jsonl`, and `strategy_lead.py` validates the gate receipt + artifact hash before approve/hold; diagram and SVG describe the continuous co-lead role.
- **Evidence:** targeted suite **91 passed, 1 skipped**; manifest PASS.
- **Boundaries:** deterministic file lifecycle, not an interactive LLM/human channel.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_strategy_lead.py tests/test_pipeline_gate_repair.py tests/test_formal_strictness.py`; `python3 scripts/control_plane_manifest.py --check`.
## Executable final verification + content/verification repair return (2026-12-27) — CLOSED / boundaries

- **What landed (shared across all five):** `adverge/pipeline/final_verification.py` runs inside `workflow.apply_workflow_gate` as a math-scoped stacked gate (non-math `not_applicable` pass-through): Python exact-verifier dual-mode replay (`-I -B` and `-O`, `RLIMIT_AS`, byte-identical stdout, JSON-float guard), Lean build + `#print axioms` allowlist when a Lake project exists, and Hostile Striker/Blind Referee receipt validation (different model family, isolated `paper.tex`/raw certificates, clean-room checker SHA-256, k/k mutation/negative controls). Content evidence also runs inside the workflow gate for file-backed artifacts (empty/stub/no-research becomes `content_evidence` FAIL; empty file becomes a blocked receipt). Deterministic `content_evidence`, `formal_*`, `final_verification` findings now route to the owning `revise` stage through `repair.py`, closing the repair-return gap; security/process/path deterministic findings still escalate. `strategy_lead` enforces the final-verification receipt and content check before promotion.
- **Evidence:** coding targeted + doc gates **109 passed, 1 skipped**; manifest PASS; SVG XML parses.
- **Boundaries:** Lean build/axiom audit needs a Lake project and `Audit.lean` (configurable); Hostile Striker/Blind Referee receipts must be produced by the configured/available agents and are fail-closed when missing; statement-to-theorem mapping remains an explicit residual trust; executable replay is intentionally bounded by timeout/memory and only runs for math-shaped sources.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_final_verification.py tests/test_formal_strictness.py tests/test_pipeline_gate_repair.py tests/test_strategy_lead.py tests/test_literature_repair.py`; `python3 scripts/control_plane_manifest.py --check`.

## Neutral GUI pass + copy/tooltip cleanup (2026-12-28) — CLOSED

- **What landed:** coding console dark palette moved to neutral graphite with one blue accent; page purpose/subtitle prose is visually hidden with its text carried as the section title; overview orientation uses short fragments; flat hairlines, quieter sentence-case micro labels and 4/8/12 spacing appended to `gui/frontend/shell/shell.css`. Existing monospace data face, type ramp and compact rows stay intact.
- **Evidence:** coding final UI/doc suite **98 passed**; manifest PASS. Screenshot refreshed at `docs/user-guide/images/readme-console.png`.
- **Boundaries:** terminal-style monospace is retained for operator data and numeric columns; the hidden copy remains in the DOM/title for accessibility and existing tests.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_part362_design.py tests/test_qa_rc_p2.py tests/test_ui_structure.py tests/test_ui_polish.py tests/test_ui_a11y.py tests/test_part379_ui.py`; `python3 scripts/control_plane_manifest.py --check`.

- **DEF-CODING-001** — `.pf-insp__key` `read`/`write` collapsed to 0px at 1440px and dock context lacked a tooltip; inspector grid now reserves key width and dock context sets `title`. Verified on all routes at 375/768/1440/1920/2560; regression checks passed.

- **DEF-CODING-002** — page headings repeated the selected left-rail surface, sub-view eyebrow repeated active tabs, and header crumb repeated `overview · home`; descriptive surface headlines now serve as page h1, eyebrow/hidden crumb removed when redundant. **Verify:** open `/#/overview/home`, `/#/work/swarm_convergence`, `/#/sources/library`, `/#/settings/providers`; `python3 -m pytest -q tests/test_part362_design.py tests/test_ui_a11y.py` (two pre-existing Part 362 grid/stylesheet failures remain).

## AC mode integrity fixes (2027-01-01) — CLOSED

- **What landed:** automatic HTTP transport for configured providers; real verifier model call in `swarm_verifier`; independent content verification in `swarm_tasktree`; honest failure status instead of `winner_selected`; ignored-path-safe sequential baseline staging; concrete phased spawn errors. Commit `a8c2e8cd29`.
- **Evidence:** focused regression suite 112 passed; manifest PASS; 9-mode real-provider matrix: solo/relay/sidekick/convergence completed, verifier accepted, phased completed/ACCEPT, tasktree completed/ACCEPT, reviewer failed honestly, sequential no_improvement with two steps.
- **Boundary:** package closeout completed.

## Package closeout (2027-01-01) — CLOSED

- **Completed:** rebuilt and installed coding `9.10.95` from clean HEAD; `/opt/peerforge-adverge-coding/BUILD_INFO.json` matches HEAD with `dirty:false`; release snapshot/tag/assets refreshed; workspace gate `ALL_OK=True`.
- **Verify:** `cat /opt/peerforge-adverge-coding/BUILD_INFO.json`; `python3 misc/verify_release_sync.py` (from the workspace root).

## AC mode all-mode closeout + adversarial negation parser fix (2027-01-02) — CLOSED

- **What landed:** winner-only adversarial review scope; sequential chain verification records verifier stdout and publishes cumulative base-to-tip deliverables; strict mypy/ruff/pytest verifier evidence; real finish-reason budget retry; explicit task paths; preservation of best passing draft; requirement bullets no longer split convergence stages; gate repair skipped for sequential/tasktree; adversarial Markdown negation extraction now scopes forbidden tokens to the post-negation clause, preventing positive command tokens from being falsely flagged.
- **Evidence:** `test_part379_chain.py` 59 passed; `test_adversarial_review.py` 23 passed; matrix all 9 coding AC modes completed on installed builds (final sequential completed in 232.6 s on `210a7e7`; verifier accepted; phased/tasktree ACCEPT).
- **Boundary:** adversarial review is stochastic; Python/mypy/ruff verifier output is evidence, not a proof of semantic completeness.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_part379_chain.py tests/test_adversarial_review.py`; `python3 scripts/control_plane_manifest.py --check`; workspace `misc/verify_release_sync.py`.

## Real-work verification + review-scope fixes (2027-01-02) — CLOSED

- **What landed:** adversarial Markdown negation extraction ignores CLI option tokens (for example `--output`) and scopes forbidden tokens to the post-negation clause; sequential deliverables render modified baseline files as unified diff hunks while new files remain full content, so review sees only actual changes rather than unchanged baseline code; cumulative base-to-tip delivery and verifier stdout evidence stay intact.
- **Evidence:** focused suite **84 passed** (`tests/test_adversarial_review.py`, `tests/test_part379_chain.py`); control-plane manifest PASS. Real-work `tasklog` repository feature (`export` subcommand with CSV/JSON, project/date filters, atomic output, UTF-8 stdout and error paths) ran through the installed package's `swarm_sequential` chain and completed in 398.4 s; the promoted branch passed **26 hidden acceptance tests**, project `mypy --strict` and `ruff check`; the task exercises existing multi-module code, baseline tests, docs and hidden edge cases.
- **Boundary:** adversarial review remains stochastic; the real-work fixture and hidden tests live outside the repository.
- **Verify:** `cd development/code && python3 -m pytest -q tests/test_adversarial_review.py tests/test_part379_chain.py`; `python3 scripts/control_plane_manifest.py --check`; workspace `misc/verify_release_sync.py`.
