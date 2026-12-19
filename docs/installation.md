# Installing PeerForge Adverge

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
