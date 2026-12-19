# UI conformance snapshot (INV-5168..INV-5205)

Derived from the specification by `scripts/ui_conformance.py`. A clause is **tested** when its invariant row's test id appears in `scripts/`; **declared-only** when it does not. Presence is not proof of strength: a static check guards drift, it does not exercise the page. Behavioural coverage lives in `ui_smoke_test.mjs`.

| INV | Clause (short) | Test | Evidence |
|---|---|---|---|
| INV-5168 | `#/overview/home` renders exactly three regions at rest: the situation band, the runs re | T-UX-01 | tested |
| INV-5169 | The situation band has at most eight cells and at most six per row; every cell links to  | T-UX-01 | tested |
| INV-5170 | Settings has exactly six sections in the order of §349.5.1; a seventh requires a Part ed | T-UX-02 | declared-only |
| INV-5171 | Providers & routing is a tier-1 Settings section with three views (`status`, `routing`,  | T-UX-02 | declared-only |
| INV-5172 | Provider key presence is tri-state (`present`/`missing`/`none`); the payload carries var | T-UX-03 | declared-only |
| INV-5173 | A run-blocking provider fact is stated at Rest in the composer (as the disabled Submit h | T-UX-04 | declared-only |
| INV-5174 | Settings → Advanced is a three-tab workspace; exactly one group is visible at a time; sc | T-UX-05 | tested |
| INV-5175 | The pattern table displays exactly six methods and five statuses (`candidate`, `promoted | T-UX-06 | tested |
| INV-5176 | Every observability family has exactly one canonical home in the map of §349.6.2; the Ov | T-UX-07 | tested |
| INV-5177 | The library tabs are **Curated** and **Discovered**; Curated is editable and durable, Di | T-UX-08 | tested |
| INV-5178 | A bulk link paste accepts at most `bulk_links_max` (default 50) URLs per batch, dedupes  | T-UX-09 | tested |
| INV-5179 | Files upload one per request, at most `file_upload_concurrency` in flight; an oversize f | T-UX-10 | tested |
| INV-5180 | The add view shows the three-stage strip (Choose, Review, Extract); the strip reflects s | T-UX-11 | tested |
| INV-5181 | Every control named in §349.9.1 carries a hint of ≤ 80 characters and a resolvable `aria | T-UX-12 | tested |
| INV-5182 | The page-mode rule of §349.2.2 is applied: a simple page has ≤ 6 controls and no table;  | T-UX-13 | declared-only |
| INV-5183 | A feature becomes a workspace only when it passes all three tests of §349.2.2 (outlives  | T-UX-14 | tested |
| INV-5184 | A dense table above 20 rows may group rows under sticky group headers, but never nests a | T-UX-15 | tested |
| INV-5185 | The status bar shows a conditional `providers` chip only when at least one enabled harne | T-UX-16 | tested |
| INV-5186 | The workspace map of §349.3 is total: every surface sub and every legacy panel named in  | T-UX-17 | tested |
| INV-5187 | The Help topic `help-numbers` lists every observability family and its home; every hint  | T-UX-18 | tested |
| INV-5188 | The Help register of §350.3 has exactly the topics shown, with those ids; every hint in  | T-UX-21 | tested |
| INV-5189 | The first-route panel appears at Rest only when zero harnesses are schedulable, has thre | T-UX-22 | declared-only |
| INV-5190 | The run Files view lists every `source_ids` entry in sent order; a skipped source keeps  | T-UX-23 | tested |
| INV-5191 | The event ledger renders five columns in the order of §350.7, newest first, 200 rows per | T-UX-24 | tested |
| INV-5192 | The hint inventory is closed: a control on `#/overview/home`, `#/settings/providers`, or | T-UX-25 | tested |
| INV-5193 | The status bar has at most eight cells and never a ninth; while a run is active the `mod | T-UX-26 | tested |
| INV-5194 | The review queue is one surface (`#/review/queue`) with six data columns (`ref`, `agent` | T-UX-27 | tested |
| INV-5195 | Every control in a mandatory class (§347.4.2) on every surface has a hint of ≤ 80 charac | T-UX-28 | tested |
| INV-5196 | Routing has exactly one presentation — the four-column table of §352.2 with an inline ro | T-UX-29 | declared-only |
| INV-5197 | The status bar renders at most the eight cells of §351.2 and no badge; `pf-statusbar.js` | T-UX-30 | tested |
| INV-5198 | The frontend is exactly the 33 files of §354.2; `index.html` loads no other script; no ` | T-UX-31 | tested |
| INV-5199 | A review selection of any size posts `POST /review/bulk` with `{action, ids, note}` and  | T-UX-32 | tested |
| INV-5200 | The run detail has exactly three tabs (Summary, Files, Events); Summary is the default;  | T-UX-33 | tested |
| INV-5201 | Settings renders a surface-local control listing its six sections in the §349.5.1 order, | T-UX-34 | tested |
| INV-5202 | Every external read returns one of `SUCCESS_WITH_DATA`, `SUCCESS_EMPTY`, `UNREADABLE`, ` | T-OBS-01 | tested |
| INV-5203 | Every external write records `ATTEMPTED`, `CONFIRMED`, `FAILED`, or `AMBIGUOUS`; no depe | T-OBS-02 | tested |
| INV-5204 | Human-owned configuration is read-only to the agent and re-read every run; an unreadable | T-OBS-03 | tested |
| INV-5205 | A budget stop is `BUDGET_STOPPED`, distinct from completed, failed, and empty; the check | T-OBS-04 | tested |

**31 of 38** clauses have a named test that exists in `scripts/`; the other 7 are the build queue.

## Method

- Read every `INV-5168..INV-5205` row whose table row names a test id.
- Search `scripts/`, `tests/`, and `adverge/` for that id. The smoke test names its ids in the assertion label; the static verifier names them in each check's docstring.
- Presence is not proof of strength; a comment is not a test.
- Regenerate after any Part edit: `python3 scripts/ui_conformance.py`.
