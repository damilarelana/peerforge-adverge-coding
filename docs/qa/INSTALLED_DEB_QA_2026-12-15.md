# Installed package UI/UX QA — peerforge-adverge-coding (2026-12-15)

Installed package: `peerforge-adverge-coding` **9.10.90** (`BUILD_INFO` commit
`1014b44`, `dirty:false`), systemd `peerforge-adverge-coding.service` active on
`127.0.0.1:8765`.

## Browser verification (installed service)

- Installed `/` loaded in Chromium: dock visible at rail lower-left (`overview ·
  home — No active task`, `role="status"`), 46 loaded resources, **0 external
  origins**.
- Route probes updated the dock: `work · swarm_convergence · compose`,
  `runs · all · list`, `sources · add`, `settings · appearance`.
- Header Theme toggled to dark: body background `rgb(15, 15, 26)`, text
  `rgb(248, 248, 242)`.
- Guide link `/docs/user-guide/` returned `200`; after the 9.10.90 rebuild the
  installed guide contains **Theme, buttons and the progress dock** and the
  provider-policy-defaults paragraph (201 features).
- Initial QA on 9.10.89 found the installed guide lacked the new dock/theme and
  provider-policy sections; fixed in 9.10.90.

## Tests

- `tests/test_progress_dock_ui.py` (25 comprehensive contracts, new guide test
  included), guide contract and plural sweep green.
- Full suite after final edits: **2,455 passed, 22 skipped**.

Screenshot: `docs/qa/images/2026-12-15/installed-coding-dark.png`.
