#!/usr/bin/env bash
# Remove PeerForge Adverge Coding.
#
#   ./uninstall.sh              # stop, disable, remove the package, keep config
#   sudo ./uninstall.sh --purge # also remove /var/lib, /opt, and the env file
#   ./uninstall.sh --dry-run    # report what would be removed
#   sudo ./uninstall.sh --force-manual   # remove a manual (non-deb) install
#
# The script verifies what it removes: the application directory is only deleted
# when it contains this engine's marker, and a manual removal is refused unless
# --force-manual is explicit.
set -euo pipefail

NAME="peerforge-adverge-coding"
APP="/opt/$NAME"
STATE="/var/lib/$NAME"
ENV_FILE="/etc/$NAME.env"
UNIT="/lib/systemd/system/$NAME.service"
GUI_BIN="/usr/bin/$NAME-gui"
DESKTOP="/usr/share/applications/$NAME.desktop"
DESKTOP_TUI="/usr/share/applications/$NAME-tui.desktop"
CODING_BIN="/usr/bin/coding"
PF_CODING_BIN="/usr/bin/pf-coding"
ICON="/usr/share/icons/hicolor/scalable/apps/$NAME.svg"
PURGE=0
DRY_RUN=0
FORCE_MANUAL=0
MARKER="$APP/adverge/orchestrator/__init__.py"

usage() {
  cat <<'USAGE'
Usage: ./uninstall.sh [--purge] [--dry-run] [--force-manual]

  --purge         also remove state, the installed app, and /etc env file
  --dry-run       print the plan, change nothing
  --force-manual  remove a tree/unit that dpkg does not know about
USAGE
}

die() { echo "ERROR: $*" >&2; exit 2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --purge) PURGE=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force-manual) FORCE_MANUAL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (try --help)" ;;
  esac
done

if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 || die "uninstalling needs root; re-run with sudo"
  SUDO=(sudo)
else
  SUDO=()
fi

run() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '  would run: %s\n' "$*"
  else
    "$@"
  fi
}

INSTALLED=0
if command -v dpkg-query >/dev/null 2>&1; then
  STATUS="$(dpkg-query -W -f='${Status}' "$NAME" 2>/dev/null || true)"
  case "$STATUS" in *"install ok installed"*) INSTALLED=1 ;; esac
fi

echo "== $NAME"
echo "   package installed: $INSTALLED"
echo "   app directory    : $APP"
echo "   unit             : $UNIT"
echo "   native client    : $GUI_BIN"

# Stop before removing files; ignore "not loaded".
run "${SUDO[@]}" systemctl stop "$NAME.service" >/dev/null 2>&1 || true
run "${SUDO[@]}" systemctl disable "$NAME.service" >/dev/null 2>&1 || true

if [ "$INSTALLED" -eq 1 ]; then
  if [ "$PURGE" -eq 1 ]; then
    run "${SUDO[@]}" dpkg --purge "$NAME"
  else
    run "${SUDO[@]}" dpkg --remove "$NAME"
  fi
else
  if [ "$FORCE_MANUAL" -ne 1 ]; then
    echo "Package is not installed by dpkg; nothing removed."
    echo "If this is a manual install, re-run with --force-manual."
    exit 0
  fi
  if [ -f "$UNIT" ]; then
    run "${SUDO[@]}" rm -f "$UNIT"
    run "${SUDO[@]}" systemctl daemon-reload >/dev/null 2>&1 || true
  fi
  [ -f "$GUI_BIN" ] && run "${SUDO[@]}" rm -f "$GUI_BIN"
  [ -f "$CODING_BIN" ] && run "${SUDO[@]}" rm -f "$CODING_BIN"
  [ -f "$PF_CODING_BIN" ] && run "${SUDO[@]}" rm -f "$PF_CODING_BIN"
  [ -f "$DESKTOP" ] && run "${SUDO[@]}" rm -f "$DESKTOP"
  [ -f "$DESKTOP_TUI" ] && run "${SUDO[@]}" rm -f "$DESKTOP_TUI"
  [ -f "$ICON" ] && run "${SUDO[@]}" rm -f "$ICON"
  if [ -d "$APP" ]; then
    [ -f "$MARKER" ] || die "refusing to remove $APP: marker missing"
    run "${SUDO[@]}" rm -rf "$APP"
  fi
fi

if [ "$PURGE" -eq 1 ]; then
  [ -d "$STATE" ] && run "${SUDO[@]}" rm -rf "$STATE"
  [ -f "$ENV_FILE" ] && run "${SUDO[@]}" rm -f "$ENV_FILE"
else
  echo "Kept $ENV_FILE and $STATE (use --purge to remove them)."
fi

echo "Done."
