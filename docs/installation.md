# Installing PeerForge Adverge

## System requirements (Debian package)

- **Platform:** Debian/Ubuntu amd64 with systemd, Python 3.10+. No developer
  checkout, virtualenv, `/home` data or pre-existing service state is required.
- **OS dependencies:** `apt` resolves the declared GTK/WebKit, ffmpeg,
  Cairo/Pango and Playwright/Chromium libraries in one transaction; the `.deb`
  bundles the Python runtime closure under `/opt/peerforge-adverge-coding/site-packages`.
- **Default-enabled auto-provisioning:** `peerforge-coding-tools-provision.service`
  installs **Playwright 1.65.2 + Chromium 159.0.8154.6** (revision 1255),
  **Manim Community 0.22.1**, **Lean 4.36.0 + Lake**, **Z3 4.15.4**, and
  **cvc5 1.1.2** into `/opt/peerforge-tools` with `/usr/local/bin` wrappers.
  No user opt-in is required. First run needs network access; offline/failed
  provisioning leaves a typed `unavailable` renderer state and retries on boot
  or with `sudo systemctl start peerforge-coding-tools-provision.service`.
- **Shared services:** `peerforge-adverge` (recommended by this package)
  supplies the default-enabled AutoSim and Rocq4All auto-provisioners. With
  `--no-install-recommends` those shared services are absent; the five pinned
  toolchains are still provisioned by this package.
- **Credentials and boundaries:** the user supplies their own provider keys or
  Ollama endpoint; no credential is packaged. Lean IR is project-scoped.
- **Data locations:** `/opt/peerforge-adverge-coding` is installed read-only;
  service state is `/var/lib/peerforge-adverge-coding`; user run state is
  `$XDG_STATE_HOME/peerforge-adverge-coding`; tool runtimes are read-only under
  `/opt/peerforge-tools`; secrets are `~/.config/peerforge/secrets.env` (0600)
  or `/etc/peerforge/secrets.env`. Clean-VM installation is the reference
  deployment validation target.

### Manual Playwright fallback

```sh
sudo /usr/bin/python3 -m venv /opt/peerforge-tools/playwright
sudo /opt/peerforge-tools/playwright/bin/pip install \
  playwright==1.65.2 greenlet==3.5.6 pyee==14.0.0 typing-extensions==4.16.0
sudo env PLAYWRIGHT_BROWSERS_PATH=/opt/peerforge-tools/playwright-browsers \
  /opt/peerforge-tools/playwright/bin/playwright install chromium
sudo sh -c 'echo /opt/peerforge-tools/playwright/lib/python3.12/site-packages \
  > /usr/local/lib/python3.12/dist-packages/peerforge_playwright.pth'
sudo ln -sf /opt/peerforge-tools/playwright/bin/playwright /usr/local/bin/playwright
sudo systemctl start peerforge-coding-tools-provision.service
```

Upstream pins: https://pypi.org/project/playwright/1.65.2/ and
https://cdn.playwright.dev/builds/cft/159.0.8154.6/linux64/chrome-linux64.zip.

One entry point. It checks the interpreter, creates what is missing, and tells you what it
did — it never overwrites a configuration and never edits your `PATH`.

```sh
python3 -m adverge.install --dry-run     # what it would touch
python3 -m adverge.install               # do it
python3 -m adverge.cli run "<task>"      # first run
```

## What it creates

| path | when |
| --- | --- |
| `config.json` | only if absent; an existing file is left byte-identical |
| `tasks/`, `ledger/`, `logs/` | only if absent |
| `bin/peerforge` | only if absent and `--no-launcher` was not passed; a `sh` script that runs this tree |

Running it twice reports `unchanged` and creates nothing.

## Why `bin/peerforge` instead of adding to `PATH`

An installer that edits a shell profile cannot be undone by uninstalling. The launcher is a
file you can delete, and its path is printed.

## Why not `adverge/cli/install.py`

The specification's §307.8 file checklist names that path. It cannot exist beside
`adverge/cli.py` — a module and a package of the same name are one directory entry — and the
tree keeps `cli.py` because every caller imports it. The capability lives in
`adverge/install.py`, and the checklist path is recorded as `superseded` in
`docs/declared_not_built.json` with that reason rather than being left as an unexplained
absence.

## System service

`packaging/systemd/peerforge.service` (user unit) and
`packaging/launchd/ai.peerforge.adverge.plist` (launch agent). Both run the tree they sit
beside, both restrict writes to it, and the plist's `WorkingDirectory` is substituted at
install time because a relative path resolves against `/` and launches an agent that cannot
find its own configuration.

```sh
# systemd (user)
cp packaging/systemd/peerforge.service ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now peerforge

# launchd
sed "s|__PEERFORGE_ROOT__|$PWD|g" packaging/launchd/ai.peerforge.adverge.plist \
  > ~/Library/LaunchAgents/ai.peerforge.adverge.plist
launchctl load ~/Library/LaunchAgents/ai.peerforge.adverge.plist
```
