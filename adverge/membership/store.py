"""Membership state (Part 348): members, two-axis health, withdrawals.

A member is an agent that took part in a run. Health has two independent axes:
``liveness`` (did it answer) and ``quality`` (did its answer verify). They are
never collapsed into one score: a live member producing failing drafts is not
"unhealthy" in the same way as a dead one.

Withdrawals and task decisions are operator state and are written outside the
checkout (``$ADVERGE_STATE_DIR`` when set, otherwise the shared state root) as
atomic, private (0600) files.  A membership file beside the module is never a
write target.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

from adverge import timeutil

MEMBERSHIP_DIR = Path(__file__).resolve().parent
#: Retained as an override seam for older tests/callers. ``None`` means
#: resolve the operator state path at call time.
WITHDRAWALS: Optional[Path] = None
STATE_FILE = "withdrawals.json"
DECISION_FILE = "membership_decision.json"
MAX_REASON = 500
MAX_ACTOR = 80
ACTIONS = ("continue", "pause")


class MembershipStateError(ValueError):
    """The operator membership state could not be read or written honestly."""


def _default_state_root() -> Path:
    override = os.environ.get("ADVERGE_STATE_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    try:
        from adverge.security import secrets_store
        return secrets_store.state_dir()
    except Exception:  # noqa: BLE001 - a fallback path outside the checkout
        return Path.home() / ".local" / "state" / "peerforge-adverge-coding"


def withdrawals_path(state_dir: Optional[Path | str] = None) -> Path:
    """Where withdrawals live; env/state root, never the source tree."""
    if state_dir is not None:
        return Path(state_dir).expanduser() / STATE_FILE
    if WITHDRAWALS is not None:
        return Path(WITHDRAWALS)
    return _default_state_root() / STATE_FILE


def _atomic_private_write(path: Path, payload: Any) -> None:
    """Write one JSON document atomically as 0600, creating a 0700 parent."""
    path = Path(path)
    try:
        existed = path.parent.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not existed:
            try:
                path.parent.chmod(0o700)
            except OSError:
                pass
    except OSError as exc:
        raise MembershipStateError("membership state directory is not writable: %s" % exc) from exc
    handle = None
    tmp_name = ""
    try:
        handle = tempfile.NamedTemporaryFile(
            "w", dir=str(path.parent), prefix=path.name + ".", delete=False,
            encoding="utf-8")
        tmp_name = handle.name
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
        handle.close()
        handle = None
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    except OSError as exc:
        raise MembershipStateError("membership state is not writable: %s" % exc) from exc
    finally:
        if handle is not None:
            try:
                handle.close()
            except OSError:
                pass
        if tmp_name:
            try:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
            except OSError:
                pass


def read_withdrawals(state_dir: Optional[Path | str] = None) -> List[Dict[str, Any]]:
    """Read the withdrawals list; a corrupt file is an error, not an empty list."""
    path = withdrawals_path(state_dir)
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise MembershipStateError("withdrawals store is unreadable: %s" % exc) from exc
    except ValueError as exc:
        raise MembershipStateError("withdrawals store is corrupt: %s" % exc) from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("withdrawals"), list):
        raise MembershipStateError("withdrawals store is corrupt: expected an object with a withdrawals list")
    rows = payload["withdrawals"]
    if any(not isinstance(row, dict) for row in rows):
        raise MembershipStateError("withdrawals store is corrupt: every withdrawal must be an object")
    return [dict(row) for row in rows]


def member(agent_id: str, *, harness: str = "", provider: str = "",
           model: str = "", verified: Optional[bool] = None,
           responded: bool = True) -> Dict[str, Any]:
    """One member record with both health axes kept separate."""
    quality = "unknown" if verified is None else ("pass" if verified else "fail")
    return {
        "agent_id": agent_id,
        "harness": harness,
        "provider_id": provider,
        "model_id": model,
        "liveness": "alive" if responded else "lost",
        "quality": quality,
        "adversarial": bool(responded and verified is not False),
    }


def pool_summary(members: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(members)
    live = sum(1 for row in rows if row.get("liveness") == "alive")
    passing = sum(1 for row in rows if row.get("quality") == "pass")
    adversarial = sum(1 for row in rows if row.get("adversarial"))
    return {
        "members": len(rows),
        "alive": live,
        "passing": passing,
        "adversarial": adversarial,
        "non_adversarial": bool(rows) and adversarial < 2,
        "single_survivor": bool(rows) and live <= 1,
    }


class MembershipStore:
    """Per-run membership persisted as ``tasks/<id>/membership.json``."""

    def __init__(self, tasks_dir: Path | str = "tasks",
                 state_dir: Optional[Path | str] = None):
        self.tasks_dir = Path(tasks_dir)
        self.state_dir = Path(state_dir) if state_dir is not None else None

    def path(self, task_id: str) -> Path:
        return self.tasks_dir / task_id / "membership.json"

    def decision_path(self, task_id: str) -> Path:
        return self.tasks_dir / task_id / DECISION_FILE

    def write(self, task_id: str, members: List[Mapping[str, Any]]) -> Path:
        path = self.path(task_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"task_id": task_id, "updated_at": timeutil.iso(),
                   "members": [dict(row) for row in members],
                   "summary": pool_summary(members)}
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return path

    def read(self, task_id: str) -> Dict[str, Any]:
        path = self.path(task_id)
        if not path.exists():
            return {"task_id": task_id, "members": [], "summary": pool_summary([]),
                    "observed": False}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise MembershipStateError("membership record is unreadable: %s" % exc) from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("members"), list):
            raise MembershipStateError("membership record is corrupt")
        payload["observed"] = True
        return payload

    # ---------------------------------------------------------- withdrawals
    def read_withdrawals(self) -> List[Dict[str, Any]]:
        return read_withdrawals(self.state_dir)

    def withdrawn(self, agent_id: str, scope: str = "global") -> bool:
        try:
            rows = self.read_withdrawals()
        except MembershipStateError:
            return False
        return any(row.get("agent_id") == agent_id and row.get("scope") == scope
                   for row in rows)

    def withdraw(self, task_id: str, agent_id: str, reason: str,
                 scope: str = "global") -> Dict[str, Any]:
        reason_text = str(reason or "").strip()
        if not reason_text:
            raise ValueError("a withdrawal reason is required")
        if len(reason_text) > MAX_REASON:
            reason_text = reason_text[:MAX_REASON]
        agent_text = str(agent_id or "").strip()
        if not agent_text:
            raise ValueError("an agent id is required")
        task_text = str(task_id or "").strip()
        if not task_text:
            raise ValueError("a task id is required")
        rows = self.read_withdrawals()
        for row in rows:
            if (row.get("task_id") == task_text
                    and row.get("agent_id") == agent_text
                    and row.get("scope") == scope):
                return dict(row, duplicate=True)
        record = {"task_id": task_text, "agent_id": agent_text,
                  "reason": reason_text, "scope": scope,
                  "ts": timeutil.iso()}
        rows.append(record)
        _atomic_private_write(withdrawals_path(self.state_dir),
                              {"withdrawals": rows})
        return record

    # ------------------------------------------------------------ decisions
    def read_decision(self, task_id: str) -> Optional[Dict[str, Any]]:
        path = self.decision_path(task_id)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise MembershipStateError("membership decision is unreadable: %s" % exc) from exc
        if not isinstance(payload, dict):
            raise MembershipStateError("membership decision is corrupt")
        return payload

    def write_decision(self, task_id: str, action: str, *,
                       actor: str = "operator", reason: str = "") -> Dict[str, Any]:
        action_text = str(action or "").strip().lower()
        if action_text not in ACTIONS:
            raise ValueError("action must be continue or pause")
        prior = self.read_decision(task_id)
        version = int((prior or {}).get("version", 0) or 0) + 1
        decision = {
            "task_id": str(task_id),
            "action": action_text,
            "actor": str(actor or "operator").strip()[:MAX_ACTOR] or "operator",
            "reason": str(reason or "").strip()[:MAX_REASON],
            "ts": timeutil.iso(),
            "version": version,
        }
        _atomic_private_write(self.decision_path(task_id), decision)
        return decision
