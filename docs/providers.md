# Providers, models and harness routes (Part 363)

A provider record is one routable endpoint. Records live in
`$ADVERGE_STATE_DIR/provider_records.json` (`ledger/` by default, mode `0600`
inside a `0700` directory); keys live in `credentials.json` beside them and are
never read back. Part 363 of the spec is the normative text; this page is the
operator's view of it.

## The active harness pool

Exactly seven harnesses are schedulable, in this order:

```
opencode · pi · omp · hermes · dsh · prime-agent · ante
```

`adverge/harnesses/roster.py` owns that set and `adverge/agents.yaml` declares it.
Five identifiers are retired (`muse`, `kimi`, `devin`, `cline`,
`deepseek-flash-<retired>`): `validate_pool` refuses a config that names one
(`E-PURGE-583`), and no interface presents them. Each harness has a canonical
config entry whose `api_backend` is a free model string (the schema does not
pin a vendor or model); a route supplies the live endpoint, model and key at
dispatch time without touching that file.

## Adding a provider — including one the codebase has never seen

A record does not have to come from the shipped catalog. The console's **Add
provider** form has two modes: *catalog* (pick a family, the form prefills its
endpoint and key variable) and *custom* (a free id, a base URL you supply, and
your own key variable). Anything the catalog has never heard of is a valid
record as long as the base URL is `https://` (or `http://` on loopback).

A record may be saved **without any model id**. That is deliberate: a relay that
publishes no `/models` list, or a keyed endpoint that answers `401` until the key
is stored, must be creatable so the key *can* be stored. The endpoint then reads
`no model is selected` until a model is saved.

## Fetching a model list, and saving it

Fetch is a read; saving is a write. Both exist on every surface, because a list
that cannot be stored leaves the routing picker empty:

| surface | fetch | save the fetched list |
|---|---|---|
| web / native console | **Fetch models** in the record form | the fetched rows become the form's draft `models`; **Save** writes the record (§363.4) |
| TUI | `f` on the selected record | same key: fetch and store in one step, keeping the record's default when the endpoint still publishes it, else the first row |
| CLI | `adverge provider discover ID` | `adverge provider discover ID --save [--default-model M]` |

Discovery rules: `/models` is appended to the base for the OpenAI protocols;
Messages-protocol bases drop a trailing `/messages` and use `/v1/models`. Auth is
`Authorization: Bearer` for OpenAI protocols and `x-api-key` +
`anthropic-version` for the Messages protocol. Bounds are 8 seconds and 2 MiB; errors are
classified as `auth` (401/403), `not_found` (404), `network`, or `shape`. A
successful reply with zero models is a fact, not an error.

The saved list is the model menu: the routing picker offers exactly it, and a
default (`model`) must appear in it. A fetch **replaces** the one saved list in
place — it is deduped, never appended. When an endpoint stops publishing a model
a route still uses, the picker keeps that value and marks it
`(not in the saved list)` so the operator sees the mismatch instead of losing it.

## Curated and free sets (§363.18)

Two subsets of the one saved list record intent, and neither can name a model the
record does not save:

| Field | What it is |
|---|---|
| `curated` | the operator's shortlist |
| `free` | models the operator declares free |

- **Pruning.** Saving a new list drops any id it no longer carries from both
  sets — a subset is never left pointing at a model the provider stopped serving.
- **A stale default is reported, not replaced.** `default_status` reads `ok`,
  `not-in-list`, or `unset`; a route whose model the list no longer carries is
  `blocked` with `model <id> is not in <provider>'s saved list` before a spawn.
- **Free candidates** are the operator's `free` picks followed by ids (or display
  names) containing `free`/`:free`. The label alone is not enough: AMD and NVIDIA
  serve free models without labelling them, which is why a hand pick exists.
  `curated_candidates` is the curated set itself, never the whole fetched list.
- **Writing them.** Web: **Saved list: curated and free** in the record form —
  filter with `N of M shown`, tick boxes, **Curated / Free / Unmark / All**. The
  record row shows the curated chips and a select per set; choosing one sets the
  default. A save answers with a receipt under the actions — `Marked 2 model(s)
  curated for relay-1. Applies to the next run.` — and reloads the record list,
  so the chips and selects show the sets that were just written. TUI: `s` on the
  selected record. CLI:

```bash
adverge provider select ID                        # print the sets and the default
adverge provider select ID --curated a,b          # write the curated set
adverge provider select ID --free c,d             # write the free set
adverge provider select ID --curated ""            # clear the curated set
```

An id outside the saved list is refused by the service with the field named; the
CLI prints that sentence and the TUI shows it as one status line. `POST
/settings/providers/{id}/default` is the default-write control the console uses,
and it refuses the same way.

## Routing: which provider answers which harness

`Routing` (web) / `f` + `b` (TUI) / `provider bind` (CLI) writes one mapping per
harness to `harness_mappings.json` (or `routing_overrides.harness_mappings` in a
hand-owned config, which the file overlays):

```json
{"version": 1,
 "mappings": {"opencode": {"provider_id": "openrouter-inkling",
                           "model_id": "thinkingmachines/inkling:free",
                           "enabled": true}}}
```

- The **model cell is a picker**, not free text, whenever the chosen record has a
  saved list; choosing a provider moves the default to that record's `model`. A
  record with no list keeps a text field with its datalist, so a hand-built route
  to an endpoint that publishes nothing is still possible.
- `enabled: false` removes the harness from the runnable pool; the status row
  reads `blocked` with "disabled by the operator".
- **Unbind** (`DELETE /settings/mappings/{harness}`) returns the harness to its
  configured entry. A provider select of `— config default —` stores
  `provider_id: ""`, which is the same thing.
- At dispatch, a bound record replaces `api_base`, `api_backend`, `api_key_env`,
  `api_protocol`, `_route_id` and `_credential_id` on a deep copy of the agent.
  Readiness is judged first (`mapping_problems` → `ROUTE_BLOCKED`), so a route
  with a missing record, model or required key never starts a run; a mapping file
  that cannot be read fails closed (`ROUTE_UNREADABLE`).
- If every harness is disabled the run returns `blocked` with `NO_ACTIVE_AGENTS`
  rather than starting an empty pool.

## Keys

Write-only, always. `POST`/`PUT` accept `api_key`; a blank value keeps the stored
one, `clear_key: true` removes it. Reads report `key_state`
(`present`/`missing`/`none`) and `key_source` (`stored`/`environment`/`none`) —
never a value, in any response, page, log, receipt or terminal line. Precedence
is stored, then `os.environ[api_key_env]`, then missing. Prefer
`--api-key-stdin` on the CLI so a key never enters shell history or the process
list.

## Removing a provider

`DELETE /settings/providers/{id}` is refused with `409` while any harness is bound
to the record, and lists those harnesses; the console offers the force path in a
confirmation. With `force` (or `--force` on the CLI) the bindings are removed and
the record is deleted, and the credential keyed by that record id goes with it. A
key supplied by the environment is never touched.

## The same thing from four surfaces

| surface | entry |
|---|---|
| web console | `Settings → Providers` — tabs **Providers**, **Routing**, **Checks** |
| native window | the Tauri/webview window renders the same shell, so the same three tabs |
| TUI | `adverge tui` → `p` opens the provider overlay; `a` add, `k` key, `f` fetch+save, `s`/`S` curated/free sets, `d` delete, `b` bind, `u` unbind, `↑↓` select, `Esc`/`p` close. The overlay keeps `s`/`S` select precedence; global `S` stops an active run only from Overview/Work/Runs after confirmation. On Settings (`8`), `e` selects a discovered local engine/model through `/api/v3/settings/providers/local-engines/use` after confirmation; the discovery report is read from `/api/v3/settings/providers/local-engines`. |
| CLI | `adverge providers`, `adverge provider add/edit/delete/key/discover/select/bind/unbind`, `adverge tui --once --view providers` for a one-frame read |

Every write goes through the same API, so the surfaces cannot disagree: the TUI
does not compute its own readiness, and the CLI prints the server's refusal
sentence rather than inventing one.
