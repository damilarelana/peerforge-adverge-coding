# GUI QA — upload and composer submit (2026-12-07)

Server: `python3 -m uvicorn gui.backend.main:app --host 127.0.0.1 --port 8765`
(Chromium via Playwright). The tree was the four-root checkout; the source file
was a 46-byte Markdown note outside the repo.

## Upload

Path: `Sources → Add → Files → choose coding-source.md → Add 1 reference`.

- the staged row showed `coding-source.md · 46 B · md · STAGED`;
- `Add 1 reference` posted `POST /api/v3/sources/files` (200);
- the page said `Added. It is available to the next run.`;
- the recently-added row shows `coding-source.md · file · READY`.

Evidence: `gui-upload.png`.

## Composer submit

Path: `Work → Swarm · Solo`, task
`Create a file hello.py whose only content is: print('hello')`, `Submit task`.

- `Submit task` posted `POST /api/v3/run` (200);
- the run `0a6f7b78-08f9-4a57-ad97-177e04ba1c67` appears in the run ledger with
  duration 3 s and `has_result: true`;
- the run is `FAILED` with outcome `placeholder`: the composer warned
  `Engine offline — no model is called`, so the engine wrote the fail-closed
  placeholder (`NotImplementedError`) and the deterministic checks failed 0/2.
  This is the offline state, not a broken submit; the CLI AC matrix on the same
  host used live providers.

Evidence: `gui-run.png`.

## Live run — 2026-12-08

The offline run above is superseded, not deleted: it still shows what the
fail-closed placeholder does. On the staged tree, with
`ADVERGE_AGENT_MODE=http` and `DEEPSEEK_API_KEY` exported, `Submit task` sent the
same description through `opencode` to the live route.

- `b93ed12b-964b-4a24-9586-8f5b53590eab` — **completed**, 718 input / 914
  output tokens, `$0.00035644`, `final/stage_output.md` 533 B, **1/2 checks**.
- `4ddfa054-93c0-4005-a29f-33be555f4421` — **completed**, 718 / 1,224 tokens,
  `$0.00044324`, `final/stage_output.md` 1,444 B, **1/2 checks**.

The failed check is an unmeasured gate (`assertions_not_removed` on the first
round and `cyclomatic_complexity` without radon), not a red test: pytest, mypy,
ruff, coverage line/branch, the canary and dead-code all passed. The matrix
entry is `docs/qa/2026-12-07-gui-matrix/coding/14-run-live.png`; the confirm
strings and run record are in `dialog-evidence.json` beside it.

Two defects were found and fixed by this run: the stager dropped
`adverge/ledger` as if it were run state, and Work's one terminal artefact
reload was nested where an earlier successful read prevented it.
