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
- `adverge/adversarial/workflow.py`: automatic completion gate called by `run_pipeline`. It reviews the delivered artifact/text against the operator task and packaged `docs/adversarial_contract.md`, records the reviewed artifact's name/path/SHA-256 in the receipt, writes `adversarial_review.json` and `.md` beside the run, and blocks `FAIL`/`NEEDS_REVIEW` with a structured blocker. `adversarial_gate` config can tune it; `ADVERGE_ADVERSARIAL_AUTO=0` is a one-off opt-out.
- `adverge/pipeline/gate_repair.py` + `stage_owner.py`: after a blocking workflow receipt, findings route to the owning `revise` stage and re-enter it with the original output and structured problems/fixes; the artifact is rebuilt and re-gated in bounded rounds (default 2; `adversarial_gate.repair.*`), with lineage, best-revision restore and fail-closed escalation/no-progress behavior. Non-owned artifacts remain blocked with `gate_repair.status=unavailable`.
- Topology: `parallel_critic_fan_in` — contracts → deterministic gate → parallel isolated critics → moderator → deterministic veto.

## Provider lane reliability

Critic-lane completions start at 2600 output tokens and retry with a doubled
budget (5200, 10400, then 16384) whenever the provider stops on
`finish_reason=length` — in both the shared `adverge.inference.chat` transport
and the direct HTTP transport. A long artifact therefore still yields a valid
JSON lane verdict instead of failing closed as `lane returned no valid JSON
verdict`; a response that is still truncated at the ceiling stays fail-closed.
Output that is not a valid JSON object is also retried up to five attempts
with a strict-JSON reminder and a raised temperature, plus one review-layer
retry, so a prose-only or malformed lane reply cannot drop a lane from 3/3.
Reference lookup retries transient network/429/5xx failures three times before
`UNVERIFIED`, fills missing pages from Crossref `article-number`, excludes
peer-review/decision records from title search, matches trailing author
initials without commas, and flags omitted metadata as `MINOR_INCONSISTENCY`.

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

## Formal strictness, final verification and strategy lead (integrated gate)

Everything below is stacked inside `apply_workflow_gate` and the existing
`run_pipeline` approval boundary — there is no parallel math-only route.

- `adverge/adversarial/formal_strictness.py` is the static math-scoped layer.
  Non-math work returns `status: "not_applicable"` and leaves the receipt
  untouched. Math-shaped work (`.lean`, formal `.tex`, verifier `.py`, or
  theorem/proof markers) adds comment/string-aware Lean escape-hatch scans,
  Python zero-float AST audit and LaTeX hygiene/log findings to the same
  receipt; findings veto a critic PASS.
- `adverge/pipeline/final_verification.py` is the executable math-scoped layer,
  called in the same receipt. Non-math work passes through. Math-shaped work
  adds dual-mode exact-verifier replay (`python3 -I -B` and `python3 -I -B -O`,
  `RLIMIT_AS`, byte-identical stdout, JSON-float guard), Lean build +
  `#print axioms` allowlist audit when a Lake project exists, and validation of
  the Hostile Striker receipt (different model family, `k/k` negative mutation
  controls, verifier SHA-256) and Blind Referee receipt (isolated
  `paper.tex`/raw certificates, clean-room checker SHA-256, reproduced margins,
  `k/k` negative controls). Missing receipts fail closed; configuration lives
  under `final_verification` (or `adversarial_gate.final_verification`).
  Statement-to-theorem mapping remains explicit residual trust.
- `adverge/pipeline/substantive_evidence.py` is the content evidence gate. It
  runs inside the workflow gate for file-backed artifacts and again at
  publication approval. Empty/stub/no-research artifacts become deterministic
  `content_evidence` violations instead of silently passing; documented
  negative results with concrete evidence remain publishable. Thresholds remain
  configurable under `substantive_evidence`/`strategy_lead.substantive_evidence`
  and can be disabled explicitly.
- `adverge/literature/repair.py::route_adversarial_report` routes deterministic
  `content_evidence`, `formal_*` and `final_verification` findings to the
  owning content stage, so repair re-entry covers content and verification
  defects as well as critic findings. Deterministic security/process/path
  findings still escalate and are never sent to a prose rewrite.
- `adverge/pipeline/gate_repair.py` re-enters only the owning `revise` stage
  with the option-1 packet, re-runs the complete workflow gate (including
  content and final verification), records lineage, stops on
  PASS/no-progress/oscillation and restores the best revision. Content and
  verification failures now follow the same repair return as adversarial
  failures.
- `adverge/pipeline/strategy_lead.py` is the separate Strategy/Publication
  Co-Lead. It writes `strategy_charter.json` before dispatch, communicates
  through `strategy_mailbox.jsonl`, reads the gate receipt, verifies the
  reviewed artifact SHA-256, rechecks content/final verification state, writes
  `strategy_lead.json`, and records `strategy_lead`/`promotion`. A blocked gate,
  missing approval, tampered artifact or unrepaired content/verification finding
  holds promotion; discovery/repair cannot approve itself.
- `adverge/adversarial/evidence.py` binds every deterministic gate result
  (adversarial, content, formal and final verification) to a canonical payload
  log with `{cmd, rc, log_path, log_sha256}` under `gate_receipts/`; the
  Strategy Lead re-validates these receipts and holds on tampering or missing
  logs. `tests/test_gate_anti_vacuity.py` adds mutant, benign specificity and
  positive-ablation controls for the adversarial, substantive and final
  verification gates plus receipt round-trip/tamper tests.
- `adverge/pipeline/provenance_ledger.py` adds the claim status vocabulary
  (`LIVE_ACCEPTED`, `STAGED_AUDITED`, `LOCAL_MEASURED`, `THIRD_PARTY`,
  `UNREVIEWED`, `MODELLED`, `SUSPENDED`, `KILLED`), provenance closure
  (derived claims never outrank their weakest input) and receipt-bound
  retraction records. `strategy_lead.json` and `repair_lineage.json` carry
  `claim_ledger`; retractions require a structured reason code plus a valid
  evidence receipt and reject free-form causal narratives.
- Diagram: `docs/diagrams/adversarial-code-review.mmd` (Mermaid
  `flowchart LR`) shows the two-lead mailbox, formal/content/final gates,
  Hostile Striker, Blind Referee, release gates, option-1 repair return and the
  published-versus-killed/withheld outcome. `RELEASE_GATE_PASSED` is distinct
  from `PUBLISHED`.
- Read-only surfaces: `coding strategy [--task-dir DIR|--task-id ID] [--json]`
  (and `adverge strategy`) plus the TUI `--strategy-task-dir`/`--strategy-task-id`
  panel render the charter, decision, mailbox, gate/evidence/final state and
  repair lineage from the task artifacts. The panel never writes or approves.

## Boundaries

- No HTTP route executes arbitrary commands from a page.
- Live external provider calls are not exercised in tests; tests inject deterministic fake lanes plus a loopback HTTP server to verify credential headers, and the suite disables automatic live review with `ADVERGE_ADVERSARIAL_AUTO=0`.
- Existing mode internals are unchanged; the completion gate adds a read-only acceptance receipt and blocker, complementing `review_a_draft`, `swarm_reviewer` and deterministic verification.
- Verification: `python3 -m pytest -q tests/test_adversarial_review.py`.
