"""Read-before-write safety (Part 322, Part 329).

Overwriting a file you have not read is how a build deletes work it did not
know about. The tool issues a read token per existing file; a write to an
existing file without a current token is refused.
"""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from adverge import timeutil


class WriteRefused(PermissionError):
    """A write would replace a file that was not read first."""


def _token(path: Path) -> str:
    return hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:16]


class WriteTool:
    def __init__(self, *, max_bytes: int = 2 * 1024 * 1024):
        self.max_bytes = int(max_bytes)
        self._tokens: Dict[str, str] = {}
        self._lock = threading.Lock()
        self.writes: list[Dict[str, Any]] = []

    def read(self, path: Path | str) -> Dict[str, Any]:
        target = Path(path)
        if not target.exists():
            raise FileNotFoundError(str(target))
        data = target.read_bytes()
        token = _token(target)
        with self._lock:
            self._tokens[token] = hashlib.sha256(data).hexdigest()
        return {"path": str(target), "token": token, "bytes": len(data),
                "sha256": self._tokens[token]}

    def write(self, path: Path | str, content: str | bytes, *,
              token: Optional[str] = None) -> Dict[str, Any]:
        target = Path(path)
        data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
        if len(data) > self.max_bytes:
            raise WriteRefused("write exceeds %d bytes" % self.max_bytes)
        if target.exists():
            expected = _token(target)
            with self._lock:
                seen = self._tokens.get(expected)
            if token is None or token != expected or seen is None:
                raise WriteRefused(
                    "refusing to overwrite %s without a current read token" % target)
            current = hashlib.sha256(target.read_bytes()).hexdigest()
            if current != seen:
                raise WriteRefused(
                    "file changed since it was read: %s" % target)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        record = {"ts": timeutil.iso(), "path": str(target), "bytes": len(data),
                  "sha256": hashlib.sha256(data).hexdigest()}
        with self._lock:
            self.writes.append(record)
            self._tokens.pop(_token(target), None)
        return record

    def create(self, path: Path | str, content: str | bytes) -> Dict[str, Any]:
        """Create a new file; refuses to overwrite."""
        target = Path(path)
        if target.exists():
            raise WriteRefused("file already exists: %s" % target)
        return self.write(target, content)

    def history(self) -> list[Dict[str, Any]]:
        with self._lock:
            return list(self.writes)