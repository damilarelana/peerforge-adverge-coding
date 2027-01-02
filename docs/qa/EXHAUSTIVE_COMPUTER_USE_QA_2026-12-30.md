# Exhaustive computer-use QA — 2026-12-30 — peerforge-adverge-coding

Status: **PASS with boundary register** (deep interaction pass).
Method: Playwright Chromium against the installed loopback console
(`http://127.0.0.1:8765`) plus source/static route registry.

## Coverage

| Surface | Checks executed | Result |
|---|---|---|
| All hash routes | 41/41 routes including all 9 Work modes, 8 Settings subs, not-found; 0 console/page errors, 0 HTTP >=400, 0 overflow at 1440 | PASS |
| Settings → Providers | `Providers` / `Routing` / `Checks` role-tab switches; Check tab `Run preflight`; `Copy curl` present | PASS |
| Settings → Data clean | folder buttons (Run records, Result exports, Run logs, Cache & scratch, Artifacts, Literature records, Ledger, Trash), refresh, disabled destructive actions guarded | PASS |
| Sources → Add | Files / Images / Links / Text tabs switch panels | PASS |
| Help / shell | Help drawer topics Routes, Keyboard, Known limits; command palette; theme; inspector | PASS |
| Static | 41-route registry parse; no unbound button IDs or missing handlers found | PASS |

## Findings

No new product defects reproduced in this pass. Submission/run start,
approval/rejection, destructive data clean, key writes and downloads remain
explicit BOUNDARY items.

## Evidence

- Playwright route crawl: 41 routes, 0 console/page errors, 0 HTTP >=400.
- Provider tabs `Routing` and `Checks` change rendered content and stay selected.
- Source tabs `Images`, `Links`, `Text` change the form; `Files` is the default.
- `help` drawer renders all inspected topic sections without console errors.


## Pill and label clipping follow-up (2026-12-30)

Method: Playwright Chromium against all routes/states at 375, 768, 1440, 1920 and 2560px, including role-tab switches and opened `<details>` panels; scanned pills/badges/chips, buttons, labels and controls for `scrollWidth > clientWidth` / `scrollHeight > clientHeight` clipping and missing tooltips.

- **DEF-CODING-001** — `.pf-insp__key` `read`/`write` collapsed to 0px at 1440px and dock context lacked a tooltip; inspector grid now reserves key width and dock context sets `title`.
- Result after fix: verified separately across 375–2560px; remaining ellipsis is intentional truncation with `title` (e.g. supervisor file tree).

## Heading de-duplication (2026-12-30, live follow-up)

- **DEF-CODING-002** — page headings repeated the selected left-rail surface (`Overview`, `Work`, `Sources`, ...), the active sub-view was printed again as a page eyebrow, and the header crumb repeated `overview · home` a third time. Added descriptive `headline` text per surface registry entry, used it for the page h1, suppressed the eyebrow when page sub-view tabs are present, and removed the duplicate header crumb. Live verified in installed `9.10.95`: `System state at a glance`, `Compose and run a task`, `References runs read first`, `Configure providers, behaviour and data`; no page eyebrow when tabs exist; no header crumb. Design/a11y tests pass except two pre-existing Part 362 contract failures (two stylesheet links; five-column shell grid) unrelated to this change.
