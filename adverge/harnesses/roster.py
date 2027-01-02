"""Active harness roster (Part 363).

The operator keeps one clean set of harnesses. Five identifiers that used to be
on the roster are retired: their adapters remain importable for old artefacts,
but the engine refuses to schedule them and the interface never presents them.

The roster is data, not a second configuration: ``agents.yaml`` must declare
exactly these ids, and the service reads this set to decide what is routable.
"""
from __future__ import annotations

ACTIVE_HARNESSES = (
    "opencode",
    "pi",
    "omp",
    "hermes",
    "dsh",
    "prime-agent",
    "ante",
)

# Retired on operator request. The names are recorded once here so a stale
# configuration fails with a sentence instead of silently running a harness the
# operator no longer maintains.
#
# §367.20: the fifth entry used to be a vendor harness named as a string. It is
# gone from this tuple because `adverge/integrity/harness_trust.py` owns that
# family and refuses it on the id, the command, the model and the endpoint; a
# second copy here would be the drift the policy module exists to remove. The
# four below are retirements of *this* product's roster, not a vendor policy.
RETIRED_HARNESSES = (
    "muse",
    "kimi",
    "devin",
    "cline",
)

RETIRED = frozenset(RETIRED_HARNESSES)
ACTIVE = frozenset(ACTIVE_HARNESSES)


def is_active(harness_id: str) -> bool:
    return str(harness_id or "").strip().lower() in ACTIVE


def is_retired(harness_id: str) -> bool:
    return str(harness_id or "").strip().lower() in RETIRED


def active_rows():
    """The roster in display order, with the label the interface uses."""
    labels = {
        "opencode": "OpenCode",
        "pi": "Pi",
        "omp": "OMP",
        "hermes": "Hermes",
        "dsh": "DSH",
        "prime-agent": "Prime Agent",
        "ante": "Ante",
    }
    return [{"id": name, "label": labels[name]} for name in ACTIVE_HARNESSES]
