# Exhaustive computer-use QA — 2026-12-29 — peerforge-adverge-coding

Status: **ADOPTED / PASS with boundary register**.
Method: Playwright Chromium automation against the installed loopback console
(`http://127.0.0.1:8765`), all 41 registered hash routes, installed native
window launch/resize, CLI/TUI snapshots, DOM inspection, link sweep, and
static selector scan.

## Coverage

| Surface / route set | Routes | Verification | Result |
|---|---:|---|---|
| Overview (`home/activity/fleet`) | 3 | load, nav, theme, inspector, links | PASS |
| Work (`9` modes) | 9 | all mode routes load; composer/topology controls visible | PASS |
| Sources (`library/add/patterns`) | 3 | type tabs (`Files/Images/Links/Text`), file input, inspector | PASS |
| Review (`queue/history/conversations`) | 3 | routes load, search filter input | PASS |
| Runs (`all/graph/experiments/time-travel`) | 4 | routes load, status filter options | PASS |
| Quality (`6` subs) | 6 | all routes load | PASS |
| Cost (`4` subs) | 4 | all routes load | PASS |
| Settings (`8` subs) | 8 | subnavigation, appearance selects, providers views, data-clean folders, agents route | PASS |
| Not-found route | 1 | explicit not-found surface | PASS |
| Native GUI | one window | launch, attach to `:8765`, resize, close | PASS |
| CLI/TUI | help/version/`--tui --once` | installed commands | PASS |

- 41/41 hash routes loaded with 0 console errors, 0 page errors, 0 HTTP >=400,
  and 0 horizontal-overflow failures.
- Home inventory: 59 controls. Safe interaction probe covered 17 controls
  (theme persist, help drawer, inspector toggle, 8 rail surfaces, 7 settings
  subs, Plan agents navigation, Review search, Runs filter, provider copy-curl,
  viewer popup, data-clean folder tabs, sources type tabs). All safe clicks
  produced observable state changes or explicit no-op-for-active-tab behavior.
- Provider view switches (`harnesses`, `modes`, `agents`, `reconfigure`,
  `connections`) verified after opening the Advanced details disclosure.
- Provider `Copy curl` changed the clipboard; `Open viewer` opened the loopback
  viewer page (`:8780`).
- Internal link sweep: 1/1 (`Guide`) HTTP 200. Static scan: 0 unbound button
  IDs, 0 unmatched data-action values, 0 missing onclick functions.

## Findings

No product defects were reproduced in this pass.

Boundaries:

- Task submission/run start, approval/rejection, destructive data-clean actions,
  provider key writes, and external downloads were not executed against live
  user data.
- The viewer popup was opened and closed; viewer-internal controls share the
  viewer service and were not part of this console route inventory.
- Native window internal controls load this same verified UI; OS file pickers
  are outside DOM automation.

## Evidence

- Installed native window `PeerForge Adverge Coding` opened, resized to
  `960x640`, stayed alive, and closed cleanly.
- `coding --help`, `coding --version`, `coding --tui --once` exited 0.
- Playwright route crawl: 41 routes, 0 errors, 0 overflow.
- No source changes were required in this repository.
