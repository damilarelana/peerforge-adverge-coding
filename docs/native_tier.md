# The native tier: one ABI, six crates, three binaries, and a Python twin for every call

The product is a Python daemon. This tier exists because four costs are not
arithmetic but concurrency: SQLite work done while holding the GIL, pure-Python
graph and grouping loops over 10⁴–10⁵ records, SSE generators inside the pipeline's
own asyncio loop, and provider discovery that walks providers one page at a time.
Rust fixes those four. Everything else the earlier plans proposed — a PyO3
interpreter, a Go tier, a 3D visualiser — is absent from this build or measurably
not worth a boundary, and is retired in the plan's own ledger.

**Python drives, the native tier computes, Python verifies.** Nothing native decides
whether a result is acceptable.

## What is built

| Crate | Artefact | Replaces | Live in the tree? |
|---|---|---|---|
| `peerforge-abi` | `libpeerforge_abi.so` | the boundary itself (`PfBuf`, envelope, guard) | — |
| `peerforge-trace` | `libpeerforge_trace.so` | `TraceDB` writes/reads | **yes** — native when the artefact loads, `sqlite3` otherwise |
| `peerforge-pattern` (not delegated: slower at every measured size) | `libpeerforge_pattern.so` | `pattern_observatory.analyzer.analyse` ranking | **yes** — validation stays in Python |
| `peerforge-canon` | `libpeerforge_canon.so` | draft fence scan | **yes** — `_fenced_blocks` (raw-text boundary) |
| `peerforge-graph` | `libpeerforge_graph.so` | swarm `signature`/`report`/`analyse` | **yes** — all three, parity-tested |
| `peerforge-embed` | `libpeerforge_embed.so` | blind-spot embedding | **yes** — `_embed`; the file walk stays Python |
| `peerforge-spawn` | `libpeerforge_spawn.so` | Part 9.0 harness lifecycle (`exec` agents) | **yes** — `cli_harness`; deadline, group kill, 0700 workspace. The `swarm_sequential` chain deliberately stays on the Python process-group supervisor for both spawn paths (`exec` and `command`-stdin), because this crate's loader writes into the parent cwd |
| `pf-cli` | `pf-cli` | the CLI's GET transport (`get <path>`) | **yes** — `_request`, same payload, Python rendering kept |
| `pf-stream` | `pf-stream` | the `events.jsonl` tail (read/split/parse) | **yes** — `stream_events`; frames, `seq` and heartbeat stay Python |
| `pf-matrix` | `pf-matrix` | bounded provider discovery | built and proven equal to `discover_models`; swap deferred on the key handoff |

Every delegation above is proven value-identical to its twin by a test that runs both
and compares, so no swap lands on a guess. `spawn` has no tree caller, and the three
binaries are installed but not wired; both are stated in the spec's gap register.

## The rules

- **Every call has a Python twin, and the twin is the default.** `PEERFORGE_NATIVE=0`
  disables the tier for one process; a missing or refused artefact disables it for
  that crate. The switch is read per call, so no restart is needed.
- **The handshake comes first.** Each crate exports
  `peerforge_abi_version_<crate>() -> u32`; the loader calls it before anything else
  and refuses on a mismatch (`ML_ABI_MISMATCH`).
- **One free site.** Rust allocates the buffer, `peerforge_free_buf` frees it, and
  `adverge/native/envelope.py` is the only Python module allowed to call that.
- **Pins are checked on load.** `adverge/native/manifest.json` carries a SHA-256 per
  artefact; a mismatch is `ML_SHA_MISMATCH` and refuses the library.
- **The GIL is released, not held.** Libraries open with `ctypes.CDLL` (never
  `PyDLL`), and the caller's lock bounds concurrency exactly as the Python path did.
- **No surface is added.** No endpoint, verb, panel or navigation entry. The three
  binaries sit beside the shipped ones.

## Building it

```bash
make native        # cargo build --release --locked, then copy into native/dist
make manifest      # write adverge/native/manifest.json (sorted, LF, sha256 per file)
make verify        # re-check the pins
python3 -m pytest tests/test_multilang.py
```

A host with no Rust toolchain skips all of this and keeps the Python
implementations: `tests/test_multilang.py` runs its contract half and skips its
parity half with a stated reason. The `.deb` builds with or without `native/dist`;
when it is present the artefacts install under `/usr/lib/peerforge/native/`.

`rust-toolchain.toml` asks for **stable** rather than pinning 1.85: the resolved
TLS stack needs rustc ≥ 1.88, and a pin below the dependency floor fails before the
workspace compiles. The code's own minimum is stated once, in `Cargo.toml`'s
`rust-version`.

## Where the tier stops

`adverge/modes/swarm_convergence.py` (frozen) and `adverge/convergence.py` are unreachable
from native code. Nothing in the tier decides a verdict, a convergence or a tie;
it produces the bytes a Python verifier would have produced.

## Cost gates: a port must be cheaper than the Python it replaces

The FFI envelope costs 10-19 us per call, so a delegation that saves less than that is a
regression however fast the Rust body is. Measured against each Python twin:

| delegation | small input | large input | gate |
|---|---|---|---|
| `canonicalize._fenced_blocks` | 9.5 us native / 1.7 us python | 0.2 ms / 1.0 ms (6.0x) | 32,768 bytes |
| `structural_convergence` + `swarm_graph` | 11.1 us / 1.1 us | 0.3 ms / 0.9 ms (2.9x) | 65,536 bytes |
| `pattern_observatory.analyse` | 19.4 us / 1.3 us | 1.1 ms / 0.2 ms (0.2x) | not delegated |

`pattern_analyse` lost on algorithm, not language: the Python walk handles tens of rows in
microseconds, and the crate re-implements the slower shape. Its crate and parity test stay;
the call site answers in Python, with the numbers in the comment.

Below a gate the wrapper returns `None` - the same contract callers already had for a
missing library - so no call site changed. A parity test proves the value and says nothing
about the cost, which is why `tests/test_multilang.py` asserts the gate from both sides:
declined below, byte-identical above.
