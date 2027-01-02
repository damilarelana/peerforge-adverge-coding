# AutoSim program discovery — the shared broker and this console's seam

AutoSim is a local program-synthesis loop: an agent writes a candidate program
that reproduces a dataset, AutoSim scores and admits it, and the admitted
versions live in a knowledge base with a viewer. This repository **does not
vendor, install or download AutoSim**, and it does **not** run a second broker.

One broker runs on the host, owned by the research package:

```text
/opt/peerforge-autosim/        the pinned runtime (root-owned)
  node/  autosim/  pi/  python/  bin/autosim  MANIFEST.json
/var/lib/peerforge-autosim/    token (0600 peerforge), run bundles, logs
/var/lib/peerforge/autosim/apps  the application repositories both consoles list
peerforge-autosim.service      User=peerforge, loopback :8795, installed by research
```

Both consoles run as `peerforge`, so coding uses that broker's runtime, token and
viewer through the same loopback contract. Coding contributes the **console
seam** only:

* `adverge/autosim_client.py` — availability/readiness, token resolution,
  application-name resolution, and the four calls;
* four FastAPI routes in `gui/backend/main.py` under `/api/v3/autosim/*`;
* the **Program discovery** card in Settings → Connections
  (`gui/frontend/surfaces/surface-settings.js`);
* `adverge/autosim_task.py` + `scripts/autosim_task.py` — the task handoff that
  `/api/v3/result/<task_id>` already reads (`final/stage_output.md`).

`packaging/systemd/peerforge-autosim.service` was removed on 2026-12-09: a
second unit would compete for port 8795 and duplicate a ~900 MB runtime. The
provisioner lives with the runtime it installs
(`research: scripts/autosim_provision.py --check/--plan/--install/--verify`).

## Why a broker at all

AutoSim is a one-shot CLI plus a per-run viewer server. The broker keeps the
runtime warm, keeps the token out of the page, and starts the viewer when a run
has a KB. It never starts a search on its own and never calls a model at
startup: a run begins only on an authenticated loopback `POST /runs`.

## Token resolution (this console)

`adverge/autosim_client.py` resolves, first readable wins:

| item | order |
|---|---|
| broker URL | `PEERFORGE_AUTOSIM_URL`, else `http://127.0.0.1:8795` |
| token | `PEERFORGE_AUTOSIM_TOKEN`, else `PEERFORGE_AUTOSIM_TOKEN_FILE`, else `/var/lib/peerforge-autosim/token` (system), else `$XDG_STATE_HOME/peerforge-autosim/token` (user) |
| applications | `PEERFORGE_AUTOSIM_APPS` (`:`-separated; the unit sets `/var/lib/peerforge/autosim/apps`), else `<state>/autosim/apps` |

*Available* means this process has a token and the broker answers; *ready* means
the broker's AutoSim runtime answers. They are separate facts, and the card
shows which one is missing. The token never crosses a payload; `token_source` is
a path label or the word `environment`.

## HTTP contracts

### Broker (loopback, `adverge-autosim-service/1`)

| method | path | meaning |
|---|---|---|
| GET | `/health` | version, readiness, agent, current viewer, run count |
| GET | `/runs` | newest-first bounded run list (`MAX_RUNS = 50`) |
| GET | `/viewer` | current viewer URL/run, if any |
| POST | `/viewer` | `{"run_dir":...}` → start AutoSim's headless viewer |
| DELETE | `/viewer` | stop the viewer |
| POST | `/runs` | `{"app":..., "dataset":..., "iterations":2, "kb":...}` → start one search |
| GET | `/runs/<id>` | status and bounded log tail |

Mutations require `X-AutoSim-Token`. The run list is persisted to `runs.json`
(0600) beside the token. Each run owns `<state>/runs/<id>/kb.sqlite`, because
AutoSim writes its bundle beside the KB and refuses a directory that already
holds a run.

### This console (FastAPI, `/api/v3/autosim/*`)

| method | path | auth | meaning |
|---|---|---|---|
| GET | `/api/v3/autosim/status` | read | availability, readiness, token source, apps, run list, limits |
| POST | `/api/v3/autosim/discover` | `require_api_key` | `{app, dataset, iterations}` → one search |
| POST | `/api/v3/autosim/viewer` | `require_api_key` | `{run_id, action}` → start/stop the viewer |
| POST | `/api/v3/autosim/handoff` | `require_api_key` | `{run_id}` → write a completed run as a task |

Four rules the code and the tests pin:

1. **No auto-run.** `GET` never starts a search; the card starts nothing on load.
2. **No path from the browser.** The form sends an application *name*; the
   backend lists the children of the apps root, matches the name, and re-checks
   the resolved path against its root (a separator, `..` or a symlinked escape is
   refused). Each child is an application **repository**: the value passed to
   AutoSim is `<repo>/autosim` when that directory exists (the layout
   `autosim example copy` produces), else the child itself.
3. **No token in any payload**, including refusals.
4. **Fail closed and name the gap**: `503 autosim_unavailable` with `missing`,
   `broker`, `token_source` and `operator_path`.

## The card

Settings → Connections → **Program discovery**. The form is `hidden` until the
broker is ready, so a page with no broker has no dead button. It takes an
application, a dataset id and 1–20 iterations; the run list shows each run's
state, opens the viewer in a **separate window**, and offers **Write to Library**
for a completed run. That writes an ordinary task under `TASKS_DIR`; the Runs
destination's detail reads `final/stage_output.md` through `/api/v3/result/<id>`.

The viewer is warmed by the broker as soon as the run's KB exists and is stopped
when the run completes (the headless viewer snapshots a run at start, so one left
running would keep serving "running").

## Task handoff

```bash
python3 scripts/autosim_task.py --app <dir> --dataset <name> --iterations 2
```

It writes `result.json`, `final/stage_output.md`, `report.json` and
`autosim.json`, refuses a run that is not complete, and never replaces an
existing task. This console reads the Markdown file; the `report.json` sidecar is
what the research console's modal renders.

## Safety invariants

* Pi only: `pi:deepseek/deepseek-flash`; no auto-detected harness and no
  second-agent fallback.
* No AutoSim import or candidate execution inside our processes; AutoSim owns
  its evaluator and sandbox.
* No auto-update and no download at runtime.
* No search/model call at service startup; explicit request only.
* Token and state private (0600/0700); loopback only; viewer in a separate
  window.
* Bubblewrap is required for the candidate sandbox; refuse rather than fall back.

## Tests

```bash
python3 -m pytest -q tests/test_autosim_service.py tests/test_autosim_task.py \
    tests/test_autosim_client.py tests/test_autosim_routes.py
```

The tests use a fake `autosim` executable; they do not start a model, a real
search or a real viewer.

## Verification

```bash
curl -s http://127.0.0.1:8795/health
curl -s -H 'Authorization: Bearer test-key' http://127.0.0.1:8765/api/v3/autosim/status
```
