# Setup notes

**PeerForge Adverge (coding).** Read this once and keep the file: the desktop notification is a ping, not a record.

## Where your data goes

- **Run state** - `$ADVERGE_STATE_DIR`, else `${XDG_STATE_HOME:-~/.local/state}/peerforge-adverge-coding`; the installed service uses `/var/lib/peerforge-adverge-coding`
- **Curated sources** - `$ADVERGE_SOURCES_DIR`, else the private user state root
- **Optional user workspace** - Settings -> Data workspace (or `--workspace PATH` for one run) selects an absolute writable folder for curated writes; runtime state stays in the user state root
- **References** - `references/` inside the install, read-only; your own shelf goes where the state root is writable
- **Provider records** - written by Settings -> Providers; secrets never enter git or the package

## Keys

Provider keys: `~/.config/peerforge/secrets.env`, mode `0600`, outside every checkout; the installed service reads `/etc/peerforge/secrets.env` when it runs as its own user. A key already exported in the environment wins.

## Nothing you add is uploaded

These products run on this machine. Nothing under your home directory is committed, packaged or sent anywhere. `git status` in a checkout shows only tracked files; your data is ignored by path.

## Where this text lives

- the Guide page (Guide -> Setup notes) - selectable, printable, `Save as`
- `docs/setup-notes.md` in the source tree
- `/usr/share/doc/peerforge-adverge-coding/setup-notes.txt` and `README.Debian`
