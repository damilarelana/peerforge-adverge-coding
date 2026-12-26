"""Source extraction: sniff, normalise, chunk, pattern candidates (Part 347).

Deterministic and stdlib-only. It does not understand a document; it normalises
it, splits it at stable boundaries, and finds candidates that a human or a later
stage can accept. Nothing here invents content that is not in the source.
"""
from __future__ import annotations

import html
import json
import re
from typing import Any, Dict, Iterable, List

HTML_TAG = re.compile(r"<[^>]+>")
SCRIPT_STYLE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
WHITESPACE = re.compile(r"[ \t]+")
HEADING = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
CODE_DEF = re.compile(r"^\s*(?:def|class|fn|func|function)\s+([A-Za-z_][A-Za-z0-9_]*)",
                      re.MULTILINE)


def sniff(raw: bytes | str) -> str:
    text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    stripped = text.lstrip()
    if not stripped:
        return "empty"
    if stripped.startswith(("{", "[")):
        try:
            json.loads(stripped)
            return "json"
        except ValueError:
            pass
    lowered = stripped.lower()
    if (lowered.startswith("<!doctype html") or "<html" in lowered[:500]
            or re.search(r"<[a-z][a-z0-9]*[^>]*>", lowered[:2000])):
        return "html"
    if re.search(r"^#{1,6}\s+\S", stripped, re.MULTILINE):
        return "markdown"
    return "text"


def normalise(text: str, kind: str = "") -> str:
    kind = kind or sniff(text)
    if kind == "html":
        text = SCRIPT_STYLE.sub(" ", text)
        text = HTML_TAG.sub(" ", text)
        text = html.unescape(text)
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = WHITESPACE.sub(" ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk(text: str, *, size: int = 800, overlap: int = 100) -> List[Dict[str, Any]]:
    if size < 1:
        raise ValueError("size must be >= 1")
    if overlap < 0 or overlap >= size:
        raise ValueError("overlap must be in [0, size)")
    cleaned = normalise(text)
    if not cleaned:
        return []
    chunks: List[Dict[str, Any]] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + size)
        if end < len(cleaned):
            boundary = cleaned.rfind("\n", start, end)
            if boundary > start + size // 2:
                end = boundary
        body = cleaned[start:end].strip()
        if body:
            chunks.append({"index": len(chunks), "text": body,
                           "chars": len(body), "start": start, "end": end})
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks


def pattern_candidates(chunks: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    for chunk in chunks:
        text = str(chunk.get("text", ""))
        for match in HEADING.finditer(text):
            candidates.append({"kind": "heading", "name": match.group(2).strip()[:120],
                               "chunk": chunk.get("index", 0),
                               "evidence": match.group(0).strip()[:200]})
        for match in CODE_DEF.finditer(text):
            candidates.append({"kind": "definition", "name": match.group(1),
                               "chunk": chunk.get("index", 0),
                               "evidence": match.group(0).strip()[:200]})
    seen = set()
    unique = []
    for row in candidates:
        key = (row["kind"], row["name"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def extract(raw: bytes | str) -> Dict[str, Any]:
    """Extract chunks and pattern candidates from a fetched document.

    Two documents cannot be read as text and say so instead of returning an
    empty string that a caller could mistake for "no content":

    * a PDF is `attachment_only` with `extractor: "none"` (E212) — this build
      has no PDF text layer, and pretending the binary decoded to text would
      put mojibake in a claim;
    * an HTML shell whose visible text is empty after script/style removal is
      `reason: "js_shell"` (E214) — the page exists, the content is rendered
      client-side, and counting the shell as a source is a false positive.
    """
    if isinstance(raw, bytes) and raw[:5] == b"%PDF-":
        return {"kind": "pdf", "text": "", "chars": 0, "chunks": [],
                "patterns": [], "attachment_only": True, "extractor": "none",
                "reason": "pdf_no_extractor"}
    source = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    kind = sniff(source)
    text = normalise(source, kind)
    chunks = chunk(text)
    out = {"kind": kind, "text": text, "chars": len(text),
           "chunks": chunks, "patterns": pattern_candidates(chunks)}
    if kind == "html" and not text:
        lowered = source.lower()
        if "<script" in lowered or "<noscript" in lowered:
            out["reason"] = "js_shell"
            out["empty"] = True
        else:
            out["reason"] = "empty_html"
            out["empty"] = True
    return out