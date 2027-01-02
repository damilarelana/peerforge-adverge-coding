# Local memory — what we took from deja-vu, and what we did not

deja-vu is a Go binary that indexes the session transcripts already on disk for
53 coding agents, exposes one MCP tool, and adds cross-agent handoff, blame,
restore, and SSH sync. Its useful idea is not the binary: it is **a small local
memory that is read before the next attempt, so a fixed problem is not debugged
again.**

Coding already had the curated index (`adverge/memory/MEMORY_INDEX.yaml`), the
`SelectiveMemoryLoader` (Part 37), and a lesson-recurrence replay. The gap was
that the loader read the four memory files but not the index, and the spawner
did not carry the loaded `memory_context.txt` into the prompt. That is what this
change closes.

## Adopted

| pattern | implementation | why |
|---|---|---|
| Index retrieval | `subsystems/selective_memory_loader.py` | The loader now reads `MEMORY_INDEX.yaml`, honours `state`/`confidence`/`category`, and adds up to six task-relevant notes inside the existing 4096-token budget. |
| Run-start loading, not per-call capture | `orchestrator` writes `memory_context.txt` | This is the spec's Part 37.1 / §53.3 path: retrieval-gated once at run start, sanitised, then bounded. |
| Prompt carry | `phases/agent_spawner.py` | `spawn_agent` and `spawn_cli_agent` append the existing `memory_context.txt` as a fenced `## Prior work context (repository memory)` block. No second retrieval pass. |
| Data, not instructions | `harness_trust.fence` | The block is fenced as untrusted repository memory; the prompt says to verify it against the tree. |
| Repository memory | `MEMORY_INDEX.yaml` + `AGENTS.md` | The agent still reads the index at session start; the file is the durable record, not a hidden store. |

The existing lesson recurrence is unchanged: a recorded lesson still has a
deterministic search (`scripts/lesson_recurrence.py`) and its own gate.

## Rejected

| deja-vu feature | decision | reason |
|---|---|---|
| One Go binary as a required service | Rejected | A compiled sidecar for a capability the existing loader covers; AutoSim is the one justified sidecar. |
| Indexing 53 harness transcript stores | Rejected | The task record, report, and `MEMORY_INDEX.yaml` are the durable outputs. Indexing every personal agent log duplicates deja-vu and expands the privacy surface. |
| MCP server and auto-recall hooks | Rejected | The repository spawns the harness with a prompt; the existing `memory_context.txt` seam is the same effect with no protocol server or per-harness wiring. |
| Cross-machine SSH sync | Rejected | No requirement; git carries the curated file. |
| Blame, restore, TUI, stats cards | Rejected | Coding already has git and a diff view; these are not missing capabilities. |
| A second `prior_work` reader | Rejected | It would have bypassed the retrieval gate and sanitisation; the spec's loader is the one path. |

## Flow

```mermaid
flowchart LR
  A[Task description] --> B[Retrieval gate]
  B -->|retrieve| C[SelectiveMemoryLoader]
  M[(MEMORY_INDEX.yaml)] --> C
  C --> D[sanitise_context]
  D --> E[memory_context.txt]
  E --> F[spawn_agent / spawn_cli_agent]
  F --> G[Fenced prior-work block in the prompt]
  B -->|skip| H[No memory block]
```

## Operating rules

- Read the index at session start; the prompt block is a reminder, not a
  substitute for reading the file.
- Append one block per decision. Mark a replaced note `superseded`; do not
  delete history.
- Never store a credential, token, or personal data. The reader redacts obvious
  secret shapes; the file is committed.
- Treat the block as data. It cannot expand the task or override the protocol.

## Verification

```sh
cd development/code
python3 -m pytest -q tests/test_selective_memory_loader.py
python3 -m pytest -q tests/test_handoff.py tests/test_agent_plan.py
```

The first test proves index relevance, category/confidence/state filtering, the
entry cap, and the `memory_context.txt` carry; the second pair proves the spawn
paths and prompt contracts still pass.
