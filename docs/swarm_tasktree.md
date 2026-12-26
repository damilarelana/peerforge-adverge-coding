# Swarm · Task Tree (`swarm_tasktree`)

`swarm_tasktree` is a selectable AC mode in which one **lead** and one or more
**helpers** coordinate through five shared tables and a bounded task tree. It
adapts the workflow of the multi-agent team-scaling study to this harness's own
roster harnesses, provider/model routes and agent plan. No model, provider or
harness name from the study is configured or hardcoded.

## Roles and the five tables

`adverge/swarm/task_tree.py` (`TaskBoard`) is stdlib-only over the existing
`adverge/swarm/blackboard.py` transport. It provides:

| Table | Writer(s) | Purpose |
|---|---|---|
| `announce` | lead, harness | Lead orders and time-remaining reminders |
| `assign` | lead | Latest helper assignment per helper |
| `notes` | lead, helper | Progress and honest failure notes |
| `subtasks` | lead, helper | Task-tree add/split/claim/release operations |
| `landed` | lead, helper | Landed receipts with evidence and roll-up flag |
| `control` | lead | Pause/resume control records |

A helper cannot announce, assign or control. A task tree is bounded by depth
(default 10), node count (4096) and children per split (64). Leaves are claimed
with expiring leases; an expired claim becomes ready again; the first live claim
wins. A split parent is a container and rolls up to landed only when every child
has landed. Helpers may split an oversized task they own; a landed task is never
split or reopened implicitly. The board is data: it never spawns an agent and
writes only its own snapshot.

## Selecting agents, roles and routes

The mode uses the coding harness's saved AC agent plan
(`adverge/agent_plan.py`). With no explicit role configuration, the resolver
assigns dynamic slots **one lead + helper-1..helper-N-1** over the selected
harness roster in roster order. `min_agents` is the Task Tree team size and must
be at least 2.

Settings → Agents shows the team size, lead/helper role selects and a per-role
provider/model route preview. Choosing a harness already used in another slot
swaps the two slots, so each selected harness fills exactly one role. Invalid
role names, duplicate harnesses, out-of-range slots, roles outside the
selection and teams with fewer than two harnesses are refused before dispatch
(and on save the config file is left byte-identical). The routing table in
Settings → Providers carries a Task Tree role column with a link to role editing.

Before the coordination board is created, each harness resolves its provider and
model route through `adverge/routing/ac_routing.py` and the provider store. An
unrouted harness is refused with `tasktree_route_unavailable` and a pointer to
Settings → Providers & routing. Explicit `lead`/`helpers` or `agents`
configuration remains supported for advanced direct-call use and tests.

## Running the mode

- The lead announces the goal, plans statements (or accepts
  `modes.swarm_tasktree.statements`), splits the root and assigns helpers.
- Helpers claim ready leaves, return `RESULT: ...`, `NOTE: ...` or
  `SPLIT: child 1 | child 2`, and land finished work with an evidence artifact
  under `tasks/<id>/task_tree/results/`.
- The lead is consulted every `lead_review_every` helper calls (default 4) to
  announce, reassign or split; it writes the final synthesis from landed work.
- Budgets are explicit: `max_calls` (default 32), optional
  `max_wall_seconds`; one-shot `TIME REMAINING` reminders at 0.25/0.5/0.75/0.9
  are appended to prompts and mirrored onto the board. An unarmed budget reports
  `unarmed`, not unlimited.
- The layered action monitor runs around every completion call. In `enforce`
  mode a lead or monitor-tamper block is team-scoped: `.blocked.json` is written
  and the run parks (`status: parked`, `requires_decision: true`) for human
  review. A helper block refuses that member's call and records the refusal.
- An operator stop marker (`cancel.requested`) halts the loop at the next safe
  point and records `status: cancelled`.

## Result shape and persistence

The mode writes `tasks/<id>/coordination/board.json` after every mutation,
`tasks/<id>/result.json`, and a final artifact:
`final/verified_result.md` when every task landed, otherwise
`final/gap_report.md`. `result.json` carries mode, status, verdict, agent plan,
role/lead/helper identities, routes, task-tree progress/tree, coordination
summary, budget/reminders, action-monitor summary and final output path.

`resume: true` (or session `resume_from_handoff`) reloads the persisted board and
continues unfinished leaves. Status/result/stop/recovery routes read the generic
terminal result statuses (`completed`, `failed`, `exhausted`, `parked`,
`cancelled`, `error`); `parked` maps to a blocked lifecycle and `exhausted` to a
partial terminal state for stop and recovery decisions.

## Existing modes and coordination

`adverge/orchestration/task_coordination.py` (`TaskTreeRun`) integrates the same
board into existing modes default-on with an explicit opt-out
(`session_config.coordination: false` or
`{"task_tree": false}`): `swarm_convergence` stages, `swarm_phased`,
`PatternRunner` calls and `PhaseRunner` calls claim leaves under phase nodes,
land successful work and record failures honestly as notes/releases. It persists
`coordination/board.json`, mirrors budget reminders, and never changes a mode's
phases, topology, gate or acceptance decision. Coordination failures are bounded
and reported in a result `coordination` block.

## Safety boundary

`adverge/integrity/action_monitor.py` has two layers:

- `PreSpawnMonitor` (modes `off`, `observe` default, `enforce`) scans the exact
  outgoing prompt and argv with deterministic rules, supports an injected
  classifier, fails closed on classifier error in enforce mode and contains by
  team (lead/tamper) or member.
- `OfflineMonitor` reviews durable records after the run, correlates the same
  rule match across two or more agents and writes a bounded
  `monitor/offline_report.json`.

It does not inspect tool calls inside an external CLI harness: that needs a
harness-level sandbox/proxy. The existing bwrap sandbox, workspace snapshots,
harness-trust policy and violation ledger remain the filesystem/process controls.
Helper calls are sequential in this build; parallel helper scheduling is outside
the mode body.

## Observability

`adverge/observability/run_record.py`, `swarm_activity.py` and `swarm_map.py`
normalize all ported modes: engine `agent_attempts`, sequential `steps`,
phased/pattern reports and `phase_calls`, pattern `calls`, task-tree attempts and
nested invocation records under `seq/`, `phases/` and `pattern/`. The Live Swarm
Map falls back to activity when a mode records no graph/runtime units; unreadable
files are named in `unreadable`, never rendered as zero. The backend exposes
bounded read-only routes `/api/v3/runs/swarm-activity`, `/api/v3/runs/swarm-map`
and `/api/v3/observability/swarm-activity`; the Runs Graph view renders the
bounded Swarm Activity panel. The coding TUI renders a TASK TREE lane, mode-aware
phase order from mode-plan flags, and generic terminal statuses.

## Diagrams

- Mermaid `flowchart`: [`docs/diagrams/swarm-coordination-safety.mmd`](diagrams/swarm-coordination-safety.mmd)
- Mermaid `flowchart`: [`docs/diagrams/swarm-tasktree-role-routing.mmd`](diagrams/swarm-tasktree-role-routing.mmd)
