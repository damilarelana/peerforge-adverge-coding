"""Reference digest assembly (Part 347).

A digest is a citable summary of one source: the source id and URL, the content
hash, the first chunks, and the extracted pattern candidates. The trace records
exactly what went in, so a digest can be audited against its blob.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping

from adverge import timeutil
from adverge.security.canonical import sha256_hex


def assemble(source: Mapping[str, Any], extraction: Mapping[str, Any], *,
             max_chunks: int = 5, max_patterns: int = 20) -> Dict[str, Any]:
    if max_chunks < 1:
        raise ValueError("max_chunks must be >= 1")
    chunks = list(extraction.get("chunks", []))[:max_chunks]
    patterns = list(extraction.get("patterns", []))[:max_patterns]
    lines = ["## Source %s" % source.get("id", "?"),
             "",
             "- url: %s" % source.get("url", ""),
             "- title: %s" % (source.get("title") or "(untitled)"),
             "- kind: %s" % extraction.get("kind", "text"),
             "- sha256: %s" % source.get("sha256", ""),
             ""]
    for chunk in chunks:
        lines += ["### Chunk %s" % chunk.get("index", 0), "",
                  str(chunk.get("text", "")).strip()[:1200], ""]
    if patterns:
        lines += ["### Patterns", ""]
        for pattern in patterns:
            lines.append("- %s: %s" % (pattern.get("kind"), pattern.get("name")))
        lines.append("")
    text = "\n".join(lines).rstrip() + "\n"
    trace = {
        "source_id": source.get("id", ""),
        "url": source.get("url", ""),
        "content_sha256": source.get("sha256", ""),
        "digest_sha256": sha256_hex(text),
        "chunks_used": len(chunks),
        "chunks_total": len(extraction.get("chunks", [])),
        "patterns_used": len(patterns),
        "ts": timeutil.iso(),
    }
    return {"text": text, "trace": trace}


def write(digest: Mapping[str, Any], directory: Path | str) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    source_id = str(digest.get("trace", {}).get("source_id", "unknown"))
    path = directory / ("%s.md" % source_id)
    path.write_text(str(digest.get("text", "")), encoding="utf-8")
    return path


def verify(digest: Mapping[str, Any], extraction: Mapping[str, Any]) -> Dict[str, Any]:
    """Recompute the digest hash from its parts; report the first mismatch."""
    source = {"id": digest.get("trace", {}).get("source_id", ""),
              "url": digest.get("trace", {}).get("url", ""),
              "sha256": digest.get("trace", {}).get("content_sha256", "")}
    rebuilt = assemble(source, extraction,
                       max_chunks=int(digest.get("trace", {}).get("chunks_used", 5)),
                       max_patterns=int(digest.get("trace", {}).get("patterns_used", 20)))
    expected = digest.get("trace", {}).get("digest_sha256")
    return {"ok": rebuilt["trace"]["digest_sha256"] == expected,
            "expected": expected,
            "actual": rebuilt["trace"]["digest_sha256"]}