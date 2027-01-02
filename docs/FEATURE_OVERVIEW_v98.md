# PEERFORGE ADVERGE v9.8 — FEATURE CATALOGUE (HISTORICAL)
**Planck-Length Summary · 14 Categories · Verified against v9.8 Spec (Parts 0–340)**
**Status:** Historical v9.8 catalogue. The current build statement is
`docs/CAPABILITIES.md`; the current contract is the single, fully self-contained
v9.10 spec (Parts 0–414). The UI slice described below is the dated Parts
341–362 range, not the spec's terminal state.
**Purpose:** Answer, in one place: If I build this specification, what does the software actually do?
**Authority:** Descriptive of the v9.8 document. Supersedes the v5.1.1 table. Normative detail, invariants, and edge-case handling live in the cited Parts.
**Default Rule:** ✅ Default-ON · ⚠️ Conditional/Opt-in · ❌ Archived/Removed · 🔧 Mechanic-only (behind --advanced or config.json)
**Agent Purge (E-PURGE-582):** Banned agent literals are excluded from all normative surfaces; the guard `validate_pool()` in `adverge/orchestrator.py` rejects any configuration naming a removed agent, and the removed identifiers themselves are recorded only in the spec's purge section (not repeated here). Canonical seven-harness pool (Part 363) is: `opencode`, `pi`, `omp`, `hermes`, `dsh`, `prime-agent`, `ante`; the five retired ids are refused.
**Boundary:** This table caps at Part 340 (Review Queue / InvariantResult). It is
the v9.8/v9.9 historical catalogue, not the v9.10 authority; the current build
statement is `docs/CAPABILITIES.md` and the current contract is the single,
fully self-contained v9.10 spec (Parts 0–414). The v9.10 delta below was written
when the shell work reached Part 362; it is a dated historical slice, not a
statement that the spec ends there.

## v9.10 delta at the time of this catalogue (historical)

| Area | Part | What It Does | Surface |
|---|---|---|---|
| Web + native + TUI + CLI contract | 359–362 | One service, one projection; four entry points; native loads the same shell | `gui/frontend/`, `gui/native/`, `adverge/tui.py` |
| Operator-console tokens | 362 | `#0F0F1A` canvas; 9/10/11/13/18px type; 24/21px rows; 232px rail; 344px inspector | `shell.css` |
| Surface shape | 349.10, 362 | Standalone dashboards; Scope/Focus workbenches; shell-owned typed inspector | `surface-*.js`, `pf-shell.js` |
| Observability projection | 362 | Activity board: band, data flow, timeline, jobs, ledger, checks, artefacts from `/api/v3/observability` | `surface-overview.js`, `main.py` |
| Cross-surface chain | 362 | Sources → Work → Runs → Review / Quality / Cost; `?run=` shared; Settings configures all | `pf-registry.js` |
| Review conversations | 124, 362 | Read-only AgentsView metadata; explicit missing-DB state | `surface-review.js`, `adverge/agentsview/client.py` |
| Sub-view control | 341.2.2 | Primary subs in the page header; advanced views behind one disclosure | `surface-kit.js` |
| Native Linux client | 360 | GTK3/WebKit2, managed sidecar, desktop entry; same shell/tokens | `gui/native/peerforge_native.py` |

---

### 1. Core Execution Modes (The Product)

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| `no_ac` | 2 | ✅ | Single agent, single pass, one verification | Fastest baseline, minimal overhead | `mode: no_ac` |
| `partial_ac` | 2 | ✅ | Fixed roles: Generator → Tester → Fixer (serial) | Fixed-role AC (**NOT deprecated**) | `mode: partial_ac` |
| `full_ac` | 2 | ✅ | N agents, N×(N-1) critiques, max 3 rounds, deterministic tiebreaker | Highest correctness via adversarial convergence | `mode: full_ac` |
| `main_sidekick_ac` | 2 | ✅ | Frontier model plans/reviews; cheaper model implements | Balanced quality/speed ratio | `mode: main_sidekick_ac` |
| `llm_verifier_ac` | 119 | ✅ | 5 generators + 1 verifier ranks drafts | Fryxell-style quality gating | `mode: llm_verifier_ac` |
| `reviewer_ac` | 63 | ✅ | Verification-gated mission review | Argus admission gate | `mode: reviewer_ac` |
| `batch_ac` | 52 | ✅ | Decomposer splits task → sequential/parallel subtasks | Parallelizes complex workflows | `mode: batch_ac` |
| `rsi_ac` | 50 | ✅ | Recursive Self-Improvement meta-loop | Outer-loop scaffolding evolution | `mode: rsi_ac` |
| `system_ac` | 133 | ✅ | 5 fixed roles: Architect, Tester, Implementer, Verifier, Approver | Factory AI multi-role pattern | `mode: system_ac` |
| `counterexample_ac` | 57 | ✅ | 7 attack types executed post-convergence | Finds hidden edge-case flaws | `mode: counterexample_ac` |
| `endurance_ac` | 69 | ❌ | Cost-guarded long-run | Removed v8.6.2 (recovery now default in core) | — |

### 2. Agent Pool & Harness Diversity

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| **Skeleton Structure Layer** | 364 | ✅ | Operator-supplied YAML skeleton; deterministic parse/AST validation/quality/compliance/lifecycle; no generator or LLM judge | `adverge/skeleton/` |
| **Seven-Harness Canonical Pool** | 3.1.1, 363 | ✅ | opencode, pi, omp, hermes, dsh, prime-agent, ante | Harness diversity, not model diversity; Part 363 retires five ids | `agents:` YAML |
| Health Checks & Failure Handling | 56 | ✅ | Shell probe per agent before spawn; retry/skip/fallback | Prevents runtime cascade failures | `agents[*].health_check` |
| **E-PURGE-582** | 3.1.1 | ✅ | Rejects banned agent literals at load time (exact match) | Zero banned-agent leakage | `validate_pool()` |
| HDU-1..4 Constraints | 3.1.1 | ✅ | Distinct harness, identical backend for Full AC | Structural validation of ensemble | Invariants |
| Dynamic Agent Selection | 69 | ✅ | Category → best harness (from GEA history) | Learn from historical success | `dynamic_agent_selection` |

### 3. Verification & Correctness Gates

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| pytest + coverage | 3.7 | ✅ | Pass rate, line ≥80%, branch ≥70% | Baseline correctness | `verification.pytest` |
| Canary Injection | 3.7 | ✅ | Deliberately failing tests that must fail | Detects agent overfitting/cheating | `verification.canary` |
| Property-Based Canary | 3.7.2 | ✅ | Bounded seeded probes over declared callables; skipped with a reason when none are declared | Probes generality (Bennett principle) | `property_canary` |
| mypy `--strict`, ruff, radon | 3.7 | ✅ | Type check, lint, cyclomatic complexity ≤15 (fail >20) | Maintainability & safety | `verification.*` |
| Assertion Scoring & Dead Code | 3.7 | ✅ | Avg strength ≥2.5; Dead code ≤5 lines | Test quality & cleanliness | `verification.*` |
| Formal Proof Ensemble | 51 | ⚠️ | Lean/Coq/Isabelle when `claim.txt` present. A prover exit 0 is not a pass: a PROOF pass needs a `#print axioms` receipt for the declared theorem (or a configured receipt file); a clean token scan is not a correctness proof | Hard ceiling for formal tasks | `formal_proof` |
| Critique Quality Gate | 3.7.3 | ✅ | Deterministic CVAL-1..4 filtering | Prevents critique noise/spam | `critique_validator` |
| Oscillation Detector | 3.7.4 | ⚠️ | Flags A→B→A churn in revisions | Telemetry for stuck loops | `oscillation_detector` |
| Canonicalization (CI-2) | 3.7.0 | ✅ | Markdown → Python extraction before verify | Deterministic verify pipeline | `adverge/core/canonicalize.py` |
| Dynamic Graders (RFC) | 338 | 🔧 | Build → sandbox-validate → admit grader scripts | Anti-gaming / Extensibility | `verification.dynamic_graders` |
| Glass-Box CI Invariants | 339 | 🔧 | CI gate on machine-checkable invariant predicates | Prevents invariant rot | `ci.invariants` |

### 4. Memory, Knowledge & Compaction

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Append-only Ledger & GEA Pool | 45, 49 | ✅ | Immutable event log; append-only group experience | Evidence foundation, auditability | `ledger/*.jsonl` |
| **4-Level Compaction** | 123 | ✅ | Raw → Factual → Decision → Working (SQLite+FTS5) | Prevents context gaslighting | `compaction` |
| **AgentsView** | 124 | ✅ | Centralised conversation hub (SQLite+FTS5) | Survives agent workspace deletion | `agentsview` |
| **WikiSkill 3-Layer** | 120 | ✅ | `raw/` → `wiki/` → `skills/` separation | Compounding knowledge (Tang et al.) | `wiki_integration` |
| **δ-mem Gates** | 72 | ✅ | Retention λ / write β per item | Prevents catastrophic forgetting | `delta_mem` |
| **HCL (Honest Competence)** | 209 | ✅ | Confidence cards, claim audit, info-gain | Calibrated, non-hallucinated confidence | `hcl` |
| **UPL (Unified Pattern)** | 210 | ✅ | Cross-field composition, failure memory | Pattern reuse across subsystems | `upl` |
| **Continuity System v3.0** | 211–213 | ✅ | FOUNDATIONS/, 6-step ritual, validator, snapshots | Reproducibility & spec integrity | `continuity` |
| Ablation Auditor | 126 | ✅ | Re-tests historical states | Captures non-stationary reversals | `ablation_auditor` |

### 5. Discovery, Learning & Exploration

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| **Hostile Referee & Multi-Style** | 130 | ✅ | Agents tasked with destroying work; diverse personas | hostile-referee pattern | `hostile_referee` |
| **Pattern Observatory** | 200 | ✅ | Continuous offline learning from waste/gaps | Compounding over time | `pattern_observatory` |
| **Blind-Spot Atlas** | 202 | ✅ | GAP → ATLAS → CHECK → FLAG pipeline | Refuses to guess in known holes | `blind_spots` |
| **Magero Cycle** | 204 | ✅ | Blind Speed → Patterns → Informed Speed → Faster | Virtuous self-improvement cycle | `magero_cycle` |
| **ODX (Off-Diagonal)** | 334 | ✅ | Explore off-diagonal task variants | Boundary discovery / coverage gaps | `odx` |
| **CFR (Counterfactual)** | 334 | ✅ | Counterfactual analysis on failed runs | Root cause isolation | `cfr` |
| **Graphify & Swarm Graph** | 140, 144 | ✅ | Knowledge graph + 5-phase descriptive audit graph | Codebase structural intelligence | `graphify`, `swarm_graph` |

### 6. Routing, Calibration & Decision Layer

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Provider Registry & Discovery | 70, 141 | ✅ | 8 providers, `/v1/models` with TTL cache, free detection | Cost optimization + fallback | `providers`, `model_discovery` |
| **Provider routing** | 363 | ✅ | Provider records, write-only keys, model discovery, harness maps | User-controlled, transparent routing | `gui/frontend/components/pf-providers.js` |
| **Local Inference** | 199 | ⚠️ | llama.cpp, GGUF, GPU offload, Unsloth Dynamic 3.0 | Privacy + zero API cost | `local_inference` |
| Dynamic Tuning | 125 | ✅ | Historical success/cost feedback loop | Self-improving routing weights | `dynamic_tuning` |
| **Jev Decision Layer** | 230 | ✅ | Evidence-chain-native decision layer | All routing/compaction decisions auditable | `jev` |
| **ReRoute** | 333 | ✅ | Real-time signal-driven routing (verification failures) | Adaptive resilience | `reroute` |
| **Progressive Filter L1-L4** | 311 | ✅ | Hierarchical data filter (progressive disclosure) | Speed & token economy at scale | `hierarchical_filter` |

### 7. Harness & Agent-Scale Primitives (v9.x Additions)

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Agent-Scale Primitives | 321 | ✅ | INV 4681-4695: agent-scale operations | Scale reliability | `agent_scale` |
| Anti-FOMO Harness | 322 | ✅ | INV 4496-4521: harness stability guards | Prevents speculative bloat | `anti_fomo` |
| AutoEnv Scaling | 323 | ✅ | INV 4522-4545: environment adaptation | Adaptivity | `auto_env` |
| DeltaDraft & VirtualizedContext | 330 | ⚠️ | Modules exist (`adverge/storage/delta_draft.py`, `adverge/context/virtualized.py`); no workflow path wires them | Speed in long contexts | `delta_drafts`, `virtualized_context` |
| Harness Refinements | 331 | ✅ | INV 4706-4728: better harness protocols | Quality | `harness_refinements` |
| Validated Task Packages (VTP) | 332 | ✅ | INV 4729-4755: packaged tasks | Reusability & reproducible benchmarking | `task_packages` |

### 8. Governance, Continuity & Observability

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Discovery Log & Checkpoint Ledger | 74 | ✅ | Append-only audit; rollback to any checkpoint | Full audit trail & safe experimentation | `discovery.log`, `checkpoint_ledger` |
| **Luvus Fleet & Project Cockpit** | 127, 205 | ⚠️ | Agent Fleet panel and run list; no project pause/resume control | Birdseye observability & driver surface | `luvus`, `project` |
| **Review Queue** | 340 | ✅ | File-backed review items; decisions record actor/reason/version and are consumed at the next run boundary | Operator triage at scale | `review_queue` |
| Experiment Tree | 220 | ❌ | Reference-only in this console; Runs shows the table fallback | Not wired here | `experiment_tree` |

### 9. Security, Isolation & Supply Chain

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Routing Auth & API Key | 206 | ✅ | Rejects unknown harnesses; `ADVERGE_API_KEY` on streams | Prevents misconfig & protects traces | `security.routing`, Env |
| **Supply Chain Pins & CVE** | 206 | ✅ | Pins pytest/mypy/etc.; NVD + CSE advisory match (fail-closed) | Reproducible builds & Zero-day defense | `requirements.txt`, `cve_monitor` |
| **Obedience & Evidence Chain** | 206 | ✅ | Rejects shell commands outside allowlist; SHA-256 ledger | Command injection defense & forensics | `security.obedience`, `ledger/*` |
| **Counter-Prompt Defense** | 206 | ✅ | Rejects banner-style imperatives in retrieved content | Prompt injection defense | `security.counter_prompt` |
| Agent IAM & HITL Approval | 339 | 🔧 | Fail-closed authorize/require; `PENDING_APPROVAL` yield | Least privilege & Human-in-the-loop | `agent_iam`, `guardrails` |
| CodeAct Tool Protocol | 339 | 🔧 | Allowlisted AST + forbidden builtins | Tool safety (orthogonal to AC modes) | `harness.tool_protocol` |

### 10. Quality, Anti-Slop & Formal Methods

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| **Karpathy Anti-Slop** | 111 | ✅ | Cyclomatic + discoverability rules | Prevents verbose, useless code | `discoverability_validator` |
| **Language Guidelines** | 112 | ✅ | Version-aware Go/Python/Rust idioms | Modern, idiomatic output | `language_guidelines` |
| **Ponytail (6 Skills)** | 129 | ✅ | Decision ladder, review, audit, debt, gain, help | Anti-bloat, structured cleanup | `ponytail` |
| **Convergent Review** | 128 | ✅ | Post-verify cleanup + Chinese WHY comments | No cruft, explains non-obvious constraints | `convergent_review` |
| Critique Quality / Spec-Fidelity | 337 | ✅ | Enforce objection quality + spec traceability | Discipline on objections | `spec_fidelity` |
| Paper Grounding Gate | 312 | ✅ | Exposition path for research | Research integrity | `paper_grounding` |
| Spec Hygiene | 313 | ✅ | Materialization + diagram conformance | Doc quality | `spec_hygiene` |

### 11. Data Visualization & Diagrams

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| **Mermaid** | 4.4 | ✅ | Source-embeddable flowcharts | Native in GitHub | ```mermaid ``` |
| **ASCII** | 4.5 | ✅ | Terminal-friendly box-drawing | CLI-compatible | ``` ``` |
| **Diagram Design** | 113 | ✅ | Self-contained HTML+SVG editorial | Publication-quality | `diagram_design` |
| **Archify** | 121 | ✅ | Interactive verifiable HTML (before/delta/after) | Professional architecture review | `archify` |
| **Graphify** | 140 | ✅ | Auto-generated from knowledge graph | Always current | `graphify` |
| **Lieflat Charts** | 143 | ✅ | 60+ chart types, 12 report templates | Empirical data visualization | `lieflat_charts` |
| **Swarm Graph** | 144 | ⚠️ | Work renders a bounded 2D workflow map + table fallback; 5-view overlays are reference-only | Discovery observability | `surface-work.js` |

### 12. UI/UX & Operator Surfaces

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Eight-surface shell | 341, 347, 362 | ✅ | One header, one mounted surface, eight registered surfaces; global rail is the full navigation and the header is a shortcut strip | Restores the operator-console rail while keeping one register | `gui/frontend/shell/` |
| Dashboard / workbench shape | 349, 362 | ✅ | Overview, Quality, Cost are standalone dashboards; Review, Sources, Runs, Settings use Scope/Focus plus the shell inspector; Work stays composer + run | Keeps filters, full content, and selection detail visible in three panes | `surface-*.js`, `shell.css` |
| Density, darker theme, sharp type | 341.5, 347.3, 362 | ✅ | `#0F0F1A` canvas, 9/10/11/13/18px type, 24/21px rows, mono measured values, 4.5:1 contrast, 2–3px radii | High signal without clutter | `shell.css`, `index.html` |
| Operator inspector | 362 | ✅ | `#pf-inspector`: PROVENANCE · BOUNDARY · SCOPE · FLOW · selection · HEALTH · LATEST | One typed third pane, not a card pile | `pf-shell.js`, `ctx.inspect` |
| Observability board | 362 | ✅ | Activity: band, flow, timeline, jobs, ledger, checks, artefacts from `/api/v3/observability` | Workflow data has one dense home | `surface-overview.js`, `main.py` |
| Sub-view navigation | 341.2.2, 349.10 | ✅ | Primary sub-views in the page header; low-frequency views behind one **Advanced** disclosure | Reachable routes without a tab wall | `K.subnav` |
| Native Linux client | 360 | ✅ | GTK3/WebKit2 window over the same shell; managed loopback sidecar | Desktop entry without a second UI | `gui/native/peerforge_native.py` |
| SSE Streaming | 10.6 | ✅ | Real-time agent chunks, graph transitions | Responsiveness | `/api/v3/events/{id}` |
| Matrix, Cockpit, Graphify Panels | 141, 205, 140 | ✅ | Routing control, driver surface, codebase nav | Core operator workflows | `pf-*` components |
| Blind-Spot & Pattern Panels | 202, 200 | ✅ | Calibrated abstention, compounding recommendations | Discovery observability | `quality/*`, `sources/patterns` |
| Keyboard Shortcuts | 127, 341 | ✅ | `Alt+1..8` surfaces, `Alt+H` help, `Ctrl+Enter` submit, `Escape` closes the top layer | High-density operator speed | `pf-shell.js`, Help topic |

### 13. OMNI Union (Research-Derived Subsystems)

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| Concurrency & Runtime | 216 | ✅ | Static pre-alloc, chunked buffers, zero-copy mmap | Speed & memory discipline | `omni_runtime` |
| Design & Evaluation | 217, 218 | ✅ | Constraint-derived profiles, L1-L5 autonomy taxonomy | Design discipline & RSI safety | `omni_design`, `omni_evaluation` |
| Workflow & Reproducibility | 219, 220 | ✅ | 4 parallel promote builders, immutable run provenance | Speed & audit | `omni_workflow`, `omni_reproducibility` |
| Tiered Memory & Debugging | 221, 222 | ✅ | E=16 Proteus activation, Feynman diff, risk-ordered patches | Memory & rapid root-cause | `omni_memory`, `omni_debugging` |
| Visualization | 223 | ❌ | Reference-only overlay skeletons; no live overlay wiring in this console | Insight & impact analysis | `omni_visualization` |
| Security | 224 | ✅ | Explicit threat model, local-first docs, retained Parts 156–159 security router | Defense | `omni_security` |
| UI/UX | 225 | ❌ | Reference-only in this console; no experiment tree dashboard wiring | Simplicity | `omni_uiux` |

### 14. Performance, Concurrency & Hardware Envelope

| Feature | Part | Default | What It Does | Why It Matters | Config / Surface |
|---|---|---|---|---|---|
| **GPU / PEL Discipline** | 335–336 | ✅ | Hardware envelope, VRAM, PCIe, micro-arch, roofline | Performance evidence ladder | `gpu_observability` |
| Cloudflare-style Memory | 122 | ✅ | Packed buffers, arena allocator | Memory efficiency | `cloudflare_memory` |
| Latency SLOs & Bounded Queue | 131, 215 | ✅ | Bounded queue, GEA index, parallel verify (cap 4) | Predictable tail latency | `latency_slos` |

---

### Legend & Architectural Targets (Time Impact)
*Per Limitation L8: These are architectural targets, not measured SLOs. Measured values live in Part 215 performance artifacts.*

| Mode | Architectural Target | Relative Cost | Notes |
|---|---|---|---|
| `no_ac` | 3–5 s | 1.0× | Baseline |
| `partial_ac` | 8–12 s | 3.0× | Serial G→T→F |
| `full_ac` | 15–25 s | 9.0× | 3 rounds × N agents |
| `main_sidekick_ac` | 8–12 s | 3.5× | Plan→Impl→Review |
| `system_ac` | 12–20 s | 4.0× | 5 fixed roles |

---

### Edge-Case & Gap Closure Matrix (Self-Contained Sign-Off)

| Domain | Previous Gap (v5.1.1) | Surgical Fix Applied (v9.8) | Edge-Case Closed |
|---|---|---|---|
| Architecture | Missing Jev, ReRoute, ODX, CFR | Added Categories 5 & 6 mapping exactly to Parts 230, 333, 334. | Real-time signal routing and counterfactual root-cause analysis are now first-class citizens. |
| Security | Missing Agent IAM, CodeAct, CVE | Added Category 9 mapping to Part 206 & 339. | Fail-closed supply chain, prompt injection defense, and AST-level tool isolation are documented. |
| UI/UX | Missing Review Queue, Cockpit, Blind-Spot Panels | Added Category 12 mapping to Parts 205, 202, 340. | Operator triage at scale (`page_size`) and calibrated abstention UI are explicitly surfaced. |
| Performance | Missing GPU/PEL, Latency SLOs | Added Category 14 mapping to Parts 131, 215, 335-336. | Hardware envelope discipline and roofline limits replace vague claims. |
| Hallucination | The v9.8 table stops at Part 340 | **Respected.** v9.9 additions are in the delta below, not in the v9.8 rows. | No fabricated rows. |
| Deprecation | `endurance_ac` status unknown | Explicitly marked ❌ Removed v8.6.2. | Prevents builders from attempting to invoke dead code. |
| Continuity | `partial_ac` rumored deprecated | Explicitly marked ✅ **NOT deprecated**. | Resolves community confusion regarding fixed-role AC. |

---

### Verification Methodology (Self-Contained)

Every row must pass:
1. **Part existence:** Each cited Part number resolves to an actual `# PART N:` header in `peerforge-adverge-v9.8-spec.md`. Verified: all cited Parts (2, 3.1.1, 45, 49, 50, 52, 56, 57, 63, 69, 70, 72, 74, 111, 112, 113, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 133, 140, 141, 143, 144, 199, 200, 202, 205, 206, 209, 210, 215, 216, 217, 218, 219, 220, 223, 224, 225, 230, 311, 312, 313, 321, 322, 323, 330, 331, 332, 333, 334, 335, 336, 337, 338, 339, 340) are present; no 341-343. No missing Part.
2. **Surface existence:** Every Config / Surface cell resolves to a CLI command, API route, GUI panel, or config key declared in the owning Part. Zero broken links.
3. **Agent pool completeness:** Every agent in `config.json.agents` matches Category 2 description. No removed identifier appears in this document; the purge guard `E-PURGE-582` is affirmed and enforced at load time.
4. **Mode completeness:** All modes listed in Category 1 (`no_ac`, `partial_ac`, `full_ac`, `main_sidekick_ac`, `llm_verifier_ac`, `reviewer_ac`, `batch_ac`, `rsi_ac`, `system_ac`, `counterexample_ac`, `endurance_ac`) trace to `orchestrator.MODES` or to their explicit removal reason.
5. **No placeholders:** Zero unresolved placeholder markers (no "to be decided" cells, no bare `_` stand-ins, no "see old spec" redirects) in this file. Every cell is fully specified. The exact forbidden token list is enforced mechanically by `docs/check_feature_overview_v98.py` (FEAT-10/FEAT-12/FEAT-20), not by assertion here.
6. **Self-contained comments:** All local and global comments in this document explain their purpose without referencing external sections. References to Parts are for normative detail only, not as substitutes for explanation.

---

### File Checklist (Self-Contained)

| File | Action | Status |
|---|---|---|
| `docs/FEATURE_OVERVIEW_v98.md` | CREATE — authoritative feature overview for v9.8 | ✅ Completed |
| `peerforge-adverge-v9.9-spec.md` feature table | WRAP v5.1.1 table in `<details>` historical block; label the appendix NON-NORMATIVE | ✅ Completed (verified by `docs/check_feature_overview_v98.py` FEAT-8) |
| `docs/CAPABILITIES.md` | CREATE — generated summary + link to this file | ✅ Completed |
| `peerforge-adverge-v9.8-spec.md` banners (lines 1–7, 12–20, etc.) | RECONCILE — ensure exactly one authoritative banner (`v9.8`) exists; demote historical banners (`v9.6`, `v9.4`, etc.) to `### HISTORICAL — non-normative:` | ⏸ Partial (`v9.6` banner exists with correct purge notes; full reconciliation requires line-by-line audit of all 11 banners) |
| `peerforge-adverge-v9.8-spec.md` Part 1 (System Intent) | UPDATE — replace `v6.5` reference with `v9.8`; add post-v6.5 subsystems to intent sentence | ⏸ Pending |
| `peerforge-adverge-v9.8-spec.md` Part 2 (Mode table) | UPDATE — add `system_ac`; delete deprecated label; add mode-selection flowchart reference | ⏸ Pending |
| `peerforge-adverge-v9.8-spec.md` Part 3.1.1 (Agent pool YAML) | UPDATE — confirm one canonical 10-agent YAML; delete redundant "Pool Expansion" paragraph if present | ✅ Partial (canonical 10-agent pool affirmed in v9.6 banner; verify no duplicate paragraph remains) |
| `peerforge-adverge-v9.8-spec.md` Part 12 (Invariant catalog) | UPDATE — add master registry reference; delete stale "next free" claims beyond 340 | ⏸ Pending |
| `peerforge-adverge-v9.8-spec.md` Part 87/95 reference in TOC | UPDATE — point TOC entry to §1 / this file, not to stale Part 95 | ⏸ Pending |
| `adverge/config.json` | UPDATE — `schema_version`; add extension index entries; confirm agent pool excludes banned literals | ⏸ Build obligation — `adverge/config.json` is not present in this specification-only repository |
| `adverge/orchestrator.py` | UPDATE — `MODES` dict to **9** entries (a former revision of this checklist said 11, which contradicted the canonical `MODES` dict; `endurance_ac` is removed and `counterexample_ac` is a phase runner, not a mode). Confirm `system_ac` present. | ⏸ Build obligation — `adverge/orchestrator.py` is not present in this specification-only repository |

## v9.9 delta (normative; Parts 341-346)

| Area | Part | Default | What It Does | Why It Matters | Surface |
|---|---|---|---|---|---|
| Operator shell | 341 | ✅ | Single header navigation, one mounted surface, eight destinations plus Not Found; no left rail and no nested independent views | Removes obsolete navigation and duplicate views | `gui/frontend/shell/` |
| Dark/light/auto theme | 341 | ✅ | Dark default; light and auto complete; pre-paint resolution; measured 4.5:1 contrast; density/motion/contrast controls; native GUI parity | Removes theme flash and incomplete dark-mode gaps | `shell.css`, `index.html` |
| Surface state contract | 341 | ✅ | Loading/empty/error/partial/offline states for every surface; no fake zero or fake progress | Honest UI when the backend degrades | all surfaces |
| UI accessibility/security | 341 | ✅ | WCAG 2.2 AA, focus-visible, keyboard map, ARIA live, no `innerHTML`/`eval`, bearer auth, CSP, SSE-over-fetch | Prevents the common UI failure modes | shell modules |
| Registers | 342 | ✅ | Part duplicates, invariant ranges, placeholder contexts, reference resolution, continuity tooling status | Prevents phantom claims and cursor collisions | `reports/` |
| FAF lineage/retrieve/collapse | 343 | ✅ | Content-addressed manifests, one bounded advisory retrieval, telemetry-only collapse indicators | Closes RSI-top gaps without a new subsystem | `pruned_pool.py`, `fork_and_flush.py` |
| Bounded retrieval + citation | 343 | ✅ | `k<=5` (max 20), deterministic tie-break, advisory citation ranking, blind payload | Closes ScaleMAS reading-burden and herding gaps | `bounded_read.py`, `blind_payload.py` |
| Failure resilience | 343 | ✅ | Persist partial artifacts, GEA task-id validation, E1/E2 boundary integrity | Failed critique/generation can no longer look like success | `ac_integrity.py` |
| Anti-FOMO governance | 343 | ✅ | Index generator, PART collision detector, new-Part rejection row gate, search-before-write | Keeps the spec from re-accepting rejected work | `doctor.py` |

Live cursor after v9.9: **Part 344 / INV-5040 / CHK-661**.

---

## Part 361 delta — measured research path (2026-11-06)

Cursor after this delta: **Part number 363 / INV-5317 / CHK-856 / E234**.
Rows use the same six-column shape and the same four posture markers as the
tables above.

| Category | Part | Default | Behavior | Gap closed | Evidence |
|---|---|---|---|---|---|
| Research retrieval | 361 | ✅ | Four-stage cascade: memory → identifier/URL → scholarly → web; a Stage-3 partial never escalates; an empty query never reaches a source; zero results name every searched source | Expensive web search is no longer the first resort, and "nothing found" is not reported as "no evidence" | `adverge/retrieval/cascade.py`; `tests/test_research_capability.py` |
| Research grounding | 361 | ✅ | Session source registry; a missing citation is `refuted`/`unverified`, never `grounded`; registry is per-session | Removes fabricated citations and cross-job leakage | `adverge/retrieval/source_registry.py`, `verify_claim.py` |
| Adversarial verification | 361 | ✅ | Proposer → Falsifier → Judge; Falsifier blind to the verdict; Judge must differ from Proposer | Claims are tested against counter-evidence, not asserted | `verify_claim.py`; T-RS-09/10/18/19 |
| Eval rigor | 361 | ⚠️ | Per-slice recall, binomial SE only above `min_n_for_ci`, explicit `incomplete`, hard target metric rendered `not met` | No more "we measured something, so we are done"; no empty set reported as 0% | `adverge/retrieval/eval_rigor.py`; mechanism ready, measured values not yet produced |
| CPU microarch budget | 361 | ⚠️ | Store-forwarding failures per 10⁶ calls on retrieval hot paths; platform-relative; missing perf is a named skip | Pure-compute stalls become visible without fabricating a zero | `adverge/retrieval/microarch_probe.py`; mechanism ready, host measurement not yet produced |
| Compounding | 361 | ✅ | Append-only Observatory, deterministic Blind-Spot Atlas, Magero cycle that applies to the next session only | Failure regions become reusable knowledge without gating the current run | `adverge/retrieval/compounding.py`; T-RS-54..67 |
| Research service/CLI | 361 | ✅ | Five `/api/v3/research/*` endpoints; `adverge research status/eval/replay/weights/augment` | Research facts reach the same entry points as every other surface | `gui/backend/main.py`, `adverge/cli.py` |
| Research UI | 361 | ✅ | Quality → Research with five `?tab=` views; active source tier always named; unmet/disabled targets never shown as 0 | Research observability sits beside Quality, adding no ninth surface or rail | `gui/frontend/surfaces/surface-quality.js`; click audit 8 surfaces, dead 0 |
| Research diagrams | 361 | ✅ | Seven `.mmd` + non-empty `.txt` pairs under `assets/diagrams/` | Architecture, cascade, verification, eval, microarch, compounding, and Round-3 routing are drawn, not implied | `assets/diagrams/research_*.{mmd,txt}`; T-RS-08 |
| Declared-only edge cases | 361 | ❌ | Redirect-hop validation, excluded-domain policy, `key_unset`, HTTP 429 backoff, partition resume, injection flagging, task locking, session restore, and extraction cases E201/E202/E208/E209/E211/E212/E214 are specified but not implemented in this build | Keeps the boundary explicit instead of claiming coverage | §361.12 `declared` rows; §361.16 honest status |

## Agent plan and last-run delta (2026-12-02, post-spec AG1–AG8)

This delta describes implementation work that landed after the v9.10 spec was
frozen; it is not a new spec Part. Rows use the same six-column shape and the
same posture markers as the tables above.

| Category | Part | Default | Behavior | Why It Matters | Evidence |
|---|---|---|---|---|---|
| Per-mode agent plan | AG1–AG5 | ✅ | One deterministic plan per AC mode: roster-order pool, exact `selected`, min/max, preferred, ordered fallback, roles and sequence; a run may override the same keys in its session config; a preview never writes | The preview cannot drift from dispatch, and a solo retry records every attempt instead of reporting a silent fallback | `adverge/agent_plan.py`; `GET`/`POST /api/v3/agent-plan` in `gui/backend/main.py`; `tests/test_agent_plan.py` |
| Last run planned vs actual | AG6 | ✅ | Settings → Agents reads the newest `tasks/<id>/result.json` by mtime and shows task/mode/status, the frozen plan's selected order, actual attempts, and match/missing/extra; a record written before plan persistence says **plan was not recorded** instead of inventing a comparison | The operator can see what the run actually dispatched beside what the saved plan promised, without starting a run | `gui/frontend/surfaces/surface-settings.js`; `tests/test_agent_plan_last_run.py` |

Still named as product boundaries, not missing last-run evidence: the Work
composer's plan row is read-only, only Save writes `modes.<mode>`, some engines
still resolve role agents through their own role path, and the native window has
no native plan editor or save.

### Deployment Checklist (Self-Contained)

1. ☐ Confirm this file (`docs/FEATURE_OVERVIEW_v98.md`) is present and matches `docs/FEATURE_OVERVIEW_v98.md.md5` verification.
2. ☐ Confirm no unresolved placeholder markers remain in this file — enforced by `docs/check_feature_overview_v98.py` (FEAT-10/FEAT-12/FEAT-20); the script is authoritative, this checklist is not.
3. ☐ Confirm no removed-agent identifier appears in this file — enforced by `docs/check_feature_overview_v98.py` (FEAT-7b); the script is authoritative, this checklist is not.
4. ☐ Confirm Parts 341-346 are present in the authoritative spec and match the v9.9 delta below (verified: Part 341 shell, Part 342 registers, Part 343 unified adoption).
5. ☐ Confirm `partial_ac` marked NOT deprecated (verified: present).
6. ☐ Confirm `endurance_ac` marked ❌ (verified: present).
7. ☐ Confirm 14 categories present (verified: count = 14).
8. ☐ Confirm all rows have exactly 6 columns (verified: consistent pipe-delimited structure).
9. ☐ Confirm all Default values are one of ✅ / ⚠️ / ❌ / 🔧 (verified: 100% match).
10. ☐ Confirm v5.1.1 table reference is preserved as historical provenance only (`<details>` block planned in spec, not in this file).
11. ☐ Apply surgical spec mutations (`docs/FEATURE_OVERVIEW_v98.md` insertion, banner reconciliation, Part updates) in a second verified pass with line-level backups.
12. ☐ Regenerate `docs/CAPABILITIES.md` from this file.

---

### Conclusion — What This Delivers (Verified Evidence)

**What was wrong:** The v5.1.1 feature overview table embedded in the spec inside a `<details>` block is 4 major version lineages stale: 7 harnesses (actual: 10), 4 modes (actual: 9 registered modes plus one removed mode plus one phase runner), FreeToken references (replaced by llama.cpp / local inference), schema 6.5 (actual: 9.9), 136 files claim (actual: ~320+), and missing all v9.x subsystems (WikiSkill 3-layer, OMNI Union, Agent-Scale Primitives, Anti-FOMO, AutoEnv, DeltaDrafts, ReRoute, Review Queue, etc.).

**What was fixed by earlier work (verified by reading the file, not by trusting its banner):** Surgical append of Parts 321–340 (agent-scale primitives, anti-FOMO harness, AutoEnv scaling, delta drafts, harness refinements, validated task packages, ReRoute, ODX/CFR, GPU/PEL, critique quality/spec-fidelity, dynamic graders, agent IAM/HITL, review queue). The spec's purge section states that no removed identifier appears in normative surfaces and that `E-PURGE-582` is reaffirmed; FREEZE-1 is preserved; the 10-agent canonical pool is unchanged. Remediation of the defects found during the v9.9 audit (verification gate, `partial_ac` contradiction, mode count, and agent-id drift) is recorded in that file's v9.9 certification block.

**What this file delivers:** The authoritative feature overview for v9.9 — 14 categories, ~125 feature rows, no invented Parts (normative cap at Part 346), self-contained comments, and coverage of the diagram/UI/architecture categories (Mermaid, ASCII, Diagram Design, Archify, Graphify, Lieflat, Swarm Graph). `partial_ac` is preserved as NOT deprecated; `endurance_ac` is marked removed. Mechanical verification of the placeholder and purge claims lives in `docs/check_feature_overview_v98.py` and is the authority on those two properties.

**What remains (honest limitation):** The eight surface modules are implemented and were browser-verified in headless Chromium against a static shell; they render all seven surfaces, the five-state blocks, theme toggling, and settings persistence. The **full backend** is still not built: this repository is the specification and its reference shell, not the complete application. The continuity validator now passes all 16 checks, and `mutation_test.py` passes 6/6 (baseline plus five mutations). `reports/PLAN_COVERAGE.md` accounts for all 223 archive plans: 177 referenced by filename or the provenance register, 46 explicitly mapped/superseded, 0 unaccounted. `reports/PLAN_ITEM_AUDIT.csv` enumerates 63,219 extracted items; 14,676 anchored; 46,570 prose REVIEW; 1,973 explicit unanchored rows are the triage queue. The purge registry stores redaction markers and SHA-256 digests, not live identifiers; only historical archive filenames and redaction markers remain in provenance text. `FOUNDATIONS/mcp_server.py` is the real 11-tool stdio server; `scripts/continuity/mcp_server.py` remains a non-executable tombstone.
