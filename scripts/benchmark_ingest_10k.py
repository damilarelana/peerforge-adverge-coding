#!/usr/bin/env python3
"""A9: 10,000 identical uploads through coding's real /api/v3/upload path.

Calls the route function directly with a temporary TASKS_DIR; no HTTP server and
no operator task tree is touched.
"""
from __future__ import annotations

import asyncio
import io
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
N = 10_000
PAYLOAD = b"same bytes for the A9 benchmark"


async def _run() -> dict:
    from starlette.datastructures import UploadFile
    import gui.backend.main as main

    with tempfile.TemporaryDirectory(prefix="a9-coding-") as tmp:
        root = Path(tmp)
        main.TASKS_DIR = root
        latencies = []
        started = time.perf_counter()
        last = None
        for _ in range(N):
            upload = UploadFile(filename="same.txt", file=io.BytesIO(PAYLOAD))
            begin = time.perf_counter()
            last = await main.upload_files([upload], task_id="a9")
            latencies.append(time.perf_counter() - begin)
        elapsed = time.perf_counter() - started
        rows = main._load_objects("a9")
        return {
            "repo": "coding",
            "n": N,
            "objects": len(rows),
            "files": sum(1 for path in root.rglob("*") if path.is_file()),
            "p50_ms": round(statistics.median(latencies) * 1000, 3),
            "p95_ms": round(sorted(latencies)[int(N * 0.95) - 1] * 1000, 3),
            "elapsed_s": round(elapsed, 3),
            "last_count": last.get("count"),
        }


def main() -> int:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    result = asyncio.run(_run())
    print(json.dumps(result, sort_keys=True))
    # A storage/time bound, not a benchmark claim: one object, and 10,000
    # repeats must not degrade into quadratic work. The thresholds are
    # deliberately generous for a loaded workstation.
    return 0 if (result["objects"] == 1 and result["p95_ms"] < 500
                 and result["elapsed_s"] < 300) else 1


if __name__ == "__main__":
    raise SystemExit(main())
