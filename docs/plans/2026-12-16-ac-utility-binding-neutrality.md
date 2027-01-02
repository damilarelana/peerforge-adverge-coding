# AC utility & binding-neutral model-call plan (2026-12-16)

**Status:** complete (2026-12-16/17); canonical gates removed, binding resolver/utility scope, config defaults, AutoSim/audit/CLI/GUI controls, installed package and GUI verification closed.
**Repo:** peerforge-adverge-coding.
**Scope:** remove vendor/model enforcement from the workflow and add utility
scope across all model-call stages.

## Goal

Make every model call resolve through the operator binding seam:

`AC mode -> mode pool/roles -> harness -> harness_mappings.json -> provider record + model`

DeepSeek remains a valid operator binding, not a workflow assumption. The
current all-harnesses-to-`deepseek/deepseek-flash` mapping is valid and must not
be rewritten. The workflow behaves like a bank customer: it does not inspect
which provider supplied the result; if no route exists it returns an explicit
`route_unavailable`/`harness_unavailable` reason rather than a hidden vendor
call.

## Non-goals

- Do not alter operator mappings, provider records, or keys.
- Do not remove DeepSeek from provider catalogs/docs/examples.
- Do not weaken test/verification gates; only model-call routing changes.
- Do not add workspace-only paths or change publication boundaries.

## Target semantics

- **Main workflow stages:** effective mode = stage override else selected global
  AC mode.
- **Utility stages, toggle OFF:** `swarm_solo` = one harness-mapped call through
  the mode's preferred/pool harness, not a raw provider call.
- **Utility stages, toggle ON:** `utility_modes`/stage override/selected global
  mode; selected mode's pool/roles and harness mappings choose executors.
- Compare resolved identities for diversity; explicit unavailable reason when
  no route. Every model-call site is registered.

## Current audit (coding)

- No utility toggle or `ac_scope` utility routing exists in this repo
  (searches find only generic utilities/docs; no `ac_scope`, `utility_modes`, or
  `utility_agent`).
- Strongest hardcoded vendor enforcement:
  - `adverge/orchestrator/__init__.py:125-136` raises `PoolError` if an agent's
    `api_backend` is not exactly `deepseek-v4-flash`.
  - `adverge/subsystems/readiness_gate.py:49` has the same
    `backend != "deepseek-v4-flash"` refusal.
  - `adverge/agents.yaml` sets all agents to `api_backend: deepseek-v4-flash`,
    `api_base: https://api.deepseek.com/v1`, `api_key_env: DEEPSEEK_API_KEY`.
  - `adverge/config.json` repeats the seven agent configs; `adverge/routing/config.yaml`
    sets DeepSeek routes; `adverge/phases/agent_spawner.py:582-583` defaults to
    DeepSeek base/model; `adverge/membership/store.py:20` defaults
    `provider="deepseek"`; `adverge/autosim_client.py`/`autosim_service.py` have
    DeepSeek defaults.
- `adverge/routing/provider_store.py` already owns `harness_mappings.json`,
  `load_mappings`, provider records, `resolve_agent_key`; use it as the only
  provider/model seam. GUI mapping endpoints exist in `gui/backend/main.py`.
- AC mode runners live under `adverge/modes/`; each consumes agent configs and
  should receive routes resolved from mode pool/role + harness mappings rather
  than literal backend validation.

## Surgical implementation steps

1. **Remove canonical-backend enforcement:** change
   `adverge/orchestrator/__init__.py` and `adverge/subsystems/readiness_gate.py`
   to validate that an agent has a complete resolved route from the provider
   store (or a declared config provider/model), not a literal
   `deepseek-v4-flash` equality; preserve error messages/provenance.
2. **Add binding resolver:** add a route resolver using
   `provider_store.load_mappings()` / records that maps
   `(mode, role, harness)` to `{harness, provider_id, model, reason}`; apply it
   in `phases/agent_spawner.py`, `modes/*`, `orchestrator/__init__.py`, and
   `membership/store.py`. Remove `provider="deepseek"` / DeepSeek base/model
   defaults from workflow code.
3. **Add utility scope/toggle:** introduce `ac_scope.utility` +
   `utility_modes` request/env/CLI convention matching research/study-prep and
   wire it into the run panel/CLI and mode runners; utility OFF -> `swarm_solo`
   via mapped harness, ON -> selected mode/utility override via mapped pool.
   Register every internal model-call stage (decision models, planner, spawner,
   review/repair helpers, audits) with utility metadata.
4. **Clean config defaults:** make `adverge/agents.yaml`, `adverge/config.json`,
   and routing defaults binding-neutral; keep DeepSeek as catalog/provider data
   and preserve operator mappings/state.
5. **Tests:** add binding-neutral fixtures (fake provider/model bindings; no
   `DEEPSEEK_API_KEY`) proving evaluation/utility/planner paths work without
   DeepSeek; tests for mixed bindings, missing route reason, utility ON/OFF;
   update existing tests asserting `deepseek-v4-flash` enforcement.

## Acceptance matrix

- Fake/alternate bindings with no `DEEPSEEK_API_KEY`: agent spawn, mode run,
  decision models, and utility calls complete; provenance records fake routes.
- Mixed bindings: mode roles resolve correctly; no `deepseek-v4-flash`
  equality gate remains.
- Utility OFF -> `swarm_solo` mapped harness; ON -> selected mode/utility
  override via mapped pool; verify request/CLI/GUI payload.
- Unmapped/disabled harness: explicit reason, no hidden vendor selection.
- Static scan: no workflow model literals outside catalog/records/docs/tests.
- Existing suite green.

## Verification

From `development/code`:

```bash
python3 -m pytest -q
git diff --check
```

Record the full-suite baseline before edits; after edits the full suite must be
green and `git status --porcelain` clean after commit.

## Constraints

- Operator mappings/keys stay private; never commit them.
- Public docs remain code-root-only; plans/handoffs remain under
  `development/code/docs/`.
- Keep existing verification/acceptance gates intact; do not bypass tests.

## Implementation (2026-12-16, slice 1)

Completed in this checkout:
- Removed the canonical-backend equality from `adverge/orchestrator/__init__.py::validate_pool` and `adverge/subsystems/readiness_gate.py`; both now validate a complete mapped or declared route with named reasons.
- Added `adverge/routing/ac_routing.py`: mapping -> provider record/model resolver with declared-config fallback, mode-plan route resolution, utility route resolution, named `harness_unmapped`/`no_model`/`no_endpoint`/`route_unavailable` reasons, and `UTILITY_CALLS` metadata.
- `adverge/stage_modes.py`: utility scope (`utility_off` -> `swarm_solo`, ON -> utility override/stage override/global), `normalize_ac_scope`/`normalize_utility_modes`, env fallbacks.
- `adverge/phases/agent_spawner.py`: removed DeepSeek base/model defaults; missing route fails with `route_unavailable`. `adverge/membership/store.py`: provider default no longer hardcoded; orchestrator passes the resolved route id.
- `adverge/phases/decision_models.py` + `query_understanding.py` + orchestrator: query-understanding workflow model can resolve through the utility stage route; local decision chain unchanged.
- GUI/API: `/api/v3/schema` and `run_task` accept/validate `ac_scope` and `utility_modes`; Work composer has `AC for utilities` checkbox and sends `ac_scope` in `session_config`.
- Tests: `tests/test_ac_binding_routing.py` fake-binding fixtures (no DeepSeek key), mixed mappings, disabled/missing routes, utility ON/OFF, schema/UI checks; updated `test_modes.py` route tests.

Verification: targeted routing/mode/provider suites passed; full suite **2,476 passed, 22 skipped** after generated-reference/man refresh.

Residual follow-up (closed 2026-12-16/17):
- `adverge/config.json` route fields/opencode model flag are neutral blank values; `adverge/agents.yaml` matches; `adverge/routing/config.yaml` uses free OpenRouter/NVIDIA routes; tests seed explicit neutral bindings; DeepSeek catalogs and operator mappings untouched.
- `autosim_service.py` / `autosim_client.py` resolve the default AutoSim agent from `AUTOSIM_AGENT` or the operator `pi` binding; no DeepSeek default remains.
- Query understanding and phased-mode audit judge use `ac_routing` stage routes; AutoSim resolution captures the `autosim` stage route; dead deterministic `planner` metadata removed.
- CLI run accepts `--ac-utility`/`--no-ac-utility`/repeatable `--utility-mode STAGE=MODE`; Work composer exposes per-utility selects and sends `utility_modes`.
- Final verification: full suite **2,479 passed, 22 skipped**; installed `peerforge-adverge-coding 9.10.95` matches checkout and Work GUI verified.
- **Post-plan follow-on (2026-12-20):** SGF-inspired long-context field stack (`adverge/runner/context_field.py`, optional `context_plan` hooks, `context_field` config) added; see `docs/OPEN_GAPS.md` and `docs/handoffs/HANDOFF.md`. This plan remains complete.

## Resume

Implementation is complete. Read `docs/handoffs/HANDOFF.md` and `docs/OPEN_GAPS.md` for current state; only follow-up defects would reopen this plan.
