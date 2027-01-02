"""Mode registry. The ten modes of Part 2/Part 379 plus the AMS phased mode."""
from __future__ import annotations

#: The historical ten (Parts 2/379) and the opt-in AMS phased structure. The
#: dispatchable set is ``registry.PORTED_MODES``; this tuple is the legacy
#: enumeration the mode modules themselves never read.
MODE_NAMES = ("swarm_solo", "swarm_relay", "swarm_sequential",
              "swarm_convergence", "swarm_sidekick", "swarm_verifier",
              "swarm_reviewer", "swarm_batch", "swarm_rsi", "swarm_system",
              "swarm_phased", "swarm_tasktree")

__all__ = list(MODE_NAMES)