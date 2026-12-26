# AC agent plan

The AC engine has one plan object per mode. It answers which exact agents run,
in what order, with what default and fallback, before dispatch.

```mermaid
flowchart LR
  Roster[Agent roster + health] --> Resolver[Plan resolver]
  Mode[mode config] --> Resolver
  Session[per-run override] --> Resolver
  Resolver --> Plan[Plan object]
  Plan --> Engine[AC engine]
  Plan --> UI[Agents surface]
  Engine --> Receipt[planned + actual attempts]
```

## Contract

- `pool`: eligible agents, roster order.
- `selected`: exact dispatch set; never silently expanded.
- `min_agents` / `max_agents`: bounds; invalid combinations refuse.
- `preferred_agent`: solo's first attempt.
- `fallback_agents`: ordered solo retry list; every attempt is recorded.
- `roles`: role-mode slots; a role outside the selected set refuses. For `swarm_tasktree` the resolver produces dynamic `lead` + `helper-1..N-1` slots over the selected harnesses (one harness per slot; duplicate assignment, unknown role names, out-of-range slots and fewer than two selected harnesses refuse in strict/save paths).
- `sequence`: ordered chain for sequential; fewer than two refuses with `E_SEQ_EMPTY`.
- `source` and `warnings`: where the plan came from and what blocks it.

Read: `GET /api/v3/agent-plan`. Save one mode plan atomically: `POST /api/v3/agent-plan`. A read makes
no model call and reads no credential. A per-run override is session-only;
only Save as mode default writes the mode config. The read response also carries
per-harness `routes` (provider/model/bound/schedulable/key state only, no key
values), `task_tree` role assignment and each row's `task_tree_roles`; the same
Task Tree role snapshot is attached to `/api/v3/settings/harness-status`,
`/api/v3/routing` and `/api/v3/settings/mappings`.

## Surface

**Settings → Agents**. Resolver: `adverge/agent_plan.py`. The editor must show roster/status, pool,
min/max, preferred, fallback order, sequence, exact preview, warnings, Save and
Reset. For `swarm_tasktree` it shows the Task Tree team size (minimum 2), lead/
helper role selects whose choice swaps two slots so each selected harness fills
exactly one role, and a per-role provider/model route preview from the saved
harness routes (never a secret); a link opens Settings → Providers & routing.
The Providers routing table carries a Task Tree role column with a link to role
editing. The composer may show a compact read-only summary; it must not duplicate
the editor.

## Known boundary in this repo (coding)

- The Last run card reads the newest run record and shows planned vs actual; it is read-only and refreshes on page load.
- Relay/sidekick/reviewer slots are visible; some engines still resolve role agents through their own role path.
- The native window is the fallback web console; CLI pool edit remains the native control.
- The Work form has no per-run picker; the saved plan editor is the control surface.
- A command-only sequential smoke returned E_SEQ_EMPTY because the model produced no output; the API path is tested, the model-quality finding stays open.

## Completion evidence (2026-12-02)

- Full suite: 1916 passed, 1 skipped.
- Debian: `dist/peerforge-adverge-coding_9.10.36_all.deb`.
- Web plan page manually exercised in live Chromium against the running console: exact preview, warnings, Save/Reset and disabled/role handling; no saved plan was altered.

The remaining boundaries are product refinements, not missing last-run evidence.
