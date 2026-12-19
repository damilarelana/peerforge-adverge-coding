# Clean-up plan — PeerForge Adverge Coding (`peerforge-adverge-coding`)

**Status: plan v2 executed (2026-12-06).** The four-root migration is complete;
this file is the historical migration brief. The current plan is
`docs/plans/2026-12-07-p2-p6-and-trio-port.md`.

**Reviewed 2026-12-08:** this migration brief is historical; the current
closure state is below and in `docs/OPEN_GAPS.md` / `docs/handoffs/HANDOFF.md`.

## 1. What this repository is

operator coding console: propose, critique and verify code repairs in task workspaces.

The runnable POC is the **staged `production/` copy** (assembled from
`development/code`), not the repository root. `design/specs/audits/*_refimpl/`
fixtures are spec assets and stay untouched.

## 2. Four-root layout (the target)

```
peerforge-adverge-coding/
  design/
    specs/   end-to-end spec that can rebuild development from scratch: the
             v9.10 spec, architecture/design decisions, diagrams, UX/design
             system, guidelines, API contracts
    data/    persistent canonical data, never deleted:
             historical/  preservation copy of the historical private folders
                          (kept private, gitignored, mode 0700)
             seed/        public-provenance content that may ship (only where
                          the product has any)
  development/
    code/    source of truth: runtime code, tests, FOUNDATIONS, packaging,
             build scripts, dev tooling, native sources, user-guide sources
    data/    developer test uploads/fixtures/outputs (ignored; private local
             test material lives here and nowhere else)
  production/
    code/    assembled staging install copied from development/code by the
             build; the live test target; wiped per test cycle
    data/    disposable test data seeded from design/data (+ development/data
             fixtures); wiped per test cycle
  releases/
    vX.Y.Z/  final .deb(s) + checksums/signatures
    work/    ephemeral build staging (gitignored, wipeable)
  README.md VERSION LICENSE AGENTS.md .gitignore .github/    # root meta files
```

Pipeline: `development/code` → build → `production/code`+`production/data` →
live test → package → `releases/vX.Y.Z/`. Edited source exists only in
`development/code`; `production/` is never hand-edited; `design/` is never read at
runtime; private data never enters a deb.

## 3. Why (measured defects in this repository)

The deb today ships:

| shipped tree | files | why it is wrong |
|---|---|---|
| `FOUNDATIONS/` | 265 | spec-traceability material (development) |
| `design/` | 340 | console tokens (runtime!) + full spec + density doc |
| `docs/` | 136 | user guide mixed with plans/tracking |
| `scripts/` | 67 | dev verifiers/build tooling |
| `ledger/` | 6 | run ledger |
| `reports/` | 1 | development report |
| `dist/` | 3 | build output |
| `tasks/` | empty dir | runtime state location |
| runtime code (`adverge/`, `gui/`, `assets/`, `config/`, `index.html`) | 1 635+ | legitimate |

Tracked/untracked risk material:

- untracked but large: `tasks/` 13 GB (runs), `ledger/` 6.8 MB.
- tracked build artefacts: `dist/` 4 files / 3.2 GB (toolchain bundle), `reports/` 12 files / 8.6 MB (dev records).
- design→runtime coupling: console CSS imports `design/tokens/`; the builder copies the tokens, the full spec and the density doc.

Problems this fixes: private documents could be published; debs are far larger
than runtime needs; design/dev material is indistinguishable from runtime; and the
historical folders make it impossible to say what a fresh install needs.

## 4. Historical folders — preservation and privacy isolation

These folders have existed since the project start and are ~80% likely to contain
private data. They must never be packaged and must be isolated like the API keys
(keys live outside the checkout and a fresh install asks the user for them; these
documents are the same kind of operator-supplied material).

Only `scripts/` exists at the repository root among the six historical folders
(111 files, 65 tracked, 1.5 MB). `credentials/`, `context/`, `guidelines/`,
`plans/`, `prompts/` are absent; historical design material lives in `design/`
(specs, density doc, tokens), `docs/plans/` (3 files), `docs/ARCHITECTURE.md`.

| historical folder | present | likely private | disposition |
|---|---|---|---|
| `scripts/` | yes | mixed (12 name-like tokens, 4 home paths) | runtime verifier needed by the unit → `development/code/scripts`; build/QA/spec tools → development; personal one-offs → preservation vault |
| `docs/plans/`, `docs/qa` | yes | low | preservation vault copy; current design → `design/specs/` |
| `design/` (existing) | yes | low | spec/density docs → `design/specs/`; **tokens are runtime** → `development/code/gui/tokens` |

**Preservation rule (do this first, before any restructuring):** copy the existing
folders into `design/data/historical/` unchanged, verify the copy byte-for-byte,
and leave the originals in place until the agent's clean-up is verified. Folders
listed as absent are simply skipped; where the historical equivalent lives
elsewhere (e.g. `docs/plans/`, `design/` in the research/coding repos) that
equivalent is preserved instead. The preserved tree is `chmod 700`, gitignored
(never committed), and never packed into a deb.

## 5. Mapping into the four roots

- **`design/specs/`** ← current design material: `design/specs`, the density doc, diagrams, `docs/ARCHITECTURE.md`, `docs/MODE_NAMING.md`, `docs/modes.md`, `docs/POC_MAP.md`
- **`design/data/`** ← preservation vault of the historical folders above, plus
  (where applicable) audited public seed content: none — code + user docs only
- **`development/code/`** ← all edited source and development material:
  runtime trees (`adverge/`, `gui/`, `assets/`, `config/`, `index.html`, design tokens after the move, `docs/user-guide/`, native sources) plus development material (`tests/`, `packaging/`, `FOUNDATIONS/`, `reports/`, build/QA/spec scripts, toolchain bundles)
- **`production/code` + `production/data`** ← assembled by the build from
  `development/code` (+ `design/data/seed`); disposable test target
- **`releases/vX.Y.Z/`** ← final packages from the packaging step
- **outside the repo** ← private operator data and run state: `tasks/`, `workspace/`, `ledger/`, native build output

## 6. Isolation and re-ingestion after install

The application must run on a fresh install with **empty user data** (only the
audited public seed, if any), just as it runs with no API keys until the user
supplies them:

- private `context/`/`credentials/`-type material stays outside the package in
  `~/.local/share/peerforge/<product>/data/uploads` (0700); the packaged app has a
  `data/` skeleton only;
- the existing onboarding/ingestion UI guides the user: which documents to upload,
  where they go, accepted formats, and an empty-state checklist (no new screens
  needed — extend the existing ingestion/settings pages); ship
  `docs/UPLOAD_GUIDE.md`;
- `postinst` creates the data skeleton (owned by the install user) and prints the
  guide, never copying private files;
- re-ingestion path: No user-document ingestion. Preserved history is audit only; the runtime
needs no private files. Fresh installs start with empty `tasks/`.
- the `design/data/historical` vault is the operator's private archive; after a
  fresh install they re-upload the documents they want the new installation to
  use (the vault is not read by the app).

## 7. Step-by-step approach for the AI agent

**Phase 0 — preservation (safe, first).**
1. For each existing historical folder: copy to `design/data/historical/<name>`.
2. Verify with `diff -rq`/hashes and record sizes; `chmod -R 700 design/data`; add
   `design/data/historical/` to `.gitignore` (never commit private copies). If
   `design/data/seed/` exists it is the only committable part, guarded by a
   provenance manifest.
3. Never delete the originals in this phase; only copy.

**Phase A — freeze the boundary (tests only, no moves).**
Add `tests/test_tree_contract.py` (production code must not import/read `design/`
or `development/`; `design/` has no runtime readers) and
`tests/test_deb_payload_allowlist.py` (payload must contain only production code +
user docs + `seed/`; no `design/`, `development/`, historical folders, uploads,
run state, tests). Both should be red on today's layout, with zero behaviour change.

**Phase B — split mixed trees and isolate private data.**
Split `scripts/` (runtime → `development/code/scripts`; dev/QA/build → development;
historical → vault), `prompts/` (generic runtime prompts → development/code;
personal prompt texts → user data/vault), and `docs/` (user docs vs design vs
tracking). Untrack private data (keep local copies), add `.gitignore` entries, and
introduce the data-root env contract (`PF_<PRODUCT>_HOME`/`_DATA`, defaults to XDG;
source checkout keeps historical relative paths). Move run state (tasks/ledger/
results/logs) outside the checkout by copy→verify, never delete.

**Phase C — assemble `production/`.**
Build step copies `development/code` + `design/data/seed` into `production/code`
(+ empty `production/data`); run the app from `production/`; update imports,
launchers, systemd units, GUI static roots, native builds and POC maps; spec
amendment for the layout (research PART 491 / coding PART 427 equivalent).

**Phase D — `development/` and `design/`.**
Move tests/FOUNDATIONS/packaging/build scripts/user-guide sources/dev docs into
`development/code`; move design docs/specs into `design/specs`; keep
`development/data` for local fixtures. `releases/work` replaces `build/`,
`releases/vX.Y.Z` replaces `dist/`; remove build outputs from git.

**Phase E — packaging and release.**
Builders stage only `production/`; package tests enforce the allowlist; `postinst`
creates the empty data dir and prints the upload guide; final debs go to
`releases/vX.Y.Z/` with checksums.

**Phase F — docs, guides, suites, gates, commit.**
Update README/ARCHITECTURE/user guides (all formats), diagrams, POC maps,
registers; run all suites, spec cursor/POC map/mode gates, secrets scan; rebuild
debs (do not reinstall); commit on `main`.

## 8. Acceptance criteria

- Deb payload contains no design/development/historical/private/run-state trees
  (enforced by test); `releases/` holds only versioned packages.
- App runs from `production/` and from a fresh deb with empty data; first run
  seeds only audited public content.
- `design/specs` has no runtime readers; private material exists only in the
  vault (gitignored, 0700) and the operator's XDG data dir.
- Keys unchanged: secrets store outside the repo, loader refuses in-repo stores,
  payload scan clean.
- All existing tests/gates green; shared files byte-identical where pinned.

## 9. Risks

- **Data loss:** copying/moving user documents; mitigation is Phase 0 copy +
  `diff -rq` verification, originals kept until Phase F.
- **Git history:** the historical private files are already in past commits;
  untracking does not remove them from clones. History rewrite (`git filter-repo`)
  is destructive and needs explicit approval.
- **Design/data is private:** if `design/data/historical` is committed, the
  private content enters git. It must be gitignored (or encrypted); the deb build
  must never read it.
- **Breakage:** moving runtime code hits imports, units, GUI paths, native builds
  and spec pins; phased moves + boundary tests + the checkpoint tag
  (`checkpoint/2026-12-04-pre-next-request`) are the rollback path.
- **Old debs:** already-built debs still contain the private/design content; do
  not distribute them until rebuilt from the cleaned tree.
- **Partial state:** resume from the last phase commit; never hand-edit paths.

## 10. Manual steps the operator can do now

Safe and reversible (no code changes, improves privacy immediately):

```bash
# 1. Back up the repository once (exclude giant build dirs), then do the
#    preservation copy below; stop the app before later moves.
tar -C .. -czf ~/peerforge-backup/peerforge-adverge-coding-$(date +%F).tgz     --exclude=peerforge-adverge-coding/build --exclude=peerforge-adverge-coding/dist --exclude=peerforge-adverge-coding/.git     --exclude=peerforge-adverge-coding/node_modules peerforge-adverge-coding
```

**Preservation commands for this repo:**

```bash
cd /opt/peerforge
mkdir -p design/data/historical
cp -a scripts design/data/historical/
cp -a docs/plans design/data/historical/docs-plans 2>/dev/null || true
cp -a design design/data/historical/design 2>/dev/null || true
chmod -R 700 design/data
```

**Do not do manually:** renaming runtime trees, changing build-script include
lists, moving runtime prompts/tokens/eval data, or rewriting git history — those
need source edits the agent must make.

## 11. Assumptions / decisions the agent will use unless told otherwise

- Four-root layout as in §2; root meta files stay at the repository root.
- `design/data/historical/` is private, gitignored and 0700; public ship-able
  content goes to `design/data/seed/` with a provenance manifest.
- Private documents are supplied by the operator after install (XDG data dir);
  the packaged app ships an empty data skeleton and an upload guide.
- Existing local data is copied, verified, then the operator decides whether to
  delete the originals; the agent never deletes user data.
- Debs are rebuilt after the cleanup and are not reinstalled as part of it.

## 12. Repository-specific notes

POC = the product tree; `design/specs/audits/*_refimpl/` fixtures stay untouched.


## Execution status (2026-12-06) — COMPLETE

- **Layout:** four-root. The checkout root holds only `design/`, `development/`,
  `production/`, `releases/` plus project meta (`.git/`, `.github/`,
  `.gitignore`, `README.md`, `VERSION`). Nothing else lives there: the test
  configuration moved to `development/code/pytest.ini`, the MCP server config to
  `development/code/.mcp.json`, and the compatibility-symlink bootstrap is gone.
- **Measured:** suite from `development/code` (see below); payload allowlist
  green against the rebuilt deb; trust `--check` prints `PASS ... anchor head`;
  secrets scan clean.
- **Package:** `releases/v9.10.58/peerforge-adverge-coding_9.10.58_all.deb`
  (74 MB, sha256 `fca8a266…a0120`) with `.sha256` and `RELEASE.json`; **not
  installed**. Staging is `releases/work`; the signed toolchain bundle is
  `releases/toolchains/` (INV-5610).
- **State:** `tasks/`, `workspace/`, `ledger/` live under `development/code`
  and are gitignored. The suite runs from `development/code`, so the historical
  relative names resolve against the real directories and no session link is
  created anywhere, including in sibling checkouts.
- **Exceptions (documented):** `design/specs/` and
  `design/OPERATOR-CONSOLE-DENSITY.md` stay in `design/`; runtime tokens moved to
  `development/code/gui/tokens/`; `install.sh`/`uninstall.sh` live in
  `development/code/scripts/` (the spec pins `scripts/install.sh`, not a root
  file); `development/code/.mcp.json` is tool meta beside the `FOUNDATIONS` tree
  it launches.
- **Inventory:** the two pre-existing `test_inventory` failures were fixed by
  modelling the spec-declared optional JSONL stores as generated runtime state
  (`RUNTIME_STATE_PATHS`), not by creating empty operator ledgers or hiding the
  paths.

The self-contained cross-repo execution brief lives in the research repository at
`development/code/docs/OPEN_GAPS.md` §102 (and §104/§105 for the research pilot),
with the companion summary in
`development/code/docs/handoffs/ADVERGE_MEDIA_CONJECTURE_HANDOFF.md` §21.79. Read
those first; they carry the invariants (shared pinned files, trust reseal order,
spec/complete-copy/guide regeneration, payload allowlist), the per-repo mappings,
the execution order (research → supervisor → job → study → coding), verification
commands and acceptance criteria.

## Anti-repeat migration checklist (learned the hard way from research)

Apply these rules to every remaining repository BEFORE declaring the migration done.
They exist because the first research pass left scratchpads and spec-pinned files
at the root, which is exactly what must not repeat.

1. **No scratchpads at the root, ever.** `dist/`, `build/`, `stage/`, `test-output*`,
   `results/`, `tasks/`, caches, logs and generated reports must end up in
   `releases/work` (build staging), `releases/shared` (shared artefacts),
   `development/code/.pytest_cache` (pytest cache_dir), or XDG state. Delete them
   before the final commit and verify with `ls -A` after a full test run.
2. **Move and delete in the same pass.** Every old top-level directory is either
   moved into `design/`, `development/code`, `production/` or `releases/`, or
   deleted. Do not leave empty four-root markers or old trees behind (the empty
   markers were themselves confusing and had to be removed from four repos).
3. **Root may keep only four folders + project meta.** Meta = README, VERSION,
   AGENTS/GEMINI docs, `.git`, `.github`, `.gitignore`, plus only those root files
   the **spec pins** (research: `agents.yaml`, `agents.example.yaml`,
   `install.sh`). A file that is not spec-pinned and not meta moves. Moving a
   spec-pinned file requires a spec amendment, not a silent move; document the
   exception in this plan. Test configuration is *not* meta: it moves beside the
   suite it configures.
4. **No tracked or session compatibility symlinks.** The suite runs from the
   application root (`cd development/code && python -m pytest`), where every
   historical relative name is a real directory. A bootstrap `conftest.py` that
   recreates those names as links is forbidden: it wrote into sibling checkouts
   and left real runtime state at the checkout root when a run was killed.
   Verify `find <checkout> -maxdepth 1 -type l` is always empty and
   `find <checkout> -maxdepth 1 -name __pycache__` is empty after a run.
5. **Tests: marker root, not depth.** Replace `Path(__file__)...parents[n]` and
   `.parent.parent` with the marker `_repo_root()` helper; migrate every test
   module in the same commit. A half-migrated test root produces dozens of
   misleading failures.
6. **Builders: app root in, release out.** Builder sources `development/code`,
   reads version/README from the repository root with a fallback, and writes
   `releases/work/<version>`. Never recreate `dist/` or `build/`.
7. **Trust and audit tools need path translation.** `harness_trust` must resolve
   the marker checkout and translate committed paths to `development/code/<rel>`;
   `control_plane_manifest.py --write` must seal the moved files; the audit tool's
   runtime root is the app root while its spec/design root is the checkout. Reseal
   after the final commit and check `--check` prints the HEAD anchor.
8. **Scrub audit-scanned docs.** Vendor identifiers, stale spec paths and hidden tool dirs
   style tokens in moved reports trigger the purge audit. Archive old drafts and
   reports under `design/specs/legacy/` (outside the runtime scan) and keep
   development documentation free of prohibited identifiers.
9. **Cross-repo tests must be layout-aware.** Research/local-model/spec tests read
   sibling trees. Resolve a path as `<sibling>/<rel>` first, then
   `<sibling>/development/code/<rel>` (or create session-only sibling links). Do
   not edit the sibling repos just to satisfy one repo's tests.
10. **State and seeds go to the right root.** Operator state to XDG (or the
    documented data dir); public seed material to `design/data/seed` with manifest
    and provenance; never ship private data or leave it at the root.
11. **Trust/spec order after every change:** commit -> `spec/resync_complete.py`
    -> copy live spec to `archive/` -> regenerate guides -> reseal trust -> commit
    seal -> full suite from the repo root.
12. **Root-owned leftovers:** a `dist/` built with sudo cannot be deleted as the
    user. Prefer non-root builds; if one exists, the operator must run
    `sudo rm -rf dist` and the plan must say so.
13. **Final gate:** full suite green, payload allowlist green, `ls -A` shows only
    the four roots + meta (+ documented spec-pinned files), no symlinks, no
    caches, no `dist/`.

### Coding-specific migration brief (apply checklist first)
Current state: old layout; Phases 0/B/E done; suite 2103/4; deb carries the
spec-required signed toolchain bundle (INV-5610). Required before declaring done:
1. Migrate its 94 test modules to the marker root; move `adverge gui assets config
   index.html native sources scripts tests packaging FOUNDATIONS reports
   docs/user-guide` into `development/code`; design specs/density stay
   `design/specs`; runtime tokens into `development/code/gui/tokens` (no runtime
   design-token reads).
2. Keep the signed toolchain bundle as a release artefact consumed by the builder
   (never a root `dist/`); builder sources `development/code`, writes
   `releases/work`; state (`tasks/workspace/ledger`) to XDG.
3. Delete old `dist/`/build leftovers, caches, old top-level trees; run Parts
   387/388/389/417 gates green; payload allowlist; then verify the root is only
   four folders + meta (+ any spec-pinned files, documented).

## production/ policy — disposable QA only

`production/` is **only** the temporary install/stage area for testing and QA of
the application. It is not a source tree, and nothing in it persists:

- `production/code/` and `production/data/` are generated staging and gitignored.
- Stage/install there, run QA, then delete the contents. Research:
  `python3 development/code/scripts/stage_production.py --clean`; other repos:
  delete `production/code` and `production/data`.
- Release build staging belongs in `releases/work/`; final packages in
  `releases/v<version>/`; operator state in XDG. No QA copy belongs in
  `development/`, `design/` or the repository root.
- Only `production/README.md` is committed. After QA, `production/` contains just
  that README (verify with `ls -A production`).

## Manual QA / security status (2026-12-06)

- Security: shared secrets and API keys are loaded only from
  `~/.config/peerforge/secrets.env` (0600) and per-product
  `~/.config/peerforge/env/*.env` (0600, dir 0700); the loaders refuse a path
  inside a checkout and never read a checkout `.env`. Rebuilt-packaged content was
  scanned: no secrets, credentials or private keys ship.
- QA: research's console was smoke-tested for real from `production/` (staged app,
  backend started, `/` 200 with the full page and `/api/v3/admission/status` 200
  JSON); `production/` was cleaned afterwards. Exhaustive click/theme/dropdown/
  navigation and multi-monitor testing of every page in every GUI is **not yet
  done** and must not be claimed; do it from `production/` next, then clean it.
- Font audit: keep the shared `--pf-fs-*` tokens; the known literal outliers are
  research (tokens only), coding (15x `13px`), job-search (many `11px`/`12px`),
  study (`12px`/`1em`), supervisor (legacy `--pf-c-*`). Normalise only after the
  visual QA pass so a styling change cannot break a window again.
- Debs: all five rebuilt and published in their release folders; no peerforge deb
  was installed, so there was nothing to uninstall.

## Migration history (2026-12-06)

An earlier attempt was reverted at `checkpoint/pre-coding-migration` after 48
failures. The retry followed the recorded order and is complete: inventory and
builder path resolution first, all 110 test modules converted to the checkout
marker root, the tree move with `git mv`, builder output to `releases/work`,
suite green, trust resealed after the move commit, and only then the old trees
deleted. The checkpoint tags `checkpoint/pre-coding-migration-2026-12-06` and
`checkpoint/pre-coding-migration` remain the rollback path.

Final audit: `ls -A` lists only the four roots plus meta; `find . -maxdepth 1
-type l` is empty; `production/` holds only `README.md`; `git status` is clean.



## Real browser QA (2026-12-06, four-root build)

Driven in Chromium against `uvicorn gui.backend.main:app` from
`development/code` with `ADVERGE_AGENT_MODE=http`:

- Overview, Runs, Settings and the eight surfaces render with no console errors;
  the theme toggle switches dark → light → dark; the mode selector exposes Solo,
  Relay, Sequential, Convergence, Sidekick, Verifier, Reviewer and Phased.
- `swarm_solo` completed in 36 s with `final/stage_output.md` (753 B), 3,739
  tokens and a 1/2 verification row; the run record, files, events and cost panes
  all render it.
- `swarm_relay` on the same trivial task was still in `S0` after three minutes
  and was not recorded as a pass; it is much slower than solo and needs a
  longer, isolated measurement.
- The rebuilt payload has no observations, strategies, learned ledgers, design,
  development, reports or tests; the payload allowlist passes. Full suite
  **2090 passed / 17 skipped**.

## Close-out (2026-12-06, final documentation pass)

- **Code HEAD:** `03a7e53` (this documentation commit follows it on `main`).
- **Root:** `design/ development/ production/ releases/` plus `.git/`, `.github/`,
  `.gitignore`, `README.md`, `VERSION`. No compatibility link, no root test
  configuration; `production/` contains only `README.md`.
- **Suite:** `cd development/code && python3 -m pytest` — 2090 passed /
  17 skipped. **Trust:** `PASS: 18 file(s) checked, anchor head`. **Payload:**
  no design/development/reports/tests/state, no host path, no key-shaped string.
- **Package:** `releases/v9.10.58/peerforge-adverge-coding_9.10.58_all.deb`,
  76,958,784 bytes, sha256 `f191da0f64341bb9f9eeeb0365408339c6aec0ca33de75c1c2cb8c1f9bb8cec0`.
  Not installed.
- **State:** `tasks/`, `workspace/`, `ledger/` remain gitignored under
  `development/code`; learned observations/strategies and legacy ledgers are
  excluded from the package.

## Remaining work (2026-12-06, third pass) — this supersedes "COMPLETE" above

The tree is four-root and the suite is green, but the **test harness is still at the
checkout root**: `pytest.ini` and `conftest.py`. That conftest re-creates the
historical tree as session symlinks, so the root is only "four roots plus project
meta" *between* runs. Removing it is the last structural step, and it is the one
the operator sees.

**Method — read OPEN_GAPS §119.1 before editing anything.** Before the four-root
move the checkout root *was* the application root, so `ROOT`, `_REPO_ROOT`,
`PROJECT_ROOT`, `_repo_root()` and bare relative paths all named one directory and
modules mix them freely. Convert **one module at a time** until it has a single
marker root and no bare relative path, then move the harness. Never rewrite by
pattern across the tree: the pattern is ambiguous precisely because the two roots
used to be one, and a blanket rewrite produces `development/code/development/code/…`
(measured cost: 98 failures across ~40 modules, OPEN_GAPS §118.4).

Steps, in order:

1. per-module marker conversion, with a green run after each group of modules;
2. `pytest.ini` → `development/code/pytest.ini`; delete the root `conftest.py`;
   put the `sys.path` bootstrap in `development/code/tests/conftest.py`; document
   `cd development/code && pytest` as the command;
3. add `tests/test_root_surface.py` — a root allowlist contract that fails on an
   unexpected entry, a symlink, a historical tree name, or a stray root harness
   (study ships the reference implementation);
4. reseal the control plane: commit → `control_plane_manifest.py --write` → commit;
5. rebuild the package afterwards so it matches HEAD (register §120, item 6).

**Do not lose a file while moving it.** The backup cross-check found **0 lost code
files** in this repository (OPEN_GAPS §119.2), and §119.3 is the destination map —
use it rather than inventing a location.

**Repo-specific:** 94 test modules; measured suite 2090 passed / 17 skipped at
`07c94e4`. `.mcp.json` already moved to `development/code/.mcp.json` and
`scripts/continuity/validate_spec.py` resolves it there (with a checkout-root
fallback). `.github/workflows/*` already run from `development/code`. Root meta
after the harness leaves: `design development production releases .gitignore
.github README.md VERSION`.

### Status of the remaining work above: DONE (2026-12-06, fourth pass)

The harness is out of the checkout. Root after a full run:
`design development production releases` + `.git .github .gitignore README.md
VERSION` — no `pytest.ini`, no `conftest.py`, no symlinks, no `__pycache__`.

**Measured:** 2093 passed / 20 skipped; trust `PASS: 18 file(s) checked, anchor
head`; `git status` clean. Commits `bdbdc9a`, reseal, `90631cc`.

Two coupling cases that only exist because the two roots used to be one directory:

* `README.md` links name both roots — `design/` is checkout-level while `docs/`,
  `reports/`, `FOUNDATIONS/` and `deploy/` are application-level — so the link
  check tries both;
* the Part 365 refimpl is spec-fenced and resolves `design/specs/...` and
  `adverge/...` from one root; it now runs in a scratch directory exposing the
  application root plus a `design` link, rather than being edited (§113 rule 7).

`tests/test_root_surface.py` freezes the layout.

### Final state (2026-12-06, seventh pass) — MIGRATION CLOSED

The checkout root is the four-root directory. The test harness lives beside the
suite, and nothing is resolved by depth, by cwd, or through a link.

| | |
|---|---|
| run command | `cd development/code && pytest` |
| suite | **2093 passed / 20 skipped** (195 s) |
| checkout root | `design/ development/ production/ releases/` plus `.git .github .gitignore README.md VERSION`. |
| symlinks at root | none |
| package | `releases/v9.10.58 (77.0 MB)`, payload allowlist green, not installed |
| trust | `control_plane_manifest.py --check` prints the HEAD anchor |

`pytest.ini` is at `development/code/pytest.ini`; the import bootstrap is the
`application/checkout import bootstrap` block at the end of
`development/code/tests/conftest.py` (import paths only — it contains no
`symlink_to`). `tests/test_root_surface.py` freezes the shape: the four roots and
the documented meta, no symlink, no historical name, no root harness, and a
bootstrap that creates no link.

No spec-carried complete copies; the Part 365 refimpl still runs from a scratch root.

**Verified after the migration.** All five suites were re-run at the final
commits — research 3305 / coding 2093 / study 1272 / job-search 3381 /
supervisor 6663, with 42 skips and 28 xfails and no failure (OPEN_GAPS §124).

**GUI and AC modes (closed 2026-12-08).** Every page, both dialogs and a run
started from the UI were driven; the final-output reader is in the Work surface.
The six-mode matrix is §134. Final suite 2166/20; package `releases/v9.10.63`.
