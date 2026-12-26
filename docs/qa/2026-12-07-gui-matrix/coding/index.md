# coding — GUI matrix (2026-12-07)

Driven against the staged tree (`production/code`), not the checkout.

| # | route | what it shows |
|---|---|---|
| 1 | `/#/overview/home` | Overview surface — `01-overview.png` |
| 2 | `/#/work/swarm_convergence` | Work surface: submit checklist and composer — `02-work.png` |
| 3 | `/#/runs/all` | Runs table — `03-runs.png` |
| 4 | `/#/review/queue` | Review surface — `04-review.png` |
| 5 | `/#/quality/invariants` | Quality surface — `05-quality.png` |
| 6 | `/#/cost/today` | Cost surface — `06-cost.png` |
| 7 | `/#/sources/library` | Sources surface — `07-sources.png` |
| 8 | `/#/settings/appearance` | Settings surface — `08-settings.png` |
| 9 | `/#/no-such-surface` | The router's not-found surface — `09-not-found.png` || 16 | `/#/settings/providers` | Hardware envelope on Connections: six measured tiers, $/h, tok/s, $/M per output token, provenance disclosure — `16-hardware-envelope.png` |


## Dialogs and a live run (2026-12-08)

The nine page shots above were the first pass. This pass drove the dialogs and
one AC run **started from the UI**, on the staged tree with a real provider:

| # | surface | interaction | evidence |
|---|---|---|---|
| 10 | shell / any | `Help` opens the modal drawer; `Close` returns focus | `10-help-drawer.png` |
| 11 | Settings → Providers | `Delete` on the throwaway `QA Temp` record; the browser confirm was accepted and the record removed | `11-provider-delete.png` |
| 12 | Sources → Library | select the throwaway paste, `Delete`; the confirm was accepted and the row removed | `12-source-delete.png` |
| 13 | Settings → Data | `Clear local data`; the confirm was accepted and preferences were reset | `13-settings-clear.png` |
| 14 | Work → Swarm · Solo | task submitted through `Submit task`; `ADVERGE_AGENT_MODE=http` called the live route | `14-run-live.png` |
| 15 | Runs → All | the same run in the ledger: `COMPLETED`, `output · checks pass`, 1/2 checks | `15-runs-live.png` |

The exact confirm strings are recorded in `dialog-evidence.json`; they are the
browser's message, not a summary:

- provider: `Delete provider qa-temp?`
- source: `Delete “qa-dialog-source.md”? Runs that already used it keep their copy.`
- settings: `Clear local preferences and the saved Work draft?`

The live run (`b93ed12b-964b-4a24-9586-8f5b53590eab`) completed with
**718 input / 914 output tokens**, **$0.00035644**, a real
`final/stage_output.md` (533 B), and **1 of 2 deterministic checks passed**.
The failed check is an unmeasured gate (`assertions_not_removed` on a first
round, `cyclomatic_complexity` without radon), not a failing test: pytest,
mypy, ruff, coverage, the canary and the dead-code gate all passed. The earlier
run (`4ddfa054…`) is the same shape at 718/1,224 tokens and $0.00044324.

Two defects surfaced while driving it, and both are fixed in this change:

- staging excluded **every** directory named `ledger`, including the
  `adverge/ledger` code package, so a staged run died with
  `ModuleNotFoundError: No module named 'adverge.ledger'`. The stager now keeps
  a ledger directory that carries `__init__.py` and removes only its runtime
  `*.jsonl`/`*.db` files.
- Work's deliverable card could stay `NO OUTPUT FILE` for a completed run
  because the terminal artefact reload was nested inside
  `if (!state.artefacts)`. It now reloads once on every terminal state, which is
  what `14-run-live.png` shows.
| 17 | `/#/settings/providers` | In-app delete dialog: title, record name, explicit danger action — `17-in-app-dialog.png` |

## How this was driven

    python3 development/code/scripts/stage_production.py --check
    cd production/code
    ADVERGE_STATE_DIR=/tmp/coding-qa-state ADVERGE_AGENT_MODE=http \
      ADVERGE_LEDGER_DIR=/tmp/coding-qa-state/ledger \
      python3 -m uvicorn gui.backend.main:app --host 127.0.0.1 --port 8765
    python3 docs/qa/2026-12-07-gui-matrix/coding/drive_matrix.py --all --live-run

The driver is committed next to this file. It uses the page's same-origin
session (no key in the browser), creates the two throwaway records it deletes,
waits for the live run's terminal status, and writes `dialog-evidence.json`.
Without `--all` it leaves the nine page shots alone; without `--live-run` it
does not spend tokens. The server mints a loopback session; no key is needed in
the browser. `tests/test_gui_matrix_manifest.py` gates the route coverage and
the file sizes.

Not driven here: Review's two-step inline confirm, because the queue was empty
after both runs (no pending decision existed to arm it). It is a conditional
surface, not an untested one; `04-review.png` is the empty state, and the
control's source is `surface-review.js`'s `pf-confirm` region.
