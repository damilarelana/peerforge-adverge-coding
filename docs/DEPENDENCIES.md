# Dependencies and installation contract (coding)

## Installed by the deb

```
Depends: python3 (>= 3.10), systemd, python3-gi, gir1.2-gtk-3.0,
         gir1.2-webkit2-4.1
```

The Python source, TUI, web console, specs and native artefacts are packaged.
The pinned Python runtime closure in `requirements.txt` (`fastapi`, `starlette`,
`uvicorn`, `pydantic`) is installed into
`/opt/peerforge-adverge-coding/site-packages` at package-build time and placed
first on `PYTHONPATH` by every launcher and the systemd unit. Because
`pydantic-core` ships a compiled wheel, the package is `Architecture: amd64`
and must be built on the target Debian/Ubuntu release. The package does
not require the host's distro versions and never asks the user to run `pip`.
No new third-party dependency was added by the final-output artifact slice; it
uses the standard library and the shared `adverge/output_manifest.py`.

## Adversarial review gate

The `.deb` installs `/usr/bin/coding-adversarial` (`pf-coding-adversarial`) and
exposes `coding adversarial` / `adverge adversarial`, and ships
`docs/adversarial_contract.md`. Critic lanes use the existing provider
configuration and stored keys outside the install tree; no external harness
command, `/usr/local` install or manual skill setup is required. Task review
receipts and provider state stay in the existing user state locations; installed
application files remain read-only. Optional external critic overrides
(`--critic lane=COMMAND`) and the portable skill (`--install-skill`) are not
dependencies.

## Required on the host

- Linux with systemd (the deb runs a service) or a user-run checkout.
- Python 3.10+ at `/usr/bin/python3`; the package bundles its Python libraries.
- GTK/WebKit for the native window, resolved by `apt` from `Depends`.
- A writable task/store directory and outbound network for model/harness work.
- For media rendering, the optional tools below; the final-output **run-status
  figure** is generated as inline SVG and needs none of them.

## Shared auto-provisioned services

`peerforge-adverge` is a default `Recommends` dependency. It ships the shared
AutoSim broker and Rocq4All checker provisioners/units; coding's `postinst`
enables any of those units that are present. Their large/downloaded runtimes
stay in `/opt/peerforge-autosim` and `/opt/rocq4all`; state is under
`/var/lib/peerforge-*`; coding's read-only install tree is unchanged.

## Optional

| tool | used for | if missing |
|---|---|---|
| Playwright + Chromium | 1.65.2 + Chromium 159.0.8154.6 (revision 1255); default-enabled `peerforge-coding-tools-provision.service` installs into `/opt/peerforge-tools` | `unavailable` while offline; status SVG/Download .md still work; retries on boot |
| ffmpeg | future MP4/GIF export | `unavailable` |
| Manim / ManimGL | future technical animations | `unavailable` |

Check: `python3 --version`, `command -v ffmpeg ffprobe`, `python3 -c "import playwright"` (optional).
Manual fallback and exact Playwright URLs are in `docs/installation.md#system-requirements-debian-package`.
