# UI progress dock browser QA — peerforge-adverge-coding (2026-12-14)

Server: `python3 -m adverge.cli serve --host 127.0.0.1 --port 8649` from
`development/code`; headless Chromium at 1365x768 and 390x800.

## Results

- One `#pf-progress-dock` (`role="status"`, `aria-live="polite"`) mounted in
  the lower-left rail above `.pf-rail__foot`; the existing rail footer and
  8-cell status bar / runtime chip remain.
- Page/view labels measured while hash-routing the live shell:
  - `#/overview/home` → `overview · home`
  - `#/work/swarm_convergence` → `work · swarm_convergence · compose`
  - `#/runs/all` → `runs · all · list`
  - `#/sources/add` → `sources · add`
  - `#/settings/appearance` → `settings · appearance`
  - `#/quality/research` → `quality · research`
  - unknown route → `not-found · route`
- Idle state is `No active task` with no invented progressbar. Pure tests in
  `tests/test_progress_dock_ui.py` cover real `/tasks` progress segments,
  `/status/{id}` lifecycle/current phase, sequential steps, ingest rows,
  Starting/Queued activity, runtime-chip reuse, ARIA progressbar only with a
  real total, and no-fake-progress cases.
- Layout: `scrollWidth == innerWidth` at 1365 and 390 (no horizontal overflow);
  at 390 the rail becomes the top row and the dock fits as a compact row.
- External resource origins: `[]` (all resources same-origin).
- Screenshots:
  - `docs/qa/images/2026-12-14/coding-home-dock.png`
  - `docs/qa/images/2026-12-14/coding-work-dock.png`
  - `docs/qa/images/2026-12-14/coding-mobile-dock.png`

## Automated gates

- `tests/test_progress_dock_ui.py` (13) + `tests/test_provider_policy_routing.py`
  (4) + existing GUI/type/theme/a11y/contract gates: 266 targeted passed.
- `python3 scripts/verify_ui_contract.py` PASS; `node scripts/ui_contract_test.mjs`
  69/69; `node scripts/ui_smoke_test.mjs` 30/30; `python3 scripts/audit_ui_wiring.py`
  PASS; `scripts/ui_conformance.py` regenerated `reports/UI_CONFORMANCE.md`
  (script-derived 31/38; prior committed 38/38 was stale).
- Provider routing: empty saved state directory resolves the packaged policy
  default via `effective_records()`; explicit harness mapping wins; no usable
  record falls back to the local classification chain.
