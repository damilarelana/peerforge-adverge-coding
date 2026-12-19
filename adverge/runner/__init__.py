#!/usr/bin/env python3
"""The sequential-chain runner package (PART 379).

``chain`` is the runner, ``baseline`` the BaselineStore adapter seam, ``handoff``
the pinned prompt contract and its renderer, ``chain_lock`` the cross-process
4-slot lock, and ``apply`` the explicit fast-forward that moves a chain's winner
into the operator's branch. Nothing here is imported by the AC modes; the
package exists so `swarm_sequential` is one implementation with one entry point.
"""
