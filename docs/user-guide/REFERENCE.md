# PeerForge Adverge — Coding — generated reference

Generated from product source by `scripts/user_guide_contract.py`.
Every row names the file and line it came from; no model and no invented
feature is involved. The narrative tutorial is [`index.html`](index.html);
the printable edition is [`user-guide.pdf`](user-guide.pdf) and the
Markdown edition is [`USER-GUIDE.md`](USER-GUIDE.md).

## CLI commands (55)

| Name | Source | Evidence |
| --- | --- | --- |
| `adverge apply` | `adverge/cli.py` | — |
| `adverge benchmark-adversarial` | `adverge/cli.py` | — |
| `adverge budget` | `adverge/cli.py` | — |
| `adverge capabilities` | `adverge/cli.py` | — |
| `adverge cost` | `adverge/cli.py` | — |
| `adverge doctor` | `adverge/cli.py` | — |
| `adverge info` | `adverge/cli.py` | — |
| `adverge list` | `adverge/cli.py` | — |
| `adverge migrate-memory` | `adverge/cli.py` | — |
| `adverge mode-pool` | `adverge/cli.py` | — |
| `adverge modes` | `adverge/cli.py` | — |
| `adverge observability` | `adverge/cli.py` | — |
| `adverge preflight` | `adverge/cli.py` | — |
| `adverge provider` | `adverge/cli.py` | — |
| `adverge provider add` | `adverge/cli.py` | — |
| `adverge provider bind` | `adverge/cli.py` | — |
| `adverge provider delete` | `adverge/cli.py` | — |
| `adverge provider discover` | `adverge/cli.py` | — |
| `adverge provider edit` | `adverge/cli.py` | — |
| `adverge provider key` | `adverge/cli.py` | — |
| `adverge provider select` | `adverge/cli.py` | — |
| `adverge provider unbind` | `adverge/cli.py` | — |
| `adverge providers` | `adverge/cli.py` | — |
| `adverge prune` | `adverge/cli.py` | — |
| `adverge quality` | `adverge/cli.py` | — |
| `adverge query` | `adverge/cli.py` | — |
| `adverge release-gate` | `adverge/cli.py` | — |
| `adverge report` | `adverge/cli.py` | — |
| `adverge research` | `adverge/cli.py` | — |
| `adverge research attribution` | `adverge/cli.py` | — |
| `adverge research augment` | `adverge/cli.py` | — |
| `adverge research cascade` | `adverge/cli.py` | — |
| `adverge research eval` | `adverge/cli.py` | — |
| `adverge research replay` | `adverge/cli.py` | — |
| `adverge research status` | `adverge/cli.py` | — |
| `adverge research target` | `adverge/cli.py` | — |
| `adverge research verify` | `adverge/cli.py` | — |
| `adverge research weights` | `adverge/cli.py` | — |
| `adverge review` | `adverge/cli.py` | — |
| `adverge review-decide` | `adverge/cli.py` | — |
| `adverge review-queue` | `adverge/cli.py` | — |
| `adverge rsi-run` | `adverge/cli.py` | — |
| `adverge run` | `adverge/cli.py` | `tests/test_part379_ui.py`, `tests/test_part394_spec.py` |
| `adverge runs` | `adverge/cli.py` | — |
| `adverge sanitize` | `adverge/cli.py` | `tests/test_sanitize_cli.py` |
| `adverge schema` | `adverge/cli.py` | — |
| `adverge serve` | `adverge/cli.py` | — |
| `adverge session-export` | `adverge/cli.py` | — |
| `adverge sources` | `adverge/cli.py` | — |
| `adverge status` | `adverge/cli.py` | — |
| `adverge stop` | `adverge/cli.py` | — |
| `adverge storage` | `adverge/cli.py` | — |
| `adverge tui` | `adverge/cli.py` | — |
| `adverge version` | `adverge/cli.py` | — |
| `adverge watch` | `adverge/cli.py` | — |

## API routes (104)

| Name | Source | Evidence |
| --- | --- | --- |
| `DELETE /api/v3/settings/mappings/{harness_id}` | `gui/backend/main.py:4395` | — |
| `DELETE /api/v3/settings/providers/{record_id}` | `gui/backend/main.py:4181` | — |
| `DELETE /api/v3/settings/providers/{record_id}/key` | `gui/backend/main.py:4194` | — |
| `DELETE /api/v3/sources/{source_id}` | `gui/backend/main.py:2618` | — |
| `GET /api/v3/agent-plan` | `gui/backend/main.py:2392` | `tests/test_agent_plan.py` |
| `GET /api/v3/agents` | `gui/backend/main.py:2138` | `tests/test_part371_engine_readiness.py`, `tests/test_ui_polish.py` |
| `GET /api/v3/autosim/agent` | `gui/backend/main.py:3997` | `tests/test_autosim_routes.py` |
| `GET /api/v3/autosim/status` | `gui/backend/main.py:3938` | `tests/test_autosim_routes.py` |
| `GET /api/v3/capabilities` | `gui/backend/main.py:547` | — |
| `GET /api/v3/config` | `gui/backend/main.py:3530` | `tests/test_settings_api.py`, `tests/test_workspace_binding.py` |
| `GET /api/v3/config/effective` | `gui/backend/main.py:3572` | `tests/test_settings_api.py` |
| `GET /api/v3/connections` | `gui/backend/main.py:3833` | `tests/test_connections_shim.py` |
| `GET /api/v3/conversations` | `gui/backend/main.py:2892` | `tests/test_part362_design.py`, `tests/test_service.py` |
| `GET /api/v3/cost/budget` | `gui/backend/main.py:3160` | `tests/test_service.py` |
| `GET /api/v3/cost/pareto` | `gui/backend/main.py:3139` | — |
| `GET /api/v3/cost/summary` | `gui/backend/main.py:3089` | `tests/test_ui_polish.py` |
| `GET /api/v3/events/{task_id}` | `gui/backend/main.py:2088` | — |
| `GET /api/v3/handoff/{task_id}/prd` | `gui/backend/main.py:1015` | — |
| `GET /api/v3/health` | `gui/backend/main.py:608` | `tests/test_part379_lifespan.py`, `tests/test_service.py` |
| `GET /api/v3/info` | `gui/backend/main.py:520` | `tests/test_service.py` |
| `GET /api/v3/membership/{task_id}` | `gui/backend/main.py:3321` | — |
| `GET /api/v3/models` | `gui/backend/main.py:3754` | `tests/test_connections_shim.py` |
| `GET /api/v3/modes` | `gui/backend/main.py:2167` | `tests/test_service.py` |
| `GET /api/v3/observability` | `gui/backend/main.py:1712` | `tests/test_part362_design.py`, `tests/test_service.py` |
| `GET /api/v3/preflight` | `gui/backend/main.py:4437` | `tests/test_provider_routing.py`, `tests/test_settings_api.py` |
| `GET /api/v3/providers` | `gui/backend/main.py:2442` | `tests/test_service.py` |
| `GET /api/v3/quality/ablation` | `gui/backend/main.py:4556` | `tests/test_settings_api.py` |
| `GET /api/v3/quality/blind-spots` | `gui/backend/main.py:4550` | `tests/test_settings_api.py` |
| `GET /api/v3/quality/calibration` | `gui/backend/main.py:4562` | `tests/test_settings_api.py` |
| `GET /api/v3/quality/checks` | `gui/backend/main.py:4495` | `tests/test_settings_api.py` |
| `GET /api/v3/quality/invariants` | `gui/backend/main.py:4484` | `tests/test_settings_api.py` |
| `GET /api/v3/quality/summary` | `gui/backend/main.py:3400` | — |
| `GET /api/v3/quality/trend` | `gui/backend/main.py:4503` | `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `GET /api/v3/queue/depth` | `gui/backend/main.py:1552` | — |
| `GET /api/v3/research/budget-stream` | `gui/backend/main.py:4722` | `tests/test_research_capability.py` |
| `GET /api/v3/research/eval` | `gui/backend/main.py:4710` | — |
| `GET /api/v3/research/replay` | `gui/backend/main.py:4716` | `tests/test_research_capability.py` |
| `GET /api/v3/research/status` | `gui/backend/main.py:4699` | `tests/test_research_capability.py` |
| `GET /api/v3/result/{task_id}` | `gui/backend/main.py:1000` | `tests/test_advisory_ui.py` |
| `GET /api/v3/review/queue` | `gui/backend/main.py:2909` | — |
| `GET /api/v3/review/{item_id}` | `gui/backend/main.py:2932` | — |
| `GET /api/v3/routing` | `gui/backend/main.py:2454` | — |
| `GET /api/v3/run-contract` | `gui/backend/main.py:763` | `tests/test_connections_shim.py` |
| `GET /api/v3/run/{task_id}/artefacts` | `gui/backend/main.py:1487` | — |
| `GET /api/v3/runs` | `gui/backend/main.py:3388` | — |
| `GET /api/v3/runtime/status` | `gui/backend/main.py:497` | `tests/test_runtime_surface_ui.py` |
| `GET /api/v3/schema` | `gui/backend/main.py:567` | `tests/test_service.py` |
| `GET /api/v3/sequential/status` | `gui/backend/main.py:994` | `tests/test_part379_status.py`, `tests/test_part379_ui.py` |
| `GET /api/v3/session/{task_id}/export` | `gui/backend/main.py:1885` | — |
| `GET /api/v3/settings/harness-status` | `gui/backend/main.py:4423` | `tests/test_provider_routing.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `GET /api/v3/settings/mappings` | `gui/backend/main.py:4298` | `tests/test_provider_routing.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `GET /api/v3/settings/providers` | `gui/backend/main.py:4077` | `tests/test_part382_spec.py`, `tests/test_provider_routing.py`, `tests/test_settings_api.py` |
| `GET /api/v3/settings/providers/local-engines` | `gui/backend/main.py:4107` | `tests/test_part382_spec.py` |
| `GET /api/v3/settings/providers/{record_id}/selection` | `gui/backend/main.py:4237` | — |
| `GET /api/v3/sources` | `gui/backend/main.py:2598` | `tests/test_service.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `GET /api/v3/sources/discovered` | `gui/backend/main.py:4576` | `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `GET /api/v3/sources/{source_id}` | `gui/backend/main.py:4606` | — |
| `GET /api/v3/sources/{source_id}/patterns` | `gui/backend/main.py:4584` | — |
| `GET /api/v3/status/{task_id}` | `gui/backend/main.py:769` | — |
| `GET /api/v3/system/sanitize` | `gui/backend/main.py:4873` | `tests/test_sanitize_cli.py` |
| `GET /api/v3/system/storage` | `gui/backend/main.py:618` | `tests/test_ui_polish.py` |
| `GET /api/v3/tasks` | `gui/backend/main.py:1557` | — |
| `GET /api/v3/workspace` | `gui/backend/main.py:2527` | `tests/test_workspace_binding.py` |
| `PATCH /api/v3/config` | `gui/backend/main.py:3543` | `tests/test_settings_api.py`, `tests/test_workspace_binding.py` |
| `POST /api/v3/agent-plan` | `gui/backend/main.py:2413` | `tests/test_agent_plan.py` |
| `POST /api/v3/autosim/agent` | `gui/backend/main.py:4010` | `tests/test_autosim_routes.py` |
| `POST /api/v3/autosim/discover` | `gui/backend/main.py:3949` | `tests/test_autosim_routes.py` |
| `POST /api/v3/autosim/handoff` | `gui/backend/main.py:4056` | `tests/test_autosim_routes.py` |
| `POST /api/v3/autosim/viewer` | `gui/backend/main.py:4035` | `tests/test_autosim_routes.py` |
| `POST /api/v3/chat/completions` | `gui/backend/main.py:3759` | `tests/test_connections_shim.py` |
| `POST /api/v3/cost/budget` | `gui/backend/main.py:3170` | `tests/test_service.py` |
| `POST /api/v3/membership/{task_id}/decision` | `gui/backend/main.py:3326` | — |
| `POST /api/v3/membership/{task_id}/{target}/withdraw` | `gui/backend/main.py:3355` | — |
| `POST /api/v3/migrate-memory` | `gui/backend/main.py:3451` | — |
| `POST /api/v3/release-gate` | `gui/backend/main.py:3441` | — |
| `POST /api/v3/research/cascade` | `gui/backend/main.py:4830` | `tests/test_research_capability.py` |
| `POST /api/v3/research/magero/rotate` | `gui/backend/main.py:4745` | `tests/test_research_capability.py` |
| `POST /api/v3/research/targets` | `gui/backend/main.py:4800` | `tests/test_research_capability.py` |
| `POST /api/v3/research/verify` | `gui/backend/main.py:4857` | `tests/test_research_capability.py` |
| `POST /api/v3/result/{task_id}/review` | `gui/backend/main.py:1027` | `tests/test_advisory_ui.py` |
| `POST /api/v3/result/{task_id}/review/decision` | `gui/backend/main.py:1049` | — |
| `POST /api/v3/review/bulk` | `gui/backend/main.py:2940` | `tests/test_service.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `POST /api/v3/review/{item_id}/decision` | `gui/backend/main.py:4628` | — |
| `POST /api/v3/rsi/start` | `gui/backend/main.py:3422` | — |
| `POST /api/v3/run` | `gui/backend/main.py:687` | `tests/test_connections_shim.py`, `tests/test_final_stubs.py`, `tests/test_runtime_hardening.py` |
| `POST /api/v3/settings/providers` | `gui/backend/main.py:4143` | `tests/test_part382_spec.py`, `tests/test_provider_routing.py`, `tests/test_settings_api.py` |
| `POST /api/v3/settings/providers/discover` | `gui/backend/main.py:4203` | `tests/test_provider_routing.py` |
| `POST /api/v3/settings/providers/local-engines/use` | `gui/backend/main.py:4120` | `tests/test_part382_spec.py` |
| `POST /api/v3/settings/providers/{record_id}/default` | `gui/backend/main.py:4280` | — |
| `POST /api/v3/settings/providers/{record_id}/selection` | `gui/backend/main.py:4252` | — |
| `POST /api/v3/sources/files` | `gui/backend/main.py:2722` | `tests/test_service.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `POST /api/v3/sources/links` | `gui/backend/main.py:2675` | `tests/test_settings_api.py` |
| `POST /api/v3/sources/promote` | `gui/backend/main.py:2630` | — |
| `POST /api/v3/sources/text` | `gui/backend/main.py:2647` | `tests/test_service.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `POST /api/v3/sources/{source_id}` | `gui/backend/main.py:2767` | — |
| `POST /api/v3/sources/{source_id}/patterns/{pattern_id}/promote` | `gui/backend/main.py:4615` | — |
| `POST /api/v3/sources/{source_id}/{action}` | `gui/backend/main.py:2784` | — |
| `POST /api/v3/stop/{task_id}` | `gui/backend/main.py:1526` | — |
| `POST /api/v3/upload` | `gui/backend/main.py:1971` | `tests/test_part350_ingest_identity.py` |
| `POST /api/v3/workspace/open` | `gui/backend/main.py:2532` | `tests/test_workspace_binding.py` |
| `POST /api/v3/workspace/user` | `gui/backend/main.py:2547` | `tests/test_workspace_binding.py` |
| `PUT /api/v3/settings/mappings` | `gui/backend/main.py:4405` | `tests/test_provider_routing.py`, `tests/test_settings_api.py`, `tests/test_ui_polish.py` |
| `PUT /api/v3/settings/mappings/{harness_id}` | `gui/backend/main.py:4379` | — |
| `PUT /api/v3/settings/providers/{record_id}` | `gui/backend/main.py:4161` | — |

## UI destinations (16)

| Name | Source | Evidence |
| --- | --- | --- |
| `Cost` | `gui/frontend/shell/pf-registry.js:216` | `tests/test_part374_ledger_chrome.py`, `tests/test_routing.py`, `tests/test_subsystems_ops.py` |
| `Overview` | `gui/frontend/shell/pf-registry.js:150` | `tests/test_part375_layout.py` |
| `Quality` | `gui/frontend/shell/pf-registry.js:205` | `tests/test_efficiency_receipt.py`, `tests/test_mini_jev_backend.py`, `tests/test_part375_layout.py` |
| `Review` | `gui/frontend/shell/pf-registry.js:183` | `tests/test_adoption_truthfulness.py`, `tests/test_advisory_ui.py`, `tests/test_ams_phased_mode.py` |
| `Runs` | `gui/frontend/shell/pf-registry.js:194` | `tests/test_advisory_ui.py`, `tests/test_part362_design.py`, `tests/test_part371_deliverable.py` |
| `Settings` | `gui/frontend/shell/pf-registry.js:227` | `tests/test_packaging_key_notice.py`, `tests/test_part361_invariants.py`, `tests/test_part362_design.py` |
| `Sources` | `gui/frontend/shell/pf-registry.js:172` | `tests/test_knowledge_ops.py`, `tests/test_qa_rc_p2.py`, `tests/test_source_intake.py` |
| `Work` | `gui/frontend/shell/pf-registry.js:161` | `tests/test_ams_phased_mode.py`, `tests/test_final_output_viewer.py`, `tests/test_part362_design.py` |
| `swarm_convergence — Swarm · Convergence` | `gui/frontend/shell/pf-registry.js:34` | `tests/test_ac_binding_routing.py`, `tests/test_adoption_truthfulness.py`, `tests/test_agent_plan.py` |
| `swarm_phased — Swarm · Phased` | `gui/frontend/shell/pf-registry.js:38` | `tests/test_ams_phased_mode.py`, `tests/test_modes.py`, `tests/test_part378_swarm_sequential_contract.py` |
| `swarm_relay — Swarm · Relay` | `gui/frontend/shell/pf-registry.js:32` | `tests/test_ac_binding_routing.py`, `tests/test_call_ledger.py`, `tests/test_mode_cascade_coding.py` |
| `swarm_reviewer — Swarm · Reviewer` | `gui/frontend/shell/pf-registry.js:37` | `tests/test_adoption_truthfulness.py`, `tests/test_mode_pools.py`, `tests/test_modes.py` |
| `swarm_sequential — Swarm · Sequential` | `gui/frontend/shell/pf-registry.js:33` | `tests/test_agent_plan.py`, `tests/test_agent_plan_last_run.py`, `tests/test_modes.py` |
| `swarm_sidekick — Swarm · Sidekick` | `gui/frontend/shell/pf-registry.js:35` | `tests/test_ac_binding_routing.py`, `tests/test_engine.py`, `tests/test_mode_aliases.py` |
| `swarm_solo — Swarm · Solo` | `gui/frontend/shell/pf-registry.js:31` | `tests/test_ac_binding_routing.py`, `tests/test_adoption_truthfulness.py`, `tests/test_agent_plan.py` |
| `swarm_verifier — Swarm · Verifier` | `gui/frontend/shell/pf-registry.js:36` | `tests/test_mode_handoff.py`, `tests/test_modes.py`, `tests/test_part378_swarm_sequential_contract.py` |

## AC modes (8)

| Name | Source | Evidence |
| --- | --- | --- |
| `swarm_convergence` | `adverge/modes/registry.py:1` | `tests/test_ac_binding_routing.py`, `tests/test_adoption_truthfulness.py`, `tests/test_agent_plan.py` |
| `swarm_phased` | `adverge/modes/registry.py:1` | `tests/test_ams_phased_mode.py`, `tests/test_modes.py`, `tests/test_part378_swarm_sequential_contract.py` |
| `swarm_relay` | `adverge/modes/registry.py:1` | `tests/test_ac_binding_routing.py`, `tests/test_call_ledger.py`, `tests/test_mode_cascade_coding.py` |
| `swarm_reviewer` | `adverge/modes/registry.py:1` | `tests/test_adoption_truthfulness.py`, `tests/test_mode_pools.py`, `tests/test_modes.py` |
| `swarm_sequential` | `adverge/modes/registry.py:1` | `tests/test_agent_plan.py`, `tests/test_agent_plan_last_run.py`, `tests/test_modes.py` |
| `swarm_sidekick` | `adverge/modes/registry.py:1` | `tests/test_ac_binding_routing.py`, `tests/test_engine.py`, `tests/test_mode_aliases.py` |
| `swarm_solo` | `adverge/modes/registry.py:1` | `tests/test_ac_binding_routing.py`, `tests/test_adoption_truthfulness.py`, `tests/test_agent_plan.py` |
| `swarm_verifier` | `adverge/modes/registry.py:1` | `tests/test_mode_handoff.py`, `tests/test_modes.py`, `tests/test_part378_swarm_sequential_contract.py` |

## Orchestration capabilities (3)

| Name | Source | Evidence |
| --- | --- | --- |
| `Batch — batch` | `adverge/orchestration/capabilities.py` | — |
| `RSI — rsi` | `adverge/orchestration/capabilities.py` | — |
| `System — system` | `adverge/orchestration/capabilities.py` | — |

## Narrative guide sections (19)

| Name | Source | Evidence |
| --- | --- | --- |
| `1 · Overview — where everything lives` | `docs/user-guide/index.html:84` | `tests/test_governance_swarm.py`, `tests/test_native_client.py`, `tests/test_part362_design.py` |
| `10 · If something looks wrong` | `docs/user-guide/index.html:128` | — |
| `2 · Work — submit a task` | `docs/user-guide/index.html:89` | `tests/test_ac_binding_routing.py`, `tests/test_adoption_truthfulness.py`, `tests/test_agent_plan.py` |
| `3 · Runs — inspect a finished run` | `docs/user-guide/index.html:94` | `tests/test_advisory_ui.py`, `tests/test_ams_phased_mode.py`, `tests/test_architecture_engine.py` |
| `4 · Sources — references for a task` | `docs/user-guide/index.html:101` | `tests/test_adoption_truthfulness.py`, `tests/test_cli.py`, `tests/test_handoff.py` |
| `5 · Review — decide what enters the work` | `docs/user-guide/index.html:105` | `tests/test_adoption_truthfulness.py`, `tests/test_advisory_svg.py`, `tests/test_advisory_ui.py` |
| `6 · Quality — invariants and checks` | `docs/user-guide/index.html:109` | `tests/test_adoption_truthfulness.py`, `tests/test_animation_visual_qa.py`, `tests/test_assertion_inventory.py` |
| `7 · Cost — what the run spent` | `docs/user-guide/index.html:113` | `tests/test_api_audit.py`, `tests/test_call_ledger.py`, `tests/test_cli.py` |
| `8 · Settings — providers and routes` | `docs/user-guide/index.html:117` | `tests/test_agent_plan.py`, `tests/test_agent_plan_last_run.py`, `tests/test_autosim_routes.py` |
| `9 · Agent plan and last run` | `docs/user-guide/index.html:124` | `tests/test_agent_plan.py` |
| `AI use, provenance and limitations` | `docs/user-guide/index.html:136` | `tests/test_ai_disclosure.py` |
| `Hardware envelope (reference)` | `docs/user-guide/index.html:133` | — |
| `How the run reads your prompt` | `docs/user-guide/index.html:132` | — |
| `Reading the final output` | `docs/user-guide/index.html:131` | `tests/test_final_output_canvas.py`, `tests/test_final_output_viewer.py`, `tests/test_output_manifest.py` |
| `Runtime status and provider keys` | `docs/user-guide/index.html:135` | — |
| `Task plan and local tools` | `docs/user-guide/index.html:131` | — |
| `Theme, buttons and the progress dock` | `docs/user-guide/index.html:141` | `tests/test_progress_dock_ui.py` |
| `What the run understood before it searched` | `docs/user-guide/index.html:131` | `tests/test_ac_binding_routing.py`, `tests/test_adoption_truthfulness.py`, `tests/test_call_ledger.py` |
| `Where your data lives — shipped defaults vs private data` | `docs/user-guide/index.html:142` | — |

## How to regenerate

```bash
python3 scripts/user_guide_contract.py
python3 scripts/user_guide_contract.py --check
```
