# STUB_REGISTER reconciliation (v9.10)

Generated from `design/specs/peerforge-adverge-v9.10-spec.md` by
`scripts/stub_register.py`. Regenerate after any spec edit; never
hand-edit the CSV.

## Definition of a hard stub site

A hard site is a line that is (a) inside a fenced **python** block
(`python`, `python-fragment`, `python-signature`,
`python-pseudocode`) and (b) executable at the stub position: it
raises `NotImplementedError` / `StubNotImplemented`, or it carries
an explicit `# STUB` / `# placeholder` marker on a `def` / `class` /
`return` / assignment line.

The fence state is computed with a CommonMark parser, so backticks
inside ASCII diagrams cannot flip the state. Lines that merely NAME
the exception (prose, tables, comments between fences) and regex
literals that *detect* stub markers are not sites.

## Computed counts

| Kind | Sites |
|---|---|
| declared-stub | 6 |
| interface-stub | 8 |
| **hard total** | **14** |
| soft placeholders (comment-only declarations) | 13 |
| rejected non-sites | 61 |

## By owning Part

| Part | Sites |
|---|---|
| 63 | 1 |
| 65 | 2 |
| 126 | 1 |
| 130 | 1 |
| 200 | 2 |
| 205 | 3 |
| 216 | 1 |
| 231 | 1 |
| 233 | 1 |
| 313 | 1 |

## Soft placeholders (declared in comments, not counted as hard sites)

These return a placeholder value but carry no hard callable contract.
They are enumerated so the register is not mistaken for a full census of
every unfinished behaviour.

| Line | Fence start | Text |
|---|---|---|
| 13877 | 13819 | # Stub: integrates with lab API when lab_in_the_loop=true |
| 13881 | 13819 | # Stub: delegates to prover when formal_proof.enabled=true |
| 18795 | 18704 | # StubNotImplemented. Returning simulated fixed scores as measured results is a |
| 18799 | 18704 | # This is a placeholder for actual agent execution  # STUB per Part 5.C.2 — tier3_live simulated scores  |
| 46662 | 46598 | # Placeholder: actual implementation would load from disk |
| 55229 | 55133 | # StubNotImplemented. Hardcoded samples are test-fixture data ONLY |
| 59418 | 59334 | # STUB per Part 130 Anthropic hostile referee — T-STUB-02, agent spawn not yet implemented |
| 76227 | 76151 | "skip_tests": []  # Placeholder for future |
| 76633 | 76618 | # Store in adverge/knowledge/positive/  # STUB per Part 5.C.2 — implement per Part 200; T-STUB-02 |
| 93681 | 93645 | # Placeholder for existing per-agent generation logic — preserved verbatim from v8.18 Part 9.2 |
| 99465 | 99421 | # Before: raise NotImplementedError → every Full-AC phase crashed before VERIFY |
| 101961 | 101939 | # Stub path (always available, CI-safe): |
| 131054 | 130991 | # Placeholder for lightweight LLM fallback (e.g., deepseek-v4-flash with low effort) |

## Rejected non-sites

| Line | Reason | Text |
|---|---|---|
| 3095 | outside-python-fence | \| `adverge/phases/cleanup.py` \| Part 9.x \| `raise NotImplementedError("adverge/phases/cleanup.py — STUB: |
| 3096 | outside-python-fence | \| `adverge/phases/adversarial_validation.py` \| Part 9.x \| `raise NotImplementedError("adverge/phases/adv |
| 3098 | outside-python-fence | \| `adverge/ledger.py` \| Part 5 \| `raise NotImplementedError("adverge/ledger.py — STUB: per Part 5.C; imp |
| 3099 | outside-python-fence | \| `adverge/core/contract.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/contract.py — S |
| 3100 | outside-python-fence | \| `adverge/core/mission.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/mission.py — STU |
| 3101 | outside-python-fence | \| `adverge/core/rollback.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/rollback.py — S |
| 3102 | outside-python-fence | \| `adverge/core/state.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/state.py — STUB: p |
| 3103 | outside-python-fence | \| `adverge/core/supervisor.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/supervisor.py |
| 3104 | outside-python-fence | \| `adverge/core/proposal.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/proposal.py — S |
| 3105 | outside-python-fence | \| `adverge/core/strategy.py` \| Part 63/Part 5 \| `raise NotImplementedError("adverge/core/strategy.py — S |
| 3106 | outside-python-fence | \| `adverge/subsystems/test_runner.py` \| Part 3.7 \| `raise NotImplementedError("adverge/subsystems/test_r |
| 3107 | outside-python-fence | \| `adverge/subsystems/canary_injector.py` \| Part 3.7 \| `raise NotImplementedError("adverge/subsystems/ca |
| 3108 | outside-python-fence | \| `adverge/subsystems/assertion_scorer.py` \| Part 3.7 \| `raise NotImplementedError("adverge/subsystems/a |
| 3109 | outside-python-fence | \| `adverge/subsystems/coverage_validator.py` \| Part 3.7 \| `raise NotImplementedError("adverge/subsystems |
| 3110 | outside-python-fence | \| `adverge/subsystems/isolation_engine.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/i |
| 3111 | outside-python-fence | \| `adverge/subsystems/stderr_filter.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/stde |
| 3112 | outside-python-fence | \| `adverge/subsystems/resource_profiler.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/ |
| 3113 | outside-python-fence | \| `adverge/subsystems/non_interruption_scheduler.py` \| Part 5.A \| `raise NotImplementedError("adverge/su |
| 3114 | outside-python-fence | \| `adverge/subsystems/failure_mode_filter.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystem |
| 3115 | outside-python-fence | \| `adverge/subsystems/goodhart_defense.py` \| Part 30 \| `raise NotImplementedError("adverge/subsystems/go |
| 3116 | outside-python-fence | \| `adverge/subsystems/champion_challenger.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystem |
| 3117 | outside-python-fence | \| `adverge/subsystems/invariant_checker.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/ |
| 3118 | outside-python-fence | \| `adverge/subsystems/red_before_green.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/r |
| 3119 | outside-python-fence | \| `adverge/subsystems/regeneration_detector.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsyst |
| 3120 | outside-python-fence | \| `adverge/subsystems/workflow_contract.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/ |
| 3121 | outside-python-fence | \| `adverge/subsystems/axelrod_arena.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystems/axel |
| 3122 | outside-python-fence | \| `adverge/subsystems/clean_session_runner.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsyste |
| 3123 | outside-python-fence | \| `adverge/subsystems/clean_room_verifier.py` \| Part 5.A \| `raise NotImplementedError("adverge/subsystem |
| 3124 | outside-python-fence | \| `adverge/knowledge/query.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/query.py — S |
| 3125 | outside-python-fence | \| `adverge/knowledge/group_experience.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/g |
| 3126 | outside-python-fence | \| `adverge/knowledge/episodic_memory.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/ep |
| 3127 | outside-python-fence | \| `adverge/knowledge/consolidator.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/conso |
| 3128 | outside-python-fence | \| `adverge/knowledge/release_gate.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/relea |
| 3129 | outside-python-fence | \| `adverge/knowledge/goal_gate.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/goal_gat |
| 3130 | outside-python-fence | \| `adverge/knowledge/benchmark.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/benchmar |
| 3131 | outside-python-fence | \| `adverge/knowledge/scaffolding.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/scaffo |
| 3132 | outside-python-fence | \| `adverge/knowledge/attribution.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/attrib |
| 3133 | outside-python-fence | \| `adverge/knowledge/eph.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/eph.py — STUB: |
| 3134 | outside-python-fence | \| `adverge/knowledge/exploration.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/explor |
| 3135 | outside-python-fence | \| `adverge/knowledge/gated_evolution.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/ga |
| 3136 | outside-python-fence | \| `adverge/knowledge/mda_proposer.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/mda_p |
| 3137 | outside-python-fence | \| `adverge/knowledge/multi_state_memory.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge |
| 3138 | outside-python-fence | \| `adverge/knowledge/skill_evaluator.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/sk |
| 3139 | outside-python-fence | \| `adverge/knowledge/voi_router.py` \| Part 46-49 \| `raise NotImplementedError("adverge/knowledge/voi_rou |
| 3170 | outside-python-fence | stub marker (e.g. `# STUB`, `# placeholder`, `credit_tracker_stub.py`) and |
| 51169 | outside-python-fence | **STUB clarification (Part 5.C):** The 45 `NotImplementedError` stubs are **intentional** — they ensure  |
| 81996 | outside-python-fence | **Stub contract (no hallucinated impl):** `Part 5.C` 45 interface stubs remain `raise NotImplementedErro |
| 99813 | outside-python-fence | \| `adverge/subsystems/jev_calibration.py` \| Part 234 \| `raise NotImplementedError("JEV-CALIBRATION-STUB  |
| 117177 | outside-python-fence | **`T-STUB-02`:** every 5.C.2 runtime stub is discoverable by grep of its declared marker (e.g., `# STUB` |
| 118874 | outside-python-fence | 2. Count reconciliation (stands; SUPERSEDES bare banner counts): Part 5.C (45 interface) + 5.C.2 (14 run |
| 118918 | outside-python-fence | \| Functional \| No `raise NotImplementedError` reachable on a default-on implemented path (call graph fro |
| 119941 | regex-literal | _ATW2_RE = re.compile(r"\b(NotImplementedError\|raise NotImplementedError\|\.\.\.\s*$)", re.MULTILINE) |
| 125391 | outside-python-fence | Every `NotImplementedError`, `# STUB`, bare-`pass`, and `...` body in a code fence maps to a `STUB_REGIS |
| 149727 | outside-python-fence | (O3) `adverge/isolation.py::enforce_workspace_permissions` is imported by 10 modules, each carrying a `# |
| 149798 | outside-python-fence | positions: 18 `# STUB` declaration markers and 9 `raise NotImplementedError` / |
| 149799 | outside-python-fence | `raise StubNotImplemented` bodies. The 45/14 split is not derivable from any |
| 149838 | outside-python-fence | grep -c 'score = 0.85 # Placeholder' design/specs/peerforge-adverge-v9.9-spec.md  # 0 |
| 149960 | outside-python-fence | (A5) claimed "27 code-position stub sites: 18 `# STUB` markers and 9 `raise` bodies". |
| 150048 | outside-python-fence | §5.C listed it as a `raise NotImplementedError` STUB and 10 modules carried |
| 150049 | outside-python-fence | `# STUB: must implement ... (P0-5)`; it was also called as `(ws, mode=0o700)`, which its |
| 150114 | outside-python-fence | real body replaces it; the 10 `# STUB: must implement ... (P0-5)` import markers are updated to the |

## Reconciliation against the spec's own claims

| Claim | Where | Computed reality |
|---|---|---|
| 88 declared STUBs (45 interface + 14 runtime) | banner timeline | 45+14 = 59 by its own arithmetic; 14 hard code sites exist |
| every stub is declared and register-gated | Part 309 | true only once this register exists; the register is generated, not asserted |
| doctor --stubs lists all 88 | PB.1 | the spec's check_stubs() body is itself a stub returning zeroed counters |
