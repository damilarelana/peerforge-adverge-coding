# FOUNDATIONS diagrams — canonical sets and retained legacy sets

This directory holds the six diagram styles per traceability item. It contains
the same item sets in **two locations**, and they are not the same thing:

| Location | Kind | Authoritative? | Written by |
|---|---|---|---|
| `features/<ID>.*`, `components/<ID>.*` | generated | **Yes** | `scripts/continuity/regenerate.py` |
| `<ID>.*` (top level) | placeholder/stub | No — retained for provenance | an earlier hand pass; no generator writes it |
| `components.*`, `features.*`, `orchestrator.*`, `peerforge-core.*` (top level) | aggregate overviews | n/a — not per-item sets | hand-written overview diagrams |

The 16 per-item IDs that exist in both locations are listed in
`FOUNDATIONS/diagrams/legacy_toplevel.txt`. The manifest is the only allowlist
for a top-level per-item set; it is checked against the tree.

## Which location is authoritative, and why

`scripts/continuity/regenerate.py` reads `FOUNDATIONS/features/*.yaml` and
`FOUNDATIONS/components/*.yaml` and writes only
`FOUNDATIONS/diagrams/features/<ID>.*` and
`FOUNDATIONS/diagrams/components/<ID>.*` (`emit()` builds `DIAGRAMS / subdir`).
`docs/ARCHITECTURE.md` §5 names those two directories as where the maps live,
and the specification's bootstrap step (Part 302.4) creates exactly
`FOUNDATIONS/diagrams/features` and `FOUNDATIONS/diagrams/components`. The
generated copy is therefore the canonical one; the top-level per-item copy is a
legacy placeholder.

The only code that resolves these paths is two `rglob` diagram checks —
`scripts/continuity/check_foundations_sync.py` (check 8) and
`scripts/continuity/validate_spec.py` (check 6). Both accept **either**
location, so before this note they were satisfied twice for every bundled item
and could not tell a generated set from a stub. No script parses a top-level
per-item diagram, and no test, build step or packaging step names one.

## The named duplicate: COMP-SHELL

The audit triage called out `FOUNDATIONS/diagrams/COMP-SHELL.*` versus
`FOUNDATIONS/diagrams/components/COMP-SHELL.*`. Measured on 2026-11-19:

| | top level | `components/` |
|---|---|---|
| files | 6, non-empty | 6, non-empty |
| total bytes | 1028 | 5232 |
| `COMP-SHELL.mmd` md5 | `5d56b47a17429ebd75c014781009cafd` | `73527b7506433febded948e150646906` |
| content kind | stub: `flowchart LR`, generic `feature`/`invariant` nodes | generated: `flowchart TB`, focal node, real links to `FEAT-UI-SHELL`, `FEAT-UI-DENSITY`, `FEAT-UI-SURFACES`, `INV-5020`, `INV-5022` |

**Decision:** `FOUNDATIONS/diagrams/components/COMP-SHELL.*` is authoritative;
`FOUNDATIONS/diagrams/COMP-SHELL.*` is the retained legacy stub. Neither set was
deleted or edited. Deletion was not taken because (a) the canonical copy alone
satisfies both gates, but the legacy copy is not provably unread — the two
`rglob` checks do resolve it — and (b) the same duplication exists for all 16
items, not only COMP-SHELL, so deleting one pair would leave the other fifteen
unexplained. The duplicate is reconciled by naming the relationship and making
it machine-checkable instead of silent.

## The rule that prevents silent divergence

`tests/test_foundations_diagrams.py` classifies every item set by **content
kind** and asserts:

1. every item declared by `FOUNDATIONS/features/*.yaml` /
   `FOUNDATIONS/components/*.yaml` has a complete, non-empty, **generated** six
   styles set under `features/` or `components/`;
2. every top-level per-item file belongs to an ID in
   `legacy_toplevel.txt`, is part of a complete six-file set, and is a
   **stub** — never generator output;
3. the set of top-level per-item IDs equals the manifest exactly, so a new item
   cannot pick up a second, silently-diverging set at the top level; and
4. an unrecognised shape fails the classification rather than being ignored.

A change to `regenerate.py` that starts writing top-level sets, or a legacy set
that becomes generator output, therefore fails the suite with a named
divergence instead of quietly creating a second source of truth.

## Reproducing and checking

```bash
python3 scripts/continuity/regenerate.py            # rewrite only features/ and components/
python3 scripts/continuity/check_foundations_sync.py
python3 scripts/continuity/validate_spec.py
python3 -m pytest tests/test_foundations_diagrams.py -q
```

If a FOUNDATIONS file is added or changed, `FOUNDATIONS/hash.txt` must be
regenerated with `python3 scripts/continuity/_recompute_hash.py` or
`validate_spec.py` check 5 fails; this note and the manifest were added under
that rule.
