# peerforge-adverge-coding — spec-gate debt, every finding named


**Reviewed 2026-12-08:** the baseline is unchanged by the theme and
final-output work; no new finding was added. `WARN` baselines may only fall.

Conformance **{'PASS': 15, 'FAIL': 3, 'WARN': 3, 'BLOCKED': 0, 'INFO': 13}**, lint **{'PASS': 2, 'FAIL': 4, 'WARN': 1, 'BLOCKED': 0, 'INFO': 4}**.

`INFO` rows are exemptions declared in `design/specs/audits/spec_gate.json`,
each with a written reason; they are not passes. `WARN` rows are frozen
baselines that may only fall.

| check | gate | status | detail |
| --- | --- | --- | --- |
| `ids.doc_block` | conformance | INFO | not_applicable (FAIL): §307.9 is research's INV-5301..5320 block. |
| `refs.local_sections` | conformance | FAIL | 50 local §307/308/309/310 reference(s) do not resolve. |
| `table.rows_307_3` | conformance | INFO | not_applicable (FAIL): §307.3 is research's 214-row feature table. |
| `index.coverage_307_4_1` | conformance | INFO | not_applicable (FAIL): §307.4.1 indexes research's feature rows. |
| `readme.outer_fence` | conformance | INFO | not_applicable (FAIL): §307.5 is research's README block. |
| `placeholder.part310` | conformance | WARN | 10 placeholder token(s) in PART 310. |
| `registry.part_addressability` | conformance | INFO | not_applicable (FAIL): §310.12/§310.13 are research's PART ledger. |
| `ids.part311_block` | conformance | INFO | not_applicable (FAIL): §311.7 is research's INV-5341..5360 block. |
| `checks.part311_block` | conformance | INFO | not_applicable (FAIL): §311.8 is research's CHK-587..606 block. |
| `ids.part313_block` | conformance | INFO | not_applicable (FAIL): §313.8 is research's INV-5361..5400 block. |
| `checks.part313_block` | conformance | INFO | not_applicable (FAIL): §313.8.1 is research's CHK-607..646 block. |
| `fences.part311` | conformance | FAIL | 12 PART 311 fence problem(s). |
| `plans.dispositions` | conformance | INFO | not_applicable (FAIL): the PART 311 plan ledger is this document's. |
| `corrigenda.anchors` | conformance | INFO | not_applicable (FAIL): reads research's corrigenda_v992.json. |
| `envelope.part311` | conformance | FAIL | PART 311 envelope=False, honest_status=False |
| `headings.version_neutral` | conformance | WARN | 163 historical heading(s) carry the version that introduced them; the baseline of 163 is frozen and may only fall. |
| `prose.version_labels` | conformance | WARN | 971 prose line(s) carry a revision label; headings are clean, these are provenance. |
| `audit.evidence_complete` | conformance | INFO | not_applicable (PASS): reads research's plan_audit_resolved.json. |
| `ledger.integrity` | conformance | INFO | not_applicable (PASS): reads research's line ledger. |
| `fences.part311_parse` | lint | FAIL | PART 311 fences=204, errors=["L157802: expected ':' (line 2)", "L157822: expected ':' (line 1)", 'L161229: unexpected indent (line 3)'] |
| `envelope.post311` | lint | FAIL | 1 envelope violation(s). |
| `stall.pure` | lint | FAIL | §311.5.5 forbidden token(s): [] |
| `status.honest` | lint | FAIL | false-PASS lines=0, blocked-statement=False |
| `corrigenda.anchors` | lint | INFO | not_applicable (FAIL): reads research's corrigenda_v992.json. |
| `materialization.allowlist` | lint | INFO | not_applicable (PASS): reads research's materialization_allowlist_v992.json. |
| `materialization.denylist` | lint | INFO | not_applicable (PASS): reads research's corrigenda_denylist_v992.json. |
| `plans.dispositions` | lint | INFO | not_applicable (FAIL): the PART 311 plan ledger is this document's. |
| `placeholder.part311` | lint | WARN | 10 placeholder token(s) in PART 311. |
