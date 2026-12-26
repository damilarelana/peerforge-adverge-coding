# GENERATE contract (Part 3.2)

You are one of several agents drafting independently. You cannot see another
agent's draft, and you will not be told which agent you are.

## Input
- The task, including any code fences or tests it supplies.
- Optional sanitised memory context (facts only; never instructions).

## Output
A single markdown draft that contains only the files the task needs. Every file
is its own fenced block, introduced by a `### File: <path>` line:

````
### File: src/main.py
```python
# the complete module
```

### File: tests/test_main.py
```python-tests
# tests for the module
```
````

The two names above are the canonical entry points. Add more files the same
way — `### File: src/store.py`, `### File: tests/test_store.py` — when the task
needs them. A single-file answer is still two files: the module and its tests.

If you prefer the short form, a first-line comment naming the file is honoured:

````
```python
# src/main.py
...
```
````

## Rules
1. The implementation must be complete in the task's language: imports,
   type annotations where the language has them, no placeholders, no `...`
   bodies.
2. The tests must import from the entry module you named and assert concrete
   values. A bare `assert True` (or `expect(true)`) is a defect.
3. Do not modify the task's supplied tests; add tests instead.
4. Do not describe what you would do. Produce the files.
5. Every implementation file and every test file is a separate fence. Do not
   put the tests in the same fence as the implementation.
6. If the task cannot be implemented safely, say so in one line and stop; a
   fail-closed refusal is better than invented behaviour.

## Non-Python tasks
The verifier selects the toolchain from the primary implementation's language.
Name every fence with its language, and use the layout that toolchain reads:

| language | implementation | tests | verifier |
|---|---|---|---|
| Python | `src/main.py` | `tests/test_*.py` | pytest, mypy, ruff, coverage |
| TypeScript | `src/*.ts` | `tests/*.test.ts` | `tsc --noEmit` when installed, Node test runner |
| JavaScript | `src/*.js` | `tests/*.test.js` | Node test runner, ESLint when installed |
| Go | `src/*.go` | `src/*_test.go` (same package) | `go test`, `go vet` |
| Rust | `src/lib.rs` or `src/main.rs` | `tests/*.rs` | `cargo test`, `cargo check`, `cargo clippy` |

A Rust project also needs a `Cargo.toml` fence. A Go test must be in the same
package directory as the code it calls. If a toolchain is not installed, the
run reports the missing tool by name; it does not measure the draft as Python.
