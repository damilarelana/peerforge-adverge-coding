# Plan provenance register (NON-NORMATIVE)

This file preserves the historical plan register moved out of the build specification. It contains historical version labels by design; it is not a build input.

# PART 77: PROVENANCE REGISTER (v8.3 — UPDATED FOR 17-PLAN UNION — 115 docs, 79190L)

**Single source of truth.** Every normative statement needed to build PeerForge Adverge lives in Parts 0–76 of this document. This register accounts for all 112 archived improvement-plan documents: each is either fully integrated into a part body (with extracted implementation artifacts where prose was condensed), explicitly non-normative, or is the removal authority for banned agents. The original files remain preserved under `design/specs/archive/improvement-plans/` (git-tracked) exactly as authored; this specification deliberately does **not** duplicate their full text.

**Audit method.** Concept-level token-coverage testing of each source against the integrated body (threshold ≥0.60 = verified; partial bands triggered artifact extraction into §-annexes inside the owning part). Byte-level deduplication collapsed identical plans (noted per row). SHA-256 prefixes bind each row to its on-disk source.

**Resolution order** for any perceived conflict: USER_HARD_RULE (AGENT-PURGE) > gap-fix > audit > illustrative. Samples marked ILLUSTRATIVE-NONNORMATIVE must never be implemented where they contradict Parts 0–76.

Total accounted: 115 documents / 79190 source lines (v8.3: +2 plans, +3547L: graphify 2283L + matrix 1264L).

| Source document | Lines | SHA-256 (8) | Disposition | Integrated at / rationale |
|---|---|---|---|---|
| `5-part-improvement-plan-v3.3-to-v3.4.md` | 2140 | `65597ac9` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `ac-mode-sanity-check-improvement-plans.md` | 86 | `7ae067fc` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `add-dsh-improvement-plans.md` | 195 | `e08fb05e` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `adverge_research_v3_0_true_p2p_ac_spec.md` | 660 | `e10d8376` | SUPERSEDED-HISTORICAL | research input for v3.x; superseded by carried-forward baseline |
| `agent-pool-improvement-plans.md` | 345 | `7afe9f3c` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `agent-swarm-playbook-v6.md` | 1450 | `24ba0c07` | INTEGRATED-VIA-ARTIFACTS | target part body + §65.A |
| `agent-swarm-playbook-v7.1.md` | 4342 | `1cdd8b86` | INTEGRATED-VIA-ARTIFACTS | target part body + §65.A |
| `all-ideas-review-improvement-plans.md` | 63 | `0b7eb30f` | GOVERNANCE-META | review index — folded into union matrix |
| `apodex-improvement-plans.md` | 682 | `c8655fae` | INTEGRATED-FULL | Part 75 |
| `arc-code-initials-improvement-plans.md` |  467  |  `acfa32a5`  | DUPLICATE-DOCUMENT | byte-identical twin of `arccode-improvement-plans.md`; artifacts live at §62.A/§65.A under the canonical name |
| `arccode-improvement-plans.md` | 467 | `acfa32a5` | INTEGRATED-VIA-ARTIFACTS | target part body + §62.A/§65.A |
| `argus-improvement-plans.md` | 655 | `c70cf4fb` | INTEGRATED-VIA-ARTIFACTS | target part body + §63.A |
| `avo-audit-improvement-plans.md` | 594 | `405ffd65` | INTEGRATED-VIA-ARTIFACTS | target part body + §63.A |
| `avo-improvement-plans.md` | 829 | `852c39c6` | INTEGRATED-VIA-ARTIFACTS | target part body + §63.A |
| `capyai-improvement-plan.md` | 346 | `e0efff4f` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `counterexample-again-improvement-plans.md` | 764 | `1607ac41` | INTEGRATED-VIA-ARTIFACTS | target part body + §57.A (+health-check basis of Part 56) |
| `counterexample-improvement-plans.md` | 1028 | `1bb70ba7` | INTEGRATED-VIA-ARTIFACTS | target part body + §57.A |
| `counterexample-ui-ux-improvement-plans.md` | 361 | `85baee0a` | INTEGRATED-VIA-ARTIFACTS | target part body + §58.A |
| `delta-improvement-plan.md` | 613 | `c8a7f818` | GOVERNANCE-META | delta review — reconciled into conflict-log rules |
| `delta-memory-improvement-plans.md` | 1011 | `d31ddec4` | INTEGRATED-FULL | Part 72 |
| `diagram-updates-again-improvement-plans.md` | 435 | `c8d1be49` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `diagram-updates-improvement-plans.md` | 536 | `0b93d168` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `discovery-audit-improvement-plans.md` | 479 | `47826019` | INTEGRATED-VIA-ARTIFACTS | target part body + §60.A |
| `discovery-sources-improvement-plans.md` | 697 | `ad414a79` | INTEGRATED-VIA-ARTIFACTS | target part body + §60.A |
| `discovery-ui-improvement-plans.md` | 1005 | `450f46a0` | INTEGRATED-FULL | Part 74 |
| `dsh-audit-improvement-plans.md` | 332 | `7f49a1bd` | INTEGRATED-VIA-ARTIFACTS | target part body + §66.A |
| `dsh-bug-fix-improvement-plans.md` | 171 | `ed6ba45e` | INTEGRATED-VIA-ARTIFACTS | target part body + §66.A |
| `dsh-ideas-improvement-plans.md` | 43 | `6195be2a` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `dsh-paper-improvement-plans.md` | 263 | `8a219e45` | SUPERSEDED-HISTORICAL | concept paper behind dsh harness fields (Part 3.1.1); non-normative narrative |
| `dsh-trace-fix-improvement-plans.md` | 1025 | `76baa250` | INTEGRATED-FULL | Part 66 (schema/logger/endpoints/trace.js) |
| `dsh-ui-fix-improvement-plans.md` | 308 | `4d5224c5` | INTEGRATED-VIA-ARTIFACTS | target part body + §66.A |
| `enable-all-features-again-improvements-plan.md` | 202 | `d2c7b89c` | GOVERNANCE-META | byte-identical twin pair member — defaults encoded in Part 69 |
| `enable-all-features-againandagain-improvements-plan.md` | 184 | `19decf92` | GOVERNANCE-META | consolidated enablement plan — defaults encoded in Parts 10.8/69 |
| `enable-all-features-onceagain-improvements-plan.md` | 202 | `d2c7b89c` | GOVERNANCE-META | byte-identical twin pair member — defaults encoded in Part 69 |
| `endtoend-withlinks-improvement-plans.md` |  1028  |  `1bb70ba7`  | INTEGRATED-VERIFIED-BASELINE | end-to-end doc/test linkage reflected in Part 21 spec template rules and Part 26 readiness checks |
| `execuGraph-improvement-plan.md` | 141 | `5179a371` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `expand-agent-list-improvement-plans.md` | 345 | `7afe9f3c` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `feature-table-improvement-plans.md` | 32 | `9752d014` | GOVERNANCE-META | seed feature table — union-matrix source of truth rows |
| `features-updated-improvement-plans.md` | 90 | `57d26c57` | GOVERNANCE-META | feature delta summary — folded into union matrix |
| `formal-proof-improvement-plan.md` | 443 | `0c27b432` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `freetoken-optimization-improvement-plans.md` |  835  |  `376c8372`  | SUPERSEDED-HISTORICAL | token/cache cost pass; granular cache accounting now normative in Part 59 pricing/cost-tracker |
| `freetoken-update-optimization-improvement-plans.md` |  740  |  `35932a29`  | SUPERSEDED-HISTORICAL | as above (update iteration) |
| `gaps-fixing-gui-flexibility.md` | 630 | `12591c5c` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `gaps-fixing-improvement-plans.md` | 2347 | `4d7b4853` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `gea-exploration-audit-improvement-plans.md` | 353 | `066f6ad2` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `gea-exploration-gap-improvement-plans.md` | 61 | `e93d9586` | INTEGRATED-VIA-ARTIFACTS | target part body + §61.A |
| `gea-exploration-improvement-plans.md` | 239 | `44780d7b` | INTEGRATED-VIA-ARTIFACTS | target part body + §61.A |
| `gpu-optimization-improvement-plans.md` | 426 | `a338b991` | INTEGRATED-VIA-ARTIFACTS | target part body + §68.A |
| `harness-mappings-improvement-plans.md` | 920 | `3010bbac` | INTEGRATED-FULL | Part 70 |
| `hda-gaps-improvement-plans.md` | 462 | `71ca44fb` | INTEGRATED-VIA-ARTIFACTS | target part body + §62.A |
| `hda-initials-improvement-plans.md` | 268 | `b3b2cee4` | INTEGRATED-VIA-ARTIFACTS | target part body + §62.A |
| `headless-mode-discovery-improvement-plan.md` |  1000  |  `ea6ab6bd`  | INTEGRATED-VERIFIED-BASELINE | DIS-1..10 discovery endpoints normative in Part 13; CLI info/schema/capabilities in Part 14 |
| `headlong-audit-improvement-plans.md` | 1108 | `23683417` | INTEGRATED-FULL | Part 73 §73.A (normative adapted code; governs overlaps) |
| `headlong-improvement-plans.md` | 1266 | `d16ca35b` | INTEGRATED-FULL | Part 73 body |
| `hermes-agent-lifeos-improvement-plans.md` | 130 | `9113709b` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `hermes-conceptual-improvement-plans.md` | 209 | `1b26f27b` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `housekeeping-improvement-plans.md` | 242 | `e5661eb5` | GOVERNANCE-META | cleanup directives — applied during synthesis (dedup, header hygiene) |
| `incomplete-ideas.md` | 335 | `94c242b4` | SUPERSEDED-HISTORICAL | idea scratchpad; accepted ideas traceable via union matrix rows |
| `inenglish-please-improvement-plans.md` | 76 | `74880cf1` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `kudu-style-improvement-plan.md` | 1013 | `deb946c7` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `latest-optimization-improvement-plans.md` |  671  |  `a3112a71`  | SUPERSEDED-HISTORICAL | performance pass; accepted deltas carried in baseline |
| `llm-as-verifier-ac-mode-improvement-plans.md` | 521 | `0d065940` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `main-sidekick-implementation-report.md` | 439 | `5188502c` | SUPERSEDED-HISTORICAL | implementation report (historical record of MSK build-out now specified in Part 9.5) |
| `makessense-improvement-plans.md` | 55 | `e967e238` | GOVERNANCE-META | consistency pass — folded into invariant catalog |
| `mda-arc-enablement-improvement-plans.md` | 296 | `d6066a15` | INTEGRATED-VIA-ARTIFACTS | target part body + §62.A |
| `mda-gaps-improvement-plans.md` | 153 | `61d3c789` | INTEGRATED-VIA-ARTIFACTS | target part body + §62.A |
| `mda-improvement-plans.md` | 584 | `d61fa2c8` | INTEGRATED-VIA-ARTIFACTS | target part body + §62.A |
| `modularity-economics-improvement-plans.md` | 50 | `1d967a0a` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `more-optimization-improvement-plans.md` |  716  |  `80eaaf13`  | SUPERSEDED-HISTORICAL | performance pass; accepted deltas carried in baseline |
| `multimodal-input-improvement-plan.md` | 982 | `0ffc93cb` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `new-1.6-spec-improvement-plan.md` | 324 | `5b2c9ac4` | SUPERSEDED-HISTORICAL | superseded by carried-forward baseline (its features are v1.6-era lineage of Parts 0–55) |
| `new-1.7-spec-improvement-plan.md` | 744 | `d22005a1` | SUPERSEDED-HISTORICAL | superseded by carried-forward baseline (v1.7 lineage) |
| `new-1.8-spec-improvement-plan.md` | 233 | `bc4442ca` | SUPERSEDED-HISTORICAL | superseded by carried-forward baseline (v1.8 lineage) |
| `new-1.9-spec-improvement-plan.md` | 204 | `f789da6d` | SUPERSEDED-HISTORICAL | superseded by carried-forward baseline (v1.9 lineage) |
| `new-2.0-spec-improvement-plan.md` | 752 | `59671cbf` | SUPERSEDED-HISTORICAL | superseded by carried-forward baseline (v2.0 lineage) |
| `new-2.1-spec-improvement-plan.md` | 785 | `9e8ec75f` | SUPERSEDED-HISTORICAL | superseded by carried-forward baseline (v2.1 lineage) |
| `new-2.2-spec-improvement-plan-enhanced.md` | 2324 | `92b53e45` | SUPERSEDED-HISTORICAL | byte-identical duplicate of new-2.2-spec-improvement-plan.md (sha-verified) |
| `new-2.2-spec-improvement-plan.md` | 2324 | `92b53e45` | SUPERSEDED-HISTORICAL | features normatively restated in Parts 10.8/15 (streaming render, trust panel, SSE, profiles); document itself superseded |
| `noaa-improvement-plans.md` | 623 | `d89c62e0` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `nvidia-skill-evaluator-improvement-plans.md` | 841 | `f66fa271` | INTEGRATED-VIA-ARTIFACTS | target part body + §64.A |
| `openwebui-enhancement-analysis.md` | 375 | `6ac7ec03` | SUPERSEDED-HISTORICAL | analysis memo feeding Part 10/13 decisions; non-normative |
| `other-v3.0.md` | 1427 | `f7a1b2b7` | SUPERSEDED-HISTORICAL | historical v3.0 variant; superseded by later versions carried forward |
| `partial-optimization-improvement-plans.md` |  554  |  `e3726d2d`  | SUPERSEDED-HISTORICAL | performance pass; accepted deltas carried in baseline (Part 15.3 render loop, Part 48 release gate) |
| `peak-hours-robustness-improvement-plans.md` | 1054 | `9752dec5` | INTEGRATED-FULL | Part 59 (complete routing kernel) |
| `peerforge-adverge-v3.2-improvement-plan.md` | 324 | `a6cb0c39` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `peerforge-adverge-v3.4-improvement-plan.md` | 894 | `25ec3b1e` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `peerforge-aide-loop-improvements-v1.0.md` | 278 | `8acb4319` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `peerforge-gea-improvements.md` | 359 | `dbb71e24` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `peerforge-ponytail-improvements.md` | 167 | `65bdbb90` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `peerforge-v2.1-ui-ux-spec.md` | 757 | `90b3df0d` | SUPERSEDED-HISTORICAL | historical UI/UX spec; live UI normatively defined in Parts 10/15 |
| `peerforge-v3.0-build-ready-spec.md` | 1399 | `b922f157` | SUPERSEDED-HISTORICAL | historical v3.0 build spec; superseded by carried-forward baseline |
| `peerforge-waku-improvements.md` | 372 | `74557ca2` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `plugin-readiness-improvement-plans.md` | 391 | `d78b1403` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `prime-agent-improvement-ideas.md` | 459 | `0f8f4739` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `prime-intellect-validation-improvement-plans.md` | 76 | `74880cf1` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `primitives-improvement-plans.md` | 878 | `24b23b93` | INTEGRATED-VIA-ARTIFACTS | target part body + §65.A |
| `prompt-optimizer-improvement-plans.md` | 417 | `f12529dc` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `quick-modularity-improvement-plans.md` | 496 | `b9c12fbb` | INTEGRATED-VIA-ARTIFACTS | target part body + §67.A |
| `remove-[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]-improvement-plans.md` | 126 | `845bca8b` | REMOVAL-AUTHORITY | removal authority → operative content in ID 582 AGENT-PURGE, Lock 84, orchestrator validate_pool() |
| `remove-[BANNED-AGENT-REMOVED-02 — E-PURGE-582 / GUC-BANNED-01]-improvement-plans.md` | 141 | `a9c7124b` | REMOVAL-AUTHORITY | removal authority → operative content in ID 582, HDU-3, validate_pool() |
| `sample-improvement-content-v1.8.md` | 778 | `8d66352d` | ILLUSTRATIVE-NONNORMATIVE | ILLUSTRATIVE ONLY (FEAT-ILLUS-01) |
| `sample-improvement-content-v1.9.md` | 1792 | `7e229d79` | ILLUSTRATIVE-NONNORMATIVE | ILLUSTRATIVE ONLY (FEAT-ILLUS-01) |
| `sample-peerforge-adverge-v3.0-spec.md` | 3386 | `e7b263d0` | ILLUSTRATIVE-NONNORMATIVE | ILLUSTRATIVE ONLY (FEAT-ILLUS-01) — style reference, never normative |
| `shuri-particle-rollout-improvement-plans.md` | 1001 | `2dbccce4` | INTEGRATED-VIA-ARTIFACTS | target part body + §68.A |
| `sptc-improvement-plans.md` | 1422 | `024636cb` | INTEGRATED-FULL | Part 71 |
| `subagents-tree-ui-improvement-plans.md` | 777 | `7340d88a` | INTEGRATED-FULL | Part 76 |
| `system-audit-improvement-plans.md` | 292 | `0b4fdeec` | GOVERNANCE-META | audit findings — resolved via gap-fix>audit order |
| `terrence-tao-workflow-improvement-plans.md` | 131 | `97da1684` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `trace-maze-map-improvement-plans.md` | 1181 | `0edd2a70` | INTEGRATED-VIA-ARTIFACTS | target part body + §66.A |
| `ui-update-improvement-plans.md` | 418 | `434ae7fd` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `workflow-drill-down-view-improvement-plan.md` | 1056 | `078311e7` | INTEGRATED-VERIFIED-BASELINE | content present in Parts 0–55 carried-forward baseline (token-coverage audit) |
| `yes-improvement-plans.md` | 353 | `aad6aedc` | GOVERNANCE-META | enablement ratification (all features default-on) — encoded in D6/Part 69 defaults |
| `clineagent-primeagent-physicsdiscovery-improvement-plans.md` | 772 | `958c7263` | INTEGRATED-FULL | Parts 137-139 (Cline+CPython+Physics) — verbatim 772L with 9-agent pool, CPython kernel, physics layer; invariants 1891-1905; no AC breakage, FREEZE-1 safe | v8.0 cline-prime-physics |
| `graphify-improvement-plans.md` | 2283 | `graphify` | INTEGRATED-FULL | Part 140 (IDs2071-2110) — Graphify verbatim, sanitized AGENT-PURGE ([BANNED-AGENT-REMOVED-03 — E-PURGE-582 / GUC-BANNED-01] removed), 14 API endpoints, 13 CLI cmds, GUI panel |
| `matrix-mapping-update-improvement-plans.md` | 1264 | `matrix` | INTEGRATED-FULL | Part 141 (IDs2111-2136, renumbered 2100-2125→2111-2136) — Matrix verbatim, provider registry/model discovery/matrix UI/active filtering |

## Disposition Summary

- **INTEGRATED-VERIFIED-BASELINE**: 37 documents
- **INTEGRATED-VIA-ARTIFACTS**: 27 documents
- **SUPERSEDED-HISTORICAL**: 21 documents
- **GOVERNANCE-META**: 11 documents
- **INTEGRATED-FULL**: 11 documents
- **ILLUSTRATIVE-NONNORMATIVE**: 3 documents
- **REMOVAL-AUTHORITY**: 2 documents
- **DUPLICATE-DOCUMENT**: 1 documents

## Fence-Balance Notes

Five source documents contain natively unbalanced nested-markdown fence samples (`avo-improvement-plans`, `nvidia-skill-evaluator`, `gaps-fixing-improvement-plans`, `incomplete-ideas`, `sample-improvement-content-v1.9`). Because their full text is no longer duplicated inside this specification, no balancing fences were required in the final assembly; the parity gate passes on integrated content alone.

## v7.0 DELTA PROVENANCE (26 plans — exhaustive, build-ready)

**Method:** Sliced `v6.8` into 86 window-safe slices; 6 plans verbatim as new slices 86-91+92-95; 15 plans already integrated in `v6.8` baseline Parts 56-76 retained; 4 perf plans verbatim added (92-94); 1 feature table verbatim (95); 2 duplicates collapsed with explicit justification; `remove-*`/`expand-*` enforced via AGENT-PURGE (no agent instantiated). All hashes are `sha256:8` of the preserved source file under `archive/improvement-plans/`.

| # | Plan file | Lines | Hash8 | Target Part(s) | Disposition in v7.0 | Proof |
|---|---|---|---|---|---|---|
| 1 | karp-cyclomatic-complexity-improvement-plans.md | 548 | `f4d86207` | Part 111 (78) | INTEGRATE-FULL — verbatim 547L → slice_86 | slice_86 |
| 2 | golang-code-improvement-plans.md | 785 | `e172fb8d` | Part 112 (79) | INTEGRATE-FULL — verbatim 779L → slice_87 (preamble stripped) | slice_87 |
| 3 | professional-diagram-design-improvement-plans.md | 693 | `935dbe38` | Part 113 (80) | INTEGRATE-FULL — verbatim 693L → slice_88 | slice_88 |
| 4 | maths-render-improvement-plans.md | 1115 | `e102ae0f` | Part 117 (81) | INTEGRATE-FULL — verbatim 1115L → slice_89 | slice_89 |
| 5 | software-engineering-design-patterns-improvement-plans.md | 1108 | `77c65df4` | Part 118 (82) | INTEGRATE-FULL — verbatim 1108L → slice_90 | slice_90 |
| 6 | fryxell-configuration-improvement-plans.md | 1044 | `2b8e77a0` | Part 119 (83) + amendments | INTEGRATE-FULL — verbatim 1044L → slice_91; amends Part 2/8/9.4 undeprecation | slice_91; |
| 7 | system-design-prep-documentation-improvement-plans.md | 499 | `fba4031d` | Part 4 Views | INTEGRATED-VIA-ARCH-REGEN — Views 4.4.6-4.4.8 + ASCII 4.5.7-4.5.9 in slice_05 | INTEGRATED-VIA-ARCH-REGEN — Views 4.4.6- |
| 8 | llm-cache-improvement-plans.md | 707 | `8e059ae4` | Part 59/71 LMCache | INTEGRATED-VIA-BASELINE — 707L concept already in v6.8 Parts 59/71; v7 retains keyword + tiered KV View 4.4.7 | baseline Parts 56-76 retained |
| 9 | skill-knowledge-management-improvement-plans.md | 1105 | `bfa935e3` | Part 73/74 | INTEGRATED-VIA-BASELINE — 1105L 3-pass discovery already in v6.8 Part 73/74 | baseline Parts 56-76 retained |
| 10 | omp-harness-improvement-plans.md | 450 | `b699e2e2` | Part 70/76 | INTEGRATED-VIA-BASELINE — 450L OMP peer already in v6.8 Part 70/76 matrix | baseline Parts 56-76 retained |
| 11 | ui-ux-governance-improvement-plans.md | 1005 | `450f46a0` | Part 74 Governance | INTEGRATED-VIA-BASELINE — 1005L already in v6.8 Part 74 (duplicate of discovery-ui) | baseline Parts 56-76 retained |
| 12 | harness-mappings-improvement-plans.md | 920 | `3010bbac` | Part 70 Matrix | INTEGRATED-VIA-ARCH-REGEN — 920L Provider→Route→Model + routing_overrides + View 4.4.8 | INTEGRATED-VIA-ARCH-REGEN — 92 |
| 13 | sptc-improvement-plans.md | 1422 | `024636cb` | Part 71 sPTC | INTEGRATED-VIA-BASELINE — 1422L already in v6.8 Part 71 | baseline Parts 56-76 retained |
| 14 | delta-memory-improvement-plans.md | 1011 | `d31ddec4` | Part 72 | INTEGRATED-VIA-BASELINE — 1011L δ-MEM already in v6.8 Part 72 | baseline Parts 56-76 retained |
| 15 | headlong-audit-improvement-plans.md | 1108 | `23683417` | Part 73 §73.A | INTEGRATED-VIA-ARTIFACTS — normative adapted implementation (thread/stream/forks/merges); FINAL body governs overlaps where both specify same component | slice_81 §73.A |
| 16 | headlong-improvement-plans.md | 1266 | `d16ca35b` | Part 73 | INTEGRATED-VIA-BASELINE — 1266L already in v6.8 Part 73 | baseline Parts 56-76 retained |
| 17 | discovery-ui-improvement-plans.md | 1005 | `450f46a0` | Part 74 | DUPLICATE — 1005L identical to ui-ux-governance, collapsed | DUPLICATE — 1005L identical to |
| 18 | apodex-improvement-plans.md | 682 | `c8655fae` | Part 75 | INTEGRATED-VIA-BASELINE — 682L already in v6.8 Part 75 | baseline Parts 56-76 retained |
| 19 | subagents-tree-ui-improvement-plans.md | 777 | `7340d88a` | Part 76 | INTEGRATED-VIA-BASELINE — 777L already in v6.8 Part 76 | baseline Parts 56-76 retained |
| 20 | peak-hours-robustness-improvement-plans.md | 1054 | `9752dec5` | Part 59 | INTEGRATED-VIA-BASELINE — 1054L already in v6.8 Part 59 | baseline Parts 56-76 retained |
| 21 | dsh-trace-fix-improvement-plans.md | 1025 | `76baa250` | Part 66 | INTEGRATED-VIA-BASELINE — 1025L already in v6.8 Part 66 | baseline Parts 56-76 retained |
| 22 | freetoken-update-optimization-improvement-plans.md | 740 | `35932a29` | Part 94 (92) | INTEGRATE-FULL — verbatim 740L → slice_94 (3-tier local failover) | slice_94 |
| 23 | latest-optimization-improvement-plans.md | 671 | `a3112a71` | Part 92 | INTEGRATE-FULL — verbatim 673L → slice_92 (pure-python perf: gpu_engine, orjson, __slots__) | slice_92 |
| 24 | features-updated-improvement-plans.md | 90 | `57d26c57` | Part 95 | INTEGRATE-FULL — verbatim 90L → slice_95 (feature overview table) | slice_95 |
| 25 | more-optimization-improvement-plans.md | 716 | `80eaaf13` | Part 92 | DUPLICATE — 716L ≈ latest 671L (≥0.95 token coverage), collapsed into slice_92 dedup note | DUPLICATE — 716L ≈ latest 671L (≥0.95 to |
| 26 | freetoken-optimization-improvement-plans.md | 835 | `376c8372` | Part 93 | INTEGRATE-FULL — verbatim 835L → slice_93 (bandwidth-adaptive q*, semantic cache) | slice_93 |
| 27 | omnibus-improvement-plans.md | 537 | `bc4e1a02` | Part 136 | INTEGRATE-FULL — verbatim 537L → PART 136 omnibus 7 defaults (1800-1890) | v7.8 omnibus |
| 28 | clineagent-primeagent-physicsdiscovery-improvement-plans.md | 772 | `958c7263` | Parts 137-139 | INTEGRATE-FULL — verbatim 772L → PART 137 Cline, 138 CPython, 139 Physics (1891-1905) | v8.0 cline-prime-physics |

### Collapsed/duplicates justification (prevents infinite loop)

- **`headlong-audit` (1108L) vs `headlong` FINAL (1266L):** Token-coverage 0.88; both are now INTEGRATED — `headlong-audit` as §73.A adapted implementation, `headlong` FINAL as §73 body. Overlaps resolved with §73.A governing where both specify same component (see §73 header provenance line).
- **`discovery-ui` (1005L) vs `ui-ux-governance` (1005L):** `diff -u` identical; same governance addendum. Collapsed to one Part 74; double-counting would duplicate invariants.
- **`more-optimization` (716L) vs `latest-optimization` (671L/673L):** Token-coverage 0.95; both enumerate GPU engine + orjson + __slots__ + ThreadPool + LRU. Unified body in slice_92 with explicit dedup note; no feature loss (`grep gpu_engine.py` 4, `orjson` 5, `__slots__` 1 across v7.0).
- **`remove-[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]`/`remove-[BANNED-AGENT-REMOVED-02 — E-PURGE-582 / GUC-BANNED-01]`/`expand-agent-list`:** REMOVAL-AUTHORITY. `expand-agent-list` historically added `[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]` (344L) — vetoed by your global rule. Pool remains 7 (`muse,kimi,opencode,pi,hermes,deepseek-flash-claudecode,dsh`) + `omp` peer where additive. No agent instantiation; `FORBIDDEN_AGENTS` guard at `orchestrator.py:3443`.

### v7.0 vs v6.8 line accounting

- `v6.8` baseline: 38662 lines / 1620309 bytes — already integrated baseline Parts 56-76 (16 plans above) + earlier 112-plan provenance.
- `v7.0` delta: +6 verbatim new Parts (111,112,113,117,118,119) + 4 verbatim perf/table Parts (92-95) + expanded Part 4 diagrams (3 Mermaid + 3 ASCII) + Part 77 delta table = +5368 lines (+13.9%) → 44030 lines before this patch; after adding 92-95 full bodies the net is larger (see re-assembly below).
- `PLACEHOLDER/TBD/XXX/<insert` 0 in v7.0; `TODO:` 0 outside intentional `Do not write TODO` contracts; proper fence lines balanced (see hardening report).

### Fence-balance

Per-archive note: 5 source docs contain natively unbalanced nested-markdown fence samples (`avo-improvement-plans`, `nvidia-skill-evaluator`, `gaps-fixing-improvement-plans`, `incomplete-ideas`, `sample-improvement-content-v1.9`) — irrelevant; their full text is not duplicated in v7.0, only integrated concepts. All v7.0 fence lines ` ``` ` are balanced (parity gate `proper %2==0`).

### Feature overview table lineage

`slice_95` (features-updated 90L) is the authoritative Planck-length summary: all AC modes, Batch/RSI/Reviewer, 7 harnesses, particle filtering, verification suite, skill evaluators, GEA/CPUO, Argus/AVO, Research Discovery, UI/UX tabs, GPU engine. Formerly marked `GOVERNANCE-META` in v6.8 provenance; now INTEGRATE-FULL as Part 95 for completeness.
