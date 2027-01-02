# Harness lease and URL class — measured 2026-11-23 (PART 386)

Scope: `scripts/gpu_lease.py`, `adverge/phases/cli_harness.py`,
`adverge/phases/agent_spawner.py`, `adverge/config.schema.json`. Every result
below was observed on this machine.

## The defect

PART 385's lease covered the process's own HTTP call and was advisory for the
CLI harness child. `classify_url` also leased by port and by substring:

```
http://example.com:8000/v1        -> local   (wrong: remote)
https://strata.example.com/v1     -> heavy   (wrong: remote)
```

## The corrected class

Only a loopback host, the single-label service name `strata`, or a host named in
`PEERFORGE_GPU_LEASE_LOCAL_HOSTS` / `PEERFORGE_GPU_LEASE_HEAVY_HOSTS` takes a
lease. A remote host on 8000/8080/11434 is `None`; a dotted `strata` name is
`None`.

## The enforced harness lease

`cli_harness.lease_wrap` wraps `run_harness` and `run_in_worktree` when the
agent row declares `gpu_lease: local|heavy`:

```
python3 scripts/gpu_lease.py run --mode <mode> --timeout <s> -- <argv...>
```

Measured:

```
heavy held, declared local harness, timeout 1s -> exit_code 124, gpu_lease "local", marker absent
heavy released, same harness                 -> exit_code 0,   marker present
spawn_cli_agent(agent with gpu_lease=local)  -> meta.command[1] ends with gpu_lease.py,
                                                meta.gpu_lease == "local"
```

The config schema declares `gpu_lease` as one of `""`, `local`, `heavy`. A
declared lease whose module cannot be imported is a named error, not a silent
unlocked spawn.

## Shipped tests

* `tests/test_gpu_lease.py` (byte-identical in all five repositories).
* `tests/test_part386_spec.py` — the gate, the five-tree bytes, the schema, the
  harness path and the measured 124/0 sequence.

## Still not proven

* An undeclared harness that reaches a local endpoint is still outside the lock.
* The wrapper adds one Python process per leased turn.
* The five `gpu_lease.py` files are copies; the build does not fetch one
  artefact.

## Repro

```bash
cd peerforge-adverge-coding
.venv/bin/python -m pytest -q tests/test_gpu_lease.py tests/test_part386_spec.py
python scripts/gpu_lease.py status
```
