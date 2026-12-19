# Normative-clause matrix (Parts 341, 347, 349, 350, 352, 353, 356, 357, 358)

This file maps the normative clauses in the Parts touched on 2026-11-03/04 to the
evidence that exercises them. **It is deliberately not all green.** A row marked
*not covered* has no test or command that asserts it; that is the honest state,
not a defect hidden in a count.

Scope: 62 lowercase "must" clauses across the nine Parts. They are grouped
below into 22 rows; a row marked *partial* covers some but not all of its group.

## How to read a row

- **covered** — a test or command fails if the clause is violated.
- **partial** — some sub-clauses are asserted; the rest are not.
- **not covered** — no assertion today. The clause may still be honoured; it is
  simply unproven.

## Matrix

| # | Part / clause | Requirement (abridged) | Evidence | Status |
|---|---|---|---|---|
| 1 | [341 §341.2.4 r6](design/specs/peerforge-adverge-v9.10-spec.md#L150442) | the left rail MUST NOT be rendered | `grep -rn "pf-rail" gui/frontend` is empty; `ui_smoke_test` mounts the shell | covered |
| 2 | [341 §341.7](design/specs/peerforge-adverge-v9.10-spec.md#L150498) | `index.html` carries the boot script before the stylesheet | `index.html` inspected; `ui_smoke_test` boots from it | partial (order is not asserted) |
| 3 | [341 §341.5.4](design/specs/peerforge-adverge-v9.10-spec.md#L150592) | published palette pairs are ≥ 4.5:1 and their ratios are accurate | `tests/test_ui_structure.py::test_published_palette_contrast_pairs_are_accurate_and_pass` recomputes every published pair | covered |
| 4 | [341 §341.9.2](design/specs/peerforge-adverge-v9.10-spec.md#L150782) | a surface MUST NOT reach outside `ctx` for services | shell wiring is exercised by the smoke test; **no static check** | partial |
| 5 | [341 §341.9.3](design/specs/peerforge-adverge-v9.10-spec.md#L150793) | every surface implements the five states; unknown renders `—`, not `0` | `surface-kit` provides them; the unknown-vs-zero rendering is **not** asserted per surface | partial |
| 6 | [341 §341.9.7](design/specs/peerforge-adverge-v9.10-spec.md#L150931) | no `innerHTML`, `eval`, or inline handlers | `verify_ui_contract` forbidden-syntax check | covered |
| 7 | [341 INV rows](design/specs/peerforge-adverge-v9.10-spec.md#L151379) | failed critique/generation visible; no silent drop | engine tests for failed rounds exist; the specific `status:"failed"` flags are **not** asserted | partial |
| 8 | [347 §347.2](design/specs/peerforge-adverge-v9.10-spec.md#L152636) | a header control is not duplicated as a sub | `test_primary_actions_are_not_duplicated_as_subviews` (literal subs; Work derives from MODE_IDS) | covered |
| 9 | [347 §347.3.2](design/specs/peerforge-adverge-v9.10-spec.md#L152672) | every data region has the four ordered parts | `test_region_parts_are_ordered_head_purpose_body_footer` asserts the builder's order | covered |
| 10 | [347 §347.5](design/specs/peerforge-adverge-v9.10-spec.md#L152916) | empty state states the consequence | `test_normative_empty_state_copy_is_present` asserts the reference sentence | covered |
| 11 | [347 §347.8.2](design/specs/peerforge-adverge-v9.10-spec.md#L153041) | an unknown/not-ready `source_id` is a 422 naming the id and its status | `tests/test_settings_api.py::test_run_rejects_unknown_and_not_ready_source_ids`; the run records `source_ids` and a corpus hash | covered |
| 12 | [347 provenance](design/specs/peerforge-adverge-v9.10-spec.md#L153095) | operator material is labelled as data, not instructions | `test_ingest_marks_pasted_material_as_data_not_instructions` | covered |
| 13 | [349 §349.3.6](design/specs/peerforge-adverge-v9.10-spec.md#L155370) | a capability has exactly one home; the map is total | `verify_ui_contract.py::check_map_totality` (T-UX-17 / INV-5186) fails if the workspace map omits a surface sub | covered |
| 14 | [350 §350.6](design/specs/peerforge-adverge-v9.10-spec.md#L156142) | ARTIFACTS lives at Work → Files with six columns and the footer rule | `test_work_files_region_matches_part_350_6` (tabs, columns, caption, footer, 0-renders-as-dash) | covered |
| 15 | [352 §352.2/352.6](design/specs/peerforge-adverge-v9.10-spec.md#L156493) + [358 §358.6](design/specs/peerforge-adverge-v9.10-spec.md#L157164) | one table, inline row editor, one `PUT` per row with `Idempotency-Key`, no grid/modal | `tests/test_settings_api.py` (PUT, replay, 409, 405); `ui_contract_test` asserts table shape; click audit exercises "Save route" | covered |
| 16 | [353 badge](design/specs/peerforge-adverge-v9.10-spec.md#L156744) | no "Part 333" status badge is rendered | `verify_ui_contract` no-status-badge check | covered |
| 17 | [356 §356.3](design/specs/peerforge-adverge-v9.10-spec.md#L156946) | a failed read is not an empty result; fail closed | `tests/test_obs_contracts.py` (4/4) | covered |
| 18 | [357 §357.2](design/specs/peerforge-adverge-v9.10-spec.md#L157113) | every command exists and runs; exit 2 is recorded, not green | `reports/VERIFICATION_LOG.md` §8 (12/12 exit 0) | covered |
| 19 | [357 §357.3](design/specs/peerforge-adverge-v9.10-spec.md#L157116) | a claim is accompanied by its command and output | this matrix + §8; the matrix rows marked *not covered* have none | partial |
| 20 | [358 §358.1–358.2](design/specs/peerforge-adverge-v9.10-spec.md#L157164) | deb staged outside checkout; installer copies before escalating | `scripts/verify_deb.sh` (payload, unit, launcher, scripts, packaged doctor); `install.sh --dry-run` | covered |
| 21 | [358 §358.3–358.4](design/specs/peerforge-adverge-v9.10-spec.md#L157164) | namespaced unit, port claimant rule, uninstall refuses unknown trees | `deploy/install-service.sh` unit/port tests; dry runs; **a real install is not run here** | partial |
| 22 | [358 §358.5](design/specs/peerforge-adverge-v9.10-spec.md#L157164) | browser path returns the shell; API/assets keep 404 | `tests/test_settings_api.py::test_a_browser_path_never_returns_raw_json`; live cURL checks in §2a | covered |
| 23 | [341 §341.9.7](design/specs/peerforge-adverge-v9.10-spec.md#L150931) | every interactive element has a visible `:focus-visible` ring; nav and live regions are labelled | `tests/test_ui_a11y.py` (4 assertions) | covered |

Totals: **17 covered, 6 partial, 0 not covered** of 23 grouped rows.

## What "not covered" means here

The build still runs; the clause is simply unproven. For example, row 8 (no
duplicated header control) and row 9 (four ordered region parts) are properties a
reader can confirm by inspecting the surface, but no test fails if a future edit
breaks them. Rows 11 and 12 are behavioural and a regression would ship silently.

## Next increments, in order

1. Row 5: a per-surface test that unknown renders `—` and zero renders `0`.
4. Row 3 (done): compute WCAG contrast from the palette tokens, failing below 4.5:1.
5. Row 21: run a real install/uninstall in a disposable rootfs (no container or
   VM tooling is installed on this host, so this is currently manual).
