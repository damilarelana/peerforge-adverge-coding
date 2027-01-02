#!/usr/bin/env python3
"""Mode: swarm_sequential — one task, one tree, one harness per pass (PART 379).

One task, one tree, one harness per pass, committed between passes. No harness
repeats; the chain is bounded by the active pool.

This module is a thin delegator to :func:`adverge.runner.chain.run`, exactly as
`swarm_solo` delegates to `adverge.modes._common.run_stage`. The chain holds no
phase logic of its own here, so the dispatcher, the tests and the status
surfaces all read the same implementation. It deliberately imports the chain at
call time: the module stays importable on its own, and the dispatcher's tests
can substitute the chain implementation.

The six dispatcher arguments are forwarded unchanged; `base` and `task_dir` are
the same `tasks/` root the other modes write under (T-SEQ-59), and `repo_root`
is forwarded from `session_config` when the transport resolved it.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

MODE = "swarm_sequential"


def run(task_id: str, task_description: str,
        config: Optional[Mapping[str, Any]] = None,
        session_config: Optional[Mapping[str, Any]] = None,
        graph: Any = None, cost_tracker: Any = None,
        *, base: Optional[Path] = None,
        task_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Execute one sequential chain. `cost_tracker` is the shared chain tracker."""
    session = dict(session_config or {})
    session.setdefault("mode", MODE)
    chain = importlib.import_module("adverge.runner.chain")
    repo_root = session.get("repo_root")
    task_dir_session = session.get("task_dir")
    if task_dir is None and task_dir_session:
        task_dir = Path(task_dir_session)
    return chain.run(
        task_id, task_description,
        config=config,
        session_config=session,
        graph=graph, cost_tracker=cost_tracker,
        repo_root=Path(repo_root) if repo_root else None,
        task_dir=Path(task_dir) if task_dir else None,
        base=Path(base) if base else None,
    )


#: Documented symbol the v9.10 specification samples import. The dispatcher
#: calls :func:`run`; this alias keeps the spec's named-runner examples
#: executable instead of raising ImportError.
run_swarm_sequential = run
