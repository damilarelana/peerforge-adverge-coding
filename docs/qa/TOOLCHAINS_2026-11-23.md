# Optional language toolchains — measured 2026-11-23 (PART 387)

The earlier handoff recorded `tsc` and `go` absent and no Rust coverage backend.
They are provisioned on this host and the verifier resolves them.

## Installed

```
tsc             7.0.2        ~/.local/node_modules/.bin/tsc (symlinked to ~/.local/bin)
@types/node     latest       ~/.local/node_modules/@types/node
go              1.27.4       ~/.local/go (SHA-256 verified against go.dev/dl)
cargo-llvm-cov  0.9.2        ~/.cargo/bin, with llvm-tools-preview
```

`scripts/ensure_toolchains.sh` reports these; `--install` provisions them under
`$HOME/.local` and writes nothing into the repository.

## Resolution order

`language_verify._which` probes `<draft>/node_modules/.bin`,
`<repo>/.toolchains/bin`, `~/.local/node_modules/.bin`, `~/.local/go/bin`,
`~/.local/bin`, then PATH. A missing binary is still `toolchain_missing:<tool>`
and the verdict fails closed.

## Measured drafts

```
TypeScript  node --experimental-strip-types --test  exit 0
            tsc --noEmit                            exit 0 (with @types/node)
Go          go test -cover ./...                    exit 0, coverage 1.0
            go vet ./...                            exit 0
Rust        cargo test --quiet                      exit 0
            cargo check --quiet                     exit 0
            cargo clippy -- -D warnings             exit 0
            cargo llvm-cov --json --summary-only    lines 100%, branches fall back to lines
```

A draft without a project file gets the minimum one: `go.mod` (`module draft`,
`go 1.22`) or a `Cargo.toml` with a `[lib]` target at the implementation path.
An existing manifest is never overwritten.

## Limit

A clean host that has not run `ensure_toolchains.sh` reports the same
`toolchain_missing:` names as before. The product does not install tools at run
time.

## PART 388 additions

* **Rust branch coverage.** `cargo +nightly llvm-cov --branch` is tried first;
  a host without nightly records `coverage_branch_source: line_fallback`. A
  branch draft measured line 1.0, branch 1.0, source `cargo llvm-cov --branch`.
* **Ambiguous layouts refuse.** Two `go.mod` without `go.work` is
  `project_layout_ambiguous:go_modules`; no `Cargo.toml` with two Rust
  implementations is `project_layout_ambiguous:rust_files`. One module and one
  lib are supported.
* **Project files.** `.mod`, `.sum`, `.lock` and `.work` are support suffixes;
  a support block with no path is skipped instead of written to the root.
* **Offline bundle.** `scripts/toolchain_bundle.py` built a 70 MB archive with
  16,169 files, SHA-256
  `f4d2fe1a365936e571dcd93fc3d50700a9eb4cfc1dbca5f679b34c6cb851d72b`;
  extraction ran Go 1.27.4 and produced `node_modules/.bin/tsc`.
  `ensure_toolchains.sh --from-bundle` installs it without network access.
