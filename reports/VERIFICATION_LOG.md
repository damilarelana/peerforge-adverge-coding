# Verification log — PeerForge Adverge v9.10 build

Run from the repository root on 2026-11-02. Every block below is a command and
its actual output. Exit codes are uniform: 0 pass, 1 fail, 2 cannot determine.

## 1. Specification structure

```
$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
exit=0

$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
[PASS] P1_unique_headings
[PASS] P2_refs_resolve
[WARN] P3_registration_fresh
[PASS] P4_toc
      parts=265 next_free=358 dangling_refs=26 declared=26
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
[PASS] I1_unique_definitions  rows=389 duplicates=0
[INFO] I4_cursor  max=5206 next_free=INV-5207
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
[PASS] (a) empty stack at EOF  — 2442 blocks, 0 unterminated
[PASS] (b) no `# PART` heading occurs inside a fence
[PASS] (c) 2041 info-string openers all matched by a closer
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_defaults.py design/specs/peerforge-adverge-v9.10-spec.md
off-switches in spec=101 registered=101
[PASS] D1 every off-switch registered  missing=0
[PASS] D2 no stale rows  stale=0
[PASS] D3 every row has a reason  blank=0
exit=0
```

## 2. UI contract

```
$ python3 scripts/verify_ui_contract.py
PASS  check=hint_inventory_closed
exit=0

$ node scripts/ui_contract_test.mjs
64/64 UI contract assertions passed
exit=0

$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
exit=0

$ python3 scripts/ui_conformance.py
38/38 tested -> reports/UI_CONFORMANCE.md
```

## 2a. UI wiring audit (buttons and routes)

A static contract proves a control exists; it does not prove the control does
anything, and it does not prove the request behind it has a route. This audit
mounts all eight surfaces across their 30 sub-views with a stub API, clicks
every button, follows every internal link, and matches every recorded request
against the live FastAPI route table.

```
$ node scripts/ui_click_audit.mjs
mount  overview  subs=3  controls=4  dead=0
mount  work      subs=9  controls=9  dead=0
mount  sources   subs=3  controls=18 dead=0
mount  review    subs=3  controls=9  dead=0
mount  runs      subs=4  controls=10 dead=0
mount  quality   subs=5  controls=0  dead=0
mount  cost      subs=4  controls=6  dead=0
mount  settings  subs=6  controls=134 dead=0

surfaces=8 dead=0 badLinks=0 requests=40
exit=0

$ python3 scripts/audit_ui_wiring.py
routes      : 56
requests    : 50 checked
dead        : 0
bad links   : 0
unbacked    : 0
RESULT: PASS
exit=0
```

### What this found, and what was fixed

The first run reported **18 request paths with no backend route** — the same
class of defect as a page that renders `{"status": 404}` instead of a surface.
The shell called these and the server did not serve them:

| Path (UI) | Was | Now |
|---|---|---|
| `/settings/harness-status` | 404 | per-agent status map |
| `/settings/providers`, `/settings/mappings` | 404 | provider rows + harness routes |
| `PATCH /settings/mappings` | 404 | validated write with a receipt |
| `/preflight` | 404 | check rows with `pass`/`fail`/`unknown` |
| `/config`, `/config/effective` | 404 | effective config, secrets redacted |
| `/quality/invariants`, `/checks`, `/trend` | 404 | invariants run live; trend from verification files |
| `/quality/blind-spots`, `/ablation`, `/calibration` | 404 | `observed: false` with a note, never fake rows |
| `/sources/discovered`, `/{id}/patterns`, `/{id}/patterns/{pid}/promote` | 404 | store-backed rows, extraction from the stored body |
| `/sources/text`, `/sources/links`, `/sources/files` | 404 | store writes; links refuse private addresses |
| `/review/{id}/decision` | 404 | decision ledger entry with a receipt |

The wiring audit is now a gate: a future control that calls an undeclared path
fails the build instead of rendering a 404 to the operator.

## 3. Application tests

```
$ python3 -m pytest tests -q
407 passed, 4 warnings in 66.38s
exit=0
```

Covered: ExecuGraph state rules, ledger hash chain and tamper detection,
convergence and the 40/25/20/15 tiebreaker, config fail-closed behaviour, deep
merge, canonicalisation, isolation containment, governor admission, all nine
modes end-to-end with real tooling, CLI/doctor, service auth and routes,
observation contracts, invariant engine, membership store, proof-adapter
fail-closed behaviour, IAM/authorization/router/evidence-chain/host
containment, the two-layer decision gate, calibration, honesty guards,
ReRoute policies and replay, context packing, delta drafts, reference and
test graders, cost-aware routing with circuit breakers, percentiles/SLO,
bounded pools and queries, loop-lag monitoring, jitter budgets, static
buffers, exact decision cache, tiered memory, lazy loading, buffered JSONL,
hierarchical compaction, associative triggers, the SQLite trace store, lens
assignment and balance, critique diversity/severity calibration, progressive
L1–L3 filtering, STE compliance, attribution decomposition, the escalation
ladder, the RSI guard, sentinel detectors/registry/monitor/kill switch and
trajectory, config receipts, SSE framing, the FOUNDATIONS scope gate,
BM25 reranking and sufficiency gates, the curated source store, SSRF-guarded
fetch, extraction/chunking/digest assembly, goal evaluation, benchmark
cases/sweeps, the adaptive pool, constraint preservation, context
compression, agent health/fallback, the file broker, bounded read/write tools,
schema-driven tool repair, idempotent output hooks, and counterexample
generation/routing/validation, Python idiom validation, the validator
registry and adapters, skill tiers 1–3 and the cabinet, and the focus sentinel
(window, anchor, escalation, redirect, feedback), the AgentsView read client
and batch writer, diagram verification, the bounded repository query API and
facade, the seeded ablation auditor, fail-closed paired comparison, and the
pushback classifier, the import graph/cycle/blast-radius overlays, the overlay
engine (no routes), metric layers, the experiment tree, the project registry,
the archify bridge, the 11-tool pure-query MCP registry/server, trace
projection (spans, maze, tree, verdict), atomic commits with a verifiable
manifest, the supply-chain gates (pinned requirements, artifact hashes,
secret scan), the bounded TTL cache, registry validation/overrides, and the
Pareto frontier over route points, the oscillation detector (wired into
stage telemetry), stderr filtering, failure-mode actions, the seeded property
canary, the readability gate, the advisory maintainability index, the
compaction guard, the anti-slop debt ledger, bounded parallel map, chunked
streams, the semantic and prefetch caches, analytical estimates, attribution,
scaffolding, the blind-spot registry, observation collection, self-consistency
the single-instance lock, cost aggregation, approvals, the quiet-window
scheduler, clean sessions, stateless context preparation, red-before-green
proofs, regeneration detection, holdout defence, promotion margins,
value-of-information routing, episodic memory, the GEA index, the release
gate, JSONL-to-SQLite import, the source API facade, wiki pages, retrieval
benchmarks, consolidation, directory import, GEA patterns, strategy
proposals, multi-state memory, claim audits, confidence cards, cost
guards, bandwidth measurement, context budgeting, test-quality checks,
critique validation, cross-validation, task calibration, skill and model
selection, agent health, workspace isolation, seeded verification, bounded
reads, command and snippet harnesses, resource profiling, math auditing and
rendering, language guidelines, formal feedback, subagent leases, and
session lifecycle, tiered memory, modularity graphs, bounded tuning,
endurance trends, seeded rollouts, local decision rules, peak-hour
backoff, profile derivation, conformity detection, explanations,
workflow contracts, invariant evaluation, test skeletons, reasoning
meta-judgement, long-horizon budgets, discoverability, strategy selection,
clean-room verification, decision benchmarks, formal-proof gating, chart
models and safe SVG, diagram layering, Mermaid emission, particle filters,
calibration metrics, arena play, speculative-generality audits, repetition
detection, stage sentinels, blind review payloads, discovery-source
validation, fork/flush conflict detection, particle verification,
pre-registered critiques, the repetition harness, trace mazes, the full-AC
strategy descriptor, diagram planning, the 13 review/exploration phases,
promotion gates, parallel verification, visual contrast checks, and
research waves, phase timers, the arena allocator, micro-benchmarks, the
profiler wrapper, cache-policy comparison, budgeted memory selection,
versioned state cache, shard splitting, transfer budgets, memory budget
allocation, prefetch planning, roofline classification, message protocol
validation, goal alignment, repository hygiene, integrity-safe flushes,
artifact manifests, change decision records, evaluation discipline,
hill-climbing acceptance, vendor-name scanning, oracle checks, routing
overrides, override merge receipts, history rows, state history,
support-adjusted ranking, the discovery cache, expected-value routing,
entanglement detection, off-diagonal probing, routing weight tuning,
checkpoints, rollback plans, the run state machine, stage contracts,
missions, proposals, reroute selection, strategy fallback, the stage
supervisor, the agent pool guard, cross-task evidence, the feedback loop,
GEA fallback, mode integration, multilingual fallback, preflight, and
stage aggregation.

## 4. Build gates

```
$ python3 -c "import adverge.orchestrator; import adverge.modes.full_ac; import adverge.knowledge.group_experience"
exit=0

$ python3 -m adverge.cli doctor --all
modes: PASS      (mode modules match MODES (9))
config: PASS     (all 9 modes configured)
tools: PASS      (pytest, coverage, mypy, ruff, radon)
invariants: PASS (INV-MODES, INV-CONFIG, INV-PURGE, INV-LEDGER)
imports: PASS    (adverge.orchestrator, full_ac, group_experience, phases.verify, gui.backend.main)
exit=0

$ python3 scripts/build_inventory.py --check
created=0 present=718 skipped=8
exit=0
```

Every declared `adverge/**` path exists. 0 fail-closed interface stubs (all declared paths implemented)
(`reports/BUILD_INVENTORY.csv`), down from 533 after the security, decisions,
reroute, routing, context, storage, verification-grader, fidelity, performance,
memory, quality, policy, sentinel, observability, knowledge-source, benchmark,
agent-tooling, validator, skill-evaluation, agentsview, repository-API and
audit, overlay, visualization, project, MCP, trace and persistence modules were
implemented. Eight are skipped because the spec supersedes
them (four legacy modes, three file-vs-package collisions) or because the file
form wins (`adverge/cli/`).

## 5. Live service smoke test

```
$ ADVERGE_API_KEY=testkey python3 -m uvicorn gui.backend.main:app --port 8765
$ curl -s http://127.0.0.1:8765/api/v3/health
{"status":"healthy","version":"9.10","uptime":9.074,"queue_depth":0}
$ curl -s -o /dev/null -w "%{http_code}" -X POST http://127.0.0.1:8765/api/v3/run \
    -H 'Content-Type: application/json' -d '{"task_description":"x"}'
401
$ curl -s http://127.0.0.1:8765/ | grep bootOptions
window.PF.bootOptions = {apiKey: "testkey"};
$ POST /api/v3/run (Authorization: Bearer testkey, mode no_ac, task "add(a,b)")
task e3cd7b2f-… -> status completed; final/stage_output.md written
```

A task the offline harness cannot synthesize ends `failed`, not `completed`.
That path was observed during the build (an unsupported task) and is the
intended fail-closed behaviour.

## 6. FOUNDATIONS traceability

```
$ python3 scripts/continuity/check_foundations_sync.py
features   : 14
components : 2
invariants : 28
stubs      : 16
Parts      : 14 claimed of 14 in scope (265 defined in spec)
FOUNDATIONS and spec are in sync.
exit=0
```

The traceability layer was initialised with a **narrow, declared** scope: Parts
252, 333, 341, 347–355, 356, 357 — the Parts whose invariants are defined in
the spec and whose surface exists in this build. Engine Parts 5–45 are
implemented but define no `INV-<number>` rows, so they are not claimed.
`FOUNDATIONS/STATUS.md` records the boundary and what initialising a wider
scope would require.

## 7. Snapshot vs commands

Part 357 §357.4 is a snapshot, not an authority. Differences are resolved in
favour of the command.

| Measure | §357.4 | This run |
|---|---|---|
| Distinct `# PART` headings | 265 | 265 |
| Invariant definition rows | 389 | 389 |
| `validate_spec` checks | 18/18 | 18/18 |
| Static UI checks | 28/28 | 28/28 |
| Runtime UI assertions | 64/64 | 64/64 |
| DOM smoke assertions | 23/23 | 23/23 |
| Observation tests | 4/4 | 4/4 |
| UI conformance | 38/38 | 38/38 |
| Frontend inventory | 33 files | 33 files |

## 8. Part 357 command sweep (all twelve, exit 0)

Run from the repository root after the final inventory reached zero stubs.

```
$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
exit=0

$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
      parts=265 next_free=358 dangling_refs=26 declared=26
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_defaults.py design/specs/peerforge-adverge-v9.10-spec.md
[INFO] reason classes: derived-from-part-status=60, recorded-decision=11, stated=30
exit=0

$ python3 scripts/verify_ui_contract.py
PASS  check=hint_inventory_closed
exit=0

$ node scripts/ui_contract_test.mjs
64/64 UI contract assertions passed
exit=0

$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
exit=0

$ python3 tests/test_obs_contracts.py
4/4 observation contract tests passed
exit=0

$ python3 scripts/ui_conformance.py
38/38 tested -> reports/UI_CONFORMANCE.md
exit=0

$ python3 scripts/continuity/_recompute_hash.py
spec digest      : ea2372030a5da071ab1cb4e935588d78a341c52d4e2835e13d0889d8a93d76e1
exit=0

$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
exit=0
```

`check_foundations_sync` exits 0 here because its prerequisite exists:
`FOUNDATIONS/STATUS.md` and the traceability layer are initialised. Part
357.2 documents exit 2 for an uninitialised layer; that case does not apply.

Supporting gates at the same revision:

```
$ python3 -m pytest tests -q
543 passed, 4 warnings

$ python3 scripts/audit_ui_wiring.py
dead: 0   bad links: 0   unbacked: 0   RESULT: PASS

$ python3 -m adverge.cli doctor --all
5/5 PASS

$ python3 scripts/build_inventory.py --check
created=0 present=718 skipped=8
```

The inventory is empty of stubs: `reports/BUILD_INVENTORY.csv` has its header
and no rows, so every declared path has a real implementation.

### Snapshot against Part 357.4

| Measure | Part 357.4 | This build | Command |
|---|---|---|---|
| Distinct `# PART` headings | 265 | 265 | `check_parts.py` |
| `validate_spec` checks | 18 / 18 | 18 / 18 | `validate_spec.py` |
| Static UI checks | 28 / 28 | 28 / 28 | `verify_ui_contract.py` |
| Runtime UI assertions | 64 / 64 | 64 / 64 | `ui_contract_test.mjs` |
| DOM smoke assertions | 23 / 23 | 23 / 23 | `ui_smoke_test.mjs` |
| Observation contract tests | 4 / 4 | 4 / 4 | `tests/test_obs_contracts.py` |
| UI conformance | 38 / 38 | 38 / 38 | `ui_conformance.py` |
| Frontend inventory | 33 files | 33 files | `verify_ui_contract.py` |

## 9. Packaging (2026-11-03)

The `.deb` is built in a temporary staging directory; only the artifact is
written, and `dist/` is gitignored.

```
$ scripts/build_deb.sh
5f07d05ab688bb52f1e052b944536233252d51b7c98085df8d779e858b38d9aa
<repo>/dist/peerforge-adverge-coding_9.10.0_all.deb
exit=0

$ ls -lh dist/peerforge-adverge-coding_9.10.0_all.deb
2.0M  dist/peerforge-adverge-coding_9.10.0_all.deb

$ dpkg-deb -I dist/peerforge-adverge-coding_9.10.0_all.deb
 Package: peerforge-adverge-coding
 Version: 9.10.0
 Architecture: all
 Depends: python3 (>= 3.10), systemd
 Recommends: python3-fastapi, python3-uvicorn
 ...

$ dpkg-deb -x dist/peerforge-adverge-coding_9.10.0_all.deb /tmp/debcheck/root
$ cd /tmp/debcheck/root/opt/peerforge-adverge-coding && python3 -m adverge.cli doctor --all
  adverge.knowledge.group_experience: import ok
  adverge.phases.verify: import ok
  gui.backend.main: import ok
exit=0
```

The packaged unit is installed directly (its source-unit comments are stripped
at build time):

```
$ sed -n '1,3p' /tmp/debcheck/root/lib/systemd/system/peerforge-adverge-coding.service
[Unit]
Description=PeerForge Adverge v9.10 - Coding engine (peerforge-adverge-coding)
Documentation=file:///opt/peerforge-adverge-coding/README.md
```

The installers are dry-run verified; a real host install was **not** run in this
session (it would add a system user and a unit to this machine):

```
$ ./install.sh --dry-run
== copying the checkout to /tmp/peerforge-install.XXXXXX/src (as alice, before any escalation)
== building the .deb inside /tmp/peerforge-install.XXXXXX
== dry run: would install /tmp/peerforge-install.XXXXXX/dist/peerforge-adverge-coding_9.10.0_all.deb
exit=0

$ ./uninstall.sh --dry-run
== peerforge-adverge-coding
   package installed: 0
Package is not installed by dpkg; nothing removed.
exit=0
```

## 10. Specification addendum (2026-11-03): Part 358

The behaviours added to the build today that earlier Parts did not state are now
normative in the specification, not only in the code:

| Part 358 section | Records |
|---|---|
| §358.1 | the `.deb` is staged outside the checkout; its payload and artifact name |
| §358.2 | `install.sh` copies to `/tmp` before escalating, with `--use-dist`/`--port`/`--dry-run` |
| §358.3 | namespaced unit, refusal of ambiguous names and bound ports, and the configured-port claimant rule |
| §358.4 | `uninstall.sh` keeps config unless purged, and refuses a manual tree without `--force-manual` |
| §358.5 | a browser path returns the shell; API paths and assets keep 404 |

The addendum adds no invariant and no check id, so the invariant cursor is
unchanged at `INV-5207`.

```
$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
exit=0

$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
      parts=266 next_free=359 dangling_refs=26 declared=26
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
RESULT: PASS
exit=0

$ python3 scripts/continuity/check_defaults.py design/specs/peerforge-adverge-v9.10-spec.md
[INFO] reason classes: derived-from-part-status=60, recorded-decision=11, stated=30
exit=0

$ python3 scripts/continuity/_recompute_hash.py
FOUNDATIONS hash : d5f97e8be2c5f6888d17b6286cb2603b20cb9ca898958709a12289c5477dad55
spec digest      : d608cd30d2fb730520c2e4ab4d9efd46ef1223296d066d0498920a1c05a78919
exit=0

$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
exit=0
```

Part 357.4 records 265 Part headings; the command now prints 266 because Part
358 was appended. Per §357.3 rule 4 the command wins; the snapshot is historical,
not a claim about the current file.

## 11. Coverage audit (the honest limit of "all edge cases")

`coverage run --source=adverge -m pytest tests -q` then `coverage report`:

```
TOTAL                                                  17466   2037    88%
280 files skipped due to complete coverage.
```

- **88% of `adverge/` statements execute under the suite.** 2037 statements do
  not; no module is at 0%, but several are well below 88%.
- Weakest measured modules: `verification/dynamic_grader.py` 48%,
  `verification/test_grader.py` 65%, `validators/base.py` 82%,
  `trace/builder.py` 92%, `telemetry/sse.py` 84%.
- Coverage does not measure semantic conformance, UI state transitions, or the
  specification's normative prose. A green suite is evidence that the declared
  paths run, not that every branch and failure mode is exercised.

A test-hermeticity defect surfaced during this audit and is fixed: the directory
import test used the persistent source store, so a repeated content hash from an
earlier run made it fail. It now passes an isolated `SourceStore` in `tmp_path`.

## 12. Coverage after the edge tests (2026-11-04)

```
$ python3 -m coverage run --source=adverge -m pytest tests -q
557 passed, 4 warnings
$ python3 -m coverage report | grep -E "TOTAL|dynamic_grader|test_grader|validators/base|telemetry/sse|trace/builder|verification/reference"
adverge/telemetry/sse.py                                  43      0   100%
adverge/trace/builder.py                                  52      0   100%
adverge/validators/base.py                                38      0   100%
adverge/verification/dynamic_grader.py                    29      0   100%
adverge/verification/reference.py                         35      0   100%
adverge/verification/test_grader.py                        31      0   100%
TOTAL                                                  17466   1986    89%
```

The six modules named in §11 are fully exercised. Overall coverage rose from
88% to 89%; 1986 statements still do not run under the suite. This is
progress against a measured gap, not a claim that all edge cases are covered.

## 13. Package, security, dependency, and latency checks (2026-11-04)

```
$ scripts/verify_deb.sh
ok   opt/peerforge-adverge-coding/adverge/orchestrator/__init__.py
ok   opt/peerforge-adverge-coding/gui/backend/main.py
ok   opt/peerforge-adverge-coding/index.html
ok   usr/bin/peerforge-adverge-coding
ok   lib/systemd/system/peerforge-adverge-coding.service
ok   etc/peerforge-adverge-coding.env.example
ok   unit description
ok   postinst syntax
ok   prerm syntax
ok   postrm syntax
ok   packaged tree: adverge.cli doctor --all
package: dist/peerforge-adverge-coding_9.10.0_all.deb
RESULT: PASS
```

Secrets scan over tracked files (excluding the spec and reports):

```
$ git grep -nE "sk-[A-Za-z0-9]{12,}|AKIA[0-9A-Z]{12,}|BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{20,}"
tests/test_supply_chain.py:38: '-----BEGIN PRIVATE KEY-----
'
```

The single match is a **test fixture** for the supply-chain scanner, not a
credential.

Dependency state:

```
$ ls requirements*.txt pyproject.toml poetry.lock uv.lock
no dependency manifest
$ python3 -m pip check
No broken requirements found.
```

**Gap:** there is no lockfile or requirements file, so an install is not
reproducible from this repository alone; the `.deb` declares
`Recommends: python3-fastapi, python3-uvicorn` and `postinst` reports them when
missing.

Latency against the declared 250 ms SLO, local server, 30 requests, `GET
/api/v3/config` (a config read, not a run):

```
{"requests": 30, "p50_ms": 1.7, "p95_ms": 1.77, "max_ms": 22.72,
 "target_ms": 250, "within_target": true}
```

This measures one read endpoint; it is not an end-to-end run latency budget.

## 14. Accessibility and the Quality-surface correction (2026-11-04)

`tests/test_ui_a11y.py` adds four static assertions over the shipped shell:

- every registered surface declares an `ariaLabel` (the nav button uses it);
- the nav is labelled `Surfaces`, the skip link targets `#pf-surface-host`,
  and the help button declares `aria-haspopup`/`aria-controls`;
- the focus reset is paired with a `:focus-visible` 2px ring, the surface host
  has a `:focus-within` box-shadow, and programmatic `data-autofocus` focus is
  the only other place the outline is removed;
- the shell has a live region and the Quality trend bar has an `aria-label`.

These are static checks. They do not replace a screen-reader or keyboard-only
pass; they fail if the affordances are deleted.

**Correction to an earlier claim.** The click audit reports `quality subs=5
controls=0`. That is by design, not a defect: Part 341's surface table gives
Quality the action "Inspect failure", its sub-views are navigated by the shell,
and the surface itself is read-only presentation (tables plus a trend chart with
a table fallback). There is no missing Control on Quality to wire.

```
$ python3 -m pytest tests/test_ui_a11y.py -q
4 passed
$ python3 -m pytest tests -q
562 passed, 4 warnings
```

## 15. Dependency manifest (2026-11-04)

The repository previously had no dependency file, so an install could not be
reproduced from it. Two pin files now record exactly what this build was
verified against:

```
$ cat requirements.txt
fastapi==0.136.1
uvicorn==0.46.0
pydantic==2.13.3

$ cat requirements-dev.txt
-r requirements.txt
pytest==9.0.3
coverage==7.16.2
mypy==2.4.0
ruff==0.15.12
radon==6.0.1

$ python3 -m pip check
No broken requirements found.
```

The `.deb` still declares `Recommends: python3-fastapi, python3-uvicorn` and
`postinst` reports a missing dependency rather than failing the install; a venv
created from `requirements.txt` is the reproducible path.

**Still not verified in this session:** a real `dpkg -i` on a disposable host.
No container or VM tooling (docker, podman, systemd-nspawn) is installed here,
and running `postinst` on this machine would create a system user and a unit.
The package is verified by extraction (`scripts/verify_deb.sh`) and both
installers by dry run; the manual steps remain in README.

## 16. Structure checks for the matrix gaps (2026-11-04)

`tests/test_ui_structure.py` converts four matrix rows from unproven to guarded,
without changing a feature:

- **Work → Files (§350.6):** the tab list, the six columns, the caption, the
  footer sentence, and the rule that a 0-character read renders an em dash.
- **Operator material (Part 347):** the ingest component says pasted text is
  data, never instructions.
- **Header control duplication (Part 347):** no literal sub-view equals a
  surface's `primaryAction`. Work derives its subs from `MODE_IDS`, so that
  surface is explicitly outside this static check.
- **Published contrast (Part 341 §341.5.4):** every published pair is recomputed
  with the WCAG formula; each is ≥ 4.5:1 and within 0.02 of the stated ratio.

Matrix after this change: **14 covered, 6 partial, 3 not covered** (was 10/7/6).
The three remaining unguarded clauses are row 9 (four ordered region parts),
row 10 (empty-state consequence wording), and row 13 (capability-table upkeep);
the first two are copy/structure properties, the third is documentation.

```
$ python3 -m pytest tests/test_ui_structure.py -q
4 passed
$ python3 -m pytest tests -q
566 passed, 4 warnings
```

## 17. Specification self-containment and the rebuilt package (2026-11-04)

Part 358 was extended so a future builder can reconstruct today's work from the
specification alone:

| New section | Records |
|---|---|
| §358.6 | the two routing-write routes (`PUT` per row and batch, `PATCH` is 405), the `PATCH /api/v3/config` allowlist and overlay semantics, and the `source_ids` run contract |
| §358.7 | every file this Part adds: packaging, install/uninstall, deb scripts, dependency pins, click/wiring audits, structure/a11y/edge tests, the clause matrix |
| §358.8 | the three commands added to §357.2 and what each asserts; coverage is recorded, not thresholded |

§357.2's command table gained three rows, so the sweep is now **16 commands**,
all exit 0:

```
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=40
exit=0

$ python3 scripts/audit_ui_wiring.py
unbacked    : 0
RESULT: PASS
exit=0

$ ./scripts/verify_deb.sh
package: dist/peerforge-adverge-coding_9.10.0_all.deb
RESULT: PASS
exit=0

$ ./scripts/test_install_rootless.sh
RESULT: PASS
exit=0
```

Spec validation after the edit (hash recomputed):

```
$ python3 scripts/continuity/_recompute_hash.py
FOUNDATIONS hash : 3f8e8c7bc4bf7b8da7021819cb0190bb4a8bf365fc5ac58c73d9f8c808547942
spec digest      : 47f4c005c2ad08603c8a860c715a4ed393ec1e552083ca9822bbf68f6e6ae8db
exit=0

$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).

$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
RESULT: PASS
$ python3 scripts/continuity/check_inv.py ...      RESULT: PASS
$ python3 scripts/continuity/check_fences.py ...   RESULT: PASS
$ python3 scripts/continuity/check_defaults.py ... exit=0
$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

The `.deb` was rebuilt after the specification edit and the packaged copy
contains §358.6–§358.8 (grep inside the extracted tree: 3/3 sections found).

```
$ ./scripts/build_deb.sh
222c330f9944a8b9a0c8be365e6abda24d6ef5ce19bdb3075515b254ea95b280
dist/peerforge-adverge-coding_9.10.0_all.deb
$ ./scripts/verify_deb.sh
RESULT: PASS
```

## 18. Real dpkg install/purge and the last unguarded clauses (2026-11-04)

### A real package cycle, without root

The maintainer scripts now honour `DPKG_ROOT`: an image/root install lays down
files only, and user creation or unit start belongs to the target system. That
is Debian-correct and it makes a real `dpkg` cycle testable here.

```
$ ./scripts/test_install_rootless.sh
== dpkg -i --root (real install, disposable)
ok   package configured
ok   postinst took the DPKG_ROOT branch
ok   /opt/peerforge-adverge-coding/adverge/orchestrator/__init__.py
ok   /usr/bin/peerforge-adverge-coding
ok   /lib/systemd/system/peerforge-adverge-coding.service
ok   /var/lib/peerforge-adverge-coding
ok   unit description
== dpkg --purge --root
ok   /opt removed on purge
ok   state removed on purge
RESULT: PASS
```

The script re-execs in an unprivileged user namespace (`unshare -r`) because
`dpkg` requires uid 0 even with `--root`, then installs into a `mktemp` root with
`--force-script-chrootless`. No system user, unit, or file is added to this
machine. What is **not** exercised is the normal-install branch (user creation
by `adduser`, `systemctl enable`, port-conflict env); that branch needs a
disposable VM, and the reason is recorded rather than hidden.

### The remaining matrix rows

- Row 9 (four ordered region parts): `test_region_parts_are_ordered_head_purpose_body_footer`
  asserts the builder emits head → purpose → body → footer.
- Row 10 (empty-state consequence): `test_normative_empty_state_copy_is_present`
  asserts §347.5's reference sentence is the one shipped.
- Row 13 (capability map totality): already covered by
  `verify_ui_contract.py::check_map_totality` (T-UX-17 / INV-5186); the matrix
  had under-counted it as documentation.

Matrix: **17 covered, 6 partial, 0 not covered** of 23 grouped rows. The six
partials are named in the file; none is silently green.

```
$ python3 -m pytest tests/test_ui_structure.py -q
6 passed
```

## 19. Part 359 — interface polish and CLI observability (2026-11-05)

The web shell and the CLI now read the same measured facts. The new Part is
`design/specs/peerforge-adverge-v9.10-spec.md` Part 359; the smoke, click, and
wiring gates remain green.

```
$ python3 -m pytest tests -q
588 passed, 4 warnings in 68s

$ python3 -m pytest tests/test_ui_polish.py -q
12 passed
$ python3 -m pytest tests/test_cli.py -q
13 passed

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
routes=63 dead=0 badLinks=0 unbacked=0
$ python3 scripts/verify_ui_contract.py
PASS (all static checks)

$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
parts=267 next_free=360 dangling_refs=26 declared=26
RESULT: PASS
$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
rows=389 duplicates=0; next_free=INV-5207
RESULT: PASS
$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
2442 blocks, 0 unterminated
RESULT: PASS
$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

Measured facts this section adds:

- `GET /api/v3/system/storage` returns tasks/sources/ledger byte and file
  totals and host disk use; the Overview storage cell and Settings → Data use
  it.
- `/tasks` carries `cost_usd`, `tokens.total`, `duration_ms`, `started_at`,
  `finished_at`, and progress, so the Runs and Overview tables stop rendering
  `—` for values the ledger already holds.
- `/run/{id}/artefacts` feeds the run-detail Files, Workflow, and Agents tabs.
- `/cost/summary` exposes `total_usd`/`spend_usd`/`usd`, `tokens`,
  `total_tokens`, `modes`, and `series`; `/quality/trend` exposes `rate`,
  `pass_rate`, `date`, `failed`, and `summary`.
- `/settings/harness-status` exposes `key_present`, `schedulable`,
  `key_required`, and `agent_mode`; the Providers table and the composer use the
  same booleans.
- `/sources` filters by status/kind/q; `/sources/{id}` supports GET, DELETE
  (tombstone), and POST (title/tags); curated rows are presented as `ready`.
- The CLI exposes `watch`, `providers`, `preflight`, `storage`, `cost`,
  `quality`, `sources`, `review-queue`, `review-decide`, and `budget`, with
  tables, `--json`, `NO_COLOR`, and exit 1 for a failed watched run.

## 20. Part 360 — native Linux desktop client (2026-11-05)

The specification requires a native Linux client (Part 303 §307.5, Part 306,
Part 308 `INV-4132`). The `.deb` already in `dist/` was a headless service
package: it installed the application tree, the `adverge serve` launcher, and
the systemd unit, but no window and no desktop entry. This section records the
package that closes that gap with a real GTK 3 / WebKit2 client.

### What ships

| Path | Purpose |
|---|---|
| `gui/native/peerforge_native.py` | GTK 3 window, WebKit2 view, managed FastAPI sidecar |
| `/usr/bin/peerforge-adverge-coding-gui` | packaged launcher |
| `/usr/share/applications/peerforge-adverge-coding.desktop` | application-menu entry |
| `/usr/share/icons/hicolor/scalable/apps/peerforge-adverge-coding.svg` | icon |
| `packaging/debian/control` | adds `python3-gi`, `gir1.2-gtk-3.0`, `gir1.2-webkit2-4.1` |
| `tests/test_native_client.py` | 12 contract tests, including a real `.deb` payload |

### Gates

```
$ python3 -m pytest tests -q
601 passed, 4 warnings in 70s

$ python3 -m pytest tests/test_native_client.py -q
13 passed

$ ./scripts/build_deb.sh --out dist
e63efae4e2935ad5e43a939641cb4d6e524aba92094da8ccc33c9ec312142eac
dist/peerforge-adverge-coding_9.10.0_all.deb

$ ./scripts/verify_deb.sh
ok   usr/bin/peerforge-adverge-coding
ok   usr/bin/peerforge-adverge-coding-gui
ok   opt/peerforge-adverge-coding/gui/native/peerforge_native.py
ok   usr/share/applications/peerforge-adverge-coding.desktop
ok   usr/share/icons/hicolor/scalable/apps/peerforge-adverge-coding.svg
ok   desktop entry Exec
ok   native dependencies
ok   native launcher --version
ok   desktop-file-validate
RESULT: PASS

$ DISPLAY=:0 PEERFORGE_BACKEND_PYTHON=<python-with-fastapi> \
    /usr/bin/python3 gui/native/peerforge_native.py --port 8802 --selftest
[native] engine ready on http://127.0.0.1:8802
PEERFORGE_NATIVE_READY http://127.0.0.1:8802/
exit=0

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
RESULT: PASS
$ python3 scripts/verify_ui_contract.py
PASS

$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
parts=268 next_free=361 dangling_refs=26 declared=26
RESULT: PASS
$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
rows=389 duplicates=0; next_free=INV-5207
RESULT: PASS
$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
2042 blocks, 0 unterminated
RESULT: PASS
$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

### Measured behaviour

- `--port` defaults to 8765. A free port starts a sidecar; an existing
  PeerForge engine is attached instead; an unrelated listener causes a free
  port to be chosen and logged.
- The child is `python -m uvicorn gui.backend.main:app --host 127.0.0.1`.
  `ADVERGE_API_KEY` is passed in the environment, never in argv.
- Readiness is `GET /api/v3/health`; a failed child is reported with the tail
  of `$XDG_STATE_HOME/peerforge-adverge-coding/native.log`.
- Closing the window, `Ctrl+Q`, `SIGINT`, or `SIGTERM` stops the sidecar
  (`SIGTERM`, five-second wait, `SIGKILL`). The package check passes with the
  sidecar stopped.
- Navigation is origin-pinned. A full-window render at 1440x900 showed the
  GTK title bar, the eight-surface header, the Overview cells, and the
  eight-cell status bar. This is a visual check; the automated gate is the
  package and shell contract above.

### Native compatibility follow-up (2026-11-05)

Reading the sibling builds (`../peerforge-adverge-research/native-gui/`,
`../supervisor-prep/docs/GUI_PROGRESSION.md`,
`../job-search/docs/native-gui.md`) and the archived GUI plan identified four
gaps in the first native pass. The design decisions are recorded in
`docs/UI_UX_PROVENANCE.md`; the code changes are:

- **Distinct application identity.** The window, header bar, About dialog, and
  menu entry now say *PeerForge Adverge Coding*, while the service still reports
  *PeerForge Adverge* on `/api/v3/info`. This is the job-search sibling's
  pattern and prevents two identically named app-menu entries when the coding
  and research builds share a host.
- **`target=_blank` is handled.** The shell marks external links `_blank`;
  WebKit reports those through `create`, not `decide-policy`. Both paths now
  share `should_open_external()`, open the URL in the desktop browser, and never
  create a second privileged `WebView`.
- **Downloads are saved.** The shell's run/preferences exports are blob links.
  `download-started` now writes to the user's Downloads folder (with the app
  data folder as a bounded fallback) under a sanitised, collision-free name; a
  failed download is reported instead of leaving a dead control.
- **Headless refusal and diagnosis.** `_fatal()` no longer attempts a GTK dialog
  when no display exists, and `--dry-run` resolves the endpoint, attach state,
  and both interpreters without a display or a child process. Shell-only chords
  (`Ctrl+Alt+B`, `Ctrl+Alt+D`) were added so WebKit keeps its standard chords.

```
$ python3 -m pytest tests/test_native_client.py -q
20 passed in 5.10s

$ python3 gui/native/peerforge_native.py --dry-run
backend=gtk3 url=http://127.0.0.1:8765/ attach=no
gui_python=/usr/bin/python3
backend_python=<python-with-fastapi>
exit=0

$ python3 -m pytest tests -q
608 passed, 4 warnings in 71.70s
```

The package still passes `scripts/verify_deb.sh`; the desktop entry now carries
`Name=PeerForge Adverge Coding` and `StartupWMClass=PeerForge Adverge Coding`,
and `tests/test_native_client.py` asserts both.

### Boundaries

- macOS `.app` construction is not built on Linux; `T-MODE-03` remains an
  external build obligation and is not claimed here.
- No TUI is added. Part 144 rejects a TUI, and the CLI remains the terminal
  interface.
- The native client adds no ninth surface, no second navigation, and no
  native-only metric computation.

## 21. UI/UX provenance and native compatibility follow-up (2026-11-05)

This section records the evidence for the follow-up described in section 20.
The design inputs are catalogued in `docs/UI_UX_PROVENANCE.md`; the normative
record is Part 360.

### Gates after the follow-up

```
$ python3 -m pytest tests -q
608 passed, 4 warnings in 71.70s

$ python3 -m pytest tests/test_native_client.py -q
20 passed in 5.10s

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
dead: 0   bad links: 0   unbacked: 0   RESULT: PASS
$ python3 scripts/verify_ui_contract.py
PASS (28 checks)

$ ./scripts/build_deb.sh --out dist
1ca909351bb6e1630fc8cb3e690b4b8f3898170492e3f08a3d6d6f3896e0ab14
dist/peerforge-adverge-coding_9.10.0_all.deb
$ ./scripts/verify_deb.sh
RESULT: PASS
$ ./scripts/test_install_rootless.sh
RESULT: PASS

$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
parts=268 next_free=361 dangling_refs=26 declared=26
RESULT: PASS
$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
rows=389 duplicates=0; next_free=INV-5207
RESULT: PASS
$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
2444 blocks, 0 unterminated
RESULT: PASS
$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

### Window smoke

```
$ DISPLAY=:0 PEERFORGE_BACKEND_PYTHON=<python-with-fastapi> \
    /usr/bin/python3 gui/native/peerforge_native.py --port 8804 --selftest
[native] engine ready on http://127.0.0.1:8804
PEERFORGE_NATIVE_READY http://127.0.0.1:8804/
exit=0
```

The full window was launched on port 8805, reached engine-ready, and was closed
with `SIGTERM`; port 8805 was closed afterwards, so the sidecar did not survive
the window. The `create` and `download-started` handlers are connected during
window construction; a bad signal name would fail that launch, and it did not.

The window identity was measured, not inferred:

```
$ wmctrl -l | grep "PeerForge Adverge Coding"
0x05e00007  0 Lana PeerForge Adverge Coding
$ xprop -id 0x05e00007 WM_CLASS WM_NAME
WM_CLASS(STRING) = "peerforge-adverge-coding", "PeerForge Adverge Coding"
WM_NAME(STRING) = "PeerForge Adverge Coding"
```

The class matches `StartupWMClass=PeerForge Adverge Coding` in the desktop
entry. `Gdk.set_program_class()` must run before the first `Gtk.Window()`; when
it ran after window construction the class was `Peerforge_native.py`, and the
launcher would not have grouped with its menu entry.

### Honest limits

- The download handler is covered by its pure destination tests and by a real
  window construction; no automated test drives a WebKit blob download to
  completion on this host. The claim is that the control is wired and the path
  is bounded, not that a pixel-level save dialog was observed.
- External-link routing is covered by `should_open_external()`; the desktop
  browser handoff itself is the same `Gtk.show_uri_on_window` call the data
  folder uses.
- macOS `.app` remains an external build obligation. No TUI exists.

## 22. Density pass — web shell and native window (2026-11-05)

The density reference was read from the sibling surfaces, not guessed:

- `../supervisor-prep/gui/frontend/mission-control.css`, `home.css`, `settings.css`
- `../supervisor-prep/docs/gui/progressive-disclosure.html`
- `../job-search/gui/assets/control.css`, `home.css`, `settings.css`

Both use 13px prose, 9–12px data and micro-labels, uppercase headers, monospace
measured values, tight row padding, and multi-column forms. The shared rule is
that density comes from spacing, row height, and type hierarchy — not from
hiding content or shrinking prose.

### What changed

| Area | Change | File |
|---|---|---|
| Type/space scale | 30px comfortable / 28px default / 24px compact rows; 13px prose, 12px data, 10px micro-labels; 20px display, 15px title; 6px radius | `gui/frontend/shell/shell.css` |
| Frame | 46px header, 12px nav type, 16px surface padding, tighter default gaps | `shell.css` |
| Tables | 12px table type, 4px/8px cells, 30px default rows, sticky headers stay, subtle zebra | `shell.css` |
| Measured values | Band and KPI values use the mono stack and tabular numerals | `shell.css` |
| Labels | Card titles and form labels are uppercase micro-heads with tracking | `shell.css` |
| Badges | Status pills are 10px uppercase with 1px/6px padding | `shell.css` |
| Overview orientation | Four bullets flow in two columns (1,2 left / 3,4 right), not a tall list | `surface-overview.js`, `shell.css` |
| Settings | Appearance and Behaviour use a responsive 2–4 column field grid in one card | `surface-settings.js`, `shell.css` |
| Work | The empty **Run** card is top-aligned instead of stretching to the composer height | `surface-work.js`, `shell.css` |

### Measured visual result

At 1440×900 in the native GTK/WebKit window:

- Overview now shows the situation band, the five-run table, and the **Next**
  region above the fold. Before the pass the **Next** region was below it.
- Runs shows 16 rows at rest with sticky headers and readable 12px cells.
- Settings Appearance puts Theme, Density, Motion, and Contrast in one
  responsive row instead of four stacked selects with a large empty right side.
- Work's **Run** card is content-height; the composer remains the tall element.
- The orientation bullets read in order (1,2 then 3,4).

This is a visual check, not a pixel-diff test. The automated gates remain the
layout/contract tests below.

### Gates

```
$ python3 -m pytest tests -q
608 passed, 4 warnings in 71.41s

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
dead: 0   bad links: 0   unbacked: 0   RESULT: PASS
$ python3 scripts/verify_ui_contract.py
PASS (28 checks)
```

The native window loads the same shell, so the density pass applies to both
web and native without a second implementation. There is no native-only
widget, no ninth surface, and no hidden column under the density preference.

## 23. Surface shape, sub-view navigation, and darker theme (2026-11-05)

### Palette

The canvas moved to the sibling mission-control depth:

| Token | Before | After |
|---|---|---|
| `--pf-bg` | `#1A1A2E` | `#0F0F1A` |
| `--pf-bg-raised` | `#23233D` | `#1A1A2E` |
| `--pf-bg-sunken` | `#131322` | `#0A0A12` |
| `--pf-border` | `#3A3A5C` | `#30364A` |
| `--pf-muted` | `#B8B8C8` | `#B9BDCE` |
| `--pf-dim` | `#8A8AA0` | `#878CA3` |

`text-rendering: optimizeLegibility` was added with the existing
`-webkit-font-smoothing: antialiased`. The light theme is unchanged. The
contrast table was recomputed: body 17.85:1, secondary 10.18:1, tertiary
5.72:1 (5.13:1 on raised), link 10.35:1, warning 10.99:1, error 6.98:1,
success 11.14:1. The native window now also enforces the 960×640 minimum
size required by Part 341.5.6.

### Surface shape

| Surface | Shape | Why |
|---|---|---|
| Overview | standalone dashboard | state at a glance, no selection object |
| Quality | standalone dashboard (table + trend) | two observability families read together |
| Cost | standalone dashboard (KPI band + modes/budget) | spend and ceiling read together |
| Work | workbench split | composer and run stay visible together |
| Sources | workbench split | library and selected source/extract stay visible together |
| Review | workbench split | queue and selected diff/decision stay visible together |
| Runs | workbench split | table and selected run stay visible together |
| Settings | one simple page per section | §349.10 quiet pages; no card grid, no preview |

The split is surface-local. The header remains the only global navigation; no
left rail, no second sidebar, and no nested surface was added.

### Sub-view navigation

Overview, Review, Runs, Quality, and Cost previously had addressable subs with
no visible control. They now render a compact segmented control in the page
header:

- Overview: Home · Activity · Fleet
- Review: Queue · History
- Runs: All runs · Graph · Experiments · **Advanced** (Time travel)
- Quality: Invariants · Checks · **Advanced** (Blind spots, Ablation, Calibration)
- Cost: Today · Modes · Budget · **Advanced** (Pareto)

The Advanced disclosure is one popover, not a second navigation. Every hidden
route remains addressable and is still mounted by the click audit.

### Visual checks at 1440×900

- Overview keeps the **Next** region above the fold after adding the sub-view
  control; the control sits in the page header, not on its own row.
- Quality reads as a dashboard: invariants table on the left, ten-run trend and
  an accessible `Table · N runs` disclosure on the right.
- Cost puts By mode and Budget side-by-side on wide screens.
- Work's empty Run card is content-height; Review and Sources switch to a
  list/detail split only when a detail is selected.

### Gates after this pass

```
$ python3 -m pytest tests -q
608 passed, 4 warnings in 71.40s

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
dead: 0   bad links: 0   unbacked: 0   RESULT: PASS
$ python3 scripts/verify_ui_contract.py
PASS (28 checks)
```

The click audit now reports controls on every surface (Overview 13, Review 15,
Runs 26, Quality 27, Cost 20) with zero dead controls.

## 24. Documentation and diagram sync (2026-11-05)

The shippable docs now match the v9.10 build, not the pre-shell design:

| Document | Update |
|---|---|
| `README.md` | Added the density/surface-shape/sub-view section, architecture link, current test counts, and the native 960×640 minimum |
| `docs/ARCHITECTURE.md` | **New** runtime, surface, theme/density, packaging, and map-of-maps reference |
| `docs/CAPABILITIES.md` | Added the theme/density/surface-shape capability row |
| `docs/FEATURE_OVERVIEW_v98.md` | Labelled historical, added the v9.10 delta table, replaced the obsolete 3-pane/left-rail row with the eight-surface + workbench rows |
| `BUILD_PLAN.md` | Authority raised to Parts 0–360; test count corrected to 608; service+GUI row includes the native client |
| `docs/UI_UX_PROVENANCE.md` | Added the darker-palette and surface-shape decisions |
| `FOUNDATIONS/features/*.yaml`, `FOUNDATIONS/components/*.yaml` | Current UI descriptions for density, shell, surfaces, and the shell component |
| `FOUNDATIONS/diagrams/**` | Regenerated all six styles; the generator now falls back to `title` when `name` is absent |
| Spec Part 306 | Added the v9.10 Linux status: GTK3/WebKit2 is shipped; Tauri/Electron remain alternate paths |
| Spec Part 341 | Native GUI clause, native parity clause, and the 341.19 diagram now show eight surfaces, the sub-view control, the service sidecar, and the native window |
| Spec Part 347.3.3 | Density scale and contrast table match the darker theme |
| Spec Part 349.10 | Added the dashboard/workbench/simple-page shape rule and clarified that the detail pane is selection-scoped, not a persistent third pane |

Gates:

```
$ python3 scripts/continuity/regenerate.py
Regenerated traceability and 16 × 6 diagrams (14 features, 2 components).

$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).

$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ python3 scripts/verify_ui_contract.py
PASS (28 checks)
```

The diagrams are generated from YAML, not hand-edited: a future UI change
updates the YAML description and reruns `regenerate.py`.

## 25. Final density pass — dense tables and compact inspectors (2026-11-05)

The last reference comparison showed two patterns that still fit this product:
the reference's data tables are tighter than ours, and its right-hand inspector
uses label/value rows instead of a header plus a one-column table.

### What changed

| Pattern | Implementation | Applied to |
|---|---|---|
| Dense data table | `.pf-table--dense`, `--pf-row-compact` row height, 12px data type, 3px/7px cells | Runs, Review queue, Sources library/discovered/recent/patterns, Quality, Cost modes/Pareto |
| Compact inspector | `.pf-kv` / `K.kv()`: uppercase micro-label left, mono value right, one rule per fact | Runs run summary, Review detail, Sources selected item |
| Table option | `K.table(..., { dense: true })` | all workbench and dashboard data tables |
| Quiet pages | dense variant is opt-in; Settings simple pages and forms keep the normal table | Settings, forms |

This is a table/inspector variant, not a third density preference. Prose stays
13px; data stays 12px; the target size does not change.

### Measured result

At 1440×900 the Runs surface now shows 20 rows at rest instead of 16, with the
same 12px data type and readable status chips. The run detail, review detail,
and source detail show scalar facts as compact rows without a table header.

### Gates

```
$ python3 -m pytest tests -q
608 passed, 4 warnings in 71.42s

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
dead: 0   bad links: 0   unbacked: 0   RESULT: PASS
$ python3 scripts/verify_ui_contract.py
PASS (28 checks)
$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

Spec updates: §347.3.2 defines the compact inspector; §347.3.3 defines the dense
table variant. README, architecture, provenance, and the `FEAT-UI-DENSITY`
diagram source were updated in the same change.

## 26. Surface-local Scope | Focus | Context workbench (2026-11-05)

The reference's three-pane layout is useful when it is surface-local, not when
it is the old app-wide rail. The implemented shape is:

| Region | Content |
|---|---|
| Scope | Filters, counts, and — in Settings — the six-section list |
| Focus | The full table, selected detail, or settings form |
| Context | Selection-scoped facts, events, and in-place actions |

Applied to:

- **Review**: filter/count scope, queue focus, selected item/decision context.
- **Sources**: library filters and view scope, library/discovered focus, selected
  source/extraction context.
- **Runs**: run filters/counts scope, run table focus, selected run context.
- **Settings**: six-section scope, current section focus, active
  preferences/scope/safety context.

Not applied to **Work** (composer + run, no collection to filter), **Overview**
(dashboard), **Quality** (dashboard), **Cost** (dashboard), or **Not found**.

The implementation is `K.workbench()` plus `.pf-workbench`:
`minmax(220px, 280px) minmax(0, 1fr) minmax(240px, 320px)`, collapsing to two
regions below 1320px and one region below 900px. The three regions share the
surface host's single scroll container. The Scope column contains no other
surface's destinations; the Context column is selection-scoped.

Spec updates: §341.2.2 rule 4, §347.3.6, §349.10 rule 5, §350.2, and the
Settings section-control paragraph now distinguish the allowed surface-local
workbench from the forbidden global rail. The 341.19 diagram now names the
workbench and routes Sources/Review/Runs/Settings through it.

### Visual checks at 1440×900

- Settings: section list left, Appearance form center, active
  theme/density/motion/contrast/version context right.
- Runs: filters/counts left, dense run table center, selected-run context right.
- The Scope column is sticky; the page itself remains the only scroll.

### Gates

```
$ python3 -m pytest tests -q
608 passed, 4 warnings in 71.42s

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=42
$ python3 scripts/audit_ui_wiring.py
dead: 0   bad links: 0   unbacked: 0   RESULT: PASS
$ python3 scripts/verify_ui_contract.py
PASS (28 checks)
$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

## Part 361 — measured research capability, eval rigor, microarch (2026-11-06)

Scope: insert `design/specs/archive/improvement-plans/micro-hardening-solve-quantum-mechanics-improvement-plans.md`
as normative **Part 361**, using the free cursor `Part 361 / INV-5207 / CHK-736`
rather than the later draft ranges (`362 / INV-6100`, `362 / INV-6061`), and
implement the modules, service, CLI, UI, diagrams, and tests it specifies.

### Reconciliation decisions recorded before editing

| Conflict | Resolution |
|---|---|
| Three Part numbers proposed (361, 361, 362) | Part 361 only; later drafts are content inputs, not authorities |
| INV-5207–5286 vs INV-6100–6199 vs INV-6061–6120 | INV-5207–5286 (matches the free cursor) |
| CHK-736–825 vs CHK-1600–1699 vs CHK-1561–1620 | CHK-736–825 |
| E200–233 vs E300–333 vs E234–260 | E200–233 |
| "One rail link, five tabs" | Quality → Research sub-view with five `?tab=` views; the rail was removed by Part 341 and is not restored |
| `fork_and_flush.py` re-declared by the draft | Reused the existing Parts 326/343 modules; no duplicate |
| NumPy in one compounding draft | Pure-stdlib implementation used; no NumPy dependency |
| `_seed_fork_context()` placeholder in the draft | Not transplanted; existing implementation unchanged |

### What was implemented

- `adverge/retrieval/`: `source_registry.py`, `augment.py`, `eval_rigor.py`,
  `microarch_probe.py`, `verify_claim.py`, `compounding.py`, `cascade.py`,
  `connectors.py`, `status.py`.
- `adverge/eval/wavefunction_bench.py`; `adverge/microarch/budget_meter.py`,
  `target_metrics.py`; `adverge/subsystems/harness_delta_attribution.py`.
- `retrieval` config block + `ROOT_KEYS` entry + `validate_retrieval()`.
- Service endpoints: `/api/v3/research/{status,eval,replay,budget-stream,magero/rotate}`.
- CLI: `adverge research status|eval|replay|weights|augment`.
- Doctor invariants: modules, config, registry, eval, compounding (5 new).
- Quality → Research UI with `Run · Observatory · Blind spots · Magero · Eval`.
- Seven diagram pairs under `assets/diagrams/`.
- `tests/test_research_capability.py` (43) and `tests/test_part361_invariants.py`
  (80 one-to-one invariant tests, T-RS-01..80).

### Placeholder and citation disposition

- 6 `[UNVERIFIED PLACEHOLDER]` external citations were replaced with the
  explicit status "external citation not independently verified in this build".
  No arXiv identifier, author list, or date was invented.
- The historical audit row that counted those markers was updated to record the
  disposition instead of replaying the marker text.
- `COMPUTE-SHA256-AT-BUILD` remains as a **declared** build-time hash
  instruction in the placeholder register and the release gate that rejects it.
  It is a named obligation with a checker, not silent prose; no value was
  fabricated to make a grep pass.
- `grep -c "UNVERIFIED PLACEHOLDER"` on the spec = 0.

### Gates

```
$ python3 -m pytest tests -q
768 passed, 4 warnings in 71.81s

$ python3 -m pytest tests/test_part361_invariants.py -q
80 passed

$ python3 -m pytest tests/test_research_capability.py -q
43 passed

$ python3 -m adverge.cli doctor --all
modes: PASS · config: PASS · tools: PASS · invariants: PASS · imports: PASS

$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed

$ node scripts/ui_smoke_test.mjs
23/23 UI smoke assertions passed

$ node scripts/ui_click_audit.mjs
mount quality subs=6 controls=43 dead=0
surfaces=8 dead=0 badLinks=0 requests=43

$ python3 scripts/audit_ui_wiring.py
routes 68 · requests 55 checked · dead 0 · bad links 0 · unbacked 0 · RESULT: PASS

$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).

$ python3 scripts/continuity/check_inv.py design/specs/peerforge-adverge-v9.10-spec.md
PASS (I1–I3); cursor max=5286 next_free=INV-5287

$ python3 scripts/continuity/check_parts.py design/specs/peerforge-adverge-v9.10-spec.md
PASS (P1, P2, P4); parts=269 next_free=362

$ python3 scripts/continuity/check_fences.py design/specs/peerforge-adverge-v9.10-spec.md
PASS

$ python3 scripts/continuity/check_foundations_sync.py
FOUNDATIONS and spec are in sync.
```

### Package gates

```
$ bash scripts/build_deb.sh
dist/peerforge-adverge-coding_9.10.0_all.deb
sha256 00a1238c574567c9781d4143f4e0af274b1e19cff25c760f7d80bbef0497fa57

$ bash scripts/verify_deb.sh
... ok   assets/diagrams/research_cascade.mmd, research_cascade.txt
... packaged tree: adverge.cli doctor --all
RESULT: PASS

$ bash scripts/test_install_rootless.sh
... dpkg --purge --root: /opt removed on purge, state removed on purge
RESULT: PASS

$ python3 docs/check_feature_overview_v98.py
RESULT: PASS (all gating checks passed; 1 advisory note)
```

### Not measured, therefore not claimed

`recall_with_ci` per slice, a real `target_met` on a supplied target,
`failures_per_million_calls` on this host, compounding effect size, and any live
connector run. The mechanism is implemented and tested; the values do not exist.

## UI/UX regression audit against the polish baseline (2026-11-06)

Baseline: `5874063` (the surface-local Scope · Focus · Context workbench merge,
which carries the density/surface-shape polish from `492b2c8`). Method: diff every
UI-adjacent path between that commit and the working tree, then re-run each
surface's own harness. The question is not "does it work" but "did absorbing Part
361 un-polish what the last session polished".

### Files touched, by surface

| Surface | Files changed vs `5874063` | Verdict |
|---|---|---|
| web-gui | `gui/frontend/surfaces/surface-quality.js`, `gui/frontend/shell/pf-registry.js` | additive; the other seven surfaces are byte-identical |
| native-gui | none | unchanged; it loads the same shell, so it inherits the verified state |
| tui | none | not built, by recorded decision (Part 144); the CLI is the terminal interface |
| cli | `adverge/cli.py` | additive `research` group plus the visibility fix below |
| backend | `gui/backend/main.py` | additive `/api/v3/research/*` endpoints only |

`gui/frontend/shell/shell.css`, `pf-shell.js`, `pf-router.js`, `pf-dom.js`,
`surface-overview.js`, `surface-cost.js`, and `surface-settings.js` are unchanged.
No design token, spacing rule, or shared primitive was edited to make the new view
fit, which is the failure mode this audit exists to catch.

### Regressions found during the audit, and their fixes

| # | Regression | Why it mattered | Fix |
|---|---|---|---|
| 1 | Target values rendered through the integer formatter (`0.71` → `1`) | `not met` next to `1 / 1` looks self-contradictory and hides the real margin | `fmtMetric` preserves up to three decimals; T-RS-31 |
| 2 | Disabled target rendered a numeric `0` | A disabled target is not a measurement of zero | disabled targets render a status card; `value` is `null`; T-RS-31 |
| 3 | Research tabs were primary buttons in a subnav container | An active tab is a location, not a call to action; it also broke the app's tab grammar | `.pf-tab` in a `tablist` with `role="tab"`, `aria-selected`, arrow keys, digit shortcuts, `tabpanel`; T-RS-79 |
| 4 | Page chip said `Measured` over an empty view | The surface claimed a measurement it did not have | four states: `Measured` / `No session` / `Reading` / `Unavailable`; T-RS-04 |
| 5 | Loading block did not name the tier | The first paint hid which stage was pending | `Reading research status (tier: unresolved)…`; T-RS-04 |
| 6 | Two datasets were both labelled `Blind spots` | Two different things under one name in one surface | research tab is `Blind-spot atlas`; spec §361.11 |
| 7 | CLI hid the tier, call count, pattern count and target precision | Values visible in the UI/API were invisible at a terminal | `Tier`, `Calls`, `Patterns` lines and decimal target formatting; `tests/test_cli.py` |
| 8 | CLI `research eval` printed only a status word | Per-slice recall existed in the payload but not on the terminal | per-slice table plus Usable / CI method lines; `tests/test_cli.py` |

### Field parity (the rule this audit adds)

Every fact in `/research/status` is now accounted for on each surface that claims
it; the table is §361.11.1. Two asymmetries are declared rather than hidden:
provenance replay is CLI/API-only (an operator check, not a run control), and
`weights`/`augment` are CLI-only static diagnostics.

### Harnesses at the end of the audit

```
$ node scripts/ui_contract_test.mjs          65/65
$ node scripts/ui_smoke_test.mjs             23/23
$ node scripts/ui_click_audit.mjs            surfaces=8 dead=0 badLinks=0 requests=43
$ python3 scripts/audit_ui_wiring.py         routes 68 · dead 0 · bad links 0 · unbacked 0 · PASS
$ python3 scripts/verify_ui_contract.py      PASS
$ python3 -m pytest tests -q                 735 passed
```

The claim is narrow and checkable: no polished surface outside Quality changed,
the native client is untouched, and every change inside Quality is either the new
sub-view or a fix listed above.

## Post-audit gap closure (2026-11-06)

The first pass left 15 edge cases `declared` and several modules with no caller.
A caller/orphan audit (`grep` over non-test code) found `verify_claim`,
`augment.route`, `BudgetMeter`, `HarnessDeltaAttribution`, `ResearchCascade`,
`BlindSpotAtlas` and `MageroCycle` reachable only from tests or status reads.
That is an integration gap regardless of the tests. This pass wired them and
closed everything that can be closed inside this Part without inventing a
network runner.

### New caller: `adverge/retrieval/session.py`

`run_cascade(task_id, query, evidence)` builds a session registry from supplied
evidence, runs the memory stage, persists `tasks/<id>/research/sources.json`,
appends a provenance eigenstate carrying the stage, and records one zero-cost
`BudgetMeter` call. `verify_claims()` loads that registry and runs
Proposer → Falsifier → Judge; an unresolved citation stays `refuted` and is never
upgraded by a later empty probe list. A second writer is refused with `locked`
(`O_EXCL`), and status reports it. The module constructs no connector and opens no
socket.

### Closed edge cases (E-table evidence updated)

| Case | Closure |
|---|---|
| E201 | `SourceRecord.excerpt()` adds `[TRUNCATED]` + URL above the cap |
| E202 | empty text renders metadata-only, never "full text read" |
| E208 | `abstract_only` flag; blocked paywall is not promotable |
| E209 | `promotable` excludes `retracted is True`; cascade selects only promotable |
| E211 | `preprint` survives `to_dict`/`from_dict` round-trip |
| E215 | `source_fetch._GuardedRedirect` validates **every** redirect hop |
| E216 | excluded domains refused before transport (`policy_blocked`) |
| E217 | `requires_env` resolves at call time; `key_unset:<VAR>`; other adapters continue |
| E218 | 429/503 → three attempts with exponential backoff → `rate_limited:<status>` |
| E222 | `scan_injection` auto-flags a record; `promotable` false |
| E226 | `O_EXCL` task lock; second writer 422 `locked`; status phase `locked` |
| E227 | malformed JSONL lines are counted and reported as `corrupt_session` |

Also closed after that pass: E212 (PDF is `attachment_only`/`extractor: none`)
and E214 (script-only shell is `reason: js_shell`) in
`adverge/knowledge/source_extract.py`, plus a config-gated guarded transport
(`retrieval.network.enabled`, default false) so the service can run the
scholarly stage when an operator opts in.

E221 is now closed by a session checkpoint: an exception or an all-adapter
failure writes `session_state.json` with `status: halted`, status reports
`halted`/`resumable`, and `resume=true` retries with the saved query and
evidence. Stale locks (dead pid or older than an hour) are reclaimed. E227 is
detected and halted but not auto-repaired by design, and
`continue_after_saturation()` still has no round driver to call it.

### New surfaces

- `POST /api/v3/research/cascade`, `POST /api/v3/research/verify`,
  `POST /api/v3/research/targets`.
- CLI: `research cascade`, `research verify`, `research target`, `augment --failure-mode`,
  `attribution --baseline/--evolved/--holdout/--control`.

### Gates after the closures

```
$ python3 -m pytest tests -q
768 passed, 4 warnings in 71.81s
$ node scripts/ui_contract_test.mjs        65/65
$ node scripts/ui_smoke_test.mjs           23/23
$ node scripts/ui_click_audit.mjs          surfaces=8 dead=0 badLinks=0 requests=43
$ python3 scripts/audit_ui_wiring.py       routes 70 · dead 0 · bad links 0 · unbacked 0 · PASS
$ python3 scripts/continuity/validate_spec.py       18/18
$ python3 scripts/continuity/check_inv.py           PASS
$ python3 scripts/continuity/check_parts.py         PASS
```

## Part 362 — operator console, projection, and manual QA (2026-11-07)

### Implemented

- Shell: global rail · focus · shell-owned typed inspector; `ctx.inspect`.
- Observability projection: `GET /api/v3/observability` over tasks,
  `events.jsonl`, `execugraph.json`, operator decision logs, and run file trees.
- Overview → Activity: band, data flow, timeline, run jobs, event ledger,
  health checks, artefacts.
- Work run detail: band, flow, timeline, phases, files, workflow, agents;
  open run fills the focus pane and clears live polling on exit.
- Cross-surface chain: `?run=` links and inspector `FLOW`; Settings boundary.
- Review: history labels, persisted bulk decisions, read-only AgentsView
  Conversations (`/api/v3/conversations`).
- Settings: Advanced three tabs with scalar forms + JSON nested editor.
- Terminal: `adverge observability` and read-only `adverge tui`.
- Regression fixes: numeric `<td class="pf-num">` is `table-cell`; band uses
  `minmax(96px, 1fr)` so eight cells stay one row at 1440; table cells stay one
  line; `.pf-chip` buttons inherit the control font/colour.

### Manual QA performed

Browser (Chromium, isolated state on `:8879`) exercised every route, sub-view,
form, filter, download, upload, modal, keyboard shortcut, theme, density,
inspector toggle, offline state, XSS payload, SSRF attempt, and API auth path.
Native GTK window was launched under the real `:0` display and visually checked
at 1440×900; the test window was closed afterward. `adverge tui` was driven
through a real PTY and exited with `q`.

### Gates

```
$ python3 -m pytest tests -q
818 passed, 4 warnings in 73.37s
$ node scripts/ui_contract_test.mjs        65/65
$ node scripts/ui_smoke_test.mjs           25/25
$ node scripts/ui_click_audit.mjs          surfaces=8 dead=0 badLinks=0 requests=45
$ python3 scripts/verify_ui_contract.py    35/35
$ python3 scripts/audit_ui_wiring.py       requests 58 · dead 0 · bad links 0 · unbacked 0 · PASS
$ python3 scripts/continuity/validate_spec.py       18/18
$ git diff --check                          clean
```

### Named limits

- A real engine/LLM run was not dispatched during the UI QA; validation, run
  detail, files/events/workflow/agents, export, stop/refresh, and run links were
  exercised against existing recorded runs.
- The Conversations list needs an external AgentsView database; both populated
  (`ADVERGE_AGENTSVIEW_DB` fixture) and missing-store states were tested.
- The TUI is intentionally read-only; a write-capable TUI would require a
  separate Part for confirmation/focus/help parity.

### Final package artifact (2026-11-07)

```
$ scripts/build_deb.sh
20cefa9416235d3fd1a52984480a432bcdabd522103390880c2034531154862a
dist/peerforge-adverge-coding_9.10.0_all.deb
$ scripts/verify_deb.sh dist/peerforge-adverge-coding_9.10.0_all.deb
RESULT: PASS
```

The package payload includes the v9.10 specification with §362.20, the
operator-console companion, `adverge/tui.py`, the shell, both launchers, and the
namespaced unit. The package is 9.10.0, `Architecture: all`.

### Typography token audit (2026-11-07)

Manual inspection found no system-wide font regression, but local size drift:
provider tabs inherited 11px body text, sealed fields used 2px vertical padding,
provider secondary labels dropped to 7px, the brand glyph was 12px, and status /
field-state words were 8px. Fixed to the existing tokens:

- tabs → `--pf-fs-data` (10px)
- badges, field state, sealed state → `--pf-fs-micro` (9px)
- sealed padding → 3px/6px
- provider secondary row → 3px/4px/5px, 8px labels
- brand glyph → `--pf-fs-body`
- global `h1` fallback 22px → `--pf-fs-display` (18px)
- removed unused `.pf-insp__copy` (private 7px button)

Rendered size set is now exactly 8 / 8.5 / 9 / 10 / 11 / 13 / 18px.
Guarded by `tests/test_part362_design.py::test_typography_uses_the_token_scale_everywhere_visible`
and `scripts/verify_ui_contract.py` (`console_qa_hardening`).

```
$ python3 -m pytest tests -q
818 passed, 4 warnings in 75.23s
$ node scripts/ui_smoke_test.mjs           25/25
$ node scripts/ui_click_audit.mjs          surfaces=8 dead=0 badLinks=0 requests=45
$ python3 scripts/verify_ui_contract.py    35/35
```


### Part 363 — provider routing and six-harness roster (2026-11-08)

The operator's roster is now exactly `opencode`, `pi`, `omp`, `hermes`, `dsh`,
`prime-agent`; `muse`, `kimi`, `devin`, `cline`, and
`deepseek-flash-claudecode` are retired and refused by `validate_pool`. The
Providers surface gained a write-only key seam, two-mode add/edit, model
discovery, delete/unbind, and a mapping that `apply_routing` turns into the
spawner's endpoint, model, protocol, and key reference.

**Automated evidence**

```
$ python3 -m pytest tests -q
836 passed, 4 warnings in 73.59s
$ python3 -m adverge.cli doctor --all
modes/config/tools/invariants/imports: PASS
$ python3 scripts/continuity/validate_spec.py
All 18 checks passed (0 warning(s)).
$ node scripts/ui_contract_test.mjs
65/65 UI contract assertions passed
$ node scripts/ui_smoke_test.mjs
25/25 UI smoke assertions passed
$ node scripts/ui_click_audit.mjs
surfaces=8 dead=0 badLinks=0 requests=45
$ python3 scripts/audit_ui_wiring.py
requests 58 checked; dead 0; bad links 0; unbacked 0; RESULT: PASS
$ python3 scripts/verify_ui_contract.py
35/35 checks PASS
```

**Manual QA (real windows, not simulated clicks)**

- A headed Chromium session at 1500×1000 added a catalog provider
  (`openrouter`) with a key, edited the key, bound `opencode` to it, disabled
  and re-enabled `omp`, unbound `opencode`, deleted a provider with the
  confirmation, and rendered Checks with `config pass`.
- A custom provider (`qa-gateway`, `http://127.0.0.1:8800/v1`) was added through
  **Custom model API**: Fetch available models returned three rows, Free only
  filtered to two, and the record saved with three models and `key_state none`
  when key-required was off.
- The native GTK/WebKit window (real X display, 1492×999) loaded
  `#/settings/providers`, showed the provider row and inspector, and opened the
  two-mode Add provider form when the Add provider button was clicked with
  XTest; the same form and key field render in the native window.
- The TUI was driven under a real pty: `p` opened the provider frame, `a` ran
  the add wizard, and the daemon then listed `qa-tui`; the record was removed
  afterwards. `adverge tui --once --view providers` renders the same frame.
- Every surface (Overview, Activity, Work, Sources, Review, Runs, Quality, Cost,
  Settings, Advanced) was loaded at 1500×1000: no console errors, no horizontal
  overflow, and no 404s.

**Typography**

All `font-size` declarations in `gui/frontend/` are token references; the
stylesheet contains no `font-size: <number>px`. The visible ramp is
9 / 10 / 11 / 13 / 18px (compact 8.5 / 9 / 10), controls keep their published
padding, and `tests/test_part362_design.py::test_no_stylesheet_rule_hardcodes_a_font_size`
guards the rule. The earlier log's “8 / 8.5 / 9 / …” sentence described
hardcoded sizes and is superseded by this entry.

**Named limits**

- Live dispatch was exercised against a local OpenAI/Anthropic-compatible test
  server for all three protocols; no paid provider call was made.
- The native window was exercised for page load and form open; the full add /
  edit / delete flow was exercised in the web shell and the API, which the
  native window loads unchanged.


### Final package artifact (2026-11-08)

```
$ scripts/build_deb.sh
fa99936c726f051a9fe169dfbab849752e6fd6fee09a076ba60c16c168d74958
dist/peerforge-adverge-coding_9.10.0_all.deb
$ scripts/verify_deb.sh dist/peerforge-adverge-coding_9.10.0_all.deb
RESULT: PASS
```

The package payload includes Part 363, the provider modules, the six-agent
roster, the two-mode provider form, the provider TUI frame, and the token-only
type ramp.
