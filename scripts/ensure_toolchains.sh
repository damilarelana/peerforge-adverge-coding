#!/usr/bin/env bash
# Install the optional language toolchains the verifier probes (PART 386/387).
#
#   scripts/ensure_toolchains.sh            # report only
#   scripts/ensure_toolchains.sh --install  # install what is missing into ~/.local
#
# The verifier never installs anything: a missing tool is `toolchain_missing:`
# and fails closed. This script is the operator's explicit opt-in. It writes
# only under `$HOME/.local` and never touches the repository.
set -euo pipefail

INSTALL=0
CHECK=0
if [ "${1:-}" = "--install" ]; then INSTALL=1; fi
if [ "${1:-}" = "--check" ]; then CHECK=1; fi
TS_VERSION="7.0.2"
TYPES_NODE_VERSION="26.6.6"
GO_VERSION="1.27.4"
GO_SHA256="7226736c2339719cda28fbf3a54d71aa63bcefe376e98cef00034268dab24840"
CARGO_LLVM_COV_VERSION="0.9.2"
if [ "${1:-}" = "--from-bundle" ]; then
  shift
  BUNDLE="${1:?--from-bundle needs an archive}"
  INTO="${2:-$HOME/.local}"
  python3 "$(dirname "$0")/toolchain_bundle.py" extract --from "$BUNDLE" --into "$INTO"
  exit $?
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -f "$ROOT/VERSION" ] && [ -d "$ROOT/design" ]; then
  CHECKOUT="$ROOT"
else
  CHECKOUT="$(cd "$ROOT/../.." && pwd)"
fi
BUNDLED="$CHECKOUT/releases/toolchains/peerforge-toolchains-9.10.32.tar.gz"
if [ "$INSTALL" -eq 1 ] && [ -f "$BUNDLED" ]; then
  python3 "$ROOT/scripts/toolchain_bundle.py" extract --from "$BUNDLED" --into "$HOME/.local"
  echo "installed the bundled toolchains"
  exit 0
fi

report() {
  printf '%-18s %s\n' "$1" "${2:-missing}"
}

have() { command -v "$1" >/dev/null 2>&1; }

TS="$(have tsc && tsc --version 2>/dev/null || true)"
GO="$(have go && go version 2>/dev/null || true)"
LLVM_COV="$([ -x "$HOME/.cargo/bin/cargo-llvm-cov" ] && "$HOME/.cargo/bin/cargo" llvm-cov --version 2>/dev/null || true)"

report "typescript" "$TS"
report "go" "$GO"
report "cargo-llvm-cov" "$LLVM_COV"

if [ "$CHECK" -eq 1 ]; then
  fail=0
  case "$TS" in *"$TS_VERSION"*) ;; *) echo "expected tsc $TS_VERSION" >&2; fail=1;; esac
  case "$GO" in *"go$GO_VERSION"*) ;; *) echo "expected go $GO_VERSION" >&2; fail=1;; esac
  case "$LLVM_COV" in *"$CARGO_LLVM_COV_VERSION"*) ;; *) echo "expected cargo-llvm-cov $CARGO_LLVM_COV_VERSION" >&2; fail=1;; esac
  exit "$fail"
fi

if [ "$INSTALL" -eq 0 ]; then
  echo
  echo "report only; run with --install to provision the missing tools"
  exit 0
fi

mkdir -p "$HOME/.local/bin"

if [ -z "$TS" ]; then
  npm install --prefix "$HOME/.local" "typescript@$TS_VERSION" "@types/node@$TYPES_NODE_VERSION"
  ln -sf "$HOME/.local/node_modules/.bin/tsc" "$HOME/.local/bin/tsc"
fi

if [ -z "$GO" ]; then
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  FILE="https://go.dev/dl/go${GO_VERSION}.linux-amd64.tar.gz"
  SHA="$GO_SHA256"
  curl -fsSL "$FILE" -o "$TMP/go.tar.gz"
  printf '%s  %s\n' "$SHA" "$TMP/go.tar.gz" | sha256sum -c -
  rm -rf "$HOME/.local/go"
  mkdir -p "$HOME/.local/go"
  tar -C "$HOME/.local/go" --strip-components=1 -xzf "$TMP/go.tar.gz"
  ln -sf "$HOME/.local/go/bin/go" "$HOME/.local/bin/go"
  ln -sf "$HOME/.local/go/bin/gofmt" "$HOME/.local/bin/gofmt"
fi

if [ -z "$LLVM_COV" ]; then
  rustup component add llvm-tools-preview
  cargo install cargo-llvm-cov --version "$CARGO_LLVM_COV_VERSION" --locked
fi

report "typescript" "$(have tsc && tsc --version 2>/dev/null || echo missing)"
report "go" "$(have go && go version 2>/dev/null || echo missing)"
report "cargo-llvm-cov" "$([ -x "$HOME/.cargo/bin/cargo-llvm-cov" ] && "$HOME/.cargo/bin/cargo" llvm-cov --version 2>/dev/null || echo missing)"
