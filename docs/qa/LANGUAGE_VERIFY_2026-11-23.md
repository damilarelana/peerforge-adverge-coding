# Language-aware verification — measured 2026-11-23

PART 384 closes PART 383 §383.9 L1.

## What changed

`adverge/phases/materialize.py` keeps a non-Python single implementation at its
declared path, writes a Go test beside its package, and recognises JS/TS/Go/Rust
test fences by path, label and code shape. `adverge/phases/language_verify.py`
selects the toolchain from the primary implementation:

| language | tests | typecheck | lint |
|---|---|---|---|
| JavaScript | `node --test` | not applicable | ESLint when installed |
| TypeScript | `node --experimental-strip-types --test` | `tsc --noEmit` when installed | ESLint when installed |
| Go | `go test -cover ./...` | `go vet ./...` | not applicable |
| Rust | `cargo test --quiet` | `cargo check --quiet` | `cargo clippy -- -D warnings` |

A missing toolchain is `toolchain_missing:<tool>` and fails closed. A check that
did not run is `{ran: false, reason}`, never an exit 0.

## Evidence

```
tests/test_language_verify.py        9 passed  (JS and Rust executed locally;
                                                 TS ran tests with type stripping;
                                                 Go reported toolchain_missing)
tests/test_draft_materialize.py     18 passed  (Python path unchanged)
tests/test_part384_spec.py           9 passed
tests/test_part385_spec.py           7 passed
```

The live materializer proof from 2026-11-22 remains: `e2e-live-materialize-2`
passed pytest/coverage/mypy/ruff with a Python draft. The language path is
covered by real Node 22 and cargo 1.99 runs, not mocks.
