# Task-input identity — what counts as the same input (PART 411)

`gui/backend/main.py` stores a run's inputs under `tasks/<id>/inputs/`. PART 411
keys them by bytes: the same payload uploaded twice for one task reuses the
stored path instead of writing a second copy.

## The decision (`upload_files`)

1. `sha256(data)` is computed per file.
2. If `tasks/<id>/.ingestion/objects.jsonl` holds that digest and the path still
   exists, no file is written; `file_paths` gets the stored path and
   `duplicates` names the received name and the reused path.
3. Otherwise the file is written and one row is appended:
   `{kind, sha256, path, bytes, added_at, text_key}`.
4. The check and the write are one critical section (`_IDENTITY_LOCK`): the
   service is threaded, and two concurrent identical uploads must not both pass
   the check before either records its row.

## The report

`dedupe_report(policy)` scans every task's index, groups by bytes (`exact`) and
text (`text`), orders superset/subset pairs by `added_at`, and returns
`reclaimable` bytes. It is a service function; no HTTP route or panel renders it
yet.

## Clean checkouts

The ledger package (`adverge/ledger/__init__.py`, `reducer.py`) must be tracked:
`adverge/ledger/*.jsonl` is runtime data and is ignored, but ignoring the whole
directory made a fresh worktree import a namespace package and every mode died
with `ImportError: cannot import name 'write_ledger_entry'`. The ignore rule now
covers runtime JSONL/DB files only, and `tests/test_ledger_package_tracked.py`
guards it.

## Limits

- Dedupe is per task: the same bytes in two different tasks are two inputs.
- No trash: sources tombstone, task inputs are not moved to a recycle area.
- Text identity covers `.md`, `.txt`, `.py`, `.json`; binary inputs dedupe by
  bytes only.
