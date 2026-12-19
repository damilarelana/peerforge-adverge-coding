#!/usr/bin/env python3
"""scripts/continuity/checkpoint.py — v1.1

Disposable working checkpoints, distinct from immutable release snapshots.

  checkpoint.py "message"          create a working checkpoint
  checkpoint.py --restore <slug>   restore, after first writing a safety copy
  checkpoint.py --list             list working checkpoints
  checkpoint.py --gc               drop checkpoints older than --ttl-days (7)

Layout (all of it outside the hashed FOUNDATIONS tree):

    FOUNDATIONS/work-in-progress/<timestamp>-<slug>/
        FOUNDATIONS/            copy of FOUNDATIONS, minus work-in-progress
        hash.txt                copy of FOUNDATIONS/hash.txt at checkpoint time
        meta.json               {slug, message, created_at, hash}
    FOUNDATIONS/work-in-progress/.pre-restore-<timestamp>/
        ... same shape, written before a --restore
    FOUNDATIONS/restore_log.jsonl
        {"restored": <slug>, "pre_restore_dir": "work-in-progress/<safety>",
         "restored_at": <iso8601>}

Why the checkpoint payload lives under FOUNDATIONS/work-in-progress and not
directly in FOUNDATIONS: `_recompute_hash.foundations_hash()` excludes
`work-in-progress`, so creating or restoring a checkpoint cannot invalidate
`FOUNDATIONS/hash.txt` (validator check 5). A backup stored directly inside
FOUNDATIONS would have changed the digest of the tree it was backing up.
"""
import argparse
import hashlib
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FOUND = REPO / "FOUNDATIONS"
WIP = FOUND / "work-in-progress"
GC_LOG = WIP / ".gc_log.jsonl"
RESTORE_LOG = FOUND / "restore_log.jsonl"
DEFAULT_TTL_DAYS = 7
META = "meta.json"
PAYLOAD = "FOUNDATIONS"


def _slugify(message: str) -> str:
    slug = "".join(c if (c.isalnum() or c in "-_") else "-" for c in message.lower())
    slug = "-".join(part for part in slug.split("-") if part)
    return slug[:60] or "checkpoint"


def _now_slug(message: str) -> str:
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{_slugify(message)}"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _copy_payload(dest: Path) -> str:
    """Copy FOUNDATIONS into dest/FOUNDATIONS, excluding volatile entries."""
    dest.mkdir(parents=True, exist_ok=False)
    target = dest / PAYLOAD
    shutil.copytree(
        FOUND,
        target,
        ignore=shutil.ignore_patterns("work-in-progress", "hash.txt", "*.pyc",
                                      "__pycache__"),
        symlinks=True,
    )
    hash_file = FOUND / "hash.txt"
    recorded = hash_file.read_text(encoding="utf-8").strip() if hash_file.exists() else ""
    (dest / "hash.txt").write_text(recorded + "\n", encoding="utf-8")
    return recorded


def _meta(dest: Path, message: str, recorded_hash: str) -> None:
    (dest / META).write_text(json.dumps({
        "slug": dest.name,
        "message": message,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "foundations_hash": recorded_hash,
    }, indent=2) + "\n", encoding="utf-8")


def create(message: str) -> int:
    WIP.mkdir(parents=True, exist_ok=True)
    dest = WIP / _now_slug(message)
    if dest.exists():
        dest = WIP / f"{dest.name}-{int(time.time() % 1000):03d}"
    recorded = _copy_payload(dest)
    _meta(dest, message, recorded)
    print(f"working checkpoint: {dest.relative_to(REPO)}")
    print(f"  FOUNDATIONS hash: {recorded[:12] or '(none)'}")
    return 0


def _resolve(slug: str) -> Path:
    candidate = WIP / slug
    if candidate.is_dir() and (candidate / PAYLOAD).is_dir():
        return candidate
    matches = sorted(p for p in WIP.glob(f"*{slug}*")
                     if p.is_dir() and (p / PAYLOAD).is_dir()) if WIP.exists() else []
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise FileNotFoundError(f"no working checkpoint matching {slug!r}")
    raise ValueError(f"{slug!r} is ambiguous: {[m.name for m in matches]}")


def restore(slug: str) -> int:
    source = _resolve(slug)
    WIP.mkdir(parents=True, exist_ok=True)

    safety = WIP / f".pre-restore-{time.strftime('%Y%m%d-%H%M%S')}"
    recorded = _copy_payload(safety)
    _meta(safety, f"pre-restore safety before {source.name}", recorded)

    # Restore payload contents without deleting the live work-in-progress area
    # or the append-only restore log.
    preserved = {name: (FOUND / name).read_bytes()
                 for name in ("restore_log.jsonl",)
                 if (FOUND / name).exists()}
    for child in list(FOUND.iterdir()):
        if child.name == "work-in-progress":
            continue
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    for child in (source / PAYLOAD).iterdir():
        target = FOUND / child.name
        if child.is_dir() and not child.is_symlink():
            shutil.copytree(child, target, symlinks=True)
        else:
            shutil.copy2(child, target, follow_symlinks=False)
    for name, data in preserved.items():
        (FOUND / name).write_bytes(data)

    # Restore the hash that belongs to the restored bytes.
    recorded_hash = ""
    if (source / "hash.txt").exists():
        recorded_hash = (source / "hash.txt").read_text(encoding="utf-8").strip()
    elif (source / META).exists():
        recorded_hash = json.loads(
            (source / META).read_text(encoding="utf-8")).get("foundations_hash", "")
    if recorded_hash:
        (FOUND / "hash.txt").write_text(recorded_hash + "\n", encoding="utf-8")

    entry = {
        "restored": source.name,
        "pre_restore_dir": str(safety.relative_to(FOUND)),
        "restored_at": datetime.now(timezone.utc).isoformat(),
    }
    with RESTORE_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")
    print(f"restored {source.name}")
    print(f"  safety copy: {safety.relative_to(REPO)}")
    print(f"  undo: checkpoint.py --restore {safety.name}")
    return 0


def list_checkpoints() -> int:
    if not WIP.exists():
        print("no working checkpoints")
        return 0
    rows = sorted(p for p in WIP.iterdir()
                  if p.is_dir() and (p / PAYLOAD).is_dir())
    if not rows:
        print("no working checkpoints")
        return 0
    for p in rows:
        meta = {}
        if (p / META).exists():
            try:
                meta = json.loads((p / META).read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                meta = {}
        age_days = (time.time() - p.stat().st_mtime) / 86400
        print(f"{p.name}\t{age_days:5.1f}d\t{meta.get('message', '')}")
    return 0


def gc(ttl_days: int) -> int:
    if not WIP.exists():
        return 0
    cutoff = time.time() - ttl_days * 86400
    removed = []
    for p in sorted(WIP.iterdir()):
        if not p.is_dir() or not (p / PAYLOAD).is_dir():
            continue
        if p.stat().st_mtime < cutoff:
            shutil.rmtree(p)
            removed.append(p.name)
    WIP.mkdir(parents=True, exist_ok=True)
    with GC_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "ran_at": datetime.now(timezone.utc).isoformat(),
            "ttl_days": ttl_days,
            "removed": removed,
        }) + "\n")
    print(f"gc removed {len(removed)} checkpoint(s) older than {ttl_days}d")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Working checkpoints")
    ap.add_argument("message", nargs="?", help="checkpoint message")
    ap.add_argument("--restore", metavar="SLUG", help="restore a checkpoint")
    ap.add_argument("--list", action="store_true", help="list checkpoints")
    ap.add_argument("--gc", action="store_true", help="prune old checkpoints")
    ap.add_argument("--ttl-days", type=int, default=DEFAULT_TTL_DAYS)
    args = ap.parse_args(argv)

    if not FOUND.exists():
        print("ERROR: FOUNDATIONS/ is missing; run bootstrap.sh", file=sys.stderr)
        return 1
    if args.list:
        return list_checkpoints()
    if args.gc:
        return gc(args.ttl_days)
    if args.restore:
        try:
            return restore(args.restore)
        except (FileNotFoundError, ValueError) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1
    if not args.message:
        ap.error("a message is required unless --list/--gc/--restore is used")
    return create(args.message)


if __name__ == "__main__":
    sys.exit(main())
