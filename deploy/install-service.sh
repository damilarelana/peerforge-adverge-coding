#!/usr/bin/env bash
# Install this tree as a systemd unit under a name that identifies the codebase.
#
# Why the name is not optional: several PeerForge-derived engines can live on one
# host, and they all default to port 8765. A shared unit name (peerforge.service
# or peerforge-adverge.service) makes `systemctl restart` pick a tree at random
# and lets one engine stop another. This installer refuses those two names
# unless --force is given, and refuses a port that is already bound.
#
#   sudo ./deploy/install-service.sh                 # peerforge-adverge-coding, 8765
#   sudo ./deploy/install-service.sh --port 8766     # second engine on the host
#   sudo ./deploy/install-service.sh --auto-port     # first free port from 8765
#   ./deploy/install-service.sh --print-unit         # show, install nothing
#   sudo ./deploy/install-service.sh --uninstall
set -euo pipefail

NAME="peerforge-adverge-coding"
PORT="${ADVERGE_PORT:-8765}"
HOST="${ADVERGE_HOST:-127.0.0.1}"
RUN_USER="${SUDO_USER:-${USER:-peerforge}}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
ENV_FILE="/etc/peerforge-adverge-coding.env"
UNIT_DIR="/etc/systemd/system"
DRY_RUN=0
PRINT_UNIT=0
UNINSTALL=0
FORCE=0
AUTO_PORT=0
ALLOW_REMOTE_BIND=0
RESERVED_NAMES=("peerforge" "peerforge-adverge")

usage() {
  cat <<'USAGE'
Install this tree as a systemd unit under a name that identifies the codebase.

  sudo ./deploy/install-service.sh                 # peerforge-adverge-coding, 8765
  sudo ./deploy/install-service.sh --port 8766     # second engine on this host
  sudo ./deploy/install-service.sh --auto-port     # first free port from 8765
  ./deploy/install-service.sh --print-unit         # show the unit, install nothing
  sudo ./deploy/install-service.sh --uninstall

Options: --name --port --host --user --python --repo --env-file
         --auto-port --dry-run --print-unit --uninstall --force
         --allow-remote-bind   accept a non-loopback --host (exposure risk)
USAGE
}

die() { printf 'ERROR: %s\n' "$*" >&2; exit 2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --name) NAME="${2:?--name needs a value}"; shift 2 ;;
    --port) PORT="${2:?--port needs a value}"; shift 2 ;;
    --host) HOST="${2:?--host needs a value}"; shift 2 ;;
    --user) RUN_USER="${2:?--user needs a value}"; shift 2 ;;
    --python) PYTHON="${2:?--python needs a value}"; shift 2 ;;
    --repo) REPO="${2:?--repo needs a value}"; shift 2 ;;
    --env-file) ENV_FILE="${2:?--env-file needs a value}"; shift 2 ;;
    --auto-port) AUTO_PORT=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --print-unit) PRINT_UNIT=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    --force) FORCE=1; shift ;;
    --allow-remote-bind) ALLOW_REMOTE_BIND=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1 (try --help)" ;;
  esac
done

REPO="$(cd "$REPO" && pwd)" || die "repository path does not exist"
case "$REPO" in
  *[[:space:]]*) die "repository path contains whitespace ('$REPO'); systemd unit values would need quoting. Move the tree or install by hand." ;;
esac
[ -f "$REPO/deploy/peerforge.service" ] || die "missing $REPO/deploy/peerforge.service"
[ -d "$REPO/gui/backend" ] || die "$REPO does not look like the Coding engine (no gui/backend)"

unit_path() { printf '%s/%s.service' "$UNIT_DIR" "$NAME"; }

port_owner() {
  # Print the process/unit listening on the port, if any.
  if command -v ss >/dev/null 2>&1; then
    ss -ltnp 2>/dev/null | awk -v p=":$1" '$4 ~ p"$" {print; exit}'
  elif command -v netstat >/dev/null 2>&1; then
    netstat -ltnp 2>/dev/null | awk -v p=":$1" '$4 ~ p"$" {print; exit}'
  fi
}

port_free() {
  local port="$1"
  [ -z "$(port_owner "$port")" ]
}

default_port_claimants() {
  # Units that do not currently listen but are configured for the same port.
  # The research console on this host is the concrete case: `systemctl is-active`
  # says active, `ss` shows no socket, and its command still defaults to 8765.
  command -v systemctl >/dev/null 2>&1 || return 0
  local unit env_text exec_text
  for unit in $(systemctl list-unit-files 'peerforge*.service' --no-legend 2>/dev/null | awk '{print $1}'); do
    [ "$unit" = "$NAME.service" ] && continue
    env_text="$(systemctl show "$unit" -p Environment --value 2>/dev/null || true)"
    exec_text="$(systemctl show "$unit" -p ExecStart --value 2>/dev/null || true)"
    # A unit that runs a `serve` command with no explicit --port is on its
    # CLI default, which for every engine in this family is 8765.
    if printf '%s' "$env_text" | grep -qE 'ADVERGE_PORT=8765|PORT=8765'; then
      printf '%s\n' "$unit"; continue
    fi
    if printf '%s' "$exec_text" | grep -q 'serve'; then
      if printf '%s' "$exec_text" | grep -qE -- '--port[= ]8765'; then
        printf '%s\n' "$unit"; continue
      fi
      if ! printf '%s' "$exec_text" | grep -qE -- '--port'; then
        printf '%s (default port)\n' "$unit"
      fi
    fi
  done
}

pick_port() {
  local port=8765
  if [ -n "$(default_port_claimants)" ]; then port=8766; fi
  while [ "$port" -le 8785 ]; do
    if port_free "$port"; then printf '%s' "$port"; return 0; fi
    port=$((port + 1))
  done
  return 1
}

peerforge_units() {
  if command -v systemctl >/dev/null 2>&1; then
    systemctl list-units --type=service --all --no-legend 2>/dev/null \
      | awk '{print $1}' | grep -i '^peerforge' | sed 's/\.service$//' || true
  fi
}

if [ "$UNINSTALL" -eq 1 ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "would stop, disable and remove $(unit_path)"
    exit 0
  fi
  systemctl stop "$NAME" 2>/dev/null || true
  systemctl disable "$NAME" 2>/dev/null || true
  rm -f "$(unit_path)"
  systemctl daemon-reload 2>/dev/null || true
  echo "Removed $NAME.service. $ENV_FILE was left in place (it holds keys)."
  exit 0
fi

case " ${RESERVED_NAMES[*]} " in
  *" $NAME "*)
    if [ "$FORCE" -ne 1 ]; then
      die "'$NAME' is the ambiguous name this installer exists to prevent. Use --name peerforge-adverge-coding (or --force)."
    fi
    ;;
esac

[ "$(id -u)" -eq 0 ] || [ "$PRINT_UNIT" -eq 1 ] || [ "$DRY_RUN" -eq 1 ] \
  || die "run as root (sudo) to install a system unit, or use --print-unit"

if [ "$AUTO_PORT" -eq 1 ]; then
  PORT="$(pick_port)" || die "no free port in 8765-8785"
  echo "Chose port $PORT (8765 is bound or claimed by another engine)."
fi

case "$PORT" in
  ''|*[!0-9]*) die "port must be a number, got '$PORT'" ;;
esac
[ "$PORT" -ge 1 ] && [ "$PORT" -le 65535 ] || die "port must be between 1 and 65535"

CLAIMANTS="$(default_port_claimants || true)"
if [ "$PORT" -eq 8765 ] && [ -n "$CLAIMANTS" ] && [ "$FORCE" -ne 1 ]; then
  echo "Port 8765 is free now, but another engine on this host claims it by default:" >&2
  printf '%s\n' "$CLAIMANTS" | sed 's/^/  /' >&2
  die "starting on 8765 would race it the moment it binds. Re-run with --port 8766 or --auto-port."
fi

OWNER="$(port_owner "$PORT" || true)"
if [ -n "$OWNER" ]; then
  echo "Port $PORT is already bound:" >&2
  echo "  $OWNER" >&2
  echo "PeerForge-derived units on this host:" >&2
  peerforge_units | sed 's/^/  /' >&2 || true
  if [ "$FORCE" -ne 1 ]; then
    die "refusing to install a second engine on port $PORT. Re-run with --port 8766, --auto-port, or --force."
  fi
  echo "Continuing because --force was given; the service will fail to bind." >&2
fi

EXISTING="$(unit_path)"
if [ -f "$EXISTING" ] && [ "$FORCE" -ne 1 ]; then
  EXISTING_DIR="$(sed -n 's/^WorkingDirectory=//p' "$EXISTING" | head -1)"
  if [ -n "$EXISTING_DIR" ] && [ "$EXISTING_DIR" != "$REPO" ]; then
    die "$EXISTING already exists for $EXISTING_DIR, not $REPO. Use --name or --force."
  fi
fi

# The console authenticates one local operator and has no user accounts, so a
# non-loopback bind publishes every write route. Refuse it unless the caller
# accepts that risk in words, and then record the opt-in in the unit itself
# (the service would refuse the same bind at startup otherwise).
case "$HOST" in
  127.0.0.1|localhost|::1) ;;
  *)
    if [ "$ALLOW_REMOTE_BIND" -ne 1 ]; then
      die "refusing --host '$HOST': the console has no network authentication and this would expose the local API, task data and provider keys to anyone who can reach the port. That is the risk of a non-loopback bind. Re-run with --host 127.0.0.1, or add --allow-remote-bind behind a trusted reverse proxy or firewall."
    fi
    ;;
esac

RENDERED="$(mktemp)"
trap 'rm -f "$RENDERED" "$RENDERED.allow"' EXIT

sed \
  -e "s|WorkingDirectory=/opt/peerforge-adverge-coding|WorkingDirectory=$REPO|g" \
  -e "s|/opt/peerforge-adverge-coding|$REPO|g" \
  -e "s|^User=peerforge$|User=$RUN_USER|" \
  -e "s|^Group=peerforge$|Group=$(id -gn "$RUN_USER" 2>/dev/null || echo "$RUN_USER")|" \
  -e "s|^Environment=ADVERGE_PORT=8765$|Environment=ADVERGE_PORT=$PORT|" \
  -e "s|^Environment=ADVERGE_HOST=127.0.0.1$|Environment=ADVERGE_HOST=$HOST|" \
  -e "s|^ExecStart=/usr/bin/python3 |ExecStart=$PYTHON |" \
  -e "s|^EnvironmentFile=-/etc/peerforge-adverge-coding.env$|EnvironmentFile=-$ENV_FILE|" \
  -e "s|^Description=.*$|Description=PeerForge Adverge v9.10 - Coding engine ($NAME)|" \
  "$REPO/deploy/peerforge.service" > "$RENDERED"

if [ "$ALLOW_REMOTE_BIND" -eq 1 ]; then
  sed -e "s|^Environment=ADVERGE_HOST=.*$|&\nEnvironment=ADVERGE_ALLOW_REMOTE_BIND=1|" \
    "$RENDERED" > "$RENDERED.allow"
  mv "$RENDERED.allow" "$RENDERED"
fi

if [ "$PRINT_UNIT" -eq 1 ]; then
  cat "$RENDERED"
  exit 0
fi

if [ "$DRY_RUN" -eq 1 ]; then
  echo "would install $EXISTING (unit name: $NAME, port: $PORT, repo: $REPO, user: $RUN_USER, host: $HOST, remote_bind: $ALLOW_REMOTE_BIND)"
  diff -u "$REPO/deploy/peerforge.service" "$RENDERED" || true
  exit 0
fi

install -m 0644 "$RENDERED" "$EXISTING"
systemctl daemon-reload
systemctl enable "$NAME" >/dev/null
systemctl restart "$NAME"

cat <<EOF

Installed $NAME.service
  unit    : $EXISTING
  port    : $PORT  (host $HOST, remote bind allowed: $ALLOW_REMOTE_BIND)
  user    : $RUN_USER
  repo    : $REPO
  env file: $ENV_FILE  (mode 0600; API keys live here, never in the unit)

  systemctl status $NAME
  journalctl -u $NAME -f
  systemctl restart $NAME

Other PeerForge-derived units on this host are untouched. Check them with:
  systemctl list-units --type=service | grep -i peerforge
EOF
