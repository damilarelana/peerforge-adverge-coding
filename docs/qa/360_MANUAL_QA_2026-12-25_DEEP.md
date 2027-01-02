# 360-degree manual QA and computer-use — coding (2026-12-25, deep pass)

**Status:** COMPLETED locally. Staged `production/code`, isolated
`HOME=/tmp/opencode/qa-2026-12-25-deep/home-coding2`, loopback service on
`:18765`; no live model/provider call, push, or rebuild/release.

## Observed evidence

| Area | Checks and observations | Result |
|---|---|---|
| Web routes | `#/overview/home`, `#/work/swarm_tasktree`, `#/work/swarm_sequential`, `#/sources/library`, `#/review/queue`, `#/runs/all`, `#/runs/graph`, `#/quality/invariants`, `#/cost/today`, `#/settings/providers`, `#/settings/agents?mode=...`, unknown mode (404 `unknown-mode`), unknown sub (default), legacy alias `#/work/solo`→`swarm_solo`, traversal (404 `traversal`); zero console/page errors; zero overflow at 375/768/1440 | PASS |
| Work composer | 9 selectable AC modes incl. Task Tree; topology choices complete/mesh/federated/parallel_paths/ring/star/debate; stage/utility controls; plan summary; `Plan agents` from Task Tree now opens `#/settings/agents?mode=swarm_tasktree` with Task Tree active and lead/helper role selects | PASS after fix |
| Task Tree editor | Mode chips, team size field, lead/helper role selects, duplicate-harness swap, per-role route previews, Save as mode default / Reset; roster 7/7 routable | PASS |
| Runs / Swarm Activity | `Runs → Graph` renders SWARM ACTIVITY with honest `no task directory at .../production/code/tasks` empty state and source route note | PASS |
| Inspector / palette / help | Inspector closes (`data-inspector=closed`, pane display none, main width grows); help drawer and palette open; theme toggle; guide link | PASS |
| Sources edge | Add-link input rejects empty/invalid via native validation without network writes; existing list/empty state honest | PASS |
| Native GUI | `/usr/bin/python3 gui/native/peerforge_native.py --url http://127.0.0.1:18765` → GTK/WebKit window **PeerForge Adverge Coding** (`wmctrl`); venv python without `gi` gives named dependency refusal (expected) | PASS |
| TUI | `--once` overview/providers frames at 80×24; providers view lists 7 records; PTY interactive `/help`, palette, `/context`; **Ctrl-C now exits 0 without traceback** | PASS after fix |
| CLI / launcher | `coding --version` 9.10.95, `--help`, `--doctor`, no-TTY rc 2; `adverge.cli modes` 12 ids; `doctor --modes` PASS; `doctor --all` clean state fails only `INV-PURGE` with named `no_model` (honest onboarding); mode contract gate exits 0 | PASS after fix |

## Findings fixed

1. Clicking `Plan agents` from Task Tree lost `?mode=` because `pf-router.js`
   dropped the `mode` query on every route. The router now keeps `mode` only
   for `#/settings/agents`; Work still drops `?mode=`; `scripts/ui_contract_test.mjs`
   covers both accepted and dropped cases.
2. Coding TUI Ctrl-C raised an unhandled `KeyboardInterrupt` and printed a
   traceback (exit 2). `adverge/tui.py` now catches it after
   `curses.wrapper()` restores the terminal and returns 0; regression test in
   `tests/test_tui_features.py`.
3. `scripts/check_mode_contract.py` missed `swarm_tasktree`; updated.
4. Work mode-field copy said "Eight AC modes" (9 selectable) and help drawer
   used `#/work/swarm_rsi` as the mode example; corrected.
5. README overclaimed that Live Swarm Map renders in Runs Graph; corrected to
   Swarm Activity in the Graph view and the map projection API-only.

## Tests and gates

- TUI: `tests/test_tui_features.py` (including new Ctrl-C test) + agent-plan /
  task-tree UI / spec suites → **62 passed**.
- Router contract: `node scripts/ui_contract_test.mjs` → **71/71**.
- Docs: `scripts/check_docs.py README.md docs/user-guide` clean;
  `scripts/user_guide_contract.py --check` clean.
- Mode contract: rc 0 (`ALL_MODE_IDS = 12`).

## Residual boundaries

- `doctor --all` reports `no_model` on a clean isolated state (no harness route
  bound); expected and not masked.
- Installed `.deb` rebuilt/reinstalled 2026-12-25; installed Agent Plan saves
  now seed and write `$ADVERGE_STATE_DIR/config.json` instead of the read-only
  `/opt` package config. Installed UI deep link, native selftest, TUI and CLI
  were verified. No live external provider run was made.
