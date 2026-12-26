# Multi-agent team-scaling study learnings (neutral adaptation)

This note records what the coding harness adopted from a published multi-agent
team-scaling study. The study is referenced neutrally: no model, provider or
harness name from the study is configured, hardcoded or required by this tree.

## What the study reported

- **Coordination is part of the work.** A lead and helpers working from shared
  tables (orders, assignments, notes, subtasks and landed receipts) survived
  long tasks better than an unstructured team, especially when helpers split
  oversized pieces and landed evidence as they went.
- **Task trees beat ad-hoc lists.** A bounded tree of claimable leaves with
  leases made progress visible and let a lead reassign or split stalled pieces.
- **Time-aware prompts matter.** Monotonically increasing time-remaining
  reminders (for example at a quarter, half, three quarters and ninety percent of
  the wall-clock budget) helped agents keep working on hard pieces instead of
  abandoning them early. Reminders are data; they never change the budget itself.
- **Safety is layered.** Sandboxes and workspace controls constrain process and
  filesystem actions; a real-time pre-spawn monitor can block an outgoing action
  in enforce mode; an offline monitor can correlate the whole team's recorded
  actions after the fact.
- **Observability must be mode-neutral.** A run's activity should read the same
  way regardless of which swarm mode produced it.

## How this tree applies them

| Learning | Coding implementation | Boundary |
|---|---|---|
| Five-table task tree | `adverge/swarm/task_tree.py` over `adverge/swarm/blackboard.py` | stdlib data primitive; no spawning |
| Existing-mode coordination | `adverge/orchestration/task_coordination.py` (default-on with explicit opt-out) | observational; never changes phases/topology/gate |
| Lead/helper AC mode | `adverge/modes/swarm_tasktree.py` with dynamic `lead`/`helper-N` agent plan roles | coding roster harnesses and provider routes only |
| Layered monitor | `adverge/integrity/action_monitor.py` wired into `adverge/phases/agent_spawner.py` and task-tree mode | prompt + argv only; no internal CLI tool interception |
| Time reminders | `adverge/budget/limits.py` wired into task-tree mode and `swarm_phased` | armed only on operator ceilings; one-shot thresholds |
| Mode-neutral activity/map | `adverge/observability/run_record.py`, `swarm_map.py`, `swarm_activity.py` | bounded read-only projections; unreadable named |

## Boundaries kept honest

- External harness tool actions are not inspected beyond the outgoing prompt and
  argv; the process/filesystem boundary remains the bwrap sandbox, workspace
  snapshots and harness-trust policy.
- Helper calls are sequential in this build; parallel helper scheduling is not
  claimed.
- The study's reported results are not local measurements. Any local quality or
  scaling claim must be measured in this repository.
- The layered monitor defaults to `observe`; enforcement is an explicit operator
  configuration. Classifier errors fail closed only when enforcement is armed.
