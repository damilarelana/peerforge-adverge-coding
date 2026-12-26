#!/usr/bin/env bash
# Exercise the package through dpkg itself, without root and without touching
# the host. dpkg gets a disposable --root and DPKG_ROOT is exported, so the
# maintainer scripts lay down and remove files inside that root only.
#
# This is a real dpkg install and purge (not an extraction). The image-install
# branch of postinst is what runs here: no system user is created and no unit is
# started, which is the correct behaviour for a root that is not the target
# system. A normal install still creates the user and enables the unit.
set -euo pipefail

# dpkg insists on uid 0 even with --root; an unprivileged user namespace gives
# it one without giving it the host. Re-exec inside the namespace once.
if [ "${PF_IN_USERNS:-0}" != "1" ]; then
    exec unshare -r env PF_IN_USERNS=1 "$0" "$@"
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -f "$ROOT_DIR/VERSION" ] && [ -d "$ROOT_DIR/design" ]; then
  CHECKOUT="$ROOT_DIR"
else
  CHECKOUT="$(cd "$ROOT_DIR/../.." && pwd)"
fi
DEB="${1:-$(ls "$CHECKOUT"/releases/work/*.deb "$CHECKOUT"/releases/v*/*.deb "$ROOT_DIR"/dist/*.deb 2>/dev/null | sort | tail -1 || true)}"
[ -n "$DEB" ] && [ -f "$DEB" ] || { echo "ERROR: no .deb to test" >&2; exit 2; }
NAME=peerforge-adverge-coding
TMP="$(mktemp -d "${TMPDIR:-/tmp}/pf-dpkg-root.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/etc" "$TMP/var/lib"
printf 'root:x:0:0:root:/root:/bin/sh\n' > "$TMP/etc/passwd"
printf 'root:x:0:\n' > "$TMP/etc/group"

DPKG=(dpkg --root="$TMP" --force-depends --force-script-chrootless)

echo "== dpkg -i --root (real install, disposable)"
"${DPKG[@]}" -i "$DEB" >"$TMP/install.log" 2>&1 || {
    echo "INSTALL FAILED"; tail -30 "$TMP/install.log"; exit 1; }

grep -q "Setting up $NAME" "$TMP/install.log" \
    && echo "ok   package configured" || { echo "BAD  not configured"; exit 1; }
grep -q "image install" "$TMP/install.log" \
    && echo "ok   postinst took the DPKG_ROOT branch" \
    || { echo "BAD  image-install branch not reported"; exit 1; }

for path in "opt/$NAME/adverge/orchestrator/__init__.py" \
            "opt/$NAME/gui/native/peerforge_native.py" \
            "usr/bin/$NAME" \
            "usr/bin/$NAME-gui" \
            "usr/share/applications/$NAME.desktop" \
            "usr/share/icons/hicolor/scalable/apps/$NAME.svg" \
            "lib/systemd/system/$NAME.service" \
            "var/lib/$NAME"; do
    [ -e "$TMP/$path" ] && echo "ok   /$path" || { echo "MISS /$path"; exit 1; }
done
grep -q "^Description=PeerForge Adverge v9.10" \
    "$TMP/lib/systemd/system/$NAME.service" \
    && echo "ok   unit description" || { echo "BAD  unit"; exit 1; }
if /usr/bin/python3 "$TMP/opt/$NAME/gui/native/peerforge_native.py" --version \
        | grep -q "PeerForge Adverge Coding 9.10"; then
    echo "ok   native launcher --version"
else
    echo "BAD  native launcher"; exit 1
fi

echo "== dpkg --purge --root"
"${DPKG[@]}" --purge "$NAME" >"$TMP/purge.log" 2>&1 || {
    echo "PURGE FAILED"; tail -30 "$TMP/purge.log"; exit 1; }
[ ! -e "$TMP/opt/$NAME" ] && echo "ok   /opt removed on purge" \
    || { echo "BAD  /opt remains"; exit 1; }
[ ! -e "$TMP/var/lib/$NAME" ] && echo "ok   state removed on purge" \
    || { echo "BAD  state remains"; exit 1; }

echo "RESULT: PASS"
