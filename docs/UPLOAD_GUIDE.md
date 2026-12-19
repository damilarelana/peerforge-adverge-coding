# Upload guide — what goes where

The coding console works on **code tasks**, not personal documents. Nothing you
add is packaged.

- installed data: `~/.local/share/peerforge/adverge-coding/data/` (mode 0700)
- source checkout: `tasks/` and `workspace/` (gitignored run state)

| content | where | formats | how |
|---|---|---|---|
| Task descriptions / transcripts | `data/tasks/<task-id>` | md/txt/json | create a run in the console |
| Attached code context | selected from the task workspace | any text file | task setup |
| Run exports | `data/exports/` | md/json | app output |

Do not upload credentials, CVs or other private documents — this product does not
need them.

## Where GUI additions and uploads are saved

Shipped defaults (code, configuration, documentation and shipped references) are read-only. Task context and curated sources you add through the GUI are written to the private user data layer: state under `$ADVERGE_STATE_DIR` or `~/.local/state/peerforge-adverge-coding/` (installed service: `/var/lib/peerforge-adverge-coding/`), with curated sources under `$ADVERGE_SOURCES_DIR`. The app shows the exact saved path after every save; an invalid or unwritable destination is an explicit error with no silent fallback. Runtime logs, tasks, ledgers and provider state stay in your private user state root. An optional user workspace can be chosen in Settings -> Data workspace or with `--workspace PATH` for one run; curated writes then go to that explicit absolute writable folder while state remains in the user state root. Nothing you add is uploaded to GitHub or included in the application package.
