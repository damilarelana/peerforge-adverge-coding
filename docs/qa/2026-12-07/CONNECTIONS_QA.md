# P2/P3 — the shim and the Connections panel (2026-12-07)

Server: `python3 -m uvicorn gui.backend.main:app --host 127.0.0.1 --port 8765`
(Chromium via Playwright, page at `#/settings/providers`).

## The panel

The Settings → Providers route now carries a **Connections** panel above the
provider table. It reads `GET /api/v3/connections` and shows:

- the shim base URL (`http://127.0.0.1:8765/api/v3`);
- one model dropdown (the tree has 0 provider records, so it says
  `No model is configured` and does not invent one);
- 6 harness rows with the command `agents.yaml` declares (`opencode`, `pi`,
  `omp`, `hermes`, `dsh`, `prime-agent`) and their routed model;
- the three config paths.

Evidence: `connections-panel.png`.

## The shim

`GET /api/v3/models` returns `{"object":"list","data":[]}` because no provider
record is configured on this tree. `POST /api/v3/chat/completions` is implemented
and auth-gated by the console's `require_api_key`; the unit tests pin the
envelope, the model resolution, the 401 without a key, and the normalised usage.
A live completion cannot be shown here without a provider record; the panel says
so instead of fabricating a model.

The shim is a direct model call, not an AC run. It writes no chain and does not
claim a gate ran; the key is resolved server-side and is never returned.
