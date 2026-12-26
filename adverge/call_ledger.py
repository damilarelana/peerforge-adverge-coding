"""Per-call model ledger (contract ``adverge-call-ledger/1``).

Every model-call site writes one row from the ``AgentResult`` it already has:
the provider that answered, the tokens the harness reported, the measured
duration and the failure state. A CLI harness that makes several internal turns
is one row with ``calls`` naming the boundary, because its inner calls are not
observable from here.

``cost`` stays ``null`` unless the caller prices the call: the ``CostTracker``
aggregates per task, and copying its total onto one call would be a fabricated
per-call price.

Contract: ``mode-audit/CALL-LEDGER-CONTRACT.md``.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional

SCHEMA = "adverge-call-ledger/1"
FILENAME = "calls.jsonl"
DIRNAME = "calls"
MODE_SOURCES = ("override", "global", "default", "utility_off",
                "invalid_override", "none")


def _int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _number(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def ledger_root(root: Optional[Path | str] = None) -> Path:
    if root is not None:
        return Path(root)
    from adverge.state_paths import ledger_dir

    return ledger_dir("ledger")


def path_for(task_id: str, root: Optional[Path | str] = None) -> Path:
    return ledger_root(root) / DIRNAME / ("%s.jsonl" % task_id)


def task_path(task_dir: Path | str) -> Path:
    """The ledger beside a task's other artifacts (state, never source)."""
    return Path(task_dir) / FILENAME


def row(*, stage: str, mode: str, mode_source: str, provider_id: str = "",
        model: str = "", role: str = "", tokens: Optional[Mapping[str, Any]] = None,
        usage: Optional[Mapping[str, Any]] = None, latency_ms: Any = None,
        cost: Any = None, status: str = "ok", calls: int = 1,
        task_id: str = "") -> Dict[str, Any]:
    use = dict(usage or {})
    tin = _int(use.get("input_tokens", use.get("prompt_tokens")))
    tout = _int(use.get("output_tokens", use.get("completion_tokens")))
    combined = tokens if isinstance(tokens, Mapping) else {}
    if tin is None:
        tin = _int(combined.get("input"))
    if tout is None:
        tout = _int(combined.get("output"))
    if tin is None and tout is None:
        payload_tokens: Optional[Dict[str, int]] = None
        usage_source = "unreported"
    else:
        tin = tin or 0
        tout = tout or 0
        payload_tokens = {"input": tin, "output": tout, "total": tin + tout}
        usage_source = "provider"
    cost_value = _number(cost)
    provider = str(provider_id or "")
    model_id = str(model or "")
    source = str(mode_source or "default")
    if source not in MODE_SOURCES:
        source = "default"
    return {
        "schema": SCHEMA,
        "ts": datetime.now(timezone.utc).isoformat(),
        "task_id": str(task_id or ""),
        "stage": str(stage),
        "mode": str(mode),
        "mode_source": source,
        "role": str(role or ""),
        "route": ("%s/%s" % (provider, model_id)).strip("/") if (provider or model_id) else "",
        "provider_id": provider,
        "model": model_id,
        "calls": max(1, int(calls or 1)),
        "tokens": payload_tokens,
        "usage": use or ({"input_tokens": payload_tokens["input"],
                          "output_tokens": payload_tokens["output"]}
                         if payload_tokens else {}),
        "usage_source": usage_source,
        "latency_ms": _int(latency_ms),
        "cost": cost_value,
        "cost_state": "accounted" if cost_value is not None else "unaccounted",
        "status": str(status or "ok"),
    }


def write(task_id: str, rows: Iterable[Mapping[str, Any]], *,
          root: Optional[Path | str] = None,
          task_dir: Optional[Path | str] = None) -> Optional[Path]:
    prepared = [dict(item) for item in rows]
    if not prepared or not task_id:
        return None
    path = task_path(task_dir) if task_dir is not None else path_for(task_id, root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            for payload in prepared:
                payload.setdefault("schema", SCHEMA)
                if not payload.get("task_id"):
                    payload["task_id"] = str(task_id)
                handle.write(json.dumps(payload, sort_keys=True) + "\n")
    except OSError:
        return None
    return path


def record_result(task_id: str, stage: str, mode: str, mode_source: str,
                  result: Any, *, role: str = "", model: str = "",
                  cost: Any = None, root: Optional[Path | str] = None,
                  task_dir: Optional[Path | str] = None,
                  calls: int = 1) -> Optional[Dict[str, Any]]:
    """One row from an ``AgentResult``. Never raises into the caller."""
    if not task_id:
        return None
    meta = getattr(result, "meta", None) or {}
    provider = str(getattr(result, "provider_id", "") or "")
    if not model and isinstance(meta, Mapping):
        model = str(meta.get("model") or "")
    usage = {}
    tin = _int(getattr(result, "input_tokens", None))
    tout = _int(getattr(result, "output_tokens", None))
    if tin is not None or tout is not None:
        usage = {"input_tokens": tin or 0, "output_tokens": tout or 0}
    status = "ok" if bool(getattr(result, "ok", False)) else "error"
    payload = row(stage=stage, mode=mode, mode_source=mode_source,
                  provider_id=provider, model=model, role=role, usage=usage,
                  latency_ms=getattr(result, "duration_ms", None), cost=cost,
                  status=status, calls=calls, task_id=task_id)
    write(task_id, [payload], root=root, task_dir=task_dir)
    return payload


def read(task_id: str, *, root: Optional[Path | str] = None) -> List[Dict[str, Any]]:
    path = path_for(task_id, root)
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out
