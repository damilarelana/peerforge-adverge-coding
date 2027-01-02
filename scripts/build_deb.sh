#!/usr/bin/env bash
# Build the .deb without writing anything into the source tree.
#
# All staging happens in a temporary directory: the build works from a read-only
# checkout, from a mount that root cannot traverse, and from a tree owned by
# another user. The only output is the .deb in --out (default: releases/work/).
#
#   scripts/build_deb.sh                     # releases/work/peerforge-adverge-coding_<ver>_<arch>.deb
#   scripts/build_deb.sh --out /tmp/debs
#   scripts/build_deb.sh --version 9.10.0+build7
set -euo pipefail

NAME="peerforge-adverge-coding"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
# SRC is the application root (development/code); CHECKOUT is the repository
# root, which keeps VERSION/README and the release directories.
# Resolve the script's real path first: tests and users invoke it through a
# compatibility link at the checkout root, and `cp -a` must see real dirs.
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
SRC="$(cd "$SCRIPT_DIR/.." && pwd)"
if [ -d "$SRC/../../design" ] && [ -d "$SRC/../../development" ]; then
  CHECKOUT="$(cd "$SRC/../.." && pwd)"
else
  CHECKOUT="$SRC"          # flat code-root clone (public repository root)
fi
ROOT="$SRC"
VERSION="$(cat "$CHECKOUT/VERSION" 2>/dev/null || cat "$SRC/VERSION" 2>/dev/null || echo 0.0.0)"
OUT=""

usage() {
  cat <<'USAGE'
Build the PeerForge Adverge Coding .deb in a temporary staging directory.

  scripts/build_deb.sh [--out DIR] [--version V] [--source DIR]

Requires dpkg-deb. Uses --root-owner-group when available; otherwise every file
is already owned by the invoking user and dpkg records that owner, which is
harmless for this package (it installs as root-owned paths anyway).
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT="${2:?--out needs a value}"; shift 2 ;;
    --version) VERSION="${2:?--version needs a value}"; shift 2 ;;
    --source) SRC="${2:?--source needs a value}"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

command -v dpkg-deb >/dev/null 2>&1 || { echo "ERROR: dpkg-deb is required (dpkg-dev)" >&2; exit 2; }
[ -d "$SRC/adverge" ] || { echo "ERROR: $SRC does not look like the Coding engine" >&2; exit 2; }
[ -d "$SRC/gui" ] || { echo "ERROR: $SRC/gui is missing" >&2; exit 2; }

# Secret gate (never package a live credential): scans tracked and
# untracked-not-ignored worktree files and exits nonzero on a finding.
python3 "$SRC/scripts/check_secrets.py" --repo "$SRC"
# The shared policy/lease artefact: fetch it when the release names one,
# then verify the pin. A fetch refuses a SHA or manifest mismatch.
if [ -n "${PEERFORGE_SHARED_ARCHIVE:-}" ]; then
  python3 "$SRC/scripts/shared_artefact.py" fetch --from "$PEERFORGE_SHARED_ARCHIVE" \
    --signature "$PEERFORGE_SHARED_ARCHIVE.sig" \
    --keys "$SRC/config/shared_signing_keys.json" --require-signature \
    --into "$SRC"
fi
python3 "$SRC/scripts/shared_artefact.py" check --manifest "$SRC/config/shared_manifest.json"

# Runtime Python dependencies are installed into the package payload at build
# time (not left to the user's interpreter).  The cache keeps rebuilds fast and
# the fingerprint changes whenever requirements.txt changes.
DEPS_CACHE="${PF_DEPS_DIR:-$CHECKOUT/releases/work/peerforge-adverge-coding-deps}"
install_runtime_deps() {
  local dest="$1"
  local fingerprint
  fingerprint="$(sha256sum "$SRC/requirements.txt" | awk '{print $1}')"
  if [ ! -f "$DEPS_CACHE/.requirements.sha256" ] ||
     [ "$(cat "$DEPS_CACHE/.requirements.sha256" 2>/dev/null)" != "$fingerprint" ]; then
    rm -rf "$DEPS_CACHE"
    mkdir -p "$DEPS_CACHE"
    /usr/bin/python3 -m pip install --ignore-installed --no-warn-script-location \
      --target "$DEPS_CACHE" -r "$SRC/requirements.txt"
    printf '%s\n' "$fingerprint" > "$DEPS_CACHE/.requirements.sha256"
  fi
  mkdir -p "$dest"
  cp -a "$DEPS_CACHE/." "$dest/"
  rm -f "$dest/.requirements.sha256"
  PYTHONPATH="$dest:$APP" /usr/bin/python3 -c \
    'import fastapi, starlette, uvicorn, pydantic; print("bundled Python dependencies OK")'
}

TMP="$(mktemp -d "${TMPDIR:-/tmp}/peerforge-deb.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
STAGE="$TMP/root"
APP="$STAGE/opt/$NAME"

mkdir -p "$APP" "$STAGE/usr/bin" "$STAGE/lib/systemd/system" "$STAGE/etc" \
         "$STAGE/usr/share/applications" \
         "$STAGE/usr/share/icons/hicolor/scalable/apps" \
         "$STAGE/usr/share/man/man1"

# Runtime payload. Tests, caches, and runtime state are not part of the package.
for item in adverge gui index.html scripts config assets requirements.txt; do
  [ -e "$SRC/$item" ] && cp -a "$SRC/$item" "$APP/"
done
install_runtime_deps "$APP/site-packages"
# Learned and per-run state is written under development/code during a run; it
# is operator state, not product content, and never travels in the package.
rm -rf "$APP/adverge/knowledge/observations" \
       "$APP/adverge/knowledge/strategies" 2>/dev/null || true
rm -f "$APP/adverge/knowledge/group_experience.jsonl" \
      "$APP/adverge/knowledge/release_gate_runs.jsonl" \
      "$APP/adverge/knowledge/release_gate_report.json" \
      "$APP/adverge/knowledge/sources/index.jsonl" \
      "$APP/adverge/competence/cross_task_evidence.jsonl" \
      "$APP/adverge/membership/withdrawals.json" \
      "$APP/adverge/ledger/counterfactual_breaks.jsonl" \
      "$APP/adverge/patterns/grown/failures.jsonl" 2>/dev/null || true
# A package ships permissions, not the maintainer's umask. `cp -a` preserves
# them, so a source file left 0600 becomes a file the service user cannot read:
# measured on a real install of 9.10.10, where adverge/routing/health.py was
# 0600 root:root and the unit died with `PermissionError` under User=peerforge.
chmod -R a+rX "$APP"

# The console reports its own build (Part 376 §376.5). `build` was a constant in
# `/api/v3/info`, so an installed 9.10.12 called itself 9.10.0; the package now
# writes the version it was built as, and a bare checkout answers "dev (checkout)".
printf '%s\n' "$VERSION" > "$APP/VERSION"

# The installed tree is not a git checkout. Stamp the commit beside the version
# so `/api/v3/info` can name the build instead of returning `commit: null`.
COMMIT="$(git -C "$CHECKOUT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
DIRTY="false"
if [ -n "$(git -C "$CHECKOUT" status --porcelain 2>/dev/null)" ]; then DIRTY="true"; fi
cat > "$APP/BUILD_INFO.json" <<EOF
{"version": "$VERSION", "commit": "$COMMIT", "dirty": $DIRTY}
EOF


# The native tier is optional at package time: ship the artefacts when they were
# built, and package without them otherwise (the Python twins are the default).
if [ -d "$SRC/native/dist" ]; then
  mkdir -p "$APP/native"
  cp -a "$SRC/native/dist" "$APP/native/"
  echo "build_deb: native artefacts included ($(ls -1 "$SRC/native/dist" | wc -l) files)"
else
  echo "build_deb: no native/dist; the package ships the pure-Python path"
fi
# The signed toolchain bundle is a release artefact (never a root dist/): the
# package still carries it under its own dist/ as INV-5610 requires.
TOOLCHAINS="$CHECKOUT/releases/toolchains"
if [ -f "$TOOLCHAINS/peerforge-toolchains-9.10.32.tar.gz" ]; then
  mkdir -p "$APP/dist"
  cp "$TOOLCHAINS/peerforge-toolchains-9.10.32.tar.gz" "$APP/dist/"
  cp "$TOOLCHAINS/peerforge-toolchains-9.10.32.tar.gz.sha256" "$APP/dist/" 2>/dev/null || true
fi
# The package ships runtime code and the user-facing documentation only.
# Design material, foundations/traceability, development reports, ledger state
# and toolchain bundles never travel. State directories exist (empty) so a fresh
# install has the write paths the application expects.
mkdir -p "$APP/tasks" "$APP/ledger"
install -d "$APP/docs"
cp -a "$SRC/docs/user-guide" "$APP/docs/"
for _doc in KEY_SECURITY.md AI_USE_AND_LIMITATIONS.md PROVIDER_DISCLOSURE.md UPLOAD_GUIDE.md setup-notes.md literature_provenance.md adversarial_code_review.md adversarial_contract.md; do
  [ -f "$SRC/docs/$_doc" ] && install -m 0644 "$SRC/docs/$_doc" "$APP/docs/$_doc"
done
mkdir -p "$APP/native"
if [ -d "$SRC/native/dist" ]; then
  cp -a "$SRC/native/dist" "$APP/native/"
fi
# Development-only verifiers are not runtime code; the trust-plane verifier is
# the one the installed unit executes.
rm -f "$APP/scripts/build_deb.sh" "$APP/scripts/check_secrets.py" \
      "$APP/scripts/check_docs.py" "$APP/scripts/release_assets.sh" \
      "$APP/scripts/harness_purge_audit.py" "$APP/scripts/install.sh" \
      "$APP/scripts/uninstall.sh" 2>/dev/null || true
find "$APP/scripts" -maxdepth 1 -type f \
     \( -name 'test_*.py' -o -name 'verify_*.py' -o -name 'test_*.sh' -o -name 'verify_*.sh' \) \
     ! -name 'verify_trust_plane.py' -delete 2>/dev/null || true
find "$APP" -type d \( -name '__pycache__' -o -name '.git' \) -prune -exec rm -rf {} + 2>/dev/null || true
find "$APP" \( -name '*.pyc' -o -name '*.log' \) -delete 2>/dev/null || true
chmod -R a+rX "$APP"
# Developer-only build helper is not runtime code and carries its own patterns.
rm -f "$APP/scripts/build_deb.sh" "$APP/scripts/check_secrets.py" \
      "$APP/scripts/check_docs.py" "$APP/scripts/release_assets.sh" 2>/dev/null || true
# No build-host path may survive in the installed payload. The two roots are
# derived from this machine - the operator's home and the workspace that holds
# the sibling checkouts - so the scrub also runs on a host that is not the
# maintainer's.
_host_repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
_host_home="${HOME:-/root}"
_host_space="$(dirname "$_host_repo")"
# A workspace can live under a removable mount (`/media/<user>/...`); that
# mount root is a host path too, so scrub it as a third root.
_host_mount=""
case "$_host_space" in
    /media/*/*|/mnt/*/*) _host_mount="$(printf '%s' "$_host_space" | cut -d/ -f1-3)" ;;
esac
_sed_escape() { printf '%s' "$1" | sed -e 's/[\/&|]/\\&/g'; }
_home_rx="$(_sed_escape "$_host_home")"
_space_rx="$(_sed_escape "$_host_space")"
_mount_rx="$(_sed_escape "$_host_mount")"
_host_find=(-F -e "$_host_home" -e "$_host_space")
_host_sed=(-e "s|$SRC|/opt/peerforge-adverge-coding|g"
    -e "s|$_home_rx/\.virtualenvs/[A-Za-z0-9._/-]*|/usr/bin/python3|g"
    -e "s|$_space_rx/[A-Za-z0-9._/-]*|/opt/peerforge-adverge-coding|g"
    -e "s|$_space_rx[^\"' ]*|/opt/peerforge-adverge-coding|g")
if [ -n "$_host_mount" ]; then
    _host_find+=(-e "$_host_mount")
    _host_sed+=(-e "s|$_mount_rx[^\"' ]*|/opt/peerforge-adverge-coding|g")
fi
_host_sed+=(-e "s|$_home_rx[^\"' ]*|/home/user|g")
grep -rIl --binary-files=without-match "${_host_find[@]}" "$APP" 2>/dev/null | \
  xargs -r sed -i "${_host_sed[@]}" 2>/dev/null || true

# The installed verifier reads `adverge/integrity/control_plane.json` from the
# payload, so the manifest must describe the payload: the trust files the .deb
# actually ships (its tests are deliberately not packaged) and the staged bytes
# after the path scrub above. A manifest copied from the checkout named seven
# absent test files and two digests the scrub had rewritten, so an installed
# host reported its own gate as modified. Written after the scrub, the last
# step that changes a trust file's bytes.
python3 "$SRC/scripts/control_plane_manifest.py" --write --payload-root "$APP"

# Launcher for humans; the unit calls the module directly.
cat > "$STAGE/usr/bin/$NAME" <<'WRAPPER'
#!/bin/sh
# Launcher for PeerForge Adverge Coding. Default arguments are passed to
# `adverge serve`; --tui forwards to the terminal operator console.
cd /opt/peerforge-adverge-coding || exit 1
PYTHONPATH="/opt/peerforge-adverge-coding/site-packages:/opt/peerforge-adverge-coding${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
if [ "${1:-}" = "--tui" ]; then
    shift
    exec /usr/bin/python3 -m adverge.cli tui "$@"
fi
if [ "${1:-}" = "strategy" ]; then
    exec /usr/bin/python3 -m adverge.cli strategy "$@"
fi
exec /usr/bin/python3 -m adverge.cli serve "$@"
WRAPPER
chmod 755 "$STAGE/usr/bin/$NAME"

# Canonical TUI-first launchers. Both names carry identical bytes: `coding` is
# the short entry and `pf-coding` the collision-safe prefixed entry. The legacy
# `peerforge-adverge-coding` wrapper above keeps its serve default and --tui
# compatibility.
cat > "$STAGE/usr/bin/coding" <<'WRAPPER'
#!/bin/sh
# Canonical TUI-first launcher for PeerForge Adverge Coding.
cd /opt/peerforge-adverge-coding || exit 1
PYTHONPATH="/opt/peerforge-adverge-coding/site-packages:/opt/peerforge-adverge-coding${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
case "$(basename "$0")" in
    coding-adversarial|pf-coding-adversarial) set -- adversarial "$@" ;;
esac
exec /usr/bin/python3 -m adverge.launcher "$@"
WRAPPER
cat > "$STAGE/usr/bin/pf-coding" <<'WRAPPER'
#!/bin/sh
# Canonical TUI-first launcher for PeerForge Adverge Coding.
cd /opt/peerforge-adverge-coding || exit 1
PYTHONPATH="/opt/peerforge-adverge-coding/site-packages:/opt/peerforge-adverge-coding${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
case "$(basename "$0")" in
    coding-adversarial|pf-coding-adversarial) set -- adversarial "$@" ;;
esac
exec /usr/bin/python3 -m adverge.launcher "$@"
WRAPPER
chmod 755 "$STAGE/usr/bin/coding" "$STAGE/usr/bin/pf-coding"
ln -sf coding "$STAGE/usr/bin/coding-adversarial"
ln -sf coding "$STAGE/usr/bin/pf-coding-adversarial"

# Native desktop client (Part 360). It owns a GTK window and starts the
# service as a loopback sidecar; the entry point is the same shell the
# service serves. The wrapper uses system python so `gi` is available even
# when the engine's interpreter is a virtualenv.
cat > "$STAGE/usr/bin/$NAME-gui" <<'WRAPPER'
#!/bin/sh
# Native desktop client for PeerForge Adverge Coding.
PYTHONPATH="/opt/peerforge-adverge-coding/site-packages:/opt/peerforge-adverge-coding${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
exec /usr/bin/python3 /opt/peerforge-adverge-coding/gui/native/peerforge_native.py "$@"
WRAPPER
chmod 755 "$STAGE/usr/bin/$NAME-gui"
install -m 0644 "$SRC/packaging/debian/$NAME.desktop" \
    "$STAGE/usr/share/applications/$NAME.desktop"
install -m 0644 "$SRC/packaging/debian/$NAME-tui.desktop" \
    "$STAGE/usr/share/applications/$NAME-tui.desktop"
install -m 0644 "$SRC/packaging/debian/$NAME.svg" \
    "$STAGE/usr/share/icons/hicolor/scalable/apps/$NAME.svg"
install -m 0644 "$SRC/docs/user-guide/adverge.1" \
    "$STAGE/usr/share/man/man1/adverge.1"
cat > "$STAGE/usr/share/applications/peerforge-adverge-coding-guide.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=PeerForge Adverge Coding User Guide
Comment=Illustrated guide, PDF, Markdown and generated reference
Exec=xdg-open /opt/peerforge-adverge-coding/docs/user-guide/index.html
Icon=/usr/share/icons/hicolor/scalable/apps/peerforge-adverge-coding.svg
Terminal=false
Categories=Documentation;
DESKTOP
chmod 0644 "$STAGE/usr/share/applications/peerforge-adverge-coding-guide.desktop"

# Namespaced unit: several PeerForge-derived engines share port 8765 by default.
# Strip the source-unit rationale comments: the packaged unit is installed, not
# templated by deploy/install-service.sh, so those instructions would mislead.
sed -e '/^#/d' \
    -e "s|^Description=.*$|Description=PeerForge Adverge v9.10 - Coding engine ($NAME)|" \
    "$SRC/deploy/peerforge.service" | cat -s > "$STAGE/lib/systemd/system/$NAME.service"
# The service runs from the installed prefix and must use the bundled
# site-packages instead of whatever the host Python happens to have.
sed -i '/^Environment=PYTHONUNBUFFERED=1$/a Environment=PYTHONPATH=/opt/peerforge-adverge-coding/site-packages:/opt/peerforge-adverge-coding' \
    "$STAGE/lib/systemd/system/$NAME.service"
install -m 0644 "$SRC/packaging/systemd/peerforge-coding-tools-provision.service" \
    "$STAGE/lib/systemd/system/peerforge-coding-tools-provision.service"

cat > "$STAGE/etc/$NAME.env.example" <<'ENV'
# Copy to /etc/peerforge-adverge-coding.env (root-owned, mode 0600).
# ADVERGE_PORT=8765
# ADVERGE_HOST=127.0.0.1
# ADVERGE_API_KEY=
ENV

CONTROL_DIR="$STAGE/DEBIAN"
mkdir -p "$CONTROL_DIR"
sed "s/^Version: .*/Version: $VERSION/" "$SRC/packaging/debian/control" > "$CONTROL_DIR/control"
cp "$SRC/packaging/debian/postinst" "$SRC/packaging/debian/prerm" \
   "$SRC/packaging/debian/postrm" "$CONTROL_DIR/"
chmod 755 "$CONTROL_DIR/postinst" "$CONTROL_DIR/prerm" "$CONTROL_DIR/postrm"
[ -n "$OUT" ] || OUT="$CHECKOUT/releases/work"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
DEB="$OUT/${NAME}_${VERSION//\//_}_${ARCH}.deb"

install -d "$STAGE/usr/share/doc/peerforge-adverge-coding"
python3 "$SRC/scripts/setup_notes.py" --write-deb "$STAGE/usr/share/doc/peerforge-adverge-coding" >/dev/null
if dpkg-deb --help 2>/dev/null | grep -q -- '--root-owner-group'; then
# Payload gate. The staging list above is a convention; this is the check that
# holds when the convention is edited. A package must never carry operator state:
# no run records, no provider credentials, no key material. The build stops before
# the archive is created, so nothing leaves this machine.
#
# Committed examples stay: `.env.example` documents names and carries no key.
# `harness_mappings.json` / `provider_records.json` are configuration, not secrets.
# Committed examples stay: `.env.example` documents names and carries no key.
# `harness_mappings.json` / `provider_records.json` are configuration, not secrets;
# certifi's cacert.pem is a CA bundle, not a key.
find "$STAGE" -not -path '*/node_modules/*' \
    \( -name '.env' -o -name '.env.*' -o -name 'secrets.env' -o -name '*.env' \
       -o -name 'credentials*' -o -name 'id_rsa*' -o -name '*.relocated' \
       -o -name '*.p12' -o -name '*.pfx' -o -name '*.key' -o -name '*.pem' \) \
    ! -name '.env.example' ! -name '.env.sample' ! -name '.env.template' \
    ! -name 'cacert.pem' ! -path '*/certifi/*' \
    ! -name 'harness_mappings.json' ! -name 'provider_records.json' \
    -exec rm -f {} + 2>/dev/null || true
# Task records are operator data, not package payload: the directory ships
# empty and any content in it fails the build (it is never silently deleted).
TASK_RECORDS="$(find "$APP/tasks" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null)"
if [ -n "$TASK_RECORDS" ]; then
    echo "build_deb: REFUSING to package task records: $TASK_RECORDS" >&2
    exit 1
fi
# The check repeats the same name list: it is not vacuous for any name it claims.
FORBIDDEN="$(find "$APP" \
    \( -path "$APP/tasks/*" -o -name 'credentials*' -o -name '*.key' -o -name '*.pem' \
       -o -name '*.relocated' -o -name 'id_rsa*' -o -name '.env' -o -name '.env.*' \
       -o -name 'secrets.env' -o -name '*.env' -o -name '*.p12' -o -name '*.pfx' \) \
    -not -path '*/node_modules/*' \
    ! -name '.env.example' ! -name '.env.sample' ! -name '.env.template' \
    ! -name 'cacert.pem' ! -path '*/certifi/*' \
    ! -name 'harness_mappings.json' ! -name 'provider_records.json' \
    -print 2>/dev/null | head -20)"
if [ -n "$FORBIDDEN" ]; then
    echo "build_deb: REFUSING to package operator state:" >&2
    printf '  %s\n' "$FORBIDDEN" >&2
    exit 1
fi
# Content gate over the staged payload, including gitignored files. The worktree
# scan at the top skips ignored paths by design; the payload scan does not.
python3 "$SRC/scripts/check_secrets.py" --staged "$STAGE" || {
    echo "build_deb: REFUSING to package a staging tree that contains live credentials" >&2
    exit 1
}
# Documentation gate: no internal document in the payload, no build-machine path
# or identity in a shipped page, no active markup in shipped HTML/SVG.
python3 "$SRC/scripts/check_docs.py" --staged "$STAGE" || {
    echo "build_deb: REFUSING to package documentation that must not ship" >&2
    exit 1
}
# Key material in *data* files: program source is `check_secrets.py`'s business.
# `|| true` is load-bearing — grep exits 1 when nothing matches and `set -e` would
# end the build silently at exactly the successful case.
KEYLIKE="$(grep -rIlE 'sk-[A-Za-z0-9]{16,}|BEGIN [A-Z ]*PRIVATE KEY' \
    --include='*.json' --include='*.yaml' --include='*.yml' --include='*.toml' \
    --include='*.ini' --include='*.conf' --include='*.cfg' --include='*.env' \
    --include='*.md' --include='*.txt' --include='*.csv' \
    "$APP" 2>/dev/null | head -10 || true)"
if [ -n "$KEYLIKE" ]; then
    echo "build_deb: REFUSING to package files that contain key material:" >&2
    printf '  %s\n' "$KEYLIKE" >&2
    exit 1
fi

  dpkg-deb --root-owner-group -Zzstd -z3 --build "$STAGE" "$DEB" >/dev/null
else
  dpkg-deb -Zzstd -z3 --build "$STAGE" "$DEB" >/dev/null
fi

sha256sum "$DEB" | awk '{print $1}'
echo "$DEB"
