# Deploying this engine as a service

> **Preferred path:** run `./install.sh` from the repository root. It builds and
> installs the `.deb` (`packaging/`, `scripts/build_deb.sh`) and copies the
> checkout to `/tmp` before escalating, which avoids permission errors when the
> checkout is on a mount root cannot read. The unit installer below remains for
> a tree you want to run in place, without packaging.

There is more than one PeerForge-derived engine, and they all default to port
8765. Two collisions are possible and this directory exists to prevent both:

| Collision | Symptom | Guard |
|---|---|---|
| **Unit name** | `systemctl restart peerforge` picks a tree at random; one engine stops another | the installer refuses `peerforge` and `peerforge-adverge` as names |
| **Port** | the second daemon exits with `address already in use` | the installer refuses a port that is already bound **or claimed by default** and names the owner |

`peerforge-adverge-research.service` on this host is exactly that situation
already: its own unit header records that a shared `peerforge-adverge.service`
name made restarts ambiguous, so it namespaces itself. This engine does the same.

## Install

```bash
sudo ./deploy/install-service.sh                 # peerforge-adverge-coding, port 8765
sudo ./deploy/install-service.sh --port 8766     # a second engine on the same host
sudo ./deploy/install-service.sh --auto-port     # first free port from 8765
```

Then:

```bash
systemctl status peerforge-adverge-coding
journalctl -u peerforge-adverge-coding -f
sudo systemctl restart peerforge-adverge-coding
```

Preview without installing:

```bash
./deploy/install-service.sh --print-unit         # the rendered unit
./deploy/install-service.sh --dry-run            # what would change
```

Remove (keeps the env file, which holds keys):

```bash
sudo ./deploy/install-service.sh --uninstall
```

For a packaged install, use the root-level `./uninstall.sh` instead; it also
handles `dpkg --purge`, state, and the env file.

## What the installer does

1. Resolves the repository path and the invoking user (`SUDO_USER`).
2. Refuses the ambiguous unit names unless `--force`.
3. Refuses a port that is already bound, naming the listener, and refuses 8765
   when another PeerForge unit runs a `serve` command that defaults to it.
   The second case is not theoretical: `peerforge-adverge-research` is active
   on this host, shows no socket, and would still race ours when it binds.
   Use `--port`, `--auto-port`, or `--force`.
4. Refuses to overwrite a unit that belongs to a different tree.
5. Renders `peerforge.service` with this tree's paths, user, host and port,
   installs it as `/etc/systemd/system/<name>.service`, then enables and
   restarts it.

## Keys

The unit contains no secrets. It reads an optional root-owned, mode 0600 file:

```
/etc/peerforge-adverge-coding.env
ADVERGE_API_KEY=...
DEEPSEEK_API_KEY=...
```

The key is never written into the shell. A browser opening the console from
this host receives an HttpOnly, SameSite=Strict session cookie (valid for twelve
hours, issued only to loopback clients), so the page can call the same-origin
API while the key stays in the service. If `ADVERGE_API_KEY` is unset, the
service generates a per-start key and prints it to the journal for headless
clients, which send `Authorization: Bearer <key>`.

## Ports and the CLI

The unit sets `ADVERGE_PORT`; `adverge.cli serve` reads it (flag > env >
8765). A headless client against a non-default port uses
`ADVERGE_API_BASE=http://localhost:<port>/api/v3`.

The unit also sets `ADVERGE_HOST=127.0.0.1`. That is a refusal boundary, not
just a default: `serve` rejects a non-loopback host unless
`ADVERGE_ALLOW_REMOTE_BIND=1` is also set, because the console has no user
accounts and publishes every write route. `install-service.sh --host <addr>`
refuses for the same reason and writes the opt-in line only when
`--allow-remote-bind` accepts the exposure (put a trusted proxy or firewall in
front of it).

## The spec-named file

`deploy/peerforge.service` is the source unit named by the specification
(Part 11 §11.1, Part 5 tree). It is a template: the installed unit name is
`peerforge-adverge-coding.service` and the paths/user/port are substituted. The
specification's file path is preserved; the host's unit namespace stays
unambiguous.
