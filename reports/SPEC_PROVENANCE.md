# Specification provenance (NON-NORMATIVE)

Historical banners moved out of the build specification. They contain version labels by design; they are not build inputs.

# PEERFORGE ADVERGE v9.4 — HISTORICAL NON-NORMATIVE SPECIFICATION (PRESERVED FOR PROVENANCE ONLY; SUPERSEDED BY THE v9.9 AUTHORITATIVE BANNER AT LINE 1)

> **v9.3 CANONICAL PRECEDENCE RULE (HISTORICAL — NON-NORMATIVE; SUPERSEDED BY v9.8 AT LINE 1):** This file is v9.3. `SPEC_VERSION = "9.4"`. This banner plus PART 320 (§320, appended capstone) are authoritative. All older `# PEERFORGE ADVERGE v…` banners below are **frozen provenance / history only** and MUST NOT be used for build decisions. Conflict resolution: later text overrides earlier text **only** where marked `SUPERSEDES <ID>`; otherwise any conflict is a build error (fail CI). CI gate `check_version.py`: exactly one level-1 banner matching `^# PEERFORGE ADVERGE v9\.3 — UNABRIDGED`.

> **SURGICAL INSERTION BANNER (v9.3 — APPEND):** Additive only. No v9.2 byte mutated: v9.2 content (125665 lines) preserved verbatim below this banner block. Appended after PART 316: PART 317 (execution-integrity + circular-dependency hardening base, 657L transplant), PART 318 (RankEvolve unique deltas only — overlapping 7-module cores DEDUPED to PART 317), PART 319 (cycle-hardening methodology + Repairs 1–7 + INT-C1/INV-4471), PART 320 (v9.3 audit-reconciliation capstone). RankEvolve's claimed "PART 316" collides with v9.2 PART 316 (remediation capstone) and is remapped to 318-deltas; its internal "PART 317 (FINAL v9.2)" draft is SUPERSEDED by circular PART 317 and not transplanted. RankEvolve's 2 rejection-list literals naming the second purged identifier redacted to markers (meaning preserved: rejected as pool members).

**Version:** v9.3 (v9.2 file 125665 L + PARTs 317-320 appended; invariants 4415..4471 contiguous after 4414: 317 takes 4415..4470, 318 takes 4438..4457 from 317's reserved range, 319 takes 4471; next free Part 321 / Inv 4472; 0 literal banned-agent ids; FREEZE-1 preserved)
**Authority:** Absolute for v9.3. PARTs 317-320 + this banner are authoritative; all prior banners/Parts preserved verbatim per the precedence rule but are non-normative where they conflict without a SUPERSEDES marker.
**Verification (machine-checked at build time by `build_v93.py`):** base-prefix byte-identity held; appended fence-LINE counts even per Part; banned-agent literal count zero; part-number uniqueness for 317-320; INV-4438..4457 each explicit; INV-4471 explicit; transplant fidelity (19+13 code-file headers, 0 missing); extracted Python compiles; specified T-INT series (01,15..22) + unique T-RE rows + CLI(7)/REST(7)/SSE(5) present.
**Resolved collisions:** RankEvolve-316→318-deltas (v9.2 PART 316 occupied); INT-C1 INV-4415→4471 (taken by §317.3); reservation 4438..4470 consumed 4438..4457 by this PART 318 record, remainder to PART 321 record; circular footer next-free cursors SUPERSEDED by PART 320; "v9.1 baseline" sentence SUPERSEDED to v9.2 bytes; Repair 5/6 executed as SUPERSEDES directives (Part 144 and palette-wording bytes untouched).

---

# PEERFORGE ADVERGE v9.2 — UNABRIDGED BUILD-READY SPECIFICATION (v9.1 + PARTS 310-315 SURGICAL APPEND; CANONICAL)

> **v9.2 CANONICAL PRECEDENCE RULE (normative, supersedes all older banners):** This file is v9.2. `SPEC_VERSION = "9.2"`. This banner plus PART 315 (§315, appended capstone) are authoritative. All older `# PEERFORGE ADVERGE v…` banners below are **frozen provenance / history only** and MUST NOT be used for build decisions. Conflict resolution: later text overrides earlier text **only** where marked `SUPERSEDES <ID>`; otherwise any conflict is a build error (fail CI). CI gate `check_version.py`: exactly one level-1 banner matching `^# PEERFORGE ADVERGE v9\.2 — UNABRIDGED`.

> **SURGICAL INSERTION BANNER (v9.2 — APPEND):** Additive only. No v9.1 byte mutated: v9.1 content (118698 lines incl. trailing newline) preserved verbatim below this banner block. Appended after PART 309: PART 310 (Host-Integration Assurance + receipts + hermetic spawn + capacity + CLM + quorum + FCER), PART 311 (Progressive Hierarchical Filter L1-L4), PART 312 (Paper Grounding Gate + exposition path), PART 313 (Spec hygiene + materialization + diagram conformance, applied LAST), PART 314 (ASD-STE100 informational), PART 315 (v9.2 audit-reconciliation capstone). Kernel/subagent plan (`kernal-subagent-improvement-plans.md`, PART 209-TIRX) is **already integrated** in v9.1 at line ~111351 and is NOT duplicated here; it is reaffirmed only.

**Version:** v9.2 (v9.1 file 118698L + PARTs 310-315 appended; invariants 4185-4394 contiguous after 4184; next free Part 316 / Inv 4395; 0 literal banned-agent ids; FREEZE-1 preserved)
**Authority:** Absolute for v9.2. PARTs 310-315 + this banner are authoritative; all prior banners/Parts preserved verbatim per the precedence rule but are non-normative where they conflict without a SUPERSEDES marker.
**Verification (machine-checked at build time by `build_v92.py`):** base-prefix byte-identity held; appended fence-LINE count even (binding gate; raw count is informational only because code-content literals contain backticks); banned-agent literal count zero (the three purged identifiers appear only as redaction markers); part-number uniqueness for 310-315; invariant contiguity 4185-4394.
**Resolved:** phantom PART_next=261/262 claims are false (v9.1 has 261 IRP + 262 SIP) so new content takes 310+; stale INV cursors (3850/4128/4140/4184/4200/4506 notes) are SUPERSEDED by computed max INV-4184, next-free INV-4185; phantom Part-87 Tao-pipeline anchor does not exist so PART 312 declares a NEW exposition subsystem; state dir canonical is `~/.peerforge/` (`~/.adverge/` forbidden); cleanup/hygiene (PART 313) applied LAST per plan order; UI/UX + diagrams + ASCII + Archify + GUI updated to encompass ALL v9.2 features (see PARTs 310-313 GUI/diagram sections + PART 315 union delta).

---

# PEERFORGE ADVERGE v9.1 — UNABRIDGED BUILD-READY SPECIFICATION (v8.32 + v9.1 AUDIT RECONCILIATION CAPSTONE PART 309; CANONICAL)

> **v9.1 CANONICAL PRECEDENCE RULE (normative, supersedes all older banners):** This file is v9.1. `SPEC_VERSION = "9.1"`. The v9.1 banner on this line plus PART 309 (§309, appended capstone) are authoritative. All older `# PEERFORGE ADVERGE v…` banners below are **frozen provenance / history only** and MUST NOT be used for build decisions. Conflict resolution: later text overrides earlier text **only** where marked `SUPERSEDES <ID>`; otherwise any conflict is a build error (fail CI). CI gate `check_version.py`: exactly one level-1 banner matching `^# PEERFORGE ADVERGE v9\.1 — UNABRIDGED`.

> **SURGICAL INSERTION BANNER (v8.28 — TEMP CHAIN):** Additive only. No v8.27 byte mutated: base v8.27 lines 1..99633 preserved verbatim below (v8.27 md5 6a0834e74ac7939ae5124e9854af76f9). 18 inserted blocks in plan_order.yaml chain sequence: TEMP-01 through TEMP-15 (no TEMP-16: pos16 folded with zero delta), TEMP-17, TEMP-18, TEMP-19, plus Pass-4 UI/diagram sweep block TEMP-20. Two delta folds carry no markers (pos16 into TEMP-15 coverage, pos19 into TEMP-19 coverage). Historical version banners below this line are untouched.

**Version:** v9.1 (v8.32 file 118554L + PART 309 v9.1 audit-reconciliation capstone; canonical SPEC_VERSION 9.1; historical banners v8.28 and below preserved verbatim as provenance only)
**Authority:** Absolute for v9.1. PART 309 + this banner are authoritative; all prior banners/Parts preserved verbatim per the prefix gate but are non-normative where they conflict without a SUPERSEDES marker.
**Verification (machine-checked at insertion time, per-block scripts in workspace/v8.28-planning/insert_*.py):** code-fence count even (3820); banned-agent counts unchanged from v8.27 baseline; claimed-part absence gates at zero; base-prefix byte-identity held for every write.
**Resolved in Phase 5C (decision records in workspace/v8.28-planning/sweep_queue.md):** INV numeric reassignment applied chain-ordered (TEMP-01 keeps 3706-3730, global next-free 3850; SCP->STC in TEMP-13); final part renumber 234-300 applied; config-schema reconciliations recorded in Part 300 (TEMP-21); STUB/placeholder methodology + timeline recorded in Part 300; §250.22.2 ASCII art included sanitized in TEMP-20. The allowlisted model count is 56 (55 baseline + 1 pool listing in the art).

---

# PEERFORGE ADVERGE v8.27 — UNABRIDGED BUILD-READY SPECIFICATION (v8.26 + PART 233 P0 BUILD-BLOCKER RECONCILIATION, FULLY SELF-CONTAINED, SURGICALLY INSERTED, ZERO UNDECLARED PLACEHOLDERS; 3 NEW DECLARED STUBS → 88 TOTAL; 5 DECLARED PLACEHOLDERS REMAIN FAIL-CLOSED; 0 BANNED AGENTS; FREEZE-1 POPULATED & ENFORCED)

> **SURGICAL INSERTION BANNER (v8.27 — P0):** Additive only. Part 233 appended after Part 232 (next free 233/3606). Implements GLM audit P0 remediation cluster (verification path, engine wiring, fence parity, stub accounting, FREEZE-1 truth, roster). All fixes fail-closed, default safe, hardware 7-core/64GB/8GB RTX 2070. 85→88 declared STUBs. Zero undeclared placeholders. E-PURGE-582 reaffirmed.

**Version:** v8.27 (v8.26 file 99138L + Part 233 387L = ~99525L; invariants 3606-3705 contiguous after 3605; next free Part 234 / Inv 3706; 88 declared STUBs (85 preserved + 3 new); 0 banned agents; FREEZE-1 populated)
**Date:** 2026-09-19
**Status:** BUILD-READY — P0 Reconciliation (P1 security + P2 consistency pending Part 234)
**Authority:** Absolute for v8.27. Parts 0-232 preserved verbatim.

---

> **FROZEN PROVENANCE — HISTORICAL HEADER BELOW (preserved per Continuity §211; authoritative is banner above + Part 233).**

# PEERFORGE ADVERGE v8.26 — UNABRIDGED BUILD-READY SPECIFICATION (v8.25 + PART 232 CONCURRENCY/FAILURE/LEDGER/RSI/UI DEPTH, FULLY SELF-CONTAINED, SURGICALLY INSERTED, ZERO UNDECLARED PLACEHOLDERS; 4 NEW DECLARED STUBS → 85 TOTAL; 5 DECLARED PLACEHOLDERS REMAIN FAIL-CLOSED; 0 BANNED AGENTS; FREEZE-1 SAFE)

> **SURGICAL INSERTION BANNER (v8.26 — DEPTH):** Additive only. Part 232 appended after Part 231 (next free 232/3506). Closes remaining P1/P2 gaps (concurrency + memory pressure, universal failure tiebreaker + canary/proof ensemble for non-Python, pure reducer schema evolution, RSI FREEZE-1 guard, UI depth with ARIA/SSE/time-travel/VRAM/responsive/virtualization). All fixes fail-closed, default safe, hardware 7-core/64GB/8GB RTX 2070. 81→85 declared STUBs. Zero undeclared placeholders. E-PURGE-582 reaffirmed.

**Version:** v8.26 (v8.25 file 98774L + Part 232 345L = ~99119L; invariants 3506-3605 contiguous after 3505; next free Part 233 / Inv 3606; 85 declared STUBs (81 preserved + 4 new); 0 banned agents; FREEZE-1 safe)
**Date:** 2026-09-18
**Status:** BUILD-READY — Executable Depth
**Authority:** Absolute for v8.26. Parts 0-231 preserved verbatim.

---

> **FROZEN PROVENANCE — HISTORICAL HEADER BELOW (preserved per Continuity §211; authoritative is banner above + Part 232).**

# PEERFORGE ADVERGE v8.25 — UNABRIDGED BUILD-READY SPECIFICATION (v8.24 + PART 231 EXECUTABLE CONTRACT RECONCILIATION, FULLY SELF-CONTAINED, SURGICALLY INSERTED, ZERO UNDECLARED PLACEHOLDERS; 6 NEW DECLARED STUBS → 81 TOTAL; 5 DECLARED PLACEHOLDERS REMAIN FAIL-CLOSED; 0 BANNED AGENTS; FREEZE-1 SAFE)

> **SURGICAL INSERTION BANNER (v8.25 — RECONCILIATION):** Additive only. Part 231 appended after Part 230 (next free 231/3406). Fixes every P0/P1 hard failure from Principal-Engineer audit (OAUTH_STATE/secrets, backend allow-list order, empty JEV endpoint, least-privilege state leakage, client-controlled policy, request-identity conflation, blocking call, compaction verbatim, sequential scoring, semantic-find edge cases, indexed-action validation, deterministic pathologies, router circularity, XSS/auth/SSE, performance SLOs, overlay warn-only). All fixes fail-closed, default OFF/safe, hardware 7-core/64GB/8GB RTX 2070. 75→81 declared STUBs. Zero undeclared placeholders. E-PURGE-582 reaffirmed.

**Version:** v8.25 (v8.24 file 98114L + Part 231 641L = ~98755L; invariants 3406-3505 contiguous after 3405; next free Part 232 / Inv 3506; 81 declared STUBs (75 preserved + 6 new); 0 banned agents; FREEZE-1 safe)
**Date:** 2026-09-18
**Status:** BUILD-READY — Executable Contract Reconciliation
**Authority:** This document is absolute source of truth for v8.25. Prior Parts 0-230 preserved verbatim.

---

> **FROZEN PROVENANCE — HISTORICAL HEADER BELOW (preserved per Continuity §211; authoritative is banner above + Part 231).**

# PEERFORGE ADVERGE v8.24 — UNABRIDGED BUILD-READY SPECIFICATION (v8.23 + JEV-NATIVE PART 230, FULLY SELF-CONTAINED, SURGICALLY INSERTED, ZERO UNDECLARED PLACEHOLDERS; 9 NEW DECLARED STUBS → 75 TOTAL; 5 DECLARED PLACEHOLDERS REMAIN FAIL-CLOSED; 0 BANNED AGENTS; FREEZE-1 SAFE)

> **SURGICAL INSERTION BANNER (v8.24 — JEV-NATIVE):** Additive only. No historical Part mutated. Part 230 appended after Part 229 (next free 230/3269). All new flags default OFF/safe. Hardware envelope 7-core/64GB/8GB RTX 2070 respected. 66→75 declared STUBs (9 new in Part 230). Zero undeclared placeholders. Agent purge E-PURGE-582 reaffirmed (0 `[BANNED-AGENT-REMOVED-01 — E-PURGE-582 / GUC-BANNED-01]`/`[BANNED-AGENT-REMOVED-02 — E-PURGE-582 / GUC-BANNED-01]`/`[BANNED-AGENT-REMOVED-03 — E-PURGE-582 / GUC-BANNED-01]`/`[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]`). Every Decision/Compaction/Routing event is Evidence-Chain citizen. Local-first + least-privilege + DSA discipline mandatory.

**Version:** v8.24 (v8.23 file 97210L + Part 230 896L = ~98114L delta; invariants 3269-3405 contiguous after 3268; next free Part 231 / Inv 3406; 75 declared STUBs (66 preserved + 9 new); 0 banned agents; FREEZE-1 safe)
**Date:** 2026-09-18
**Status:** BUILD-READY — Fully Self-Contained, Idiot-Proof
**Authority:** This document is the absolute source of truth for v8.24. It supersedes v8.23 and all prior; prior improvement plans remain historical provenance only. Part 230 is verbatim transplant from `design/specs/archive/improvement-plans/jev-improvement-plans.md` (896L) with no placeholders.

---

> **FROZEN PROVENANCE — HISTORICAL HEADER BELOW (preserved per Continuity §211; authoritative is banner above + Part 230). Do not use historical header for build.**

# PEERFORGE ADVERGE v8.21 — UNABRIDGED BUILD-READY SPECIFICATION (v8.14 + HCL + HCL Addendum + UPL + Continuity System v3.0 + Addenda A/B + Part 215 Performance Hardening + Litho Omnibus + Continuity Gaps-Fixing, FULLY SELF-CONTAINED, SURGICALLY INSERTED, ZERO UNDECLARED PLACEHOLDERS; 5 DECLARED PLACEHOLDERS REMAIN (CVE-REFERENCED-NVD-ENTRY (builder must supply verified NVD ID; fail-closed until replaced) / CSE-REFERENCED-ADVISORY-ID (builder must supply verified advisory; fail-closed until replaced) / COMPUTE-SHA256-AT-BUILD (see §17.4; gate rejects build if placeholder remains) — FAIL-CLOSED; SEE LIMITATIONS)

# v8.21 SURGICAL INSERTION: Part 227 (Research Graph + Calibrated Decisions + Closed-Loop Lab, INV 3118-3159) + Part 228 (Engineering Hygiene + Ledger + Context + Escalation + Speedrun + Hardware Profile, INV 3160-3208) + v8.21 Architecture Delta (all-features, Mermaid/ASCII/Archify/GUI union, #4DD0E1 + #FFB74D + #BD93F9). Agent purge E-PURGE-582 reaffirmed (0 banned agents). FREEZE-1 untouched. 66 declared STUBs (59 preserved + 7 new). Zero undeclared placeholders. Self-contained; no old-section references.

# PEERFORGE ADVERGE v9.5 — UNABRIDGED BUILD-READY SPECIFICATION (v9.4 + PARTS 324-329 SURGICAL APPEND; CANONICAL)

> **v9.5 CANONICAL PRECEDENCE RULE (normative, supersedes all older banners):** This file is v9.5. `SPEC_VERSION = "9.5"`. This banner plus PART 329 (§329, appended capstone) are authoritative. All older banners below are **frozen provenance / history only** and MUST NOT be used for build decisions. Conflict resolution: later text overrides earlier text **only** where marked `SUPERSEDES <ID>`; otherwise any conflict is a build error (fail CI). CI gate `check_version.py`: exactly one level-1 banner matching `^# PEERFORGE ADVERGE v9\.5 — UNABRIDGED`.

> **SURGICAL INSERTION BANNER (v9.5 — APPEND):** Additive only. No v9.4 byte mutated: v9.4 content (127865 lines, md5 db94d90ad7188f6d1870c3c73be04837) preserved verbatim below this banner block. Appended after the Part 344 addendum: PART 324 (hillclimb vector + lang-abstraction detective + agent artifacts, remapped from plan-321 PLAN-INV-4472..4491 to INV-4569..4588), PART 325 (unified goal-alignment / focus sentinel: plan-322 + Part-165 modules + ASTRA + plan-209 SteerBuffer redirect, remapped to INV-4589..4612), PART 326 (fork-and-flush basin escape: plan-318 + Part-166 modules, capacity-aware, remapped to INV-4613..4632), PART 327 (verification-centric persistence capstone, documentary, INV-4633..4642), PART 328 (anti-FOMO validator-first + zero-abstraction + verification-harness infra from abstraction Parts 207/316, remapped to INV-4643..4657), PART 329 (v9.5 audit-reconciliation capstone + UI/diagram/GUI union + purge). All plan-internal old numbers (321/322/318/209/165/166/207/316/317-ASTRA/4472..4650/2498..2565/2611..2645) are SUPERSEDED as normative identifiers; the transplanted bodies below are verbatim with an explicit REMAP table per Part and are normative under the new numbers. 0 literal banned-agent ids; FREEZE-1 preserved.

**Version:** v9.5 (v9.4 file 127865L + PARTs 324-329 + §329.7 fixup appended; invariants 4569..4680 contiguous after 4568; next free Part 330 / Inv 4681; 0 literal banned-agent ids; FREEZE-1 preserved)
**Authority:** Absolute for v9.5. PARTs 324-329 + this banner are authoritative; all prior banners/Parts preserved verbatim per the precedence rule but are non-normative where they conflict without a SUPERSEDES marker.
**Verification (machine-checked at build time by `workspace/v95/build_v95.py`):** base-prefix byte-identity held; appended fence counts even per Part; banned-agent literal count zero; part-number uniqueness for 324-329; INV-4569..4680 each explicit; extracted Python blocks compile-checked (informational).
**Resolved collisions:** plan-321→324 (v9.4 Part 344 occupied by compounding ancestry); plan-322→325 (v9.4 Part 345 occupied by evidence-bounded execution); plan-323/318→326 (v9.4 PARTs 323/318 occupied by dense strip / RankEvolve deltas); plan-324-persistence→327 (next-free, no collision); abstraction-316/207→328 (v9.4 PART 316 occupied by remediation capstone); plan-209/165/166/207 bodies folded as sub-sections (no separate normative numbers); plan INV ranges 4472..4650/2498..2565/2611..2645 SUPERSEDED to 4569..4657 per-part tables below; agent purge applied LAST; UI/diagram/ASCII/Archify/GUI union in PART 329 applied LAST per plan order.
# PART 324 — HILLCLIMB VECTOR + LANGUAGE-ABSTRACTION DETECTIVE + AGENT-VERIFICATION ARTIFACTS (NORMATIVE; FREEZE-1 SAFE; ADDITIVE ONLY)


## Pre-Part preamble (historical)

**Version:** v8.20 (v8.18 spec file + HCL + HCL Addendum + UPL + Continuity System v3.0 + Addenda A/B + Part 215 Performance Hardening + Litho Omnibus + Continuity Gaps-Fixing + OMNI UNION [initial 1,136L + final 1,875L, 16+12 sources, 59 learnings, 176 new invariants] = 11-plan union; invariants 2554-3117 contiguous: HCL 2554-2634 + UPL 2635-2684 + Continuity 2685-2810 + MCP-B 2811-2830 + Litho 2831-2900 + Habitat 2901-2940 + OMNI 2941-3117 [2942-2999 Set A + 3000-3052 Set B + 3053-3117 Security Retained]; new free Part: 226; new free invariant: 3118; 59 declared STUBs unchanged (Part 5.C/5.C.2 — import-safe, call-time NotImplementedError); 5 declared placeholders remain (CVE-REFERENCED-NVD-ENTRY (builder must supply verified NVD ID; fail-closed until replaced) / CSE-REFERENCED-ADVISORY-ID (builder must supply verified advisory; fail-closed until replaced) / COMPUTE-SHA256-AT-BUILD (see §17.4; gate rejects build if placeholder remains) — FAIL-CLOSED; SEE LIMITATIONS); 0 UNDECLARED placeholders; FREEZE-1 safe; E-PURGE-582 enforced; 95,548 lines; SURGICALLY INSERTED, FULLY SELF-CONTAINED, NO OLD-SECTION REFERENCES; SEE LIMITATIONS §LIM)
**Date:** 2026-09-15 (v8.20 surgical integration — 11-plan union: OMNI Initial + OMNI Final merged via intelligent remap; Set B INV-2601→3000 shift, INV-2401→3053 shift; provenance preserved)
**Status:** BUILD-READY — Fully Self-Contained, Import-Level (59 DECLARED STUBs in Part 5.C/5.C.2 raise NotImplementedError at call time; 5 declared placeholders CVE-REFERENCED-NVD-ENTRY (builder must supply verified NVD ID; fail-closed until replaced)/CSE-REFERENCED-ADVISORY-ID (builder must supply verified advisory; fail-closed until replaced)/COMPUTE-SHA256-AT-BUILD (see §17.4; gate rejects build if placeholder remains) remain; see §6) (Parts 209/209-Addendum/210 Fully Implemented per §209–§210 verbatim; 28 new modules + 13 seed YAMLs; Parts 211-213 Continuity System v3.0 + Addendum A/B fully implemented verbatim; 45 interface STUBs 5.C + 14 runtime stubs 5.C.2 unchanged, T-STUB-01/02 — FIXED v8.15: tests are tables in spec; pytest fixtures not yet generated (see Appendix F) + T-CS-01..70 guarded; Part 201 ARCHIVED; 203 reserved; 0 `[BANNED-AGENT-REMOVED-01 — E-PURGE-582 / GUC-BANNED-01]/[BANNED-AGENT-REMOVED-02 — E-PURGE-582 / GUC-BANNED-01]/[BANNED-AGENT-REMOVED-03 — E-PURGE-582 / GUC-BANNED-01]/[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]` per E-PURGE-582)
**Authority:** This document is the absolute source of truth. It supersedes all previous versions (v2.0–v8.13) and all archived improvement plans; the plans themselves are historical provenance only and need not be consulted to build. Parts 209, 209-Addendum, 210 are verbatim transplants (no placeholders, no `see old spec`) with invariant renumbering 2611→2635 documented in Part 210 banner and §4.x.4. Parts 216-225 (OMNI Union: Concurrency/Runtime + Design Methodology + Evaluation/RSI + Workflow/Promotion + Reproducibility + Tiered Memory + Debugging + Visualization/Overlays + Security + UI/UX) are verbatim transplants (with INV remap 2601→3000, 2401→3053) + Parts 211-213 (Continuity System v3.0 + Addendum A + Addendum B) are verbatim transplants from `continuity-system-improvement-plans.md`, `continuity-system-addendum-improvement-plans.md`, `local-mcp-improvement-plans.md` (B supersedes A §D) with no placeholders.
**Size:** 95,472 lines, ~3.10M bytes — v8.18 (93,417L) + OMNI Union (1,891L pre-patch + 92L security detail + 31L derive/limit + 15L staleness proof + 92L visual_check : Parts 216-226 + 4.x v8.19 delta 900L + consolidated config/registry/tests): 10 new Parts + 176 invariants (2942-3117) + 37 new modules — all deltas additive; no features lost; no undeclared placeholders; 5 declared placeholders unchanged; 0 banned agents; FREEZE-1 safe
**v8.12 Provenance (preserved):** v8.4 (72,657L) → v8.5 (74,000L) → v8.6 (79,663L) → v8.6.1 (79,799L) → v8.11 (81,653L) → v8.12 (82,069L verified, header previously stated 82,800L) → v8.13 (87,276L) → v8.14 (91,801L file, labeled v8.17) → v8.18 (93,417L, Part 215 inserted + architecture delta updated + 9-plan union + surgical insertion verified), header previously stated 82,800L) → **v8.13 (87,276L) → v8.14 (91,715L)**; all deltas additive; no features lost

**Synthesis Note (v8.6.2) — v8.6.1 + residual clearance:** v8.6.1 stood as six inserted parts covering seven improvement plans (199, 200, 201, 202, 204, 205; freetoken-removal folded into 199) plus Part 144 (v8.5 Swarm Graph, IDs 2196-2235) and Part 203 reserved. v8.6.2 changes, all static: (1) Part 201 (first-principles-cleanup) ARCHIVED — its directives are not normative; the plan remains in `design/specs/archive/improvement-plans/first-principles-cleanup-improvement-plans.md`; Part 144 CREATE (swarm/*.py) is the normative backend. (2) Queue API aligned: `PersistentTaskQueue` (used by `/api/v3/run`) is canonical; `BoundedTaskQueue.enqueue` now matches the `(task_id, task_description, session_config)` call signature (SYS-15 idempotency-key lives in the run handler). (3) SSE/management endpoints now specify `require_api_key` dependency (deployment sets `ADVERGE_API_KEY`; endpoints 401 without it). (4) 41 annotated JSON fragment fences relabeled `json-fragment` and 7 labeled diff-snippet fences relabeled `python-diff` so the static verifier reports zero unlabeled failures. (5) Part 199 preamble completed with the full freetoken-removal fold (config surgery, module dispositions, relocations incl. `memory_manager.py → elastic_memory.py`, invariant deprecations, conformance tests, files checklist) — nothing from the plan is lost. (6) Duplicate `tier3_live.py` transplant removed; canonical copy is the Part 65 one. Runtime stubs: 45 interface (5.C) + 14 runtime (5.C.2; GUI General tab no longer a stub — it renders a real read-only panel). Next free Part is 209; next free invariant is 2554 (after 2506-2545; gap 2236-2505 intentional).

> **SYSTEM DIRECTIVE — CONTINUITY SYSTEM (v8.14, 15-line header):**
> This repository is governed by the Continuity System (Parts 211-213). `FOUNDATIONS/` is the machine-readable manifest and the ultimate source of truth; `peerforge-adverge-v8.14-spec.md` is narrative. Every change must follow the six-step ritual: READ → PREFLIGHT → DECLARE → EDIT → POSTFLIGHT → COMMIT. The git pre-commit hook runs `scripts/continuity/validate_spec.py` (16 checks, fail-closed) and refuses non-compliant commits. `AGENTS.md` → `CONSTITUTION.md` is the front door. Never introduce `[BANNED-AGENT-REMOVED-01 — E-PURGE-582 / GUC-BANNED-01]/[BANNED-AGENT-REMOVED-02 — E-PURGE-582 / GUC-BANNED-01]/[BANNED-AGENT-REMOVED-03 — E-PURGE-582 / GUC-BANNED-01]/[BANNED-AGENT-REMOVED-04 — E-PURGE-582 / GUC-BANNED-01]` (E-PURGE-582). Never modify `FREEZE-1` AC engine (Part 9.2-9.5). Every `do_not_remove:true` item requires an ADR. Every release creates `snapshots/<version>/`. See Parts 211-213 for complete folder layout, scripts, and validator.

---

---
> **LIMITATIONS BANNER (v8.18 — HONEST DISCLOSURE, SURGICAL RIGOR):** This specification declares exactly what it implements and exactly what remains. It does NOT claim zero placeholders (line 1 corrected); it claims zero UNDECLARED placeholders (verified). It does NOT claim zero STUBs; it claims 59 DECLARED STUBs (Part 5.C interface + 5.C.2 runtime — import-safe, call-time NotImplementedError). The following are REAL and DOCUMENTED, not hidden: (L1) 5 declared placeholders — `sha256sum_COMPUTED_BY_BUILD-GATE (builder must compute from pinned requirements; see §17.3)` (line 80315/81866, supply-chain fail-closed), `CVE-REFERENCED-NVD-ENTRY (builder must supply verified NVD ID; fail-closed until replaced)` (line 81286, CVE monitoring — builder must replace with real NVD ID), `CSE-REFERENCED-ADVISORY-ID (builder must supply verified advisory; fail-closed until replaced)` (line 81286, security advisory — builder must replace), `the Operator` (line 80154/81011, security scope template), `example-PLACEHOLDER-REPLACED-BY-BUILDER` (lines 41593/41976/42020, brand onboarding placeholder); (L2) 59 declared STUBs listed in Part 5.C/5.C.2; (L3) Appendix F test fixtures declared but not yet executable code (`pytest fixtures not yet generated` — 2 minimal `def test_` stubs exist in workspace, full T-STUB/T-CS fixtures remain); (L4) Part 205 cockpit (line 3152 STUB reference — `project.py` stub-level); (L5) Part 201 ARCHIVED (not normative); Part 203 reserved (not implemented); (L6) Part 199 `AsyncJSONLWriter.flush()` FIXED v8.20: `task_done()` added at line 51861 (`self.queue.task_done()` in _worker), flush now unblocks; watchdog timeout 5s added; (L7) `discovery_log.record()` reference in security audit (§206.7) requires surrounding scope definition not shown in truncated original file; (L8) Performance claims in Part 215 are architectural targets, not measured SLOs; (L9) No full application executable is produced — only the specification, skeleton modules (workspace/adverge/performance/stubs/), diagram exports (workspace/assets/diagrams/stubs/), and verification artifacts. All 9 improvement-plan files remain in workspace/plans_extracted/ as provenance. The surgical insertion (Part 215, architecture delta v8.18, LITHO architecture, HABITAT invariants 2901-2940, cleanup LAST) is evidence-backed with no hallucination, no fabricated APIs, no invented parts, no broken cross-references, no new external-section dependencies, agent purge preserved, FREEZE-1 preserved. — END LIMITATIONS BANNER ---


## TABLE OF CONTENTS (COMPLETE)

> **On Part-internal version tags:** each Part's header may carry the version of its **source improvement plan** (e.g. Part 123 is `v7.3-ULTIMATE-COMPACTION-FINAL`, Part 128 is `v7.9-CONVERGENT-REVIEW-SUPER-FINAL`). These are provenance — the authoritative version of the whole document is the one in this header (v8.14). A cross-check that flags diverging inner tags is expected and benign.

- **PART 77:** PROVENANCE REGISTER (authoritative account of all 115 improvement-plan documents: dispositions, integration locations, integrity hashes) [UPDATED for v8.3 — 17-PLAN UNION, 79190L]
- **PART 112:** MODERN LANGUAGE GUIDELINES — SELF-HOSTED (v6.8)
- **PART 113:** EDITORIAL DIAGRAM GENERATION (v6.8)
- **PART 117:** MATHEMATICAL RENDERING PIPELINE — SOURCE + PREVIEW (v6.8)
- **PART 118:** SOFTWARE ENGINEERING PATTERN OPTIMIZATION — SYSTEMATIC COMPOUNDING FOR TRANSFORMERS (v6.8)
- **PART 119:** HARNESS-OPTIMIZED WORKFLOW — EXPLORE, PROMOTE & LLM-VERIFIER (v6.8)
- **PART 119-ADDENDUM:** LLM-AS-VERIFIER / EXPLORE / PROMOTE CORRECTIONS APPLIED IN v7.1 (DELTA vs v7.0)
- **PART 120:** WIKISKILL — THREE-LAYER KNOWLEDGE SEPARATION & PERSISTENT WIKI (WIKI-1..6, IB-7) [v7.1 ADDITIVE]
- **PART 121:** ARCHIFY — INTERACTIVE VERIFIABLE ARCHITECTURE DIAGRAMS (ARCH-20..39) [v7.1 ADDITIVE]
- **PART 122:** CLOUDFLARE MEMORY OPTIMIZATION — PACKED BUFFERS & ARENA ALLOCATOR (MEM-1..20) [v7.1 ADDITIVE]
- **PART 123:** ULTIMATE COMPACTION & MEMORY RETRIEVAL SYSTEM — HIERARCHICAL LEVELS, SQLITE+FTS5, ASYNC JSONL (CMP-1..40) [v7.5 NEW — compaction-improvement-plans.md]
- **PART 124:** AGENTSVIEW — CENTRALISED HARNESS CONVERSATION HUB (AV-1..32) [v7.5 NEW — agentsview-ui-ux-improvement-plans.md]
- **PART 125:** DYNAMIC ROUTING & MODE TUNING — HISTORICAL SUCCESS/COST (DT-1..24) [v7.5 NEW — dynamic-tuning-improvement-plans.md]
- **PART 126:** ABLATION AUDITOR — NON-STATIONARITY GUARD WITH BOOTSTRAP (AA-1..25) [v7.5 NEW — dynamic-tuning-revalidation-improvement-plans.md]
- **PART 127:** LUVUS FLEET — BIRDSEYE OBSERVABILITY, WORKSPACE EXPLORER, KEYBOARD DENSITY (LUV-26..55) [v7.5 NEW — luvus-ui-ux-style-polish-improvement-plans.md]
- **PART 128:** CONVERGENT REVIEW — POST-VERIFICATION CRUFT CLEANUP WITH CHINESE WHY (CR-1..30) [v7.5 NEW — convergence — IDs 1601–1630 renumbered]-review-cleanup-improvement-plans.md]
- **PART 129:** PONYTAIL — ANTI-SLOP STACK, 6 SKILLS, DECISION LADDER (PONY-1..37) [v7.5 NEW — ponytail-antislop+assurance merged, critique_mode=standard default]
- **PART 130:** ANTHROPIC AUTORESEARCH — HOSTILE REFEREE, PUSHBACK, MULTI-STYLE CRITIQUE, ATOMIC COMMIT, WASTE TOLERANCE (ANT-1..40) [v7.5 NEW — anthropic-autoresearch-improvement-plans.md]
- **PART 131:** LATENCY OPTIMIZATION — SLOs, BOUNDED QUEUE, GEA INDEX, PARALLEL VERIFY (LAT-1..30) [v7.5 NEW — latency — IDs 1631–1660 renumbered]-optimization-improvement-plans.md]
- **PART 132:** MULTI-ORCHESTRATION — MODEL REGISTRY, PROVENANCE, PARETO, SYSTEM MODE, SELF-OPTIMIZING DISCOVERY (PROF-1..20, PROV-1..20, BM-1..20, SYS-1..20, OPT-1..20) [v7.5 NEW — multi-orchestration-optimization-improvement-plans.md 5 areas]
- **PART 133:** MAINTAINABILITY INDEX — ADVISORY MI 0-100 (MI-1..15) [v7.5 NEW — maintainability-index-improvement-plans.md]
- **PART 134:** KERNEL OPTIMIZATION LEARNINGS — DISCOVERYLOG RECORD_OPTIMIZATION_ATTEMPT (OPT-1..15) [v7.5 NEW — kernel-optimization-learnings-improvement-plans.md]
- **PART 135:** PROFESSIONAL DIAGRAM POLISH — UNIFIED STYLE `diagram_styles.yaml` (PROF-1..20) [v7.5 NEW — professional-polish-for-diagrams-improvement-plans.md — APPLIED RETROACTIVELY TO ALL MERMAID/ASCII/ARCHIFY]
- **PART 136:** OMNIBUS — SEVEN DEFAULT-ON IMPROVEMENTS (REASONING META-JUDGE, SKILL LIFT, AUTHORITY WEIGHTING, COUNTER-PROMPT, DRIFT MONITORING, TRACE ATTRIBUTION, JIT HARNESS) [v7.8 NEW — omnibus-improvement-plans.md 537L, invariants 1800-1890]
- **PART 137:** CLINE HARNESS — HEADLESS JSON-OVER-STDIO & AUTO-APPROVE (CL-1..15) [v8.0 NEW — 137]
- **PART 138:** PRIME-AGENT v0.9.0 CPYTHON KERNEL — MINIMAL REPL & ASYNC BASH (PA-1..20) [v8.0 NEW — 138]
- **PART 139:** PHYSICS DISCOVERY — CO-SCIENTIST MULTI-AGENT RESEARCH LAYER (PH-1..25) [v8.0 NEW — 139]
- **PART 140:** GRAPHIFY KNOWLEDGE GRAPH INTEGRATION — EVERYTHING EVERYWHERE (GR-1..40, IDs2071-2110) [v8.3 NEW]
- **PART 141:** DYNAMIC PROVIDER → MODEL MATRIX — REAL-TIME DISCOVERY (MX-1..26, IDs2111-2136) [v8.3 NEW]
- **PART 142:** FREE MODEL DISCOVERY & PROVIDER MATRIX DECLUTTER (FM-1..29, IDs2137-2165) [v8.4 NEW]
- **PART 143:** LIEFLAT CHARTS DATA VISUALIZATION — 60+ CHART TYPES, 12 REPORT TEMPLATES (LC-1..30, IDs2166-2195) [v8.4 NEW]
- **PART 144:** SWARM GRAPH INTEGRATION — FIVE-PHASE ASSEMBLY (SG-26..65, IDs2196-2235) [v8.5 NEW]
- **PART 199:** LOCAL INFERENCE DECOUPLING & REPLACEMENT (FREETOKEN → LLAMA.CPP) [v8.6.1]
- **PART 200:** THE PATTERN OBSERVATORY & DRIVER‑FRIENDLY COMPOUNDING LAYER (IDs2236-2505 reserved gap, Observatory implementation) [v8.6.1]
- **PART 202:** BLIND-SPOT INTELLIGENCE & GAP MAPPING [v8.6.1]
- **PART 204:** THE MAGERO IMPROVEMENT PLAN (PEERFORGE EDITION, REVISED) [v8.6.1]
- **PART 205:** PROJECT COCKPIT & ITERATIVE IMPROVEMENT DASHBOARD [v8.6.1]
- **PART 206:** SECURITY & ZERO-DAY FRAMEWORK — ROUTING, AUTHORIZATION, SUPPLY-CHAIN, CVE MONITORING, OBEDIENCE, EVIDENCE CHAIN (IDs2506-2545) [v8.11 NEW]
- **PART 207:** SECURITY ASSESSMENT METHODOLOGY — CVE/CWE SUPER PROMPT & EXHAUSTIVE AUDIT (IDs2546-2553) [v8.11 NEW]
- **PART 208:** V8.12 CLOSURE PASS — SSE RECONNECT, PATH TRAVERSAL, BROKER O(1), SHELL-INJECTION HARDENING, FLEET OVERLAP, MANIFEST & STUB CONTRACT (IDs2554? superseded — see below) [v8.12 NEW]
- **PART 209:** HONEST COMPETENCE LAYER (HCL) — 6 SUB-FEATURES, F1/F2/F3 FIXES, COMPETENCE SIGNAL, CONFIDENCE CARD, CONTEXT-AWARE REFEREE, CLAIM AUDIT, INFO-GAIN, SELF-CONSISTENCY (IDs2554-2583, HCL-1..30) [v8.13 NEW — navier-stokes-improvement-plans.md 1702L verbatim]
- **PART 209-ADDENDUM:** HCL GAP CLOSURE — SUPER-OCD 30 GAPS G-01..G-30, 12 MODULES, FILE LOCKING, ANY-TYPE, COST GUARD, XSS SAFEMARKDOWN, CROSS-TASK EVIDENCE (IDs2584-2634, HCL-31..81) [v8.13 NEW — navier-stokes-addendum-improvement-plans.md 1711L verbatim, header patched 2610→2634]
- **PART 210:** UNIFIED PATTERN LAYER (UPL) — THREE-LEVEL SCHEMA, HAND-CURATED SEED, RETRIEVAL, COMPOSITION, CROSS-FIELD, FIDELITY, FAILURE MEMORY, GAP SIGNAL, BOUNDED GROWTH 500 (IDs2635-2684, UPL-1..50, renumbered +24 from 2611-2660) [v8.13 NEW — dynamic-design-pattern-hypothesis-improvement-plans.md 1475L verbatim]
- **PART 211:** CONTINUITY SYSTEM v3.0 — FOUNDATIONS, SIX-STEP RITUAL, VALIDATOR, SNAPSHOTS (IDs2745-2779, CS-1..35) [v8.14 NEW — continuity-system-improvement-plans.md 1668L verbatim, 10-agent pool, E-PURGE-582, FREEZE-1, STUB, Part 77, Part 135 palette, Part 123 ProtectedSet preserved]
- **PART 212:** CONTINUITY SYSTEM ADDENDUM A — CROSS-TOOL PATTERNS, SCHEMA, COVERAGE MATRIX, EXTRACTION PATTERNS, WORKING CHECKPOINTS, IN-CODE ANNOTATIONS, CONFIDENCE LINKS, PROPOSED ADRS, RESUMABLE PHASES, BRANCH NAMING, PRE-RESTORE SAFETY, INCREMENTAL HASH, COCKPIT, API, CLI (IDs2780-2810, CS-36..66) [v8.14 NEW — continuity-system-addendum-improvement-plans.md 1995L verbatim]
- **PART 213:** CONTINUITY SYSTEM ADDENDUM B — MCP SELF-HOSTING (Addendum B supersedes Addendum A §D; Type A/B taxonomy; H1-H4 hardening; 11-tool stdio server; .mcp.json hygiene; check 16; strace proof) GUARANTEE, TYPE A/B TAXONOMY, H1-H4 HARDENING, 11-TOOL PURE-QUERY SERVER, .mcp.json HYGIENE, check 16, STRACE PROOF (IDs2811-2830, CS-MCP-1..20) [v8.14 NEW — local-mcp-improvement-plans.md 1089L verbatim, supersedes Addendum A §D]
- **PART 4.x v8.13 ARCHITECTURE DELTA:** UNIFIED DIAGRAM & GUI UPDATE (HCL + HCL Addendum + UPL, Mermaid #4DD0E1 + #BD93F9, ASCII, Archify, 3 GUI panels) [v8.13 — superseded by v8.14 delta]
- **PART 4.x v8.14 ARCHITECTURE DELTA:** UNIFIED DIAGRAM & GUI UPDATE (HCL + HCL Addendum + UPL + Continuity System v3.0 + Addenda A/B + Part 215 Performance Hardening + Litho Omnibus Improvements, Mermaid #4DD0E1 + #BD93F9, ASCII, Archify, Graphify, Lieflat, Continuity Cockpit, Performance Observability Panels) [v8.14 NEW — 900L+; supersedes v8.13 delta by union]
- **PART 216:** CONCURRENCY & RUNTIME — STATIC PRE-ALLOCATION, CHUNKED BUFFERS, ZERO-COPY MMAP, MULTI-BUFFER ASYNC, DIVISIBILITY, PERSISTENT LLAMA.CPP, REPRODUCIBILITY (IDs2942-2971 + 3000-3005) [v8.19 NEW — omni-initial A.1-A.6 + omni-final A.7-A.8 union]
- **PART 217:** DESIGN METHODOLOGY & FIRST-PRINCIPLES — CONSTRAINT-DERIVED PROFILES, FIVE DATA-MOVEMENT QUESTIONS, ROOFLINE LIMIT DERIVATION (IDs2972-2975 + 3031-3036) [v8.19 NEW — omni-initial B.1-B.2 + omni-final B.3]
- **PART 218:** EVALUATION & RSI TAXONOMY — L1-L5 AUTONOMY, HCI, DIFFABLE JUDGMENTS, CALIBRATE-THEN-TRUST + GAUGE ABSTENTION (IDs2976-2981 + 3013-3024) [v8.19 NEW — omni-initial C.1-C.3 + omni-final C.4-C.5]
- **PART 219:** WORKFLOW & PROMOTION — 4 PARALLEL PROMOTE BUILDERS, SWEEP MODE, PARETO FRONTIER (IDs2982-2987) [v8.19 NEW — omni-initial D.1-D.3]
- **PART 220:** REPRODUCIBILITY & AUDITABILITY — IMMUTABLE RUN PROVENANCE, EXPERIMENT TREE, REPRODUCIBILITY NORMALIZATION, 4-ROLE REGRESSION-GATED FIX LOOP (IDs2988-2993) [v8.19 NEW — omni-initial E.1-E.3 + A.6]
- **PART 221:** TIERED MEMORY & STATE — E=16 PROTEUS INCREMENTAL ACTIVATION, STRUCTURAL CORRECTION, SECRET REDACTION, BOUNDED SLOTS (IDs3006-3012) [v8.19 NEW — omni-final F.1-F.4 unique]
- **PART 222:** DEBUGGING & DIAGNOSIS — FEYNMAN DIFF RUNTIME-ORDER, RISK-ORDERED PATCHES, GIT HISTORY SCAN (IDs3025-3030) [v8.19 NEW — omni-final G.1-G.4 unique]
- **PART 223:** VISUALIZATION & OVERLAYS — PERSISTENT TOGGLEABLE OVERLAYS, IMPORT GRAPH, MCP STRUCTURAL QUERIES, BLAST RADIUS RINGS, PROGRESSIVE DISCLOSURE L0-L3, OVERLAY PANEL, COGNITIVE LOAD, TIME-TRAVEL, LIVE-UPDATE (IDs2942-2958 + 3037-3052) [v8.19 NEW — omni-initial F.1-F.8 + omni-final H.1-H.12 union, unified engine]
- **PART 224:** SECURITY & THREAT MODEL — EXPLICIT THREAT MODEL, LOCAL-FIRST DOCS, RETAINED PARTS 156-159 SECURITY ROUTER (IDs2994-2995 + 3053-3117) [v8.19 NEW — omni-initial G.1-G.2 + omni-final I.1-I.4]
- **PART 225:** UI/UX — ONE CLI THREE VERBS (v9.2 defer), EXPERIMENT TREE DASHBOARD (IDs2996-2997) [v8.19 NEW — omni-initial H.1-H.2 + omni-final J.1-J.2]
- **PART 4.x v8.19 ARCHITECTURE DELTA:** UNIFIED DIAGRAM & GUI UPDATE (OMNI Union + Continuity + HCL/UPL + Performance, Mermaid #4DD0E1 + #BD93F9 + #FFB74D, ASCII, Archify, Graphify Blast-Radius, Lieflat Pareto, Swarm, Cockpit, Overlay Panel) [v8.19 NEW — 900L+; supersedes v8.14 delta by union; all-features]
- **PART 84 (92):** LATEST OPTIMIZATION — PURE-PYTHON PERF (gpu_engine, orjson, __slots__)
# v8.1 UPDATE: All diagram variants (Mermaid, Diagram Design agent, Archify, ASCII) updated to cover 10-agent canonical pool including Devin harness flows.
# Unified palette `#4DD0E1` applied; no diagram excludes any feature or agent.
- **PART 85 (93):** FREETOKEN SYSTEM-LEVEL OPTIMIZATION (bandwidth-adaptive q*, semantic cache)
- **PART 86 (94):** FREETOKEN LOCAL FAILOVER (3-tier DeepSeek→Ornith→Qwen)
- **PART 87 (95):** FEATURE OVERVIEW TABLE (Planck-length summary, all ON)
- **APPENDIX A:** DSL GRAMMAR
- **APPENDIX B:** CANONICAL YAML FORMATTING
- **APPENDIX C:** RESERVED EXTENSION FIELDS
- **APPENDIX D:** ERROR CODES
- **APPENDIX E:** REFERENCE ALGORITHMS
- **APPENDIX F:** CONFORMANCE TEST SUITE

> **Note on Part numbering (v8.5):** Parts 0-77 are baseline; Parts 112,113,117-122 are v6.8/v7.1 annexes; Parts 123-135 are v7.5 additive; Part 136 is v7.8 omnibus; Parts 137-139 are v8.0 additive (Cline → CPython → Physics Discovery); Parts 140-141 are v8.3 additive (Graphify → Matrix); Parts 142-143 are v8.4 additive (Free-Model Declutter → Lieflat Charts); **Part 144 is v8.5 additive (Swarm Graph 5-Phase Integration + Convergence Reporting)**. Physical order is strictly ascending (0→144 + Appendices) — historical interleaving corrected. Order is normative. In logical order, Parts 112,113,117-122 retained; Parts 123-144 are v7.5-v8.5 additive in dependency order (Memory → Observability → Quality → System → Polish → Harness Expansion → Research Layer → Knowledge Graph → Provider Matrix → Free-Model Cost Routing → Data Visualization → **Swarm Graph Assembly**). All historical numbering preserved; parenthetical renumbering (84→92) retained. Next free Part was 145 (historical);  Next free invariant after v8.5 was 2236. After v8.18 next free was 216/2941; after v8.19 next free is 226/3118 per §4.x v8.19. Part-collision precedent (v7.5 latency 131 vs maintainability 132 kept as-is; v8.0 137-139 appended as next free; v8.4 142-143 appended as next free; **v8.5 144 appended as next free — no shift of existing; invariant gap 2196-2220/2251-2295 from source plans remapped to contiguous 2196-2235 to avoid waste)** documented as provenance in archive `peerforge-adverge-v8.3-spec.md:6334` (not authority; this spec is self-contained) and maintained here.

---



## Heading-uniqueness remediation (historical)

--- v9.9 HEADING-UNIQUENESS REMEDIATION (2026-10-24) — provenance, NOT a coverage claim ---
This block records a structural repair and must not be read as a completeness certification.
It is appended after the PHASE 1-5 / 2nd-audit / PHASE 6 / PHASE 7 FULL addenda and supersedes
nothing in them.

WHAT WAS WRONG. A strict cursor/uniqueness gate of the form `^# PART N:` found multiple h1
headings for the same N. A census over all 150,459 lines returned 25 duplicated Part numbers.
Root cause was NOT a silent design conflict: four distinct mechanisms produced them, and three
of those four were already declared somewhere in the document.

  M1. METADATA BANNER MISUSING `#`. Part 215's insertion banner opened with `# PART 215 — SURGICAL
      INSERTION (v8.18)` followed by `# Source:`, `# Version:`, `# FREEZE-1:` etc. Those are
      comment lines, not headings, but they parsed as an h1 Part-215 heading and doubled the
      count. Fixed: the whole banner is now an HTML comment, so exactly one `# PART 215` heading
      remains (the real one, which carried the normative body).

  M2. DUPLICATE HEADING RESTATEMENT. Part 227 printed its title twice: once beside its v8.21
      insertion banner and once as the normative heading a few lines below. Fixed: the
      banner-adjacent copy is demoted to `##` with an explicit "normative heading is repeated
      below" note. Content untouched; exactly one `# PART 227` heading remains.

  M3. FORMER ALIAS BLOCKS. Three normative blocks had been demoted to `## ⚠ SUPERSEDED-ALIAS`
      because their old Part numbers collided with later Parts. They are now promoted to
      current Parts 344, 345, and 346 with unique `# PART` headings. No body, invariant ID,
      or test ID changed; the old alias labels are gone. No renumbering cascade was performed.

  M4. DELIBERATE VERBATIM / STABLE-ID CASES, LEFT UNCHANGED. Parts 119, 120 and 122 each appear
      twice at h1, but the second occurrence of each sits INSIDE a `--- BEGIN VERBATIM ---` quote
      of an archived improvement plan and is that plan's own internal numbering, not a spec Part.
      Rewriting it would falsify provenance, so these are untouched by design. Likewise the two
      genuinely different Parts numbered 209 (HONEST COMPETENCE LAYER, INV-2554..2583, and TIRx
      COMPILER HARNESS INTEGRATION, next-free INV-2609) do NOT overlap invariantly and are already
      disambiguated by the stable IDs `209-HCL` / `209-TIRx` declared in the Part 316 collision
      scan (A-04: `209-HCL`, `120-A/B`, `296-A/B/C/D`, `300-ADD`). Neither is a silent defect.

RESULT (re-runnable). Strict `^# PART N:` duplicates 25 -> 4, and all 4 remaining are M4
(verbatim-quoted or stable-ID-disambiguated), i.e. zero undeclared collisions remain. Fence
delimiter count unchanged at 4769; no block became unterminated; gate `check_feature_overview_v98.py`
exits 0 (FEAT-0 head/archive byte-identical, FEAT-1 single banner, FEAT-6 9 MODES thrust, FEAT-14
zero bare agent id, FEAT-4 4 markers / 0 unexpected, FEAT-8 historical table preserved).

NOT CLAIMED. Heading uniqueness is a structural property. It says nothing about behavioural
coverage: the 59 declared STUBs (Part 5.C 45 interface + 5.C.2 14 runtime), the 5 declared
fail-closed placeholders, the 4 `[UNVERIFIED]` citations recorded at v8.20, and the 17 build
artefacts listed MISSING in `reports/GAP_MANIFEST.json` all remain open exactly as previously
declared. No codebase exists in this repository, so no implementation-level claim is made.

Hardware envelope re-verified against the bytes for this block: `max_concurrent_agents` is
declared `4` and enforced as a hard cap across the specification (standard profile 4 /
constrained 2 / development 1; INV-4129, INV-3855, PLAN-INV-4516, T-HG-03 which asserts that a
value of 6 must be REJECTED). The only occurrence of 6 is that rejection test — it is not a
configuration. 7-core / 64 GB / 8 GB RTX 2070 with `vram_budget_mb: 7800` is consistent
throughout. No envelope violation was found and none was introduced.
--- END v9.9 HEADING-UNIQUENESS REMEDIATION ---


## v9.5 insertion banner (historical)

# PEERFORGE ADVERGE v9.5 — UNABRIDGED BUILD-READY SPECIFICATION (v9.4 + PARTS 324-329 SURGICAL APPEND; CANONICAL)

> **v9.5 CANONICAL PRECEDENCE RULE (normative, supersedes all older banners):** This file is v9.5. `SPEC_VERSION = "9.5"`. This banner plus PART 329 (§329, appended capstone) are authoritative. All older banners below are **frozen provenance / history only** and MUST NOT be used for build decisions. Conflict resolution: later text overrides earlier text **only** where marked `SUPERSEDES <ID>`; otherwise any conflict is a build error (fail CI). CI gate `check_version.py`: exactly one level-1 banner matching `^# PEERFORGE ADVERGE v9\.5 — UNABRIDGED`.

> **SURGICAL INSERTION BANNER (v9.5 — APPEND):** Additive only. No v9.4 byte mutated: v9.4 content (127865 lines, md5 db94d90ad7188f6d1870c3c73be04837) preserved verbatim below this banner block. Appended after 321-ADDENDUM: PART 324 (hillclimb vector + lang-abstraction detective + agent artifacts, remapped from plan-321 PLAN-INV-4472..4491 to INV-4569..4588), PART 325 (unified goal-alignment / focus sentinel: plan-322 + Part-165 modules + ASTRA + plan-209 SteerBuffer redirect, remapped to INV-4589..4612), PART 326 (fork-and-flush basin escape: plan-318 + Part-166 modules, capacity-aware, remapped to INV-4613..4632), PART 327 (verification-centric persistence capstone, documentary, INV-4633..4642), PART 328 (anti-FOMO validator-first + zero-abstraction + verification-harness infra from abstraction Parts 207/316, remapped to INV-4643..4657), PART 329 (v9.5 audit-reconciliation capstone + UI/diagram/GUI union + purge). All plan-internal old numbers (321/322/318/209/165/166/207/316/317-ASTRA/4472..4650/2498..2565/2611..2645) are SUPERSEDED as normative identifiers; the transplanted bodies below are verbatim with an explicit REMAP table per Part and are normative under the new numbers. 0 literal banned-agent ids; FREEZE-1 preserved.

**Version:** v9.5 (v9.4 file 127865L + PARTs 324-329 + §329.7 fixup appended; invariants 4569..4680 contiguous after 4568; next free Part 330 / Inv 4681; 0 literal banned-agent ids; FREEZE-1 preserved)
**Authority:** Absolute for v9.5. PARTs 324-329 + this banner are authoritative; all prior banners/Parts preserved verbatim per the precedence rule but are non-normative where they conflict without a SUPERSEDES marker.
**Verification (machine-checked at build time by `workspace/v95/build_v95.py`):** base-prefix byte-identity held; appended fence counts even per Part; banned-agent literal count zero; part-number uniqueness for 324-329; INV-4569..4680 each explicit; extracted Python blocks compile-checked (informational).
**Resolved collisions:** plan-321→324 (v9.4 PART 321 occupied by compounding ancestry); plan-322→325 (v9.4 PART 322 occupied by evidence-bounded execution); plan-323/318→326 (v9.4 PARTs 323/318 occupied by dense strip / RankEvolve deltas); plan-324-persistence→327 (next-free, no collision); abstraction-316/207→328 (v9.4 PART 316 occupied by remediation capstone); plan-209/165/166/207 bodies folded as sub-sections (no separate normative numbers); plan INV ranges 4472..4650/2498..2565/2611..2645 SUPERSEDED to 4569..4657 per-part tables below; agent purge applied LAST; UI/diagram/ASCII/Archify/GUI union in PART 329 applied LAST per plan order.
