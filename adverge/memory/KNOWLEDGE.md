# KNOWLEDGE.md — declarative facts about this system

These are facts a drafting agent may rely on without re-deriving them.

## K-01 Pipeline shape
GENERATE → CRITIQUE → REVISE → VERIFY, at most three rounds. Convergence needs
every gate green and no new objections. At the ceiling the scored tiebreaker
(40% tests, 25% line coverage, 20% branch coverage, 15% complexity) picks the
winner even if it fails.

## K-02 Isolation
Each agent has its own workspace (mode 0700). An agent never critiques its own
draft and never sees another agent's revision.

## K-03 Verification is the judge
pytest (exit 0), coverage (line ≥ 0.80, branch ≥ 0.70), canaries (all must
fail), mypy --strict, ruff, radon (< 15), assertion strength (≥ 2.5), dead code
(≤ 5 lines). A canary that passes means the draft failed: it accepted a false
claim.

## K-04 State is files
`tasks/<id>/execugraph.json` is the authoritative phase record;
`ledger/stages/<id>.jsonl` is the append-only audit chain;
`tasks/<id>/cost.json` is the spend record. There is no hidden database of run
state.

## K-05 Modes
Exactly ten: swarm_solo, swarm_relay, swarm_convergence, swarm_sidekick, swarm_verifier,
swarm_sequential,
swarm_reviewer, swarm_batch, swarm_rsi, swarm_system. A tenth registered mode is a build
error.