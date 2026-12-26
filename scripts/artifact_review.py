#!/usr/bin/env python3
"""Advisory review of one rendered image with the shared decision layer.

The review is informational: it never accepts, rejects, deletes or rewrites the
artifact. A missing engine is a typed `unavailable`, not a fabricated answer.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}


def review(path, *, backend=None, subject="the artifact", min_confidence=0.5):
    from adverge.decision_core.artifact_qa import review_artifact
    from adverge.decision_core.backends import OllamaTypedBackend
    from adverge.decision_core.policy import DecisionCache

    image = Path(path)
    if image.suffix.lower() not in IMAGE_SUFFIXES:
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True, "reason": "unsupported_kind",
                "suffix": image.suffix.lower()}
    if not image.is_file():
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True, "reason": "missing_image"}
    engine = backend or OllamaTypedBackend()
    status = engine.available()
    if not status.get("ok"):
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True, "reason": str(status.get("reason") or "unavailable")}
    result = review_artifact(engine, image, subject=subject,
                             min_confidence=float(min_confidence),
                             cache=DecisionCache(ttl_seconds=300.0))
    return {"ok": bool(result.get("ok")), "advisory": True,
            "authorized_action": False, "model": str(getattr(engine, "model_id", "")),
            "review": result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--subject", default="the artifact")
    parser.add_argument("--min-confidence", type=float, default=0.5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = review(args.image, subject=args.subject,
                    min_confidence=args.min_confidence)
    if args.json:
        print(json.dumps(result, sort_keys=True))
    else:
        if result.get("unavailable"):
            print("advisory review unavailable: " + str(result.get("reason")))
        else:
            print("advisory review (nothing is changed):")
            for row in (result.get("review") or {}).get("results") or []:
                print("  %s -> %s (%s)" % (row.get("question"), row.get("answer"),
                                           row.get("confidence")))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
