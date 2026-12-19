# Spec tip (SHR-03)

Each shipped specification is its own identifier space, so the cursors must be derived
rather than remembered. `mode-audit/spec_cursor.py` reads every shipped specification in
this workspace and reports each document's next free triple; this table is its output.
`python3 mode-audit/spec_cursor.py --check` fails when a tip disagrees with its own
document, and when two byte-identical copies state different cursors. Overlap between
different documents is reported as information, not failed.

| what | value |
| --- | --- |
| spec | `design/specs/peerforge-adverge-v9.10-spec.md` |
| terminal Part | **426** |
| next free Part | 427 |
| next free `INV-` | INV-5809 |
| next free `CHK-` | CHK-1133 |

## Why the cursors are derived and not guessed

The **Part** cursor is per document, and so are `INV-` and `CHK-`: two products that ship
the same file share one space, and two that ship different files do not. An earlier
revision of this file said *the sequences are interleaved across five products* and left
the id cursors underived on that basis. The measurement says otherwise — the v9.9 guide
defines invariants up to INV-5130 and the v9.10 specifications define up to INV-6603, in
separate documents — so a single family-wide cursor would allocate ids that collide with
nothing and mean nothing in the smaller document.

Two exclusions decide whether a number is right, and both were found by getting them wrong:

* a **mention is not a mint**. The first version counted every `INV-nnnn` occurrence and
  reported `INV-5146` for the v9.9 guide, because one sentence says "IDs unique across
  INV-10..INV-5146". A definition is a table row whose first cell is the id; the guide's
  definitions stop at 5130;
* `INV-9999` is a documented negative-test sentinel ("sentinel INV-9999/part(9999)
  negative tests unchanged"), so it does not move a cursor.

## What this repository can check on its own

`scripts/declared_not_built.py --check` fails when a path the guide declares starts
existing without its register row being removed. That is the one spec-versus-tree claim
peerforge-adverge-coding can verify without the others, and the register states what question it answers:
unmet declarations, never coverage.
