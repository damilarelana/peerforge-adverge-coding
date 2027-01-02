# CONSTRAINTS.md — machine-checkable restrictions

Every line here is enforced somewhere in code. A constraint without an owner is
prose, and prose is not a constraint.

- **C-01 FREEZE-1.** No change to GENERATE, CRITIQUE, REVISE, VERIFY,
  convergence, or tiebreaker weights may be introduced by a feature. Owner:
  `adverge/modes/_common.py`, `adverge/convergence.py`.
- **C-02 Ten modes.** `MODES` has ten keys (the ninth legacy set plus `swarm_sequential`); `doctor --modes` asserts the
  on-disk mode modules match. Owner: `adverge/orchestrator/__init__.py`,
  `adverge/doctor.py`.
- **C-03 Agent purge.** No removed identifier and no backend other than
  `deepseek-v4-flash` may appear in the pool. Owner: `validate_pool`.
- **C-04 Information barriers.** No self-critique; revisions cannot read peer
  revisions. Owner: `adverge/phases/critique.py`, `workspace.py`.
- **C-05 Human-owned configuration is read-only.** An unreadable required file
  stops the run with `PREFERENCES_UNREADABLE`; defaults fill absent keys only.
  Owner: `adverge/config_loader.py`.
- **C-06 Writes need acknowledgement.** A local return is not a confirmation.
  Owner: `adverge/obs/contracts.py`.
- **C-07 Budget stop is visible.** `BUDGET_STOPPED` is a terminal state, never
  reported as completed. Owner: `CostTracker`, `budget_status`.
- **C-08 No semantic AST scoring.** Quality is measured by tools and canaries,
  not by an AST heuristic with magic weights.