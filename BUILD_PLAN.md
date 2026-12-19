# PeerForge Adverge v9.10 — build plan and status

Authority: `design/specs/peerforge-adverge-v9.10-spec.md` (Parts 0–363).
This file is build state, not spec.

## Definition of done

1. `python -c "import adverge.orchestrator; import adverge.modes.swarm_convergence; import adverge.knowledge.group_experience"` exits 0. **Done.**
2. `python3 -m adverge.cli doctor --all` exits 0 (modes 9/9, config, tools, invariants, imports). **Done.**
3. `python3 -m pytest tests -q` passes (836 tests). **Done.**
4. `python3 scripts/continuity/validate_spec.py` → 18/18. **Done.**
5. Every command in Part 357 §357.2 runs and exits 0, including
   `check_foundations_sync` (scope initialised, 14 Parts, see
   `FOUNDATIONS/STATUS.md`). **Done.**

## Delivered

| Layer | Paths | Owner parts | State |
|---|---|---|---|
| config + utilities | `adverge/config_loader.py`, `config.json`, `config.schema.json`, `agents.yaml`, `timeutil.py` | 6, 3.1.1 | implemented |
| engine core | `adverge/orchestrator/` (package + governor), `adverge/modes/` (9), `adverge/phases/` | 2, 8, 9, 50, 52, 63, 119 | implemented |
| state + audit | `execugraph.py`, `ledger/`, `convergence.py`, `events/` | 3.4, 3.5, 45 | implemented |
| verification | `test_runner`, `coverage_validator`, `canary_injector`, `assertion_scorer`, `verify_parse`, `verify.py`, `canonicalize.py` | 3.7 | implemented |
| knowledge + memory | retrieval gate, extractor, group experience, query, sanitizer, loader | 37, 43, 46, 49, 53 | implemented core |
| service + GUI | `gui/backend/` (queue, routes, critique matrix, observability projection), shell (rail · focus · inspector), native GTK/WebKit client, `cli.py`, `doctor.py` | 10, 13, 14, 15, 341–362 | implemented |
| operator console | `design/OPERATOR-CONSOLE-DENSITY.md`, Part 362, `surface-kit.js`, `surface-overview.js` Activity, `pf-shell.js` inspector | 362 | implemented + tested |
| terminal clients | `adverge/cli.py observability`, `adverge/tui.py` | 359, 362, 363 | implemented; observability frame read-only, provider frame writes |
| conversations | `/api/v3/conversations`, Review → Conversations, `adverge/agentsview/client.py` | 124, 362 | implemented; external store optional |
| governance | invariant engine, membership store, proof adapter, observation contracts | 12, 51, 348, 356 | implemented core |
| routing | `adverge/routing/` (registry, pricing, breakers, chains) | 59, 125 | implemented |
| provider routing | `adverge/routing/provider_store.py`, `provider_client.py`, `provider_catalog.py`; Settings → Providers; `provider` CLI; TUI `p` frame | 363 | implemented |
| security + decisions | `adverge/security/`, `adverge/decisions/`, `adverge/reroute/` | 206, 252, 333 | implemented core |
| performance + memory | `adverge/performance/`, `adverge/memory/` | 123, 215, 216, 237, 242 | implemented core |
| quality + policy | `adverge/quality/`, `adverge/policy/` | 130, 232, 311, 314, 333, 345 | implemented core |
| sentinel + observability | `adverge/sentinel/`, `adverge/observability/`, `adverge/telemetry/` | 165, 317, 325 | implemented core |
| retrieval + benchmark | `adverge/knowledge/`, `adverge/benchmark/` | 37, 244, 347, 35, 219 | implemented core |
| agent tooling + constraints | `adverge/subsystems/` (broker, tools, hooks, counterexamples) | 57, 321, 322, 331 | implemented core |
| validators + skills + focus | `adverge/validators/`, `adverge/skilleval/`, `adverge/sentinel/focus/` | 64, 165, 325, 328 | implemented core |
| API + audit | `adverge/api/`, `adverge/audit/`, `adverge/agentsview/`, `adverge/analysis/` | 121, 124, 126, 321 | implemented core |
| overlays + projects | `adverge/overlays/`, `adverge/visualization/`, `adverge/project/` | 120, 205, 220, 223, 346 | implemented core |
| MCP + trace + persistence | `adverge/mcp/`, `adverge/trace/`, `adverge/persistence/` | 66, 76, 213, 220 | implemented core |
| supply chain | `adverge/security/supply_chain.py` | 206 | implemented core |
| declared inventory | 0 fail-closed interface stubs | §5.y | declared, importable |

## Honest gaps

- 0 declared modules are interface stubs (`reports/BUILD_INVENTORY.csv`).
  They import and raise `StubNotImplemented`; they do not return empty results.
- `FOUNDATIONS/` traceability is initialised for the 14 Parts with real
  invariant definitions; the engine Parts 5–45 are implemented but not claimed,
  because they define no `INV-<number>` rows. See `FOUNDATIONS/STATUS.md`.
- The offline agent harness is deterministic; it is not an LLM and is not
  presented as one. Live mode requires `ADVERGE_AGENT_MODE=http` and provider
  keys.
- `docs/FEATURE_OVERVIEW_v98.md` is a historical v9.8 catalogue with a v9.10
  delta block; `docs/CAPABILITIES.md` is the current build statement.
- The TUI observability frame is read-only. Its provider frame (`p`) writes
  through the provider API for add, key, delete, bind, and unbind; it is
  line-oriented, not a modal client. Part 363 records this contract.
- Review → Conversations depends on an external AgentsView SQLite database
  (`~/.agentsview/agents.db` or `ADVERGE_AGENTSVIEW_DB`). A missing database is
  reported as “not installed”, never as zero conversations.
- The native GTK window was visually exercised under a real X display in this
  environment; a headless host still gets the typed refusal and must use the
  service or CLI.

## Rules followed

- No fabricated output: every claim in `reports/VERIFICATION_LOG.md` carries the
  command and its output.
- Offline by default: no network call in tests; provider adapters gated by env.
- Fail closed: unknown config key, unreadable required file, missing tool,
  unacknowledged write.
- Deterministic: no wall-clock assertion, no unseeded randomness.