#!/usr/bin/env bash
# Holistic installer for PeerForge Adverge Coding.
#
# Run it as yourself or with sudo:
#
#   scripts/install.sh                 # build the .deb and install it
#   scripts/install.sh gui             # install and point at the native client
#   scripts/install.sh --use-dist      # install an existing releases/work/*.deb
#   scripts/install.sh --port 8766     # force a port for this engine
#   scripts/install.sh --dry-run       # show what would happen
#
# The tree is copied to a temporary directory FIRST, by the invoking user, and
# every build step runs there. That is deliberate: when the checkout lives on a
# mount that root cannot read (a user-mounted disk, a FUSE share), `sudo` on the
# original path fails with permission errors even though the files are readable
# to you. Copying before escalating removes that class of failure, and it also
# means the installer never writes a build artifact into your checkout.
set -euo pipefail

NAME="peerforge-adverge-coding"
# This file lives in development/code/scripts; SRC is the application root and
# CHECKOUT keeps VERSION and the release directories.
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -f "$SRC/VERSION" ] && [ -d "$SRC/design" ]; then
  CHECKOUT="$SRC"
else
  CHECKOUT="$(cd "$SRC/../.." && pwd)"
fi
VERSION="$(cat "$CHECKOUT/VERSION" 2>/dev/null || echo 9.10.0)"
USE_DIST=0
DRY_RUN=0
PORT=""
PURGE_CONFIG=0
MODE="service"

usage() {
  cat <<'USAGE'
Usage: scripts/install.sh [MODE] [--use-dist] [--port N] [--dry-run] [--help]

  MODE           service (default) | gui | all
                 service/headless/systemd/web install the engine and unit;
                 gui/all install the same package and print the native client
                 entry point (the package always contains it).
  --use-dist     install an existing releases/work/*.deb instead of building one
  --port N       write /etc/peerforge-adverge-coding.env with this port
  --dry-run      copy, build, and report; install nothing
  --help         this text

The script copies the checkout to a temporary directory before doing anything
with root privileges, so a checkout on a mount root cannot traverse still
installs.
USAGE
}

die() { echo "ERROR: $*" >&2; exit 2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --use-dist) USE_DIST=1; shift ;;
    --port) PORT="${2:?--port needs a value}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --gui) MODE="gui"; shift ;;
    -h|--help) usage; exit 0 ;;
    service|headless|systemd|web) MODE="service"; shift ;;
    gui|all) MODE="gui"; shift ;;
    plugin|cordis|hermes)
      die "$1 is not built by this package; run install.sh gui for the native client"
      ;;
    *) die "unknown argument: $1 (try --help)" ;;
  esac
done

[ -d "$SRC/adverge" ] || die "$SRC does not look like the Coding engine"
[ -f "$SRC/scripts/build_deb.sh" ] || die "missing scripts/build_deb.sh"

if [ "$(id -u)" -eq 0 ]; then
  OWNER="${SUDO_USER:-root}"
else
  OWNER="$(id -un)"
fi
AS_OWNER=()
if [ "$(id -u)" -eq 0 ] && [ "$OWNER" != "root" ]; then
  AS_OWNER=(sudo -u "$OWNER")
fi

TMP="$(mktemp -d "${TMPDIR:-/tmp}/peerforge-install.XXXXXX")"
APT_TMP=""
cleanup() { rm -rf "$TMP" ${APT_TMP:+"$APT_TMP"}; }
trap cleanup EXIT

echo "== copying the checkout to $TMP/src (as $OWNER, before any escalation)"
mkdir -p "$TMP/src" "$TMP/dist"
# tar keeps ownership and permissions, skips VCS, caches, and build output.
"${AS_OWNER[@]}" tar -C "$SRC" \
  --exclude='./.git' --exclude='./.git.broken-*' \
  --exclude='./dist' --exclude='./build' \
  --exclude='__pycache__' --exclude='*.pyc' \
  --exclude='./tasks' --exclude='./ledger' --exclude='./workspace' \
  -cf - . | tar -C "$TMP/src" -xf -
if [ "$(id -u)" -eq 0 ]; then chown -R "$OWNER" "$TMP/src" "$TMP/dist"; fi

DEB=""
if [ "$USE_DIST" -eq 1 ]; then
  DEB="$(ls "$CHECKOUT"/releases/work/*.deb "$CHECKOUT"/releases/v*/*.deb "$SRC"/dist/*.deb 2>/dev/null | sort | tail -1 || true)"
  [ -n "$DEB" ] || die "--use-dist was given but releases/work, releases/v*/ and dist/ have no .deb"
  echo "== using $DEB"
else
  echo "== building the .deb inside $TMP"
  "${AS_OWNER[@]}" bash "$TMP/src/scripts/build_deb.sh" --out "$TMP/dist" --version "$VERSION" >/dev/null
  DEB="$(ls "$TMP"/dist/*.deb | sort | tail -1)"
fi
[ -f "$DEB" ] || die "the build produced no .deb"

if [ "$DRY_RUN" -eq 1 ]; then
  echo "== dry run: would install $DEB"
  dpkg-deb -I "$DEB" | sed -n '1,12p'
  exit 0
fi

if [ -n "$PORT" ]; then
  case "$PORT" in (*[!0-9]*) die "port must be numeric";; esac
  [ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || die "port out of range"
  TMP_ENV="$TMP/$NAME.env"
  printf '# Written by install.sh\nADVERGE_PORT=%s\n' "$PORT" > "$TMP_ENV"
fi

if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 || die "installing needs root; re-run with sudo"
  SUDO=(sudo)
else
  SUDO=()
fi

echo "== installing $DEB"
if command -v apt-get >/dev/null 2>&1; then
  # APT must own the transaction so Depends are resolved against the existing
  # package database. The copy in TMP is private (0700), so stage a readable
  # copy for apt's _apt sandbox user.
  APT_TMP="$(mktemp -d "${TMPDIR:-/tmp}/peerforge-coding-install.XXXXXX")"
  chmod 0755 "$APT_TMP"
  install -m 0644 "$DEB" "$APT_TMP/$(basename "$DEB")"
  "${SUDO[@]}" apt-get install -y "$APT_TMP/$(basename "$DEB")"
elif command -v dpkg >/dev/null 2>&1; then
  echo "apt-get unavailable; installing with dpkg (dependencies are not resolved)" >&2
  "${SUDO[@]}" dpkg -i "$DEB"
else
  die "neither apt-get nor dpkg is available"
fi

if [ -n "$PORT" ]; then
  "${SUDO[@]}" install -m 0600 -o root -g root "$TMP_ENV" "/etc/$NAME.env"
  "${SUDO[@]}" systemctl restart "$NAME.service" >/dev/null 2>&1 || true
fi

echo
echo "Installed $NAME $VERSION"
"${SUDO[@]}" systemctl --no-pager --lines=0 status "$NAME.service" 2>/dev/null || true
cat <<EOF

  unit   : $NAME.service
  binary : /usr/bin/$NAME
  native : /usr/bin/$NAME-gui
  app    : /opt/$NAME
  state  : /var/lib/$NAME
  env    : /etc/$NAME.env  (optional, mode 0600)

  journalctl -u $NAME -f
  systemctl restart $NAME
  /usr/bin/coding          # TUI-first launcher (also: pf-coding)
  /usr/bin/coding --gui    # native desktop client (or use the application menu)
  $NAME-gui                # legacy native desktop wrapper
  scripts/uninstall.sh     # remove (keeps /etc/$NAME.env)
EOF

if [ "$MODE" = "gui" ]; then
  cat <<EOF

  Native client installed. Launch it from the application menu as
  "Coding (GUI)", or run: coding --gui
  The terminal operator console is "Coding (TUI)" / coding --tui or pf-coding --tui.
  It starts the engine as a loopback sidecar on port 8765 and stops it when
  the window closes. A running service on 8765 is reused instead.
EOF
fi
