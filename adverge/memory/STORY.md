# STORY.md — why this repository exists, in order

1. **The problem.** A single stochastic generator produces plausible code with
   no verification and no memory. Correctness comes from structured
   disagreement between harness-diverse agents, not from one smarter prompt.
2. **The loop.** Agents cycle through GENERATE, CRITIQUE, REVISE, VERIFY until
   convergence, with deterministic tooling as the judge. Roles rotate; no agent
   owns a phase.
3. **The barriers.** Agents must not see what would let them tailor tests to
   code. Isolation is enforced by the filesystem, not by instruction.
4. **The record.** Every transition lands in an ExecuGraph; every round lands in
   an append-only ledger. A claim without a command is an opinion.
5. **The build.** This tree is the v9.10 application: engine, service, shell,
   and the tooling that proves the specification's own claims.