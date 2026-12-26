# Coding console QA — 2026-11-23 (PART 391)

A real-browser pass (headed Chromium, 1600×1250) over the coding console on
`127.0.0.1:8765`. The server was the checkout's own
`python -m adverge.cli serve`.

## Defects measured and fixed

| defect | before | after |
|---|---|---|
| work surface terminal set | missed `no_improvement`, `no_lift` | includes both; artefact refresh and poll stop |
| shell poll terminal set | missed `winner_selected`, `interrupted`, `no_improvement`, `no_lift` | includes all four |
| runs surface state path | read `state.status.status`, never assigned | `runStateOf(state)` reads `state.detail.status`; empty membership names the real state |
| decision on an ended run | Continue/Pause offered, decision posted | no actions for a terminal run; text refusal, nothing posted |
| button vs field size | button 10 px, input/select/textarea 13 px | both `--pf-fs-control` (11 px) |
| settings model select | 9 px, 1/4 px padding | 10 px, 2/6 px padding |
| settings chip | 9 px, 2/6 px padding | 10 px, 2/6 px padding |

## Pages

| route | result |
|---|---|
| `#/overview/home` | overview, six surfaces, status strip; 9/10/11/13/18 px |
| `#/work/swarm_convergence` | mode select, textarea, submit; controls 11 px |
| `#/runs/all` | 60-row ledger; selecting an `interrupted` run renders zero Pause/Continue actions |
| `#/settings/providers` | provider records, route table, model sets; select 10 px, chips 10 px |
| `#/sources/library` | library, add, patterns; controls 11 px |
| `#/cost/today` | budget field and actions; controls 11 px |

The before-census was `9/10/13/18 px`; the after-census is
`9/10/11/13/18 px`, with `14 px` on the settings section title. No off-ramp
size appears.

Screenshots: `2026-11-23/coding-work.png`, `coding-runs.png`,
`coding-settings.png`.

## Tests

```bash
.venv/bin/python -m pytest -q \
  tests/test_part391_spec.py tests/test_part391_console_closure.py \
  tests/test_part362_design.py tests/test_type_scale_contract.py
```
