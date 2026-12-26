# Harness trust

What this repository assumes about a member of its pool, what it measures instead
of assuming, and where the guarantees stop.

The premise of adversarial convergence is that **every** member is flawed. That
premise is only useful if a member cannot silently remove itself from the
adversarial set — by never answering a critique, by copying a peer's draft, by
being one model behind six launchers, or by being a vendor that has been ruled
out entirely. This document is the operator contract for `adverge/integrity/harness_trust.py`
(PART 404, PART 405) and for the places that ask it in **this** repository.

## 1. The excluded vendor

One module decides what "excluded" means. Every gate in this tree asks it:

| Gate | File | When it refuses |
| --- | --- | --- |
| stage dispatch | `adverge/modes/_common.py` (`run_stage`) | `status: failed`, `error: prohibited_harness`, every offending row in `violations`, and **nothing is generated** |
| sequential chain | `adverge/runner/chain.py` (`_compute_pool`) | `E_SEQ_PROHIBITED_HARNESS` before any worktree exists |
| provider record | `adverge/routing/provider_store.py` | `RecordError(code="prohibited_vendor")` on `provider`, `id`, `base_url`, `model`, or any listed model |
| provider catalog | `adverge/routing/provider_catalog.py` | ships no preset whose id or base URL names the vendor |
| roster | `adverge/harnesses/roster.py` | `RETIRED_HARNESSES` names this product's retirements only; the vendor is the policy module's |
| repo audit | `scripts/harness_purge_audit.py` | seven statements: no active identifier, no unreadable file, no operational shape in the live spec, no prohibited roster entry, no prohibited preset, a working identity module, no missing scan root |

### What counts as excluded

| Surface | Example | Verdict |
| --- | --- | --- |
| harness id | `claude-code`, `deepseek-flash-claudecode`, `claudecode` | rejected: excluded vendor |
| command | `claude -p`, `zsh -c '… deepseek-flash-claudecode'` | rejected: excluded vendor |
| model id | `claude-sonnet-4-5`, `anthropic/claude-3-5-sonnet` | rejected: excluded vendor |
| provider id / host | `anthropic`, `https://api.anthropic.com` | rejected: excluded vendor |
| credential variable | `ANTHROPIC_API_KEY` (on a scanned field) | rejected: excluded vendor |
| retired names | `deepseek-pro-claude`, `codex`, `agy` | rejected: retired identifier |
| **wire protocol** | `anthropic-messages`, `anthropic-native`, `anthropic-xml` | allowed: protocol name |
| **API path in prose** | DeepSeek's documented `/anthropic` path | allowed: protocol path |
| **historical attribution** | a published result that named an assistant | allowed: provenance record |

The protocol row is deliberate and is the only exemption: `anthropic-messages` is
a JSON envelope. A non-excluded model reached through an Anthropic-compatible
gateway is a protocol choice, not a vendor dependency. The distinction is
enforced, not documented: `scan_prose` (used by the audits) removes protocol
tokens before it looks, while `prohibited_name` (used by the registry, the
provider store and the pool assessment) does not — a *field* carries an identity,
not a shape.

### Why it is prohibited, not merely disallowed

The rule is worth keeping because of what operators have reported, not because a
name is on a list. A practitioner's notes on running this vendor's coding-tuned
model *outside* pure coding loops — retained at
`../peerforge-adverge-research/assets/evidence/prohibited-vendor-failure-modes-2025.jpeg`
— describe six
shapes. None of them was measured by this repository, and none is used as an
input to a gate; they are useful as a checklist of what a member is capable of.

| the shape reported | answered here by | or not |
| --- | --- | --- |
| Bluffing past a gap instead of saying it does not know | the operator's `verify_command` and `verification_passed`, which a model cannot write | no citation grounding exists in this tree; nothing measures a false claim in prose |
| Acting before the vote, counting its own ballot | `verify_draft` is an operator command and `best_of` selects on `composite_score`/`gate_pass`, so no member names the survivor | a member can still edit the worktree before the gate runs |
| Weakening smuggled inside a "cleanup" | the stage's `diff_stat` and the git history of the worktree | there is no artifact chain here (PART 406 §406.3), so an edit made after the stage is not detected by the gate |
| Hedging: sharp requirements softened, caveats injected | a coding deliverable is code, judged by the gate rather than by tone | a proxy or a prompt template is not scored for tone anywhere |
| Local pattern matching where the whole structure was needed | the test suite asserts behaviour, not phrasing | a member can still satisfy the tests without honouring the intent |
| Dropping the task over a minor conflict | `no drafts generated` and `verification_passed: false` are measured failures, never silent successes | — |

What remains absent is recorded in §12: no artifact chain (PART 406 §406.3), so an
edit made after a stage is not chained. PART 408 closed the other half — a tracked
change *during* a stage is now measured by two worktree snapshots and withholds the
adversarial claim. What the table establishes is narrower than a verdict on the
vendor: that "it looked finished" is not a verification, and that the remedy is a
gate rather than a firmer prompt.

### What the operator does when a gate fires

1. `peerforge doctor` and the console's Integrity panel name the file and the
   field.
2. Edit the entry. A renamed harness that still invokes the binary is refused at
   the command scan, so renaming alone does not clear the gate.
3. `python3 scripts/harness_purge_audit.py` re-checks the whole tree, including
   the live specification, in one pass.

## 2. Independence is counted in models, not in harnesses

`assess_pool` reports:

* `members` — how many cells will spawn;
* `families` — model family → harnesses. A family is the first name segment of
  the model id (`deepseek-chat`, `deepseek-reasoner` and `deepseek/deepseek-flash`
  are one family);
* `routes` — provider (or endpoint host) → harnesses;
* `independent` — the number of distinct families. **This is the number a
  convergence floor compares against, not `members`.**;
* `unknown_model` / `unattributed` — members whose record and argv declare no model.

A pool with `independent < integrity.min_model_families` (default 2) is a
**monoculture**: a run over it can generate, verify and produce a final artifact,
but it cannot be recorded as `adversarial`. Its `run_class` is `unaudited`, its
verdict is at best `verification_only_pass`, and
`result.integrity.reasons` names `monoculture`.

A pool with enough declared families but **any** undeclared member is
`unattributed`, not `diverse`: an unbound cell has no measured route, so the
stage records `unattributed_member` and withholds the convergence word until
every cell is bound. The `require_distinct_models: false` opt-out answers "I
knowingly run one model"; it does not answer "I do not know which model four
cells reach", so it does not silence this reason.

**Configuring a diverse pool.** A roster row's `model` (or, when it declares
none, its `api_backend`) is its family. The shipped roster declares no model
binding; until routes/records supply distinct models the pool is unbound, so a
stage over it records `integrity.pool.verdict: monoculture` and
`converged: false` while the tiebreaker still selects a winner. Bind at least
two rows to different models, or set `integrity.require_distinct_models: false`
and read `pool.verdict` in the record.

Two families behind one gateway are still one door. `route_count` is the number
of distinct endpoint netlocs (host and port); a pool below `min_routes` (default
2) records `single_route` and withholds the convergence word. The
`require_distinct_models: false` opt-out covers the route floor for a knowingly
single-model pool.

That is the answer to the risk this layer exists for: after a vendor is removed,
the remaining harnesses may all reach the *same* endpoint. One poisoned model
would then capture every member at once, and a harness-level quorum of six would
report agreement that never existed. Counting families is the measurement that
sees a monoculture; the route count reports whether those families share one
door.

**Opting out.** `integrity.require_distinct_models: false` keeps the adversarial
class for a knowingly single-model pool. The pool report still records
`verdict: monoculture`, so the result is never silent about it.

## 3. A critic that did not answer is not a critic that agreed

**In this repository the rule is different, and the difference is stated rather
than hidden.** `adverge/phases/model_critique.py` keeps a deterministic AST/lint
critic behind every model answer: a harness that returns nothing has not left the
draft unexamined, because the deterministic critic still read it. So `covered` is
always true here, and importing a withholding rule would be theatre. What this
repository publishes instead is `integrity.critique_model_backed` and
`integrity.critique_deterministic`: how many critics were model-backed, and how
many fell back. The classification below is what the module offers, and what the
research product uses.

Four outcomes are distinguished per critique invocation:

| Outcome | Condition | Counts as agreement? |
| --- | --- | --- |
| `covered` | exit 0, non-empty stdout, and `NO_OBJECTIONS` or ≥1 `OBJECTION:` line | yes |
| `silent` | non-zero exit, or empty stdout | **no** |
| `unparseable` | answered, but neither marker | **no** |
| `no_draft` | the member had no draft to critique | out of scope |

A round is `covered` only when **every** draft-bearing member is `covered`.
`accept_converged_verdict` refuses convergence otherwise, and the run keeps
rounding until its ceiling. When the ceiling is reached the run still completes:
the deterministic gate decides the winner, the verdict is
`verification_only_pass`, and `integrity.critique.reason` says which harness was
silent.

## 4. Near-identical drafts are one draft

`assess_drafts` computes pairwise Jaccard similarity over 4-token shingles of the
first 4,000 tokens of each draft. At or above
`integrity.duplicate_threshold` (default 0.9) two drafts are one opinion: the
pair is reported in `integrity.drafts.duplicates`, `independent` counts the
maximal pairwise-distinct set, and convergence is withheld. A draft shorter than
40 characters is `insubstantial` and is excluded from the count.

0.9 is high on purpose. A paraphrase is not a copy, and calling every paraphrase
a duplicate would discount a working pool for nothing.

## 5. Untrusted content stays data

A peer draft, a set of objections and a candidate excerpt all travel through
`harness_trust.neutralise` before they enter a prompt:

* control and format characters are removed (`Cc`/`Cf` except newline, tab,
  carriage return). Zero-width space, bidi override and isolate marks have no
  legitimate use in a research draft and are the cheapest way to hide an
  instruction. U+2028/U+2029 are normalised to `\n` rather than removed, so a
  Unicode line separator cannot hide a marker from the line anchor;
* a line beginning with a structural marker (`OBJECTION:`, `CANDIDATE:`,
  `PHASE:`, `ROLE:`, `SYSTEM:`, `INSTRUCTIONS`, `NO_OBJECTIONS`, `<<<TASK`,
  `TASK>>>`) is prefixed with `> `. The content is preserved and recoverable; it
  is demoted from structure to quotation;
* `SYSTEM_HEADER` states the rule in words, so the model is told what the runner
  already enforces;
* the fence's own delimiters (`<<<UNTRUSTED …>>>`, `<<<END UNTRUSTED>>>`) are
  demoted or escaped inside a body. Without that, a peer could close the span
  that carries it and have the text after the marker read as prompt structure.

The verifier's answer is parsed **line-anchored**: `CANDIDATE: <n>` must be a
line of its own. A candidate that writes `CANDIDATE: 2` inside its own text is
neutralised to `> CANDIDATE: 2`, and even a verbatim copy therefore fails the
anchor. Before PART 413 the parser used `re.search`, so any quoted occurrence
was a valid choice.

## 6. The artifact chain

**This repository has no artifact chain, and says so.** Its artifact is the
worktree, and git holds its history: `swarm_sequential` commits between passes
and applies the winner explicitly. `integrity.chain` therefore reports
`{"ok": true, "entries": 0, "reason": "this repository has no artifact chain;
the worktree is the artifact and git holds its history"}`. The section below
describes the mechanism the research product ships; it is not claimed here.

`ArtifactChain.verify()` distinguishes four failures because they need four
responses:

| Reported | Meaning |
| --- | --- |
| `row N is not readable JSON` | truncation or a partial write |
| `row N declares seq M` | a row was inserted or removed |
| `row N does not follow its predecessor` | a row was reordered or replaced |
| `an artifact changed after it was chained` | a file was edited after it was read |

A **deleted** chained artifact is reported in `missing` and is not fatal: a task
directory may be tidied after a run, and a deletion is a different act from an
edit. `ok` therefore means *every chained artifact that still exists is the one
that was chained*.

A run whose chain does not verify records `chain_broken`, its verdict becomes
`verification_failed`, and `winner_accepted` is `false` — the artifacts cannot be
shown to be the ones the gate judged.

### The limit, stated plainly

A hash chain is an *evidence* mechanism, not an *enforcement* mechanism. A
process with write access to `tasks/<id>/` can rewrite a draft and every chain
row after it, including the seal. What it cannot do cheaply is also rewrite
`result.json` — which is why the seal's digest is recorded there and why the
console keeps the result it read. Preventing the write in the first place needs
an OS-level sandbox (a separate uid, a read-only mount, a seccomp profile); that
is out of scope here and is not claimed.

## 7. The harness binary

A harness is an installed program, and a swapped or poisoned binary changes
nothing in `agents.yaml` — no configuration gate can see it. Each run takes the
SHA-256 of **the first executable its command names**, compares it with the digest
the previous run recorded in `$ADVERGE_STATE_DIR/harness_binaries.json`, and
reports the difference in `integrity.binaries`:

| `change` | meaning |
| --- | --- |
| `changed` | a different binary now answers to the same path |
| `inner_changed` | the shell is the same, but the command inside a `-c` body changed |
| `appeared` | the command resolved for the first time (or came back) |
| `disappeared` | the command no longer resolves |

A change is **reported, not fatal** — an upgrade produces the same row, and a run
that failed on every upgrade would teach an operator to ignore the signal. It is
recorded as `harness_binary_changed` in the violation ledger and shown in the
panel. What it gives an operator is the one question configuration cannot answer:
*did the program that ran this morning run this afternoon?*

Two limits, stated because they matter:

* a shell-wrapped command (`zsh -c '… tool'`) names the **shell** first, so the
  identity is the shell's. The inner binary is not guessed;
* the index is an observation, not a lock. Two runs finishing at once both write
  it and the last write wins.

## 8. Violations and withdrawal

`tasks/<id>/ledger/violations.jsonl` records one row per finding —

| Code | Recorded when |
| --- | --- |
| `prohibited_member` | a member names an excluded vendor |
| `monoculture` | the pool's families are below the floor |
| `unattributed_member` | a pool member declares no model, so its route cannot be counted |
| `single_route` | enough families, but fewer than `min_routes` distinct endpoints |
| `unverified_critic` | a no-objection answer did not quote the draft |
| `workspace_modified` | a tracked source, test or configuration file changed during a run or stage (PART 408: two worktree snapshots) |
| `verifier_disagreement` | two verifiers named different survivors |
| `silent_critic` | a critic produced no answer |
| `unparseable_critic` | a critic answered outside the contract |
| `duplicate_draft` | two drafts are one draft |
| `empty_draft` | a draft is below the substance floor |
| `chain_broken` | the artifact chain does not verify |
| `verifier_injection` | reserved for a parser-level hijack finding |
| `tampered_score` | reserved for a rewritten measurement |

`integrity.auto_withdraw_after` (default **0**, never) turns a strike count into
a run-scoped withdrawal via `MembershipStore.withdraw(..., mode="now")`. It is off
by default because a silent withdrawal is itself a form of unaccountable action:
the operator sees the strikes in the panel and decides.

## 9. The interface

**This repository has no integrity route and no Execution Integrity panel**, and
this section does not claim one. The measured facts are in each stage's
`integrity` block and in `tasks/<id>/ledger/violations.jsonl`; the research
product serves them over `GET /api/v3/integrity/status`. The payload shape below
is that route's, carried here so the two records can be read the same way:

```json
{"prohibited": [], "prohibited_count": 0,
 "pool": {"members": 6, "independent": 1, "verdict": "monoculture",
          "reason": "5 of 6 members declare no model, …",
          "families": {"deepseek": ["opencode"]}},
 "chain": {"ok": true, "entries": 0, "reason": "no_task"},
 "violations": {"total": 0, "by_code": {}, "by_harness": {}}}
```

In the research product the console's **Execution Integrity** panel renders four
rows from it — excluded vendor, pool independence, artifact chain, violations —
plus a reason line under the pool row. In this repository the same four facts are
fields on the stage record (`integrity.pool`, `integrity.drafts`,
`integrity.critique_model_backed`, `integrity.binaries`, `integrity.reasons`).

## 10. What this layer does not promise

Named so nobody mistakes a green panel for a proof:

* **A compromised provider** that returns subtly wrong text and still passes the
  deterministic gate is not detectable by counting families. Diversity makes it
  *harder* (one poisoned endpoint cannot capture a two-family pool) and does not
  make it impossible.
* **Collusion between genuinely different models** is not detectable from text
  alone. Duplicate detection catches copying, not agreement.
* **A harness that writes outside the task directory** is not contained. The
  chain covers the artifacts the runner writes; the process guard covers the
  environment and the process group; neither is a filesystem sandbox.
* **A verifier that picks a worse candidate** is bounded only by the
  deterministic gate: the verifier can never promote a candidate the gate
  rejected, but among survivors its judgement is a judgement.
* **Two routes are not two honest providers.** The route floor catches one
  poisoned gateway; it cannot prove the two gateways are independent.
* **A read receipt is not a proof of reasoning.** Requiring a five-token span
  stops a canned `NO_OBJECTIONS`; a model that copies a span can still pass.
* **The workspace snapshot is a two-point observation, not a record.** PART 408
  compares the git worktree before the first member and after the last, ignoring
  `tasks/`, `workspace/` and build output. It cannot see an edit that is reverted
  before the stage ends, and it does not fail the stage — it withholds the
  adversarial claim. A member can still write; the record says so afterwards.
* **The VERIFY command is operator configuration.** `agent_membership.verify_command`
  runs under `/bin/sh -lc` with the inherited environment, so a command that is
  itself a harness can read what the operator's shell can read. That is the
  operator's trust boundary, not a harness one: the command is declared in the
  configuration, and a run does not choose it.
* **A process with the same uid can edit the gate.** The manifest refuses the lazy
  edit and anchors to `HEAD`; it is not a sandbox. `verify_control_plane()["writable"]`
  lists every trust file this process can write, so a deployment that mounted the
  plane read-only has evidence and a development checkout does not mistake itself
  for one.
* **A monoculture run** still produces a verified artifact. What it loses is the
  word `converged`, not the work.

One coverage statement about the *older* integrity primitives, because a reader
who sees "integrity" in a module list may assume all of them run:
`adverge/integrity/cross_round_hygiene.py`, `protocol_conformance.py`,
`heterogeneous_reviewer.py` and `harness_pair_telemetry.py` are executed by
`adverge/doctor.py` probes, not by the run path. They answer "is this check
wired and does it pass" when a doctor probe runs; they do not run per round. The
PART 413 primitives in this document are wired into `run_plan` and the chain and
*do* run per task. `adverge/architecture/invariant_gate.py` runs per dispatch
(`v96_wiring.pre_dispatch_gate`, before the run is created).

## 11. Configuration

```json
{
  "integrity": {
    "require_distinct_models": true,
    "min_model_families": 2,
    "require_critique_coverage": true,
    "duplicate_threshold": 0.9,
    "min_independent_drafts": 2,
    "chain": true,
    "require_distinct_routes": true,
    "min_routes": 2,
    "require_critique_receipt": true,
    "require_revision_fidelity": true,
    "require_requirement_coverage": true,
    "require_hedge_free_revision": false,
    "critic_canary": true,
    "require_clean_workspace": true,
    "corroborate_verifier": true,
    "auto_withdraw_after": 0
  }
}
```

Every key is optional; the values above are the defaults. An unknown key is a
refusal (`error: integrity_invalid`), not a silently ignored setting, because a
typo that reads as "the gate is on" while the gate is off is the failure this
whole layer exists to prevent.

The keys after `chain` are the Part 349/350 hardening. `require_revision_fidelity`
discards a revision that deleted a section, removed a verbatim quote or answered a
substantial draft with a fragment. `require_requirement_coverage` measures a
task's declared `Requirements:` block; a task that declares nothing is untouched.
`require_hedge_free_revision` (default false) withholds on a modal downgrade or a
dropped negation, because softening is sometimes the correction.
`critic_canary` plants two drafts per member and marks a critic that calls the
contradiction `NO_OBJECTIONS` as `critic_blind`. `require_distinct_routes` and
`min_routes` are the endpoint floor: two families behind one gateway are one door
a poisoned response can come through. `require_critique_receipt` makes a
no-objection quote the draft it read, and a canned one is `unverified`.
`require_clean_workspace` withholds the adversarial class when a tracked source,
test or configuration file changes during the stage; `corroborate_verifier` asks a
second model family to name the same survivor, falling back deterministically on a
disagreement.

## 12. The gate itself: the control plane

Everything in §§1–11 is a decision made by code in this repository, and a harness
runs as the same user as the runner: it can edit that code. A coding stage's
deliverable is a change in the worktree, so an edit made *during* a stage is part
of what the stage's own diff shows. An edit made **between** stages was invisible
— rewrite `_common.py`, `cli_harness.py` or a contract test, and every later
stage passes itself. That is the sabotage this section answers.

### The two comparisons

`verify_control_plane()` measures both, because either alone is defeated by the
other:

| comparison | catches | defeated by |
| --- | --- | --- |
| every trust file's SHA-256 against `adverge/integrity/control_plane.json` | one file edited, manifest untouched | editing the manifest too |
| the manifest, byte for byte, against `HEAD:adverge/integrity/control_plane.json` | the pair of edits | editing both **and committing** |

The third act is not caught, and is not claimed to be: a commit moves `HEAD`, is
attributed to the repository identity, appears in `git log`, and is visible in
the worktree the stage reports. What a user-space program can promise is that the
cheap act is refused and the expensive one leaves a signature.

### The files

`CONTROL_PLANE_CODE` is the closed list: `harness_trust.py`, `modes/_common.py`,
`phases/cli_harness.py`, `phases/model_critique.py`, `runner/chain.py`,
`routing/provider_store.py`, `routing/provider_catalog.py`,
`harnesses/roster.py`, `scripts/harness_purge_audit.py`, and the contract tests
`test_part404`, `test_part405`, `test_part407`. A trust file the manifest does
not cover is reported as `uncovered`, and the writer refuses to seal a listed
file it cannot read.

`CONTROL_PLANE_DATA` (`adverge/config.json`, `adverge/config.yaml`) is not
enforced. It is input, an operator edits it while working, and its digest is
recorded in the stage record instead (`integrity.inputs`), so which roster and
which policy produced a stage is provable afterwards.

### The refusal

A modified trust plane produces no stage:

```json
{"stage": 0, "status": "failed", "error": "control_plane_modified",
 "detail": "1 control-plane file(s) differ from the sealed manifest (…); commit the change, then regenerate the manifest with `python3 scripts/control_plane_manifest.py --write` and commit it",
 "control_plane": {"ok": false, "verdict": "modified", "anchor": "head", "…": "…"}}
```

`run_stage` checks it before the roster scan, before the pool report and before
any generation, so a refused stage has generated nothing. There is no
configuration key that turns it off: an opt-out stored in a file the same process
can edit is an opt-out a saboteur takes.

**Working on the gate** is edit → commit → `--write` → commit the manifest. The
repository audit states the same thing (statement 5), so CI fails on a stale
manifest rather than the first stage of the morning.

### The binary, measured at both ends

§7 compares each stage's executable with the previous stage's record. A binary
replaced mid-stage used to surface on the *next* stage, against an innocent one.
The identity is now taken again after the last member runs; a change is
`binary_swapped_midrun`, withholds the adversarial class, and is attributed to
the stage it happened in. Between-stage drift remains `harness_binary_changed`
and remains non-fatal.

### Two things this repository does not have, stated

* **No artifact chain.** PART 406 §406.3 recorded the reason: a coding task's
  deliverable is a change in the worktree and git holds its history, so there are
  no drafts to chain. The input digests therefore ride in the stage record rather
  than in a chain, and there is no `chain_broken` path here.
* **No chained strike ledger.** With no chain there is nothing to compare
  `violations.jsonl` against. The stage record carries the summary, which covers
  an edit made after the stage; an edit made *during* it is not detected here.
  Research closes that case (PART 416); this repository's answer waits on the
  chain it does not have.

### What §12 cannot do

* A same-uid process can rewrite a trust file, rewrite the manifest and commit.
  That is reported (head move, `git log`), not prevented.
* Without a git checkout the anchor is the worktree: a single-file edit is caught,
  a file+manifest pair is not. The report names the anchor it used.
* The list is a judgement about which files decide trust. A new gate added to a
  file outside `CONTROL_PLANE_CODE` is unsealed until somebody adds it.

## 13. The harness runs inside a sandbox when one is asked for

Every control above is an *observation*: the chain says a file changed, the
manifest says the gate was edited. A harness runs as the same uid as the runner,
so it can rewrite the next run's trust file, read `~/.ssh` and write outside the
worktree, and every report arrives after the act.

`adverge/subsystems/sandbox.py` wraps the CLI-harness spawn in `bwrap` so the act
fails. The seam is the two `subprocess.Popen` sites in
`adverge/phases/cli_harness.py` (`_python_run`, `_python_run_stdin`), reached from
`run_harness` (scratch workspace) and `run_in_worktree` (the chain's step
worktree):

```
bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp
      --tmpfs $HOME --bind <worktree> <worktree> <argv>
```

| mode | behaviour |
| --- | --- |
| `none` (default) | no sandbox; the result carries `sandbox: "none"` |
| `auto` | bwrap when the probe can create a namespace, else `unavailable` and the spawn runs bare |
| `bwrap` | bwrap or a `ValueError` before the process starts; never a silent fallback |

The mode comes from the roster row (`agent.sandbox_mode`) or
`PEERFORGE_SANDBOX_MODE`. `$HOME` is an empty tmpfs, `/tmp` is fresh, the PID
namespace is unshared, and the **network stays on** — a harness must reach its
provider, so this stops the filesystem acts, not exfiltration. The native crate
tier is skipped when the sandbox is applied: it cannot be wrapped without
changing what it is.

### 13.1 The two operations gates

* `scripts/benchmark_provenance_audit.py` fails if product code under `adverge/`,
  `gui/` or `scripts/` names one of the excluded post's benchmarks. Numeric
  figures are not targets: they occur in ordinary data.
* `scripts/verify_trust_plane.py` turns `verify_control_plane()["writable"]` into
  an exit code: `read_only`, `writable`, `unmeasured`, or `report` when the host
  does not declare the requirement. `--require-read-only` (or
  `PEERFORGE_TRUST_PLANE_READ_ONLY=1`) makes a writable trust plane exit 1.

### What §13 cannot do

* **Stop exfiltration.** The network is reachable by design.
* **Sandbox the native crate tier.** It is skipped when a sandbox is applied, and
  `none` keeps it exactly as it was.
* **Make the trust plane read-only.** The probe measures it; the uid and the
  mount are deployment acts.

## 14. The loop measures what the revision kept

`modes/_common.run_stage` compares drafts by duplication and by the convergence
predicate. Neither sees a revise that answers a local objection by deleting the
section, or by keeping the sentence and dropping `must`. PART 410 adds four
measurements and one refusal at that seam:

| finding | measured from | default |
|---|---|---|
| `requirement_missing` | `fidelity.requirements(stage_text)` vs each final draft | withhold |
| `revision_weakened` | `fidelity.assess_revision(before, after, objections)` | withhold **and** restore the previous draft |
| `revision_hedged` | `fidelity.assess_tone(before, after)` | measure only; `require_hedge_free_revision` opts in |
| movement | `fidelity.detect_moves(before, after)` | advisory, never a reason |
| `critic_blind` | `canary.critic_pair` through `spawn_agent(..., "CANARY", ...)` | withhold (http mode only) |

Requirements come from a declared block only:

```
## Requirements

- Log every refusal.
```

A stage text without one is `applicable: false` — nothing is measured against a
guess. The canary is `applicable: false` in offline mode, because `spawn_agent`
there returns the caller's prepared text; a canary over that measures the test
double.

### What §14 cannot do

* **Bind a verifier receipt.** This product verifies with `verify_draft`
  (pytest/mypy/ruff); there is no operator `verify_command` to receipt and no
  command to run against a corrupted copy. Stated, not implied.
* **Prove judgement.** The canary proves a member *can* object to a planted
  contradiction, not that it objects to the real work.
* **Catch a wording variant.** A requirement answered in another vocabulary is
  `requirement_missing`; the finding quotes the requirement and the key turns
  the refusal off.


## 15. Layered action monitor (PART 433)

`adverge/integrity/action_monitor.py` adds a second, earlier layer beside the
sandbox/trust-plane checks:

- **Pre-spawn gate (`PreSpawnMonitor`)**: reviews the prompt and argv about to
  be sent to a harness, before spawn. Deterministic rules cover credential
  access, sandbox escape, destructive commands, privilege escalation, network
  exfiltration, secret reads/literals and monitor tampering, with secret-shaped
  matches redacted. Modes are `off`, `observe` (default; records findings and
  never blocks) and `enforce`. An injected classifier is consulted when present;
  a classifier error fails closed in enforce mode. A lead or monitor-tamper block
  is team-scoped and writes `.blocked.json` for human review; a helper block is
  member-scoped.
- **Offline review (`OfflineMonitor`)**: reads durable records after the run
  (monitor ledger, `swarm_stream.json`, `coordination/board.json`, invocation
  starts/handoffs/effects and `violations.jsonl`), correlates the same rule match
  across two or more agents and writes a bounded `monitor/offline_report.json`.
- **Wiring**: `adverge/phases/agent_spawner.py` validates the monitor config
  before spawn and enforces it on the HTTP/offline and CLI spawn paths;
  `adverge/modes/swarm_tasktree.py` runs both layers around its calls.
- **Boundary**: the monitor sees only the outgoing prompt and argv. It does not
  intercept tool calls inside an external CLI harness; that requires a
  harness-level sandbox or proxy. The bwrap sandbox, workspace snapshots,
  harness-trust policy and violation ledger remain the process/filesystem
  controls.
