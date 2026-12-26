# Performance Optimisation Plan — PeerForge suite (v2)

> **Historical (reviewed 2026-12-08).** Kept as evidence of the pass; this is
> not a live queue. Current state: `docs/OPEN_GAPS.md` and
> `docs/handoffs/HANDOFF.md`.

> **For Hermes:** implement task-by-task; every task ends with a gate. Nothing here is
> adopted on plausibility — a task that measures and finds nothing is a *successful*
> task and closes the item.

**Goal:** take the measurable speed wins that exist in the five repos, and refuse the
ones that do not exist, without changing a single behaviour an operator can observe.

**Architecture:** two levers only, applied per measurement:

1. **Remove work that repeats** — an O(n²) walk, a rebuilt index, an import graph
   loaded for a call site that never uses it.
2. **Move work that waits** — network round-trips and subprocess handoffs, where the
   unit is large and the occurrence count is high.

Everything else (a language boundary, a thread pool over GIL-bound Python, a
micro-optimisation at 1×) is refused in writing, with the number that refuses it.

**Tech stack:** Python 3.12, FastAPI/React (supervisor-prep, study-prep), FastAPI +
vanilla JS (job-search), Rust `cdylib` tier where it already exists (coding, research).
No new dependency is introduced by this plan.

**Scope:** `supervisor-prep`, `job-search`, `exam-prep/study-prep`,
`peerforge-adverge-coding`, `peerforge-adverge-research`.

---

## 1. The cost model (the whole plan in one line)

    cost = unit × occurrences-per-run × runs-per-day   (+ growth, for anything that
                                                        scales with data or rows)

A 60 ms unit at 60 occurrences is 3.6 s every run. A 19 µs unit at 60 occurrences is
1.1 ms and does not deserve a commit. **Both directions matter** — the model is not a
licence to optimise, it is a way to decide, and it has already refused two items.

### Admission rule

Adopt a change only when all four hold:

| # | Condition | Why |
|---|---|---|
| A1 | The unit cost is **measured**, not estimated | Three times this session a value matched while the call was wrong |
| A2 | The occurrence count is counted from the code, not imagined | `max_rounds=3` × agents × phases is knowable |
| A3 | The parity gate is written **before** the change | A parity test proves value, never cost |
| A4 | Rollback is one revert | Every item ships as its own commit |

### Anti-FOMO / anti-BLOAT rules (from the archived refactor plans, now earned)

- **F1 — Measure the tree before believing the plan.** In the research repo, 18 of 26
  proposals named a module that does not exist. The plan is a hypothesis set.
- **F2 — The loop comes first, the tier second.** Fix the arithmetic before reaching
  for a language boundary; the two measured wins (17.4 s → 1.41 s, 32.4 s → 0.08 s)
  were dead loops and bad data structures, not marshalling.
- **F3 — A port must beat its twin at the caller's size.** The FFI envelope measured
  10–19 µs; `pattern_analyse` lost to Python at 1 row *and* at 500. Every native
  delegation now carries a size gate or a measured reason to be unconditional.
- **F4 — A subprocess has a floor.** `pf-cli` costs 0.6 ms per call. Fine against a
  network round-trip, fatal inside a per-row loop. Never put a process spawn in a loop.

---

## 2. Baseline — measured, this session

| Repo | Measurement | Before | After | Status |
|---|---|---|---|---|
| supervisor-prep | `import adverge` | 0.341 s (822 modules) | 0.010 s | **landed** `33f59b0` |
| supervisor-prep | `import adverge.routing.provider_store` | 0.410 s | 0.020 s | **landed** `33f59b0` |
| supervisor-prep | paginated dedupe step (2 000 + 500 rows) | 0.0570 s | 0.000098 s | **landed** `bddc659` |
| job-search | store dedupe, same shape | 0.0570 s | 0.000098 s | **landed** `d729075` |
| job-search | scenario+order query, 5 000 rows | 0.0020 s (SCAN) | 0.0015 s (SEARCH) | **landed** `4692b1e` |
| job-search | status group-by | 0.0009 s | 0.0003 s | **landed** `4692b1e` |
| coding | `canon.fenced_blocks` @ 90 KB | 1.0 ms Python | 0.2 ms native | **landed** `ab33e7a` (gated ≥32 KB) |
| coding | `canon.fenced_blocks` @ 34 B | 1.7 µs Python | 9.5 µs native | **refused** — gate |
| coding | `graph.signature` @ 90 KB | 0.9 ms Python | 0.3 ms native | **landed** (gated ≥64 KB) |
| coding | `pattern_analyse` @ 500 rows | 0.2 ms Python | 1.1 ms native | **delegation disabled** `ab33e7a` |
| coding | `pf_spawn_run` deadline, `sleep 5` @ 1 s limit | 5.03 s | 1.03 s | **landed** `cf53ddf` |
| coding | `pf-cli` process floor | — | 0.6 ms | measured, transport retained |
| research | spec linter | 17.40 s | 1.41 s | **landed** `465d9ae` |
| research | swarm graph @ 100 nodes | 32.4 s | 0.08 s | **landed** `465d9ae` |
| study-prep | `import peerforge` | 24 ms | 24 ms | **nothing to win** |

Test-suite wall time is *not* in this table: it is developer feedback, not product
cost, and it is dominated by fixture setup and live-provider paths (see N4).

---

## 3. Decisions

| ID | Decision | Why |
|---|---|---|
| D1 | No Rust tier for supervisor-prep, job-search or study-prep | Their cost is I/O wait, imports and a missing index. A crate would leave every number unchanged |
| D2 | Size gates on every native delegation | The envelope costs 10–19 µs; below the crossover the port is a regression |
| D3 | Verification stays sequential | It is GIL-bound CPU: threads cannot parallelise it, and processes cost 30–50 ms per spawn against a 3 ms unit |
| D4 | `MAX_WORKERS = 5` unchanged | A stated production benchmark limit; raising it is a capacity decision for the owner, not a performance fix |
| D5 | job-search WAL/`executemany` **not** adopted | Measured 6 ms per 5 000-row batch across 17 connection sites — not worth the blast radius |
| D6 | Every refusal is written in the repo, not in a chat log | `ARCHITECTURE.md` rule 10, spec §366.10 — the next person reads the number before re-proposing it |

## 4. Non-goals

| ID | Non-goal | Reason |
|---|---|---|
| N1 | Rewriting any surface in Rust | Nothing measured supports it (D1) |
| N2 | New caches in front of the provider store | Hot paths are already reading a small JSON file; a cache adds an invalidation bug for no measured gain |
| N3 | Raising concurrency limits | Capacity/rate-limit policy, not performance (D4) |
| N4 | Speeding up the test suites | 229 s and 228 s are fixture and live-network cost; a faster suite is a testing project, needs its own decision |
| N5 | Font, spacing or stylesheet changes | Out of scope for this plan; the last font pass is the reference and must not drift |
| N6 | Schema changes to `opportunities` | Indexes were additive; a column change would touch migration logic for no measured win |

## 5. Edge-case register

| ID | Case | Handling | Phase |
|---|---|---|---|
| E01 | Native artefact absent / refused (`ML_SHA_MISMATCH`) | Wrapper returns `None`, caller's Python twin runs | done |
| E02 | Input below the size gate | Wrapper declines **before** touching the library, so no FFI cost is paid | done |
| E03 | Input exactly at the gate boundary | Gate is `<` MIN, so equality goes native; both sides asserted in T-ML-10/11 | done |
| E04 | Provider object rebuilt per call (if true) | Cache per run, keyed by provider id; fall back to constructing if the cache is cold | **P1** |
| E05 | Concurrent pipeline agents sharing a provider client | Session must be thread-safe (`requests.Session` is not); either one session per worker or a lock — decided by the measurement in Task 1 | **P1** |
| E06 | CLI invoked in a loop by the TUI | Import cost is per process; already reduced 34×. No further work | done |
| E07 | Log rotated under a held offset | `pf_stream_tail` returns `restarted` and the caller takes `next_offset` | done |
| E08 | Deadline fires while the child holds the pipe | Reads are non-blocking, so the deadline is re-checked every poll | done |
| E09 | Frontend list longer than the render cap | `RENDER_CAP = 250` plus a filter; count renders before changing it | **P2** |
| E10 | Row count crosses the index/pragma threshold | Threshold defined in Task 6; below it, the pragma is not added | **P2** |

---

## 6. Tasks

### Task 1 — Per-call overhead in the LLM path: **closed with a count, not a timing** (2026-11-10)

The question was whether ~60 calls per run each rebuild a provider and its
`requests.Session` (which would mean a TLS handshake per call). Counted instead of
guessed:

    ProviderRegistry()      constructed at mode entry — 6 sites, one per mode, none in a loop
    providers registered    11
    sessions built          2 at construction (the providers that need one)
    get_provider() x60      sessions built: 0
    identity                get_provider("deepseek") is get_provider("deepseek")  -> True

So clients are cached for the life of the registry and a lookup is a lookup. The per-call
unit is the HTTP round-trip itself, which Rust cannot shorten.

Two things the count cannot prove, recorded rather than assumed:
- the registry is built once per **mode invocation**; if a future mode constructs it per
  *round*, that is 3 constructions per run instead of 1 — still bounded, still fine;
- a provider whose session is lazily created on first use would not appear in the count
  above; `tests/test_llm_call_overhead.py` asserts the identity and the zero-build
  property, which covers that too.

Guard: `supervisor-prep/tests/test_llm_call_overhead.py` (T-OC-01..03).

### Task 2 — Time one call end to end, split by phase (P1)

**Objective:** know whether the 2 s assumed per call is network or client overhead.

**Files:** Create `supervisor-prep/scripts/bench_llm_call.py`; no production file changes.

**Steps:** point it at a loopback stub that sleeps 0; record connect, first-byte,
total, and JSON parse separately over 20 calls. Commit the numbers into
`docs/bench/llm_call_<date>.md`.

**Gate:** the report exists and names the largest phase. If client overhead is under
5 ms of a 2 s call (0.25%), close the item — the LLM path is network-bound and no
further work belongs here.

---

### Task 3 — Apply the same audit to the research repo (P1)

**Objective:** the coding repo's native tier was re-priced; research's was not.

**Files:** Create `peerforge-adverge-research/tests/test_part365_native_cost.py`
(mirrors `tests/test_multilang.py`'s gate assertions).

**Steps:** for every delegation in research (`rust_auditor`, `swarm_graph`, any
`pf_*` binding) time native against twin at a small and a large input. Any delegation
that loses at the caller's size gets a gate or is disabled, exactly as `ab33e7a` did.

**Gate:** every delegation has either a gate, or a recorded measurement showing it
wins unconditionally; suite stays at 753+ passed.

---

### Task 4 — Frontend render count, job-search (P2)

**Objective:** the filter box re-renders the model list on every keystroke; with a
400-id provider that is a per-keystroke cost multiplied by typing.

**Files:** Modify `job-search/gui/assets/providers.js`; test in
`job-search/tests/test_provider_frontend_contract.py`.

**Step 1:** instrument `renderCredModels` with a counter exported for tests; assert
`filter (20 chars) → renders ≤ 20 + debounce collapses to 1`. Expect FAIL today.

**Step 2:** debounce the filter by 120 ms and batch the DOM write in one
`DocumentFragment`.

**Gate:** render count ≤ keystrokes/3, the visible filtered set is identical before
and after, and no stylesheet rule changes.

---

### Task 5 — Prove the disabled delegation cannot silently return (P2)

**Objective:** `pattern_analyse` is disabled by `if False and ...`, which a well-meaning
cleanup could "fix".

**Files:** Modify `peerforge-adverge-coding/tests/test_multilang.py`.

**Step 1:** assert `analyzer._analyse_native_used is False` (add the flag in
`analyzer.py` next to the comment) and that `analyse()` returns the twin's result.

**Gate:** a future re-enable fails the test with the measurement in the assertion
message.

---

### Task 6 — Row-count threshold for the job-search pragmas (P2)

**Objective:** convert a refused optimisation into a decision with a trigger, so the
next person does not re-derive it.

**Files:** Modify `job-search/ARCHITECTURE.md` (extend rule 10) and create
`job-search/scripts/bench_store.py`.

**Steps:** record the measured crossover — the index changed nothing at 5 000 rows;
at 50 000 the scan plan costs ~46 ms per page. State the trigger: *adopt WAL +
`executemany` when a real database exceeds 250 000 opportunity rows, measured, not
before.*

**Gate:** the threshold is written; no code changes.

---

### Task 7 — Close the cost ledger (P1, last)

**Objective:** one table that answers "what did optimisation buy" with numbers.

**Files:** Create `docs/plans/2026-11-10-cost-ledger.md` (this repo-agnostic location).

**Content:** every row from §2, plus `unit × occurrences = per-run total`, plus the
refusals. Update it whenever a task lands.

**Gate:** every landed commit in the five repos appears in the ledger or is explicitly
out of scope.

---

## 7. Test matrix

| Area | File | Count | Asserts |
|---|---|---|---|
| Native gates, both sides | `coding/tests/test_multilang.py` T-ML-10/11 | 2 | declined below, byte-identical above |
| Pattern twin is the shipped path | `test_multilang.py` T-ML-12 | 1 | same result as twin |
| Spawn deadline | `coding/tests/test_cli_harness_lifecycle.py` T-SP-02/06 | 2 | 124 inside the deadline; native == python |
| Event frames | `test_multilang.py` T-ML-17 | 1 | byte-identical frames, resume, half-line |
| Import budget | `supervisor-prep/tests/test_import_budget.py` **exists** (T-IP-01/02) | 2 | `import adverge` < 100 ms; `run_pipeline` still reachable |
| Provider construction | `test_llm_call_overhead.py` (Task 1) | 1 | ≤ agents per run |
| Store indexes | `job-search/tests/` store tests | existing | read-back equality unchanged |

## 8. Acceptance criteria

1. Every item in §2 marked *landed* is in `git log` on `main` of its repo.
2. Every item marked *refused* has a written reason in that repo's docs.
3. No task changes an observable output: all suites at or above their prior counts
   (4763 / 2577 / 83 / 885 / 753).
4. No stylesheet changes; the font scale is untouched.
5. The cost ledger in Task 7 accounts for every number quoted in §2.

## 9. Risks and rollback

| Risk | Mitigation | Rollback |
|---|---|---|
| A gate mis-set hides a real win | Gate values are measured crossovers × 2, and each is asserted from both sides | Lower the constant; no logic change |
| Caching a provider breaks thread safety | E05: decide from the measurement; one client per worker or a lock | `git revert` the caching commit |
| Debounce changes perceived behaviour | Render-count test asserts the *visible set* is identical | `git revert` |
| A refused item gets re-proposed | D6 + Task 5 + Task 6 put the number in the repo | — |

## 10. Implementation discoveries (this session, kept because they repeat)

| Symptom | Root cause | Lesson |
|---|---|---|
| A 1 000 ms deadline returned after 5 026 ms | `drain` read a **blocking** pipe, so the loop never re-checked the deadline | A supervisor must be measured with a deadline it has to enforce |
| Native port was 5× slower at every size | Parity test compared values, never cost | Value parity and cost parity are two different tests |
| `pf-cli get` requested `/status/t-1` | The base carried the `/api/v3` mount; the binary derived its own | A stub answers any path — assert the path, not the payload |
| Save "worked" but the list was not stored | Write reply omitted the provider list the picker read | Assert the reply's shape, not its status |
| `import adverge` took 0.341 s | Package `__init__` imported the orchestrator | A package exports names; it does not build the world |
| Dedupe cost 583× too much | The id set was rebuilt per row | An O(n²) hidden in a set comprehension looks like a set lookup |
