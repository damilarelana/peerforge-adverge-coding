# Multi-Language Optimisation Plan — Part B (Rust where it actually wins)

> **Historical (reviewed 2026-12-08).** Kept as evidence of the pass; this is
> not a live queue. Current state: `docs/OPEN_GAPS.md` and
> `docs/handoffs/HANDOFF.md`.

> **For Hermes:** Part A (`2026-11-10-performance-optimisation-plan.md`) is the
> measurement-and-decision protocol. This document is the *porting* plan that follows
> from it. Every task here ends with a gate; a task whose measurement says "no" is a
> successful task and closes its candidate.

**Goal:** put a native kernel behind every hot path where the measurement says Rust
beats its Python twin at the size the product actually passes — and nowhere else.

**Standing contract for any new crate** (earned, not assumed):

| # | Rule | Number |
|---|---|---|
| C1 | FFI envelope costs **10–19 µs** per call; a port must win by more than that | measured |
| C2 | Port only where the Python twin is **≥ 50 µs** of compute per call, **or** the call count ≥ 100/run with a measurable win | derived from C1 |
| C3 | Every delegation carries a **size gate** at twice the measured crossover, or a measurement showing it wins unconditionally | §366.10 |
| C4 | Parity tests assert **value and cost direction**: declined below the gate, byte-identical above | T-ML-10/11 |
| C5 | One C ABI (`PfBuf` + JSON envelope), version handshake first, SHA-256 pins (`ML_SHA_MISMATCH` refuses) | PART 366 |
| C6 | `PEERFORGE_NATIVE=0` disables the tier per process; a refusal returns `None` and never raises into a request | PART 366 |
| C7 | Per-crate `Cargo.toml` derived from that crate's own `use` statements — a dependency cannot be invented | PART 366 |
| C8 | One-shot work is a **subprocess with a deadline**, never an `abi3` load; a process spawn inside a loop is a defect (0.6 ms floor) | measured |
| C9 | **Algorithm before language.** `pattern_analyse` lost to Python because its algorithm was worse; porting a bad algorithm harder is not a plan | §366.10 |

---

## 1. Tier A — measured, landed, keep

| Path | Repo | Win | Gate |
|---|---|---|---|
| `TraceDB` insert/query | coding | native batching, plan's own body | none (wins at all sizes measured) |
| `canon.fenced_blocks` | coding | 6.0× at 90 KB | ≥ 32 KB |
| `graph.signature` / `report` | coding | 2.9× at 90 KB | ≥ 64 KB |
| `swarm_graph.analyse` | coding | 32.4 s → 0.08 s at 100 nodes | none |
| spec linter dead loop | research | 17.40 s → 1.41 s | none (loop deleted, not ported) |
| `pf_spawn_run` | coding | deadline honoured 5.03 s → 1.03 s | none |
| `pf_stream_tail` | coding | read/split/parse off the event path | none |
| `pf-cli get` | coding | 0.6 ms floor vs network round-trip | none |
| `embed` | coding | native, parity proven | none |

**Not to be re-litigated:** the pattern kernel stays disabled; its crate and parity
test stay as the record.

---

## 2. Tier B — candidates, each with its own measurement gate

Each B-task is: **measure → decide → port or close**. The measurement is specified
precisely enough to run without this conversation.

### B1 — `pattern_analyse`: **closed by measurement, 2026-11-10**

The twin's cost per call, measured (7 reps, median):

    1 row      1.4 us
    10 rows    4.4 us
    100 rows  40.6 us
    500 rows 188.2 us      (native: 1 100 us — the port is 5.9x slower here)
    5000 rows 1917.5 us

A well-written Rust single pass would plausibly reach 0.2–0.4 ms at 5 000 rows, so a
port would win **above roughly 2 000 rows**. Two facts close it anyway:

1. **There is no production caller.** `grep -rn "pattern_observatory" adverge/` returns
   only the module itself; `analyse` is exercised by tests alone. Occurrence count is
   zero, so C2 fails before cost is even relevant.
2. The pipeline's realistic payload is tens of rows (agents × objections), where the
   twin is 4–40 µs — an order below the FFI envelope.

**Reopen when:** a caller appears that feeds this function a ledger of ≥ 2 000 rows and
runs it more than 100 times per run. Then port the *algorithm* first (one pass, one
hash map), re-time against the twin, and gate at 2 000 rows.

### B2 — Research repo: **closed, there is no native surface to audit** (2026-11-10)

    grep -rn "ctypes|CDLL|loader.get(" research/adverge   ->  zero hits

Research never grew an FFI tier: PART 364 concluded that no new language was warranted,
and its two measured wins were algorithmic — the spec linter's dead loop (17.40 s →
1.41 s) and the swarm graph's edge index (32.4 s → 0.08 s). So there is nothing to
re-price here, and the honest record is the negative result rather than a crate added
to make the plan look symmetrical.

**Reopen when:** a `pf_*` binding appears in `research/adverge`, at which point B2's
recipe (time native vs the `_python` twin at a small and a large input) applies.

### B3 — Convergence / ledger index: **measured; the win was a cache, not a kernel** (2026-11-10)

Measured on the real entry points:

    log_event            36-56 us per event      (append, already O(1))
    query_recent        1355 us at 200 events    (full re-parse per call)
    _compute_objection_hashes  22 us per objection (file read + sha, per round)

`query_recent` was the only unit above C2's 50 µs *and* it grew with history — the
compounding shape. A Rust kernel would still perform the same file read and JSON
decode, so it was refused: the win came from parsing once per file state.

    before   200 events 1.4 ms, 5000 events ~7 ms per query, every call
    after    200 events 0.33 ms first / 0.024 ms cached
             5000 events 7.11 ms first / 0.348 ms cached

Landed in job-search (`adverge/ledger_index.py`, rule 11 in ARCHITECTURE.md), with
`tests/test_ledger_index_cache.py` asserting equality against a full scan and zero
`json.loads` calls on the second query.

### B4 — Verification scorer, supervisor-prep (conditional)

**Why measured now:** 5.6 ms per 45 KB draft × 40 tasks serialised is 0.225 s per run;
a persistent 8-process pool did 0.078 s (2.88×). Rust would remove the pickle and the
spawn but cannot beat the task granularity limit.

**Rule:** port only if verification drafts grow past ~200 KB *and* the per-run total
passes 1 s. Until then the process pool is the answer and Rust is not.

**Files:** `supervisor-prep/adverge/phases/verify.py`, `adverge/scoring/*`.

**Gate:** measured per-run verification total > 1 s. Otherwise close with the number.

---

### B5 — Provider discovery parse: **closed, linear and dwarfed by the socket** (2026-11-10)

Measured on both repos with a realistic page (500 models, id + name + context_window +
pricing), timing `json.loads` + `parse_models` + the dedupe set — the whole client side
of one page, excluding network:

    supervisor-prep   793.1 us/page    -> 3.17 ms for a 4-page walk
    job-search        790.7 us/page    -> 3.16 ms for a 4-page walk

Two facts close it:

1. **The cost is linear and already tight.** 1.6 us per model, and roughly 500 us of the
   793 is `json.loads` of a ~100 KB body. `parse_models` uses a set for the dedupe and a
   single pass over the page — there is no quadratic to remove (the per-row set rebuild
   that cost 583x was removed from the *walk* earlier, not from here).
2. **The occurrence count is operator-triggered.** Discovery runs when someone presses
   Fetch — a handful of times a day — against four network round-trips of 100-400 ms
   each. 3.2 ms of compute inside a 1-2 s action is 0.2%, and C2's ">= 100 calls/run"
   clause does not hold either.

A Rust kernel would port a linear loop that the socket already dwarfs, and would add an
FFI envelope to a path with no repeated call. **Reopen when** discovery becomes
scheduled (a crawl that walks hundreds of pages per run) rather than pressed by hand —
at that point the per-page unit is the same and the multiplier is not.

### B6 — Startup: a native launcher (only at frequency)

**Measured:** `import adverge` 0.010 s after the lazy fix; `pf-cli` starts in 0.0006 s.
So a Rust launcher would save ~9 ms per invocation.

**Rule:** adopt only if a command is invoked more than ~1 000 times per operator-day
(9 s/day). Below that, close — this is the clearest FOMO candidate in the plan.

**Gate:** invocation count evidence from logs, not intent.

---

### B7 — Frontend: refused, for the record

WASM would add a build target, a bundle-size cost and a second toolchain for a UI
whose measured cost is a re-render of ≤ 250 rows (Part A Task 4 handles that in 20
lines of JS). **No module, no task, no code.**

---

## 3. Tier C — refused, with the number that refuses it

| Candidate | Refusal |
|---|---|
| Port JSON decode of provider payloads | Network-dominated; the parse is inside the 4–6 ms round-trip |
| Rust HTTP client replacing urllib | `pf-cli` already does this at a 0.6 ms floor; a second client is duplication |
| Threads over GIL-bound work | 8 threads measured **0.62×** — slower than serial |
| Rewriting whole phases in Rust ("port the pipeline") | The pipeline's cost is LLM latency; concurrency, not language, addresses it (Part A Task 1) |
| A Rust crate for study-prep | No SQLite, no hot loop, 24 ms imports — nothing measured to accelerate |
| WASM frontend | See B7 |

---

## 4. Edge cases (extends Part A's register)

| ID | Case | Handling | Phase |
|---|---|---|---|
| E11 | Input exactly at a gate boundary | `<` MIN means equality goes native; asserted both sides | done |
| E12 | Crate builds but ABI version mismatches | `ML_SHA_MISMATCH` / handshake refuses; caller falls back to the twin | done |
| E13 | `native/dist` absent (fresh clone, CI) | Contract half of the tests runs; parity half skips via `needs_build` | done |
| E14 | A port wins on large input, loses on small | Gate, and both sides asserted | done |
| E15 | Algorithm is the problem, not the language | C9: rewrite the algorithm first; a port must beat the *rewritten* twin | B1 |
| E16 | Process pool used instead of a crate | Spawn amortised across ≥ 4 tasks; never one process per task (C8) | B4 |
| E17 | Native path panics | `guard()` converts a panic into `None`; the caller's twin answers | done |

## 5. Risks

| Risk | Mitigation | Rollback |
|---|---|---|
| A gate hides a real regression when inputs shift | Gates are 2× the measured crossover, asserted from both sides | Lower the constant |
| Crate drift from the Python twin | Parity tests run on every suite; both values compared above the gate | Disable the delegation |
| Toolchain floor breaks the build | `rust-toolchain.toml = stable`, `rust-version` in `Cargo.toml` | Pin or revert |
| Tier grows without evidence | C2 + this document's Tier C list; a new crate needs its own gate row here first | — |

## 6. Test matrix additions

| Area | File | Count | Asserts |
|---|---|---|---|
| Gate, both sides | `coding/tests/test_multilang.py` T-ML-10/11 | 2 | declined below, identical above |
| Disabled path stays disabled | `test_multilang.py` T-ML-12 + flag | 1 | twin answers; re-enable fails loudly |
| Cost direction | `test_multilang.py` T-ML-13 (new) | 1 | native ≤ twin × 1.0 **at the gate size**, using a generous bound so it never flakes |
| Research parity | `research/tests/test_part365_native_cost.py` (B2) | per delegation | gate or unconditional win |
| Spawn deadline | `coding/tests/test_cli_harness_lifecycle.py` | 2 | 124 inside the deadline; native == python |

## 7. Acceptance

1. Every Tier A row is in `git log` on `main` of its repo.
2. Every Tier B candidate is either ported with a gate, or closed with a recorded
   measurement and the number that closed it.
3. Tier C rows are unchanged and still have their refusal table entry.
4. All suites at or above baseline: 885 / 753 / 4763 / 2577 / 83.
5. No stylesheet or font change anywhere in this plan.

## 8. Status — every Tier B candidate resolved

| # | Candidate | Outcome | Number that decided it |
|---|---|---|---|
| B1 | `pattern_analyse` kernel | **closed** | no production caller; twin is 1.4-40 us at realistic sizes; reopen at >= 2 000 rows |
| B2 | research repo audit | **closed** | zero `ctypes`/`CDLL`/`loader.get` hits — no native surface exists |
| B3 | ledger index queries | **landed** `0fd7a31` | 7.11 ms -> 0.348 ms cached at 5 000 events; Rust refused (I/O-bound) |
| B4 | verification scorer | **closed** | 0.225 s serial vs 0.078 s with an 8-process pool; reopen past 200 KB drafts |
| B5 | discovery client compute | **closed** | 793 us/page, linear at 1.6 us per model, 3.2 ms inside a 1-2 s socket-bound action |
| B6 | native launcher | **closed** | ~9 ms per invocation; needs > 1 000 invocations/operator-day |
| B7 | WASM frontend | **refused** | no measured win; Part A Task 4 covers the re-render in ~20 lines of JS |

Tier A (already landed) is in §1. Nothing in this document proposes a crate that has
not been measured, and the next proposal has to argue against this table rather than an
open field.

## 9. Sequencing (historical — kept for the record)

    B1  CLOSED — no caller; reopen only when one feeds >= 2 000 rows
    B2  CLOSED — nothing to audit
    B3  LANDED  — parse-once cache, job-search
    B5  CLOSED  — linear, socket-dominated
    B4  CLOSED  — process pool is the right answer until drafts grow
    B6  CLOSED  — invocation frequency not met
