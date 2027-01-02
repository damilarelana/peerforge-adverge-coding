"""Server-Sent Events framing (Part 13, GRAPH-6).

The wire format is data, so it is built and parsed here rather than duplicated
inside the route. A frame always ends with a blank line; a heartbeat carries no
``id`` so it cannot advance a client's resume point.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional


def encode(payload: Dict[str, Any], *, seq: Optional[int] = None,
           event: Optional[str] = None) -> str:
    lines: List[str] = []
    if seq is not None:
        lines.append("id: %s" % int(seq))
    if event:
        lines.append("event: %s" % event)
    lines.append("data: %s" % json.dumps(payload, sort_keys=True))
    return "\n".join(lines) + "\n\n"


def heartbeat() -> str:
    return 'data: {"type": "heartbeat"}\n\n'


def encode_batch(events: Iterable[Dict[str, Any]], *, start: int = 0) -> str:
    frames = []
    for offset, event in enumerate(events):
        frames.append(encode(event, seq=start + offset))
    return "".join(frames)


def parse(frames: str) -> List[Dict[str, Any]]:
    """Parse an SSE payload into events; unknown fields are ignored."""
    events: List[Dict[str, Any]] = []
    for block in frames.split("\n\n"):
        if not block.strip():
            continue
        fields: Dict[str, str] = {}
        for line in block.splitlines():
            if ":" in line:
                key, _, value = line.partition(":")
                fields[key.strip()] = value.lstrip()
        if "data" not in fields:
            continue
        try:
            payload = json.loads(fields["data"])
        except ValueError:
            continue
        if "id" in fields:
            try:
                payload.setdefault("seq", int(fields["id"]))
            except ValueError:
                pass
        if "event" in fields:
            payload.setdefault("event", fields["event"])
        events.append(payload)
    return events