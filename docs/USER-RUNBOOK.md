# peerforge-adverge-coding — Where things live (user runbook)

Status of the job: the eight-surface rail at the top shell; statusbar cell (live); Runs surface (/runs) for per-task state; Overview artefacts panel. pollMs perf budget is in Settings>Advanced (default 2000); a stalled engine looks like an idle UI — there is no explicit "still alive" pulse.
Results of the last run: surfaced per surface — artefacts + deliverables downloads on the Work surface; Quality surface invariant tables; Cost surface tables. There is no single /results destination yet.
Directive chat: n/a — directives flow through the orchestrator jobs, not a chat. The Help drawer lists topics; Advanced settings>Advanced is the expert config (raw effective-config JSON with expert-notice caveat).

Honesty caveats:
- Only source change this session: compact-density --pf-fs-micro 8.5px->9px (visible only at compact density; matches live spec's explicit 9px elsewhere). ENTIRELY a font-scope change; zero behavioural change.
- Spec fence copies were NOT touched — this repo has no spec fence on shell.css (spec md5s do differ live vs archive because of PART 377; shell.css is not spec-fenced; audit scripts in this repo are advisory, not blocking gates).
- Installed deb (9.10.15) lags repo; dist/peerforge-adverge-coding_9.10.16_*.deb is being built in background — verify before installing; install requires your own approval.
- Gate: scripts/verify_ui_contract.py --strict passes (this change).


## Task Tree mode, coordination and Swarm Activity (PART 433)

- **Swarm · Task Tree** is selectable from the Work composer, CLI (`adverge run --mode swarm_tasktree`),
  TUI composer and API. It runs one lead plus one or more helpers from selected harnesses using the saved
  agent plan roles (`lead`, `helper-1..N`) and harness provider/model routes. Configure team size and roles
  in Settings → Agents; each selected harness fills one role and choosing an already-used harness swaps the
  two slots. Set the role's provider/model route in Settings → Providers & routing; the routing table shows a
  Task Tree role column. An unrouted harness is refused before the coordination board is created.
- Run records live under `tasks/<id>/coordination/board.json` and `tasks/<id>/result.json`; accepted output is
  `final/verified_result.md`, incomplete or parked runs write `final/gap_report.md`. Stop (`cancel.requested`)
  is honoured at the next safe point; `resume` continues unlanded leaves. Status/stop/recovery read generic
  terminal result statuses (`completed`, `failed`, `exhausted`, `parked`, `cancelled`, `error`).
- Existing modes (`swarm_convergence`, `swarm_phased`, pattern/phase runs) use the same task-tree board by
  default; opt out per run with `session_config.coordination: false` or `{"task_tree": false}`.
- The layered action monitor defaults to `observe`; `action_monitor.mode: enforce` blocks matching prompts or
  argv before spawn (classifier errors fail closed), writes `.blocked.json` for a lead/tamper team block and
  parks the run for review. An offline report is written under `monitor/offline_report.json`.
- Wall-clock/call ceilings are operator-declared (`max_wall_seconds`, `max_agent_calls`); prompts receive
  `TIME REMAINING ...` at 0.25/0.5/0.75/0.9 thresholds and results record `budget`/`reminders`.
- Runs → Graph shows a bounded **Swarm Activity** panel from `/api/v3/runs/swarm-activity`; the same bounded
  data is available at `/api/v3/observability/swarm-activity` and `/api/v3/runs/swarm-map` (Live Swarm Map,
  with activity fallback when no graph/runtime units exist). Unreadable files are named, never shown as zero.
- The TUI Runs detail renders a **TASK TREE** lane (root, lead, helpers, landed/ready/max depth), mode-aware
  phase order from mode-plan flags and generic terminal statuses; parked/exhausted runs cannot be stopped.

See [`swarm_tasktree.md`](swarm_tasktree.md) and
[`learnings/swarm-team-scaling-learnings.md`](learnings/swarm-team-scaling-learnings.md).
