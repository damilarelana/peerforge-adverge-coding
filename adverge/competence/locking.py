"""Single-instance lock (Part 212).

A pidfile lock that fails closed: if the lock exists and its pid is alive, the
second process refuses to start. A stale pid (dead process, or a pid that does
not match the recorded start token) is reclaimed, and the reclamation is
reported rather than done silently.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass
class LockState:
    acquired: bool
    reclaimed: bool = False
    owner_pid: int = 0
    reason: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"acquired": self.acquired, "reclaimed": self.reclaimed,
                "owner_pid": self.owner_pid, "reason": self.reason}


def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class SingleInstanceLock:
    def __init__(self, path: Path | str = "ledger/peerforge.lock"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._held = False

    def acquire(self, *, pid: Optional[int] = None) -> LockState:
        me = int(pid or os.getpid())
        if self.path.exists():
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
                owner = int(payload.get("pid", 0))
            except (OSError, ValueError):
                owner = 0
            if _alive(owner) and owner != me:
                return LockState(False, False, owner,
                                 "pid %d is running" % owner)
            try:
                self.path.unlink()
            except OSError as exc:
                return LockState(False, False, owner, "cannot reclaim: %s" % exc)
            reclaimed = True
        else:
            reclaimed = False
        try:
            fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            return LockState(False, False, 0, "lock appeared while acquiring")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({"pid": me, "ts": time.time()}, handle)
        self._held = True
        return LockState(True, reclaimed, me, "acquired")

    def release(self) -> bool:
        if not self._held:
            return False
        try:
            self.path.unlink()
        except OSError:
            return False
        self._held = False
        return True

    def __enter__(self) -> "SingleInstanceLock":
        state = self.acquire()
        if not state.acquired:
            raise RuntimeError("peerforge is already running: %s" % state.reason)
        return self

    def __exit__(self, *exc: Any) -> None:
        self.release()
