
# Mode pools from the shell

`select_agents(..., mode=...)` narrows a session to a mode's pool. The pool lives in
`adverge/config.json`:

```json
{"modes": {"swarm_convergence": {"pool": ["a", "c"], "min_agents": 2}}}
```

Mode names accept every spelling documented in
[`MODE_NAMING.md`](MODE_NAMING.md): a block written under an older spelling or
an older `--mode` value is normalised on read, and an explicit pool write
stores the canonical `swarm_*` key. The dispatchable set comes from
`adverge/modes/registry.py` (`PORTED_MODES` has twelve entries here;
`NOT_PORTED_MODES` is empty). A selector renders `SELECTABLE_MODES`, the nine
AC ids (the opt-in `swarm_phased` and `swarm_tasktree` included); `swarm_batch`, `swarm_rsi` and
`swarm_system` are capability entries (PART 394) reached through
`adverge run --capability`, and a legacy `--mode` id
still runs with a capability-use record.

## Read it

    adverge modes
    adverge modes --json

```
MODE               MIN      POOL
swarm_convergence            2        a, c
swarm_solo              -        a, b, c
```

`-` means no minimum is declared; a pool that is not declared resolves to the whole roster.

## Change it

    adverge mode-pool swarm_convergence --agents a,c --min-agents 2

Three rules, each one a way the config and the resolver could disagree:

    roster order    ["c","a"] is stored as ["a","c"] — swarm_convergence assigns locks and critique
                    streams by position, so a click order would be a different run
    empty = unset   `--agents ""` deletes the pool and the minimum, returning the mode to
                    "the whole roster", so a roster that grows later is picked up
    min <= pool     `--min-agents` above the pool is refused, both numbers named, exit 2,
                    with nothing written

## Where the console reads modes

The console is a FastAPI web UI and serves `GET /api/v3/modes` (the AC selector and the
capability rows); Work renders its mode select from that route and the shared frontend
registry. Mode pools themselves are edited from the CLI (`adverge mode-pool`), not from a
web form; `doctor --modes` reports the registry-derived mode list plus the
`NON_MODE_MODULES` exemption for the resolver helpers.

Specification: PART 367 (`design/specs/peerforge-adverge-v9.10-spec.md`), INV-5348..5355,
CHK-895..902.
