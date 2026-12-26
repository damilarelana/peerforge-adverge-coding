# AutoSim integration — coding's console seam (2026-12-09)

**Status:** complete in source; the package is built and installed, and the
shared broker is live. Coding ships the console seam only.

## Decision

**One system broker, owned by the research package.** Research installs
`/opt/peerforge-autosim` (node/autosim/pi/python, sealed `MANIFEST.json`),
`/var/lib/peerforge-autosim` (token, run bundles) and
`peerforge-autosim.service` as `peerforge` on loopback `:8795`. Both consoles
run as `peerforge`, so coding uses that broker's runtime, token and viewer
through the loopback contract.

Coding therefore does **not** ship a broker unit or a provisioner: a second unit
would compete for `:8795` and duplicate a ~900 MB runtime. The earlier
`packaging/systemd/peerforge-autosim.service` was removed, and the Apps root is
shared (`PEERFORGE_AUTOSIM_APPS=/var/lib/peerforge/autosim/apps`).

## What coding ships

* `adverge/autosim_client.py` — availability vs readiness, token resolution
  (system path first), application *name* → `<repo>/autosim` resolution with the
  root re-check, and the four calls;
* `gui/backend/main.py` — the four FastAPI routes under `/api/v3/autosim/*`
  (mutations behind `require_api_key`);
* `gui/frontend/surfaces/surface-settings.js` — the Program discovery card in
  Settings → Connections: hidden until ready, paid-run warning, run list,
  separate-window viewer, **Write to Library**;
* `adverge/autosim_task.py` + `scripts/autosim_task.py` — the task handoff
  (`result.json`, `final/stage_output.md`, `report.json`, `autosim.json`), which
  `/api/v3/result/<task_id>` already reads;
* `adverge/autosim_service.py` — the broker code is carried here too (it is the
  same contract the research package runs), so a user-run console
  (`python3 scripts/autosim_service.py --port 8795` as the desktop user) works
  for development.

## Safety invariants

* Pi only: `pi:deepseek/deepseek-flash`; no auto-detected harness and no
  second-agent fallback.
* No AutoSim import or candidate execution inside our processes.
* No auto-run and no model call at startup; only `POST /discover` starts one.
* No token in any payload; loopback only; the viewer opens in a separate window.
* Bubblewrap is required for the candidate sandbox; refuse rather than fall back.

## Verification

```bash
cd development/code
python3 -m pytest -q tests/test_autosim_service.py tests/test_autosim_task.py \
    tests/test_autosim_client.py tests/test_autosim_routes.py
python3 -m pytest -q
curl -s http://127.0.0.1:8795/health
```

## Files to read first

`docs/AUTOSIM_SERVICE.md`, `adverge/autosim_client.py`,
`gui/backend/main.py` (`/api/v3/autosim/*`),
`gui/frontend/surfaces/surface-settings.js` (`programDiscovery`),
`docs/OPEN_GAPS.md`, `docs/handoffs/HANDOFF.md`.
