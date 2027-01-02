"""Provider failover for one live call (Part 368).

A free-tier pool fails in ways a paid pool does not: a provider answers 429 for
seconds at a time, a key silently loses its credit, a request dies after the
connection is made, and two providers in the same pool run at 20 and 100 tokens
per second. This module turns one attempt into a policy: what may be retried,
how long to wait, and when to try the next provider instead.

Three rules, and every one of them is measured rather than assumed:

1. **A failure is classified by where it happened**, not by its message. A
   429 is a rate limit; a bare timeout is a stalled provider; a 401 is a dead
   key; a 400 is this process's own bad payload and is never sent anywhere else.
2. **Only a transient failure is retried on the same provider.** Auth and
   credit failures move to the next provider at once — retrying them spends
   nothing but time. A caller error moves nowhere.
3. **The substitution is a fact, not a log line.** Every attempt is returned to
   the caller so the run can record which provider answered.

The module is stdlib-only and holds no state: the breaker lives in
``adverge.routing.health`` and the records live in ``adverge.routing.provider_store``.
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# Failure kinds. `status` carries the HTTP code for KIND_HTTP.
KIND_HTTP = "http"
KIND_NETWORK = "network"
KIND_TIMEOUT = "timeout"
KIND_PROTOCOL = "protocol"

SUPPORTED_PROTOCOLS = ("openai-chat", "openai-responses", "anthropic-messages")


@dataclass(frozen=True)
class Failure:
    """What went wrong, and what may be done about it."""

    kind: str
    detail: str = ""
    status: int = 0
    retry_after_s: float = 0.0

    @property
    def transient(self) -> bool:
        """Worth another attempt on the same provider."""
        if self.kind in (KIND_NETWORK, KIND_TIMEOUT):
            return True
        if self.kind == KIND_HTTP:
            return self.status == 429 or 500 <= self.status < 600
        return False

    @property
    def provider_fault(self) -> bool:
        """Another provider may answer; this one will not."""
        if self.kind == KIND_HTTP:
            return self.status in (401, 402, 403)
        return False

    @property
    def retryable(self) -> bool:
        return self.transient or self.provider_fault


@dataclass(frozen=True)
class RetryPolicy:
    """The retry shape an agent declares through ``retry_behavior``."""

    label: str
    attempts: int
    base_delay_s: float = 0.5
    factor: float = 2.0
    max_delay_s: float = 30.0
    jitter: bool = True


# The four labels the roster uses (agents.yaml, HDU-2). Each is a different
# amount of patience, not a different mechanism: pattern-healing and
# recovery-context-rollback both retry more than once because their harnesses
# rewrite the prompt after a failure; the basic pair retries once or twice.
POLICIES: Dict[str, RetryPolicy] = {
    "basic-retry": RetryPolicy("basic-retry", attempts=2, base_delay_s=0.5,
                               factor=2.0, max_delay_s=8.0),
    "basic-backoff": RetryPolicy("basic-backoff", attempts=3, base_delay_s=1.0,
                                 factor=2.0, max_delay_s=20.0),
    "pattern-healing": RetryPolicy("pattern-healing", attempts=3, base_delay_s=1.0,
                                   factor=2.0, max_delay_s=30.0),
    "recovery-context-rollback": RetryPolicy("recovery-context-rollback",
                                             attempts=3, base_delay_s=1.0,
                                             factor=2.0, max_delay_s=30.0),
}
DEFAULT_POLICY = POLICIES["basic-backoff"]


def policy_for(behavior: Any) -> RetryPolicy:
    """The policy a label selects; an unknown label keeps the default shape.

    An unknown label must not disable retries (a typo would then turn every
    transient failure into a lost turn) and must not invent patience either, so
    it lands on the documented default and the caller reports the label it saw.
    """
    return POLICIES.get(str(behavior or "").strip().lower(), DEFAULT_POLICY)


def delay_for(policy: RetryPolicy, attempt: int, failure: Failure, *,
              rand: Optional[random.Random] = None) -> float:
    """Seconds to wait before attempt ``attempt + 1``.

    A server that states ``Retry-After`` is obeyed to the second (capped by the
    policy's ceiling so a broken header cannot park a turn for an hour); a
    server that states nothing gets exponential backoff with full jitter, which
    is what stops a thundering herd of agents from re-firing together.
    """
    if failure.retry_after_s > 0:
        return min(float(failure.retry_after_s), policy.max_delay_s)
    raw = min(policy.max_delay_s, policy.base_delay_s * (policy.factor ** attempt))
    if not policy.jitter:
        return raw
    rng = rand or random
    return raw * rng.uniform(0.0, 1.0)


def _model_for(record: Mapping[str, Any]) -> str:
    model = str(record.get("model") or "").strip()
    if model:
        return model
    for entry in record.get("models") or []:
        if isinstance(entry, Mapping) and entry.get("id"):
            return str(entry["id"])
    return ""


def candidate_agents(agent: Mapping[str, Any], *,
                     root: Any = None,
                     health: Any = None,
                     exclude: Sequence[str] = ()) -> List[Tuple[str, Dict[str, Any]]]:
    """Providers that may answer when ``agent``'s own route cannot.

    A candidate is an enabled provider record that declares a supported
    protocol, has a model, and whose key is present or not required. Records
    are considered in the operator's own order, so the fallback order is the
    order the settings page lists them in — never an invented ranking. An open
    circuit removes a candidate without spending a request on it.

    A caller error (a 400) never reaches this function: the payload, not the
    provider, is what failed.
    """
    from adverge.routing import provider_store

    used = {str(agent.get("_route_id") or ""), *[str(x) for x in exclude]}
    out: List[Tuple[str, Dict[str, Any]]] = []
    try:
        rows = provider_store.records(root=root)
    except Exception:  # an unreadable store is not a candidate list
        return out
    for row in rows:
        provider_id = str(row.get("id") or "")
        if not provider_id or provider_id in used:
            continue
        protocol = str(row.get("api_protocol") or "openai-chat").strip().lower()
        if protocol not in SUPPORTED_PROTOCOLS:
            continue
        model = _model_for(row)
        if not model:
            continue
        try:
            state = provider_store.key_state(row, root=root)
        except Exception:
            continue
        if state.get("required") and state.get("state") != "present":
            continue
        if health is not None and not health.allows(provider_id):
            continue
        candidate = dict(agent)
        candidate["id"] = str(agent.get("id"))
        candidate["api_base"] = str(row.get("base_url") or agent.get("api_base") or "")
        candidate["api_backend"] = model
        candidate["api_protocol"] = protocol
        candidate["api_key_env"] = str(row.get("api_key_env") or "")
        candidate["_route_id"] = provider_id
        try:
            stored = provider_store.credential_value(provider_id, root=root)
        except Exception:
            stored = ""
        candidate["_credential_id"] = provider_id if stored else None
        out.append((provider_id, candidate))
    return out


@dataclass
class Attempt:
    """One request: which provider, what happened, how long it took."""

    provider_id: str
    attempt: int
    ok: bool
    failure: Optional[Failure] = None
    duration_ms: int = 0
    retry_after_s: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {"provider": self.provider_id, "attempt": self.attempt,
                "ok": self.ok,
                "kind": self.failure.kind if self.failure else "",
                "status": self.failure.status if self.failure else 0,
                "detail": self.failure.detail if self.failure else "",
                "duration_ms": self.duration_ms,
                "retry_after_s": self.retry_after_s}


def summarise(attempts: Sequence[Attempt]) -> Dict[str, Any]:
    """The route facts a receipt can carry."""
    return {"attempts": len(attempts),
            "providers": [a.as_dict() for a in attempts],
            "answered_by": next((a.provider_id for a in attempts if a.ok), ""),
            "substituted": bool(attempts) and attempts[0].provider_id
            != next((a.provider_id for a in attempts if a.ok), attempts[0].provider_id)}
