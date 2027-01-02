# Manual UI QA — 2026-11-26

## Scope

Actual Chromium (Playwright 1.65, Chromium 156) against the **source** services,
not the installed packages:

- Research `http://127.0.0.1:8594`
- Coding `http://127.0.0.1:8766`
- Job Search `http://127.0.0.1:9185`
- Supervisor Prep `http://127.0.0.1:9187`
- Study Prep `http://127.0.0.1:5173` (Vite client; API on `:5000`)

## Results — Coding

| Check | Result |
|---|---|
| Unique pages opened from the shipped navigation | **18** |
| Page errors (console/pageerror) | **0** |
| Failed requests | **0** |
| API GET smoke | **39 GET routes: 33 × 200, 6 × 401 (guarded routes)** |
| Broken images / guide anchors | **0** |
| Generated reference | `features.json`, `REFERENCE.md` and `reference.html` present; `--check` passes |
| Dropdown / tab / theme / help | visible controls exercised; no page error |
| Font audit | no actionable outlier after excluding off-screen skip links and checkbox/radio controls |

## Fixed in this pass

Fixed `pf-help-drawer.js` missing string concatenation that stopped the shell from booting; fixed `pf-dom.js` to set style through CSSOM so the strict CSP no longer blocks layout (with a DOM-stub fallback).

## Notes and limits

The six non-sequential modes produced `final/stage_output.md`; solo 3.7 s, relay 7.5 s, convergence 19.5 s, sidekick 9.3 s, verifier 7.5 s, reviewer 9.5 s. Sequential is a commit chain: it finished `no_improvement` in 103.9 s, wrote `seq/handoff.json` and two step records, and had no accepted winner commit because neither pass changed the tree. It now also writes `final/stage_output.md` from the last produced step, so the user still gets the answer.

The browser pass is reproducible with the source services and the generated
reference gate:

```bash
python3 scripts/user_guide_contract.py --check
python3 -m pytest tests/test_user_guide_contract.py -q
```

The generated reference proves the surface inventory and link integrity; the
narrative guide and screenshots remain hand-authored.

## Follow-up: packaged guide is now a menu surface

- Coding :8767; header Guide -> `/docs/user-guide/`; 200 for `index.html`, `user-guide.pdf`, `USER-GUIDE.md`, `REFERENCE.md`; PDF 20 pages, cover + narrative + reference.
- The guide page links the printable PDF, Markdown narrative and Markdown reference; no filesystem path is required.
- Browser QA used real Chromium/Playwright against the source service; the packaged `.deb` was extracted separately and its `user-guide.pdf` opened with PyMuPDF to prove the bytes are readable.

