# Adversarial code review — audit and hardening

Audited against the ASDLC adversarial-code-review pattern (independent critic session, spec/contract first, structured PASS/FAIL verdict, deterministic backing for negation blindness).

## Existing surfaces (kept, not replaced)

- **Reviews:** `adverge/phases/critique.py` lensed deterministic critique with no self-critique; `adverge/phases/adversarial_validation.py` refutation-wins validation; `swarm_reviewer`/`swarm_verifier` modes; `phases/verify.py` deterministic gates.
- **Interactions:** critique/revise rounds, `SystemRunner` fixed roles with bounded handoffs, `PatternRunner` isolated scopes.
- **Orchestration:** `orchestration/patterns.py::review_a_draft` (three critics → synthesis → outside check with coverage retry), `review_a_draft_split`.
- **Verification:** deterministic tests/type/build/proof gates, modal/negation fidelity checks, integrity receipts.
- **Workflow:** `swarm_reviewer` gates acceptance and opens a review queue item when blocked; `swarm_phased` can select `review_a_draft`.
- **Topologies:** shared topology control plane (complete/mesh/federated/dual-branch/ring/star/debate) plus review fan-out/fan-in.

## Gaps found originally

1. No spec+diff gate deriving deterministic checks from `MUST NOT`/`NEVER`/`DO NOT` clauses; negation clauses can be silently missed by model-only review.
2. No structured violation contract (`file:line`, contract clause, impact, remediation direction, test requirement) with moderator deduplication across lanes.
3. No fail-closed provenance check for fresh, read-only, distinct critic sessions.
4. No harness-neutral review CLI; prior SDK examples were vendor-specific.
5. No explicit `NEEDS_REVIEW` verdict for missing spec, unbacked negations or absent critic lanes.

## Added hardening

- `adverge/adversarial/contract.py`: deterministic spec/constitution contract checks over unified-diff added lines, forbidden paths, required tests, size limits and required terms; fresh/distinct session validation.
- `adverge/adversarial/review.py`: deterministic gate first, parallel read-only critic lanes (spec compliance, architecture/security, correctness/edge cases), moderator deduplication/severity ordering, deterministic and provenance veto.
- `adverge/adversarial/providers.py`: auto-configures critic lanes from the product's existing provider seam (Settings provider records, saved credentials and packaged local model policy). Route order is the explicit `adversarial`/`workflow` binding, configured harness bindings, saved records, the policy's active engine and remaining policy rows. Credentials resolve from stored provider credentials (including env-name matches), `$PEERFORGE_SECRETS`, `~/.config/peerforge/secrets.env` (and the shared system file when present) and the process environment; calls fall back across the remaining usable routes. The per-product state slug is stable across checkout and installed prefixes. No external critic command, harness SDK, `/usr/local` binary or manual skill install is required. `--provider off` runs deterministic checks only; `--critic lane=COMMAND` remains an explicit override.
- `adverge/adversarial/workflow.py`: automatic completion gate called by `run_pipeline`. It reviews the delivered artifact/text against the operator task and packaged `docs/adversarial_contract.md`, writes `adversarial_review.json` and `.md` beside the run, and blocks `FAIL`/`NEEDS_REVIEW` with a structured blocker. `adversarial_gate` config can tune it; `ADVERGE_ADVERSARIAL_AUTO=0` is a one-off opt-out.
- Topology: `parallel_critic_fan_in` — contracts → deterministic gate → parallel isolated critics → moderator → deterministic veto.

## Nominal-user usage

The `.deb` installs `/usr/bin/coding` (`pf-coding` alias) and the package-owned review command `/usr/bin/coding-adversarial` (`pf-coding-adversarial` alias). Both forms are supported:

```bash
# Package-owned command (defaults to packaged docs/adversarial_contract.md and configured provider):
coding-adversarial --artifact-file ~/.local/state/peerforge-adverge-coding/tasks/<id>/final_output.md

# Same gate through the canonical launcher or module CLI:
coding adversarial --artifact-file ~/.local/state/peerforge-adverge-coding/tasks/<id>/final_output.md
adverge adversarial --artifact-file ~/.local/state/peerforge-adverge-coding/tasks/<id>/final_output.md

# Explicit diff / quality gate / format:
coding adversarial --diff-file change.diff --quality-gate 'python3 -m pytest -q' --format markdown
```

- Without `--spec` or `--contract`, the packaged `docs/adversarial_contract.md` is loaded automatically.
- Without `--critic`, critic lanes use the configured provider records; with no usable provider the result is deterministic-only `NEEDS_REVIEW`, never a fabricated PASS.
- `--provider off` or `--no-default-spec` disables provider lanes or packaged-contract loading for deterministic-only runs.
- External command overrides remain available via repeatable `--critic lane=COMMAND` (prompt on stdin, JSON on stdout).
- Exit codes: `0` PASS/PASS_WITH_NOTES, `1` FAIL, `2` NEEDS_REVIEW.

## Installed package and workflow wiring

- The `.deb` owns the code, docs, wrappers and provider configuration paths. The install tree (`/opt/peerforge-adverge-coding`) stays read-only; state, provider records and task review reports use the existing user state/XDG locations.
- No manual `/usr/local/bin/peerforge-adversarial`, `/usr/local/lib/peerforge-adversarial` or `~/.agents/skills/critic` setup is part of the package contract. `adverge/adversarial/skill/SKILL.md` remains an optional portable skill for external agent workflows; `coding adversarial --install-skill` is opt-in and not required for the package feature.
- No local daemon is added. The gate is a stateless stdlib CLI plus the product's existing provider path; model latency dominates while a daemon would add a port, unit and state root.
- Automatic workflow review runs after every completed pipeline result when a reviewable artifact/text exists. Review receipts are written under the task directory and are also attached to the run result.

## Boundaries

- No HTTP route executes arbitrary commands from a page.
- Live external provider calls are not exercised in tests; tests inject deterministic fake lanes plus a loopback HTTP server to verify credential headers, and the suite disables automatic live review with `ADVERGE_ADVERSARIAL_AUTO=0`.
- Existing mode internals are unchanged; the completion gate adds a read-only acceptance receipt and blocker, complementing `review_a_draft`, `swarm_reviewer` and deterministic verification.
- Verification: `python3 -m pytest -q tests/test_adversarial_review.py`.
