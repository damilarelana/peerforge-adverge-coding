"""Async operation fan-out (Part 137).

Waits for all coroutine results and reports failures individually. A failed
operation does not cancel the rest.
"""
from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Dict, List, Sequence


def run(operations: Sequence[Awaitable[Any]]) -> Dict[str, Any]:
    async def gather() -> List[Dict[str, Any]]:
        results = []
        for operation in operations:
            try:
                results.append({"ok": True, "value": await operation, "error": ""})
            except Exception as exc:
                results.append({"ok": False, "value": None,
                                "error": "%s: %s" % (type(exc).__name__, exc)})
        return results

    rows = asyncio.run(gather())
    return {"results": rows, "failed": sum(1 for row in rows if not row["ok"]),
            "ok": all(row["ok"] for row in rows)}
