"""Information gain (Part 209).

A candidate is worth verifying only if it would change the decision. Gain is
measured against the current distribution over hypotheses:

    gain = H(prior) - E[H(posterior)]

When a candidate is certain to confirm the leading hypothesis, the expected
posterior entropy equals the prior and the gain is 0. That is what "still no
new information" means, and it is why a stalled loop computable rather than
inferred.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping

EPSILON = 1e-12
DEFAULT_THRESHOLD = 0.01


class InfoGainError(ValueError):
    """A distribution is malformed; gain cannot be computed."""


@dataclass(frozen=True)
class Outcome:
    """One possible result of a candidate and its effect on the hypothesis."""
    label: str
    probability: float
    likelihood: Mapping[str, float]


def entropy(distribution: Mapping[str, float]) -> float:
    """Shannon entropy in bits. A malformed distribution raises."""
    mass = sum(float(value) for value in distribution.values())
    if mass <= 0:
        raise InfoGainError("distribution has no mass")
    total = 0.0
    for value in distribution.values():
        p = float(value) / mass
        if p > EPSILON:
            total -= p * math.log2(p)
    return round(total, 9)


def kl_divergence(p: Mapping[str, float], q: Mapping[str, float]) -> float:
    """KL(p || q); infinite where p puts mass that q does not."""
    total = 0.0
    for key, value in p.items():
        pv = float(value)
        if pv <= EPSILON:
            continue
        qv = float(q.get(key, 0.0))
        if qv <= EPSILON:
            return float("inf")
        total += pv * math.log2(pv / qv)
    return round(total, 9)


def posterior(prior: Mapping[str, float],
              likelihood: Mapping[str, float]) -> Dict[str, float]:
    updated = {key: float(prior[key]) * float(likelihood.get(key, 0.0))
               for key in prior}
    mass = sum(updated.values())
    if mass <= EPSILON:
        raise InfoGainError("outcome is impossible under the prior")
    return {key: value / mass for key, value in updated.items()}


def expected_gain(prior: Mapping[str, float],
                  outcomes: Iterable[Outcome]) -> Dict[str, Any]:
    """Expected entropy reduction in bits and the most informative outcome."""
    rows = list(outcomes)
    if not rows:
        raise InfoGainError("no outcomes declared")
    prior_entropy = entropy(prior)
    total = 0.0
    detail: List[Dict[str, Any]] = []
    best = None
    for outcome in rows:
        probability = float(outcome.probability)
        if not 0.0 <= probability <= 1.0:
            raise InfoGainError("outcome probability out of range: %r"
                                % outcome.label)
        # Expected gain = prior entropy minus the entropy of this outcome's
        # posterior, weighted by how likely the outcome is. Both terms are
        # computed from data, never assumed.
        post = posterior(prior, outcome.likelihood)
        post_entropy = entropy(post)
        gain = round(prior_entropy - post_entropy, 9)
        detail.append({"outcome": outcome.label, "gain": gain,
                       "posterior_entropy": post_entropy})
        total += probability * gain
        if best is None or gain > best["gain"]:
            best = {"outcome": outcome.label, "gain": gain}
    return {
        "prior_entropy": prior_entropy,
        "expected_gain": round(total, 9),
        "best_outcome": best,
        "outcomes": detail,
    }
