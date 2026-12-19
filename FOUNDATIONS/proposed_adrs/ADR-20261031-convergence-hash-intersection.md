# ADR-20261031: compare objection hashes over the critic intersection

Status: **proposed** — awaiting operator decision. Authority: FREEZE-1 exception request for `adverge/convergence.py` / `adverge/modes/full_ac.py` convergence comparison. Nothing in the specification has been changed by this document.

## Context

Part 9.2 computes convergence from two facts: every present draft passes the verification gates, and the set of objection hashes is identical to the previous round.

- `current_hashes` is built from every objection file produced in the round (`design/specs/peerforge-adverge-v9.9-spec.md`, Part 9.2 run loop, `current_hashes: set()` then `hashlib.sha256(content.encode())` per file).
- The comparison is `current_hashes == global_previous_hashes` in the convergence branch, with `global_previous_hashes = current_hashes` carried at the end of each round.
- The set is **global**: it has no critic identity. Two objection files with identical bytes collapse to one hash; two rounds with different critics but identical objections are indistinguishable.

Part 348 (agent membership, two-axis health and graceful loss) makes a mid-run loss explicit and recordable: a member can be `withdrawn`, `failed`, or `quarantined` between rounds, and the pool that produced round N's objections may be smaller than the pool that produced round N-1's. Part 348 gates the case where **one** member survives (`last_agent_standing` withholds the converged verdict), but it does not address the case where `N >= 2` and a single critic disappears. That case has two distinct defects, and both are caused by the same missing identity.

### Defect A — spurious non-convergence

A vanished critic's objection files are absent from `current_hashes` but present in `global_previous_hashes`, so the sets differ. The predicate reports "new objections" when in truth the objections were **withdrawn**. The run burns its remaining rounds and falls through to the tiebreaker. The outcome is still sound — the tiebreaker is deterministic and verification-gated — but the artifact claims the run failed to converge when it may have converged, and the extra rounds cost tokens for a reason the operator never chose.

Worked case: round 1 produces objections `{x}` from critic `kimi`. `kimi`'s provider circuit opens before round 2 and it is quarantined. Round 2 produces no objections at all, because the surviving critics had none. `current_hashes = {}` versus `global_previous_hashes = {h(x)}` → not converged, even though no surviving critic raised anything new.

### Defect B — spurious convergence

If the vanished critic was the **only** objector and the surviving critics object to nothing, then round 2's `current_hashes` is empty and round 1's set — recomputed after the loss — is also empty, because the missing file no longer contributes. The two empty sets are equal, and the predicate accepts convergence in a pool that never actually converged. This is the same vacuous-agreement failure Part 348 forbids at `N == 1`, reappearing one member higher.

Worked case: round 1 objections `{h(x)}` from `kimi` only. `kimi` fails mid-run. Round 2: no objection files. Both the carried set and the new set are `{}` → converged, with the objection that started the round unresolved and now unattributable.

## Decision (proposed)

Give every objection hash a critic, and compare only over critics that existed in **both** rounds.

1. Hash per directed pair. The canonical hash input becomes `{critiquer, target, objections}` serialised with sorted keys, rather than the file's raw bytes. Every existing objection file already records `critiquer` and `target` (Part 9.2 writes `objections_{critiquer}_{target}_{round}.json`), so no producer changes.
2. Compare the intersection. `stable = current ∩ previous` by critic pair; the predicate asks whether any **present** critic raised a new objection, not whether the byte-set is unchanged.
3. Record what was lost. The convergence report gains `critics_absent: [ids]` and `objections_withdrawn: n`, so an audit can see that agreement was measured over a smaller pool. The run result already carries the `quorum` block required by Part 348 §348.6.1.
4. Withdrawn objections are **not** resolved. A critic leaving neither clears nor confirms its objection; the objection is recorded as unattributed and excluded from the stability test.

### Reference implementation sketch

```python
# adverge/convergence.py — proposed change, exact shapes
import hashlib, json
from pathlib import Path
from typing import Dict, List, Set, Tuple

Pair = Tuple[str, str]


def objection_hashes_by_critic(paths: List[Path]) -> Dict[Pair, str]:
    """One hash per (critiquer, target) pair, over the canonical payload."""
    out: Dict[Pair, str] = {}
    for path in paths:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        critiquer = str(data.get("critiquer", ""))
        target = str(data.get("target", ""))
        if not critiquer or not target:
            continue
        canonical = json.dumps(
            {"critiquer": critiquer, "target": target,
             "objections": data.get("objections", [])},
            sort_keys=True, separators=(",", ":"))
        out[(critiquer, target)] = hashlib.sha256(canonical.encode()).hexdigest()
    return out


def stability(current: Dict[Pair, str],
              previous: Dict[Pair, str],
              present_critics: Set[str]) -> dict:
    """No present critic may raise a new or changed objection."""
    absent = sorted({c for c, _t in previous} - present_critics)
    withdrawn = sum(1 for pair in previous
                    if pair[0] in absent and pair not in current)
    fresh = {pair: h for pair, h in current.items()
             if pair[0] in present_critics and previous.get(pair) != h}
    return {"stable": not fresh,
            "new_or_changed": sorted("%s->%s" % pair for pair in fresh),
            "critics_absent": absent,
            "objections_withdrawn": withdrawn}
```

The predicate change is local: `all_pass and not stability(...)["stable"]` replaces `all_pass and current_hashes == global_previous_hashes`. `all_pass` itself, the gate thresholds, the round ceiling, and the tiebreaker weights and sort order are untouched.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Do nothing; rely on Part 348's `N == 1` gate | Leaves Defect B at `N >= 2`, which is the common case: a pool of three loses one member and still looks quorate. |
| Salt the global set with a membership epoch | Removes Defect A by construction but without attribution: every epoch boundary changes every hash, so the report cannot say which critic left, and the run cannot distinguish withdrawal from new objections at all. |
| Re-run the lost critic's critique from a substitute | Turn off in this proposal: substitution already happens at the round boundary (Part 348 §348.5), and a substituted critic from mid-round would compare a pre-substitution objection set with a post-substitution one — the same defect with extra tokens. |
| Treat a withdrawn objection as resolved | Would make withdrawal a way to silence an objection, which is the wrong incentive for an operator-facing control. |

## Consequences

**Positive.** Both spurious modes disappear. The convergence report becomes auditable per critic, which is what `CCM-1`/`CCM-2` (critique-matrix reconstruction) already assume about the matrix. Part 348's degraded runs and Part 9.2's convergence become consistent: agreement is always measured over a named set of critics.

**Negative.** This edits the convergence comparison, so it is a FREEZE-1 exception (Part 9.2 "Invariants" and the FREEZE-1 statement that GENERATE, CRITIQUE, REVISE, VERIFY, convergence and tiebreaker are not modified). Stored convergence rates are not comparable across the boundary: spurious convergences stop counting as convergences, so the rate moves **down** for any history that contained a mid-run loss. Any metric that pins convergence rate needs a note naming the change point.

**Neutral.** Cost and latency do not change on the happy path: with no membership change, `critics_absent` is empty, `objections_withdrawn` is 0, and the decision is identical to the byte-set comparison whenever critics and payloads are unchanged. The new fields are additive to the report.

## Rollout and rollback

1. Ship dark behind `convergence.objection_hash_scope` with values `global` (default, current behaviour) and `critic` (this proposal). The flag is read where the predicate is computed; no other call site changes.
2. Enable `critic` in one mode (`full_ac`) for a measured window and compare round counts and tiebreaker incidence against `global` on the same task set. A drop in tiebreaker incidence with no drop in verification pass rate is the expected signature.
3. Rollback is a configuration change, not a code revert.

## Tests required before acceptance

| Test | Asserts |
|---|---|
| T-CONV-01 | A critic that vanishes with non-empty objections does not produce "new objections"; `critics_absent` names it |
| T-CONV-02 | When the **only** objector vanishes, convergence is **not** declared in that round (regression for Defect B) |
| T-CONV-03 | With no membership change, the verdict and the round at which it is reached are identical to `objection_hash_scope: global` |
| T-CONV-04 | A changed objection payload from a present critic still blocks convergence |
| T-CONV-05 | `objections_withdrawn` counts exactly the objection files that disappeared with absent critics |
| T-CONV-06 | Tiebreaker weights, sort order, and the verification gate are byte-identical before and after the change |

## Open questions for the approver

1. Whether the metric re-baseline is recorded in `reports/VERIFICATION_LOG.md` only, or also in `reports/PLAN_COVERAGE.md`.
2. Whether `convergence.objection_hash_scope` belongs in the Part 6 root schema immediately or only when the flag is enabled.
3. Whether Part 348's `critics_absent` field should be populated from this report or recomputed from `membership.json`; the proposal prefers the report, because it is measured where the decision is made.

## Approval

Decision: _pending_ — approve, approve-with-changes, or reject.
Approver:
Date:
Notes:

On approval, this file moves to `FOUNDATIONS/adr/` with the approval block filled in, the `convergence.objection_hash_scope` default flips to `critic` for `full_ac`, and the spec gains the corresponding invariant and the T-CONV tests. On rejection, Part 348's `N == 1` gate stands as the only mitigation and this file stays here as the record of the analysis.
