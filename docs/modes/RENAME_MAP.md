# AC -> Swarm mode rename map (migration appendix)

**Normative naming contract:** [`../MODE_NAMING.md`](../MODE_NAMING.md). This
page is the legacy→canonical appendix; where the two differ, MODE_NAMING wins.

The AC mode family was renamed to self-explanatory `swarm_*` identifiers
across code, tests, CLI, GUI, config and docs. Legacy identifiers remain
**readable forever on read** via `adverge.modes.aliases` (alias-forever-on-read;
legacy is never written), so no persisted task data, steering receipts or
config files need migration.

All eleven canonical modes are defined and ported by this harness
(`registry.PORTED_MODES` has eleven entries — the ten historical ids, including
`swarm_sequential`, shipped by PART 379's chain runner in `adverge/runner/`,
plus the opt-in `swarm_phased` — and `NOT_PORTED_MODES` is empty).
The alias contract is live: every legacy spelling below still reads,
and legacy is never written. This map's rename deferral for the fenced spec and
the hash-traced registries is unchanged.

## Mapping (legacy -> canonical)

| Legacy id | Canonical id |
|---|---|
| `no_ac` | `swarm_solo` |
| `partial_ac` | `swarm_relay` |
| `full_ac` | `swarm_convergence` |
| `main_sidekick_ac` / `sidekick_ac` | `swarm_sidekick` |
| `llm_verifier_ac` | `swarm_verifier` |
| `reviewer_ac` | `swarm_reviewer` |
| `batch_ac` | `swarm_batch` |
| `rsi_ac` | `swarm_rsi` *(ported)* |
| `system_ac` | `swarm_system` *(ported)* |

## What is deliberately NOT renamed here

This repository's v9.10 specification and its supporting registries are
**preserved byte-identical by design**:

- `design/specs/peerforge-adverge-v9.10-spec.md` and its byte-identical twin
  under `design/specs/archive/`
- `FOUNDATIONS/` (freeze_list.yaml, inv_traceability.csv, feature_defaults.csv,
  mcp_server.py, proposed ADRs) — hash-traced registries
- `reports/` (PLAN_ITEM_AUDIT, VERIFICATION_LOG) — point-in-time audit records
- `docs/FEATURE_OVERVIEW_v98.md` and `docs/check_feature_overview_v98.py` —
  versioned v98 feature registry

Those files cite legacy ids and the fenced spec holds a live `adverge/modes/full_ac.py`
path. Amendment would be a hash-trace cascade with verification blast radius
disproportionate to its value. Research repo amended its twin spec under its
own resync/audit gates; this repo defers by recorded decision.

`tests/test_mode_id_fence.py` enforces that no legacy id leaks into any
non-fenced, non-alias file.

## Known fence tensions (fence holds; recorded deferral)

- `FOUNDATIONS/freeze_list.yaml` cites `adverge/modes/full_ac.py` — the file
  lives at `adverge/modes/swarm_convergence.py` now. Both executable consumers
  (`scripts/continuity/validate_spec.py` stub_and_freeze gate, `build_v98.py`
  gate_freeze1) iterate a `fingerprints` block that this file does not contain,
  so nothing ever lstat's the cited path. Left byte-identical; amending the
  frozen registry is an amendment-protocol change, not a rename edit.
- `FOUNDATIONS/inv_traceability.csv`, `FOUNDATIONS/feature_defaults.csv`,
  `FOUNDATIONS/mcp_server.py`, `docs/CAPABILITIES.md`, `docs/FEATURE_OVERVIEW_v98.md`
  and its checker, and `Reports/PLAN_ITEM_AUDIT.md` cite legacy ids or legacy paths.
- The fenced v9.10 spec (`design/specs/peerforge-adverge-v9.10-spec.md` + twin)
  declares the legacy `adverge/modes/*_ac.py` module paths. The inventory gate
  `scripts/build_inventory.py` folds those declared paths through
  `adverge.modes.aliases` (MODE_ALIAS + RESERVED_ALIAS) when checking declared
  paths, so the fenced document stays byte-identical while the inventory test
  stays green. `tests/test_mode_id_fence.py` enforces no legacy id leaks into
  any non-fenced, non-alias file.

## Deltas intentionally not in this map

- Spec twins, FOUNDATIONS registries, v98 feature overview pair, counterexample sharp
  tests (`*_ac` test names), and `adverge/subsystems/counterexample_ac.py` — renamed by
  design decision 5 (deferral, recorded here), not by oversight.
