# Mode naming and aliases (normative)

This page supersedes [`modes/RENAME_MAP.md`](modes/RENAME_MAP.md) as the
normative statement of mode names. The map remains the migration appendix.

Two files define the contract; neither is generated and neither is edited by
consumers:

- `adverge/modes/aliases.py` — the byte-identical cross-repo spelling map.
- `adverge/modes/registry.py` — which canonical ids *this* harness dispatches.

## Canonical ids

Twelve ids are defined by the shared label table. All twelve are ported and
dispatchable by the coding harness; `NOT_PORTED_MODES` is empty. The **AC
selector** is `SELECTABLE_MODES`, the nine `ac` ids (PART 394 plus the opt-in
AMS phased mode and the selectable task-tree mode); `swarm_batch`, `swarm_rsi` and `swarm_system` are integral
capabilities, reached through
`adverge run --capability {batch,rsi,system}`. A legacy capability id on
`--mode` still runs and records `CAPABILITY_NOT_AC_MODE`. `swarm_sequential`
shipped in PART 379 on the CLI-harness spawn path
(`cli_harness.run_in_worktree` + `agent_spawner.spawn_cli_agent`, cwd = the step
worktree) and its chain runner lives in `adverge/runner/chain.py`.

A chain step takes one of two spawn paths, in this order:

- **`exec` (preferred):** the roster row declares a non-empty `exec` argv; it is
  run as a supervised process with the prompt appended as its last argument.
- **`command` (shipped schema):** the row declares no `exec` but a non-empty
  `command` shell string. It is run as `/bin/sh -lc <command>` with the prompt
  written to its **stdin**, cwd = the step worktree, persistent workspace,
  process-group deadline. This is the shape `adverge/config.json`,
  `adverge/agents.yaml`, and the documented schema declare. `exec` wins when a
  row declares both.

The step record, the `seq.json` launch snapshot, and the health record name the
path that ran (`spawn_mode: "exec" | "command"`). The command path cannot make
an interactive CLI consume stdin: a harness that ignores its stdin is bounded by
the step timeout, which kills the process group. That is a stated limitation, not
an assumption that every CLI reads a prompt from stdin.

| Canonical id | Long label | Short | Ported |
|---|---|---|---|
| `swarm_solo` | Swarm · Solo | Solo | yes |
| `swarm_relay` | Swarm · Relay | Relay | yes |
| `swarm_convergence` | Swarm · Convergence | Convergence | yes |
| `swarm_sidekick` | Swarm · Sidekick | Sidekick | yes |
| `swarm_verifier` | Swarm · Verifier | Verifier | yes |
| `swarm_reviewer` | Swarm · Reviewer | Reviewer | yes |
| `swarm_batch` | Swarm · Batch | Batch | yes |
| `swarm_rsi` | Swarm · RSI | RSI | yes |
| `swarm_system` | Swarm · System | System | yes |
| `swarm_sequential` | Swarm · Sequential | Sequential | yes (runner, PART 379) |
| `swarm_phased` | Swarm · Phased | Phased | yes (opt-in, not the default; PART 488) |
| `swarm_tasktree` | Swarm · Task Tree | Task Tree | yes (PART 433; lead/helper task tree) |

`swarm_phased` is the opt-in AMS structure: **explore apart, prove together,
judge independently; bounded retry from an archived state.** It is not the
default, and no existing mode's default behaviour changes. It also takes a
`pattern` setting — `general` is the default, a task-specific catalogue entry
(`review_a_draft`, `prepare_meeting_minutes`, `create_an_image`,
`write_a_story`) is opt-in by name, and `auto` opts in to choosing the pattern
from the detected work kind.

`swarm_tasktree` is the selectable lead/helper task-tree mode (PART 433). It
uses the coding harness's roster harnesses, saved agent plan (dynamic `lead` +
`helper-1..N` role slots) and provider/model routes; explicit `lead`/`helpers`/
`agents` configuration remains compatible. The `task_tree`, `task-tree` and
`tasktree` spellings normalise to `swarm_tasktree`. See
[`swarm_tasktree.md`](swarm_tasktree.md).

`swarm_*` is the only form ever written to config, receipts, task data, URLs
and APIs. Display labels (`Swarm · Sidekick`) are for humans and are never a
value. The service reads the long labels from `MODE_LABELS`; the browser
registry mirrors them so both render the same text.

## Accepted spellings

Every separator (`-`, `.`, `/`, whitespace) folds to `_`, casing is ignored,
and the bare form drops the `swarm_` prefix. Unknown names pass through so the
caller can report them rather than silently run a default.

| Accepted | Canonical |
|---|---|
| `swarm_solo`, `swarm-solo`, `swarm solo`, `SWARM_SOLO`, `solo` | `swarm_solo` |
| `swarm_relay`, `relay`, `partial_ac` | `swarm_relay` |
| `swarm_convergence`, `convergence`, `full_ac` | `swarm_convergence` |
| `swarm_sidekick`, `sidekick`, `main_sidekick_ac`, `sidekick_ac`, `main_sidekick`, `main sidekick` | `swarm_sidekick` |
| `swarm_verifier`, `verifier`, `llm_verifier_ac`, `llm_verifier`, `LLM-Verifier` | `swarm_verifier` |
| `swarm_reviewer`, `reviewer`, `reviewer_ac` | `swarm_reviewer` |
| `swarm_batch`, `batch`, `batch_ac` | `swarm_batch` |
| `swarm_rsi`, `rsi`, `rsi_ac` | `swarm_rsi` |
| `swarm_system`, `system`, `system_ac` | `swarm_system` |
| `no_ac`, `noac`, `No AC` | `swarm_solo` |
| `swarm_tasktree`, `swarm-task-tree`, `task_tree`, `task-tree`, `tasktree`, `Task Tree` | `swarm_tasktree` |

The full legacy→canonical table, including the identifiers that persist in
fenced artefacts, is in [`modes/RENAME_MAP.md`](modes/RENAME_MAP.md).

## Where normalisation happens

- **Config reads** (`adverge/config_loader.py`) normalise the top-level `mode`
  and every key under `modes` in memory. Files are not rewritten on read.
- **Dispatch** (`adverge/lib.py`, `adverge/orchestrator/`) normalise the mode
  before the run is written or executed, so `session_config.json` stores the
  canonical id.
- **Service ingress** (`gui/backend/main.py`) normalises `mode` and
  `session_config.mode` before queueing.
- **Mode pools** (`adverge/modes/pool.py`) resolve any stored spelling to the
  canonical block; an explicit write stores the canonical key.
- **Run-list and ledger readers** normalise each row's mode before returning
  it, so links and counts never mix spellings.
- **CLI and doctor** take `PORTED_MODES` from the registry, not a literal
  table; `--mode no_ac` is accepted and validated in canonical form.
- **GUI hash routes** map every accepted spelling to its canonical route. An
  unknown work sub is an explicit not-found, never a silent fallback to
  Convergence.

## Refusals

`registry.refusal_for(name)` returns `None` for a dispatchable mode, otherwise
a structured refusal used by the API, the orchestrator and the CLI:

| Code | Meaning |
|---|---|
| `MODE_NOT_PORTED` | A defined mode this harness does not implement. Empty for this repo. |
| `UNKNOWN_MODE` | Not a mode at all (typo or stale config). |

The refusal names the supported set; it never substitutes a different mode.
