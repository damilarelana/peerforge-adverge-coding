# FOUNDATIONS — status

This directory is **two layers with different maturity**. Read this before
"fixing" anything in it.

## Live artifacts (used by gates)

| Artifact | Used by |
|---|---|
| `default_off_register.csv` | `scripts/continuity/check_defaults.py` (D1–D3) |
| `freeze_list.yaml`, `purge_list.yaml` | freeze / purge checks |
| `removal_ledger.jsonl`, `renumbering_ledger.jsonl` | removal and renumber checks |
| `adr/`, `proposed_adrs/` | removal ADR check |
| `palette.yaml` | six-diagram style check |
| `fixtures/` | negative fixtures for the gates |
| `stubs.yaml` | spec-marker check |
| `invariants.yaml` | curated invariant list |
| `inv_traceability.csv` | generated from the spec by `scripts/continuity/inv_traceability.py`; read by `check_inv.py` (I3) |
| `hash.txt`, `spec_digest.txt` | `validate_spec.py` checks 1 and 5 |

Changing the specification or anything under this directory requires
`python3 scripts/continuity/_recompute_hash.py`.

## Harness roster (Part 363)

The active roster is `opencode`, `pi`, `omp`, `hermes`, `dsh`, `prime-agent`;
`muse`, `kimi`, `devin`, `cline`, and `deepseek-flash-claudecode` are retired.
`purge_list.yaml` names the six-agent allowlist and `mcp_server.py` advertises
it. `feature_defaults.csv` and `default_off_register.csv` are historical
extractions from earlier Parts; their retired-harness rows describe the text
those Parts contained, not the current runtime. Do not reconstruct a retired
adapter from them.

## Traceability layer — initialised (v9.10)

`scope.yaml`, per-item `features/*.yaml` and `components/*.yaml`,
`traceability.json`, and the six diagram styles now exist and agree with the
specification. `check_foundations_sync.py` exits **0**.

The scope is deliberately narrow and stated in `scope.yaml`:

- **In scope (14 Parts):** 252, 333, 341, 347, 348, 349, 350, 351, 352, 353,
  354, 355, 356, 357. These are Parts whose invariants are *defined* in the
  spec and whose surface exists in this build.
- **Not claimed:** the engine Parts 5–45. They are implemented, but the spec
  defines no `INV-<number>` rows for them, so there is nothing to trace to. They
  are not listed as covered, and no item claims them.
- **Out of scope:** 69 (`endurance_ac`, removed by Part 2) and 201 (archived
  plan). No item claims either.

This is not a PASS file. The 16 claimed items each map to a Part that exists,
to invariant rows that exist, and to diagrams on disk; the counts in
`scope.yaml` are checked against the tree by the gate itself. Widening the
scope requires adding real items and real invariants, not editing a count.

## Current counts

- 14 features, 2 components (one item per YAML file)
- 28 declared invariant references across those items
- 16 stubs (`stubs.yaml`); 389 invariant definition rows in the spec
- 268 `# PART` headings defined; 14 Parts claimed

## Regenerating

```bash
python3 scripts/continuity/regenerate.py        # traceability.json + diagrams
python3 scripts/continuity/_recompute_hash.py   # hash.txt + spec_digest.txt
python3 scripts/continuity/check_foundations_sync.py
python3 scripts/continuity/validate_spec.py
```