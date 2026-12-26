"""Kill switch (Parts 165, 283).

A file-backed switch an operator can flip without a restart. It fails closed: an
unreadable or malformed state file is treated as ENGAGED, because stopping a run
by mistake is cheaper than continuing one that should have stopped.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict

from adverge import timeutil

DEFAULT_PATH = Path("ledger/kill_switch.json")


class KillSwitch:
    def __init__(self, path: Path | str = DEFAULT_PATH):
        self.path = Path(path)

    def state(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {"engaged": False, "reason": "", "ts": None,
                    "observed": False}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return {"engaged": True, "reason": "unreadable state: %s" % exc,
                    "ts": None, "observed": False}
        if not isinstance(payload, dict) or not isinstance(payload.get("engaged"), bool):
            return {"engaged": True, "reason": "malformed state",
                    "ts": None, "observed": False}
        return {"engaged": payload["engaged"],
                "reason": str(payload.get("reason", "")),
                "ts": payload.get("ts"), "observed": True}

    def engaged(self) -> bool:
        return bool(self.state()["engaged"])

    def engage(self, reason: str) -> Dict[str, Any]:
        if not str(reason).strip():
            raise ValueError("a kill-switch reason is required")
        return self._write(True, reason)

    def release(self, reason: str) -> Dict[str, Any]:
        if not str(reason).strip():
            raise ValueError("a release reason is required")
        return self._write(False, reason)

    def _write(self, engaged: bool, reason: str) -> Dict[str, Any]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"engaged": engaged, "reason": reason, "ts": timeutil.iso()}
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), prefix=".kill-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2)
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return payload