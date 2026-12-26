# Next session plan — coding

**Status: executed (2026-12-07, three passes; P4 data and the live UI run
closed 2026-12-08).** Every console surface is captured and gated, the dialogs
are driven, and an AC run started from the UI completed in http mode. P4's six
rows are `adverge/hardware_recipe_table.json`. See `docs/OPEN_GAPS.md`.
Date: 2026-12-07. The canonical cross-repo brief is research’s
`docs/plans/2026-12-07-p2-p6-and-trio-port.md`; this is coding’s slice.

### Final state (2026-12-08)

Closed, including the final-output reader and the theme audit that confirmed
coding's canonical type ramp. Suite **2166 passed / 20 skipped**; package
`releases/v9.10.63/peerforge-adverge-coding_9.10.63_all.deb` from `904453e`,
not installed. No item on this plan remains open.

## Goal

Coding already has P1 (Magnitude engine) and P2/P3 (the OpenAI shim and the
Connections panel). The next session is not a port of those into coding; it is
the remaining Magnitude work that applies here, plus the open non-P gaps.

## Already done — do not reopen

| item | evidence |
|---|---|
| P1 Magnitude engine | `scripts/local_engine_selection.py`, byte-identical in all five |
| P2 shim | `GET /api/v3/models`, `POST /api/v3/chat/completions`; `require_api_key`; `tests/test_connections_shim.py` |
| P3 Connections | panel on Settings → Providers; `GET /api/v3/connections`; `docs/qa/2026-12-07/CONNECTIONS_QA.md` |
| promoted/self-healing chain | the earlier 2026-12-07 session; 2105/20 |

## Work

### 1. Loopback key UX audit

Determine and record, in `docs/KEY_SECURITY.md` or the closest existing doc:

- a loopback browser gets the HttpOnly session cookie; which route issues it;
- a headless client needs `Authorization: Bearer <key>`;
- a non-loopback bind is refused or requires the key; name the file;
- whether the new shim follows the same rule. It does: `require_api_key` on the
  POST, no dependency on the GET list.

Apply the Magnitude lesson (“any key works on loopback”) only if it does not
weaken the non-loopback case. If the current session cookie already gives the
same convenience, record that as the answer rather than adding a second path.

### 2. P4 hardware envelope

Coding consumes the shared resolver if research builds it. If the external
recipe table is available, expose the tier → strongest runnable model / $/h /
$/M row on the Cost or Settings surface and add the refusal for a wasteful
provision. If the table is not available, record the data dependency; do not
invent rows.

### 3. The full GUI matrix

The 2026-12-07 QA drove one upload and one composer submit. The remaining gate
is the full §120.3 matrix: every page, every tab, every dialog, and an AC run
driven from the UI. Record screenshots under `docs/qa/2026-12-07/` or a new
dated directory.

### 4. The console-offline gap

`OPEN_GAPS.md` open #2: the console reports `Engine offline — no model is called`
while the CLI has live providers. Either wire the console to the same provider
records/keys the CLI uses, or make the message name the missing key/record. A
composer submit is a fail-closed placeholder until this is resolved.

### 5. P5/P6

Not coding work. P5 is deferred until research trains; P6 is a research
measurement. Do not duplicate them here.

## Gates

- `tests/test_connections_shim.py` stays green;
- `tests/test_part380_spec.py` frontend inventory stays at 33 files;
- no new Settings sub-view beyond the seven-sub cap;
- suite, trust `--check`, tree clean, docs + OPEN_GAPS + HANDOFF, package.

## Resume

    cd development/code
    python3 -m pytest -q                      # expect 2159 passed / 20 skipped
    python3 scripts/control_plane_manifest.py --check
    git -C .. status --porcelain              # expect empty

## Third pass — 2026-12-07

* **Register vs spec resolved (spec change).** Part 340's declared test was
  renamed to `tests/test_part340_scion.py` in both live spec copies (5
  occurrences each, archive byte-identical), the conformance/lint baselines were
  re-recorded with the spec-fenced tools, `declared_not_built.json` regenerated
  (1,174 declared / 888 built / 6 absent), and `harness_purge_audit.py` reports
  0 active identifiers — it failed at HEAD on the HANDOFF's prose.
* **Engine readiness.** `GET /api/v3/agents` carries
  `providers {ready,total,missing_keys}` (presence only); the work surface names
  `ADVERGE_AGENT_MODE=http` or the missing `api_key_env`. 8 tests.
* **Surface matrix.** 9 screenshots (every `surface-*.js` + the router
  fallback) in `docs/qa/2026-12-07-gui-matrix/coding/`, gated by
  `tests/test_gui_matrix_manifest.py`.
* **P4 derives and now carries data.** `$/M = $/h ÷ (tokens/s × 0.0036)`; a
  supplied `$/M` is refused, `$0/h` needs `marginal-energy`,
  `--validate`/`--probe`/`--template`/`--run-cost` ship. 29 tests. The six rows
  are `adverge/hardware_recipe_table.json` (reference `catalog.json` @
  `1a9add0`). Read research `OPEN_GAPS.md` §142.8 before quoting a `$/M`;
  §142.9 is the table.

Next: nothing in this plan. The last row (the dialogs and a UI-started AC run)
closed with `docs/qa/2026-12-07-gui-matrix/coding/` rows 10–15. That run needs
`ADVERGE_AGENT_MODE=http` and a provider; it is documented, not a default.
