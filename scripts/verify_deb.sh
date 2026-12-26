#!/usr/bin/env bash
# Verify a built .deb without installing it on the host.
#
# Extracts the package into a temporary root, then checks the payload, the
# launcher, the packaged unit, and the maintainer scripts. Finally it runs the
# packaged tree's doctor to prove the payload imports.
#
#   scripts/verify_deb.sh                       # newest releases/work/*.deb
#   scripts/verify_deb.sh path/to/file.deb
#   scripts/verify_deb.sh --expect-version 9.10.16
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -f "$ROOT/VERSION" ] && [ -d "$ROOT/design" ]; then
  CHECKOUT="$ROOT"
else
  CHECKOUT="$(cd "$ROOT/../.." && pwd)"
fi
EXPECT_VERSION=""
DEB=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --expect-version)
      [ "$#" -ge 2 ] || { echo "ERROR: --expect-version needs a value" >&2; exit 2; }
      EXPECT_VERSION="$2"
      shift 2
      ;;
    *)
      DEB="$1"
      shift
      ;;
  esac
done
[ -n "$DEB" ] || DEB="$(ls "$CHECKOUT"/releases/work/*.deb "$CHECKOUT"/releases/v*/*.deb "$ROOT"/dist/*.deb 2>/dev/null | sort -V | tail -1 || true)"
[ -n "$DEB" ] && [ -f "$DEB" ] || { echo "ERROR: no .deb to verify" >&2; exit 2; }

# The repository has one version source. A verifier that accepts whatever
# artifact happens to be newest can print PASS for a stale build, which is the
# defect this check exists to prevent.
if [ -z "$EXPECT_VERSION" ] && [ -f "$CHECKOUT/VERSION" ]; then
  EXPECT_VERSION="$(tr -d '[:space:]' < "$CHECKOUT/VERSION")"
fi

if [ -n "$EXPECT_VERSION" ]; then
  ACTUAL_VERSION="$(dpkg-deb -f "$DEB" Version 2>/dev/null || true)"
  if [ "$ACTUAL_VERSION" != "$EXPECT_VERSION" ]; then
    echo "ERROR: newest artifact is ${ACTUAL_VERSION:-unknown}, expected $EXPECT_VERSION" >&2
    echo "       selected: $DEB" >&2
    exit 2
  fi
  echo "version: $EXPECT_VERSION"
fi

TMP="$(mktemp -d "${TMPDIR:-/tmp}/peerforge-verify.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

dpkg-deb -e "$DEB" "$TMP/control"
dpkg-deb -x "$DEB" "$TMP/root"

fail=0
check() { if [ -e "$TMP/root/$1" ]; then echo "ok   $1"; else echo "MISS $1"; fail=1; fi; }
check opt/peerforge-adverge-coding/adverge/orchestrator/__init__.py
check opt/peerforge-adverge-coding/gui/backend/main.py
check opt/peerforge-adverge-coding/index.html
check usr/bin/peerforge-adverge-coding
check usr/bin/peerforge-adverge-coding-gui
check usr/bin/coding
check usr/bin/pf-coding
check opt/peerforge-adverge-coding/gui/native/peerforge_native.py
check opt/peerforge-adverge-coding/assets/diagrams/research_cascade.mmd
check opt/peerforge-adverge-coding/assets/diagrams/research_cascade.txt
check usr/share/applications/peerforge-adverge-coding.desktop
check usr/share/applications/peerforge-adverge-coding-tui.desktop
check usr/share/icons/hicolor/scalable/apps/peerforge-adverge-coding.svg
check lib/systemd/system/peerforge-adverge-coding.service
check etc/peerforge-adverge-coding.env.example

grep -q '^Description=PeerForge Adverge v9.10' \
  "$TMP/root/lib/systemd/system/peerforge-adverge-coding.service" \
  && echo "ok   unit description" || { echo "BAD  unit description"; fail=1; }

grep -q '^Exec=coding --gui$' \
  "$TMP/root/usr/share/applications/peerforge-adverge-coding.desktop" \
  && echo "ok   GUI desktop entry Exec" || { echo "BAD  GUI desktop entry Exec"; fail=1; }
grep -q '^Exec=coding --tui$' \
  "$TMP/root/usr/share/applications/peerforge-adverge-coding-tui.desktop" \
  && echo "ok   TUI desktop entry Exec" || { echo "BAD  TUI desktop entry Exec"; fail=1; }
cmp -s "$TMP/root/usr/bin/coding" "$TMP/root/usr/bin/pf-coding" \
  && echo "ok   canonical launchers identical" || { echo "BAD  canonical launchers differ"; fail=1; }
grep -q 'python3-gi' "$TMP/control/control" \
  && echo "ok   native dependencies" || { echo "BAD  native dependencies"; fail=1; }
if (cd "$TMP/root/opt/peerforge-adverge-coding" \
      && /usr/bin/python3 gui/native/peerforge_native.py --version >/dev/null 2>&1); then
  echo "ok   native launcher --version"
else
  echo "BAD  native launcher cannot run"; fail=1
fi
if command -v desktop-file-validate >/dev/null 2>&1; then
  desktop-file-validate \
    "$TMP/root/usr/share/applications/peerforge-adverge-coding.desktop" \
    "$TMP/root/usr/share/applications/peerforge-adverge-coding-tui.desktop" \
    >/dev/null 2>&1 \
    && echo "ok   desktop-file-validate" \
    || { echo "BAD  desktop-file-validate"; fail=1; }
fi

for script in postinst prerm postrm; do
  if sh -n "$TMP/control/$script" 2>/dev/null; then echo "ok   $script syntax";
  else echo "BAD  $script syntax"; fail=1; fi
done

if (cd "$TMP/root/opt/peerforge-adverge-coding" \
      && PYTHONPATH="$TMP/root/opt/peerforge-adverge-coding/site-packages:$TMP/root/opt/peerforge-adverge-coding" \
         /usr/bin/python3 -c 'import adverge.cli, gui.backend.main, fastapi, uvicorn, pydantic; print("imports ok")' >/dev/null 2>&1); then
  echo "ok   packaged tree imports with bundled site-packages"
else
  echo "BAD  packaged tree does not import"; fail=1
fi

echo "package: $DEB"
if [ "$fail" -ne 0 ]; then echo "RESULT: FAIL"; exit 1; fi
echo "RESULT: PASS"
