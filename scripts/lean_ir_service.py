#!/usr/bin/env python3
"""A local, project-scoped service over the Lean IR Tool.

The upstream IR Tool is not a daemon: it reads a project's `ir.toml`, `Tables/`
and compiled Lean project, writes `Readings/*.md`, and exits. Running it on every
reader open pays the Lean/GF cold start each time. This service runs it once,
caches the readings by a project fingerprint, and serves the saved text over
loopback.

It intentionally does not translate arbitrary Lean text. The tool needs the
project's own words and tables; a request without a configured project is a
typed `not_configured`, not an invented reading.

    python3 scripts/lean_ir_service.py \
        --tool /path/to/lean-ir-tool \
        --project /path/to/project \
        --gf /path/to/gf \
        --port 7711 --warm

Endpoints (loopback only):

    GET  /health           configured, ready, fingerprint, pages, last error
    POST /warm             run reader.py/glossary.py now
    GET  /pages            every readings page (name, title, text)
    GET  /page?name=...    one readings page

The service is stdlib-only. `GF_BIN` may point at a local GF 3.12 binary; the
caller's `LD_LIBRARY_PATH` is preserved so an extracted GF package works.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

MAX_PAGE_BYTES = 1_000_000
PAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


class LeanIRError(RuntimeError):
    """A named failure the HTTP layer can return without guessing."""

    def __init__(self, code: str, detail: str, status: int = 503):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status


class LeanIR:
    """One configured Lean IR project, cached by a content fingerprint."""

    def __init__(self, tool: Path, project: Path, *,
                 python: str = "python3", gf: Optional[str] = None,
                 timeout: int = 600):
        self.tool = Path(tool).expanduser().resolve()
        self.project = Path(project).expanduser().resolve()
        self.python = python
        self.gf = gf
        self.timeout = max(30, int(timeout))
        self._lock = threading.Lock()
        self._fingerprint = ""
        self._last_error = ""
        self._last_run = 0.0

    # ── configuration ────────────────────────────────────────────────────
    def configured(self) -> bool:
        return ((self.tool / "Scripts" / "reader.py").is_file() and
                (self.project / "ir.toml").is_file())

    def missing(self) -> list[str]:
        rows = []
        if not (self.tool / "Scripts" / "reader.py").is_file():
            rows.append("tool/Scripts/reader.py")
        if not (self.project / "ir.toml").is_file():
            rows.append("project/ir.toml")
        if not (self.project / "Tables").is_dir():
            rows.append("project/Tables/")
        return rows

    def _fingerprint_now(self) -> str:
        """Cheap content fingerprint of the inputs the tool reads.

        The tool caches by its own file hashes; this is only the service's
        decision to re-run. A missing file is part of the fingerprint, so a
        project that gains a table is not served a stale reading.
        """
        digest = hashlib.sha256()
        for rel in ("ir.toml",):
            path = self.project / rel
            digest.update(rel.encode())
            digest.update(b"\0")
            digest.update(path.read_bytes() if path.is_file() else b"<missing>")
        tables = self.project / "Tables"
        if tables.is_dir():
            for path in sorted(tables.glob("*.tsv")):
                digest.update(path.name.encode())
                digest.update(b"\0")
                digest.update(path.read_bytes())
        lean = self.project / "lean"
        if lean.is_dir():
            for path in sorted(lean.rglob("*.lean")):
                digest.update(str(path.relative_to(lean)).encode())
                digest.update(b"\0")
                try:
                    stat = path.stat()
                    digest.update(("%d:%d" % (stat.st_mtime_ns, stat.st_size)).encode())
                except OSError:
                    digest.update(b"<unreadable>")
        return digest.hexdigest()

    # ── run ──────────────────────────────────────────────────────────────
    def _env(self) -> Dict[str, str]:
        env = dict(os.environ)
        if self.gf:
            env["GF_BIN"] = str(Path(self.gf).expanduser())
        return env

    def _run(self, script: str, *args: str) -> subprocess.CompletedProcess:
        command = [self.python, str(self.tool / "Scripts" / script), *args]
        return subprocess.run(command, cwd=str(self.project), env=self._env(),
                              capture_output=True, text=True,
                              timeout=self.timeout, check=False)

    def warm(self, force: bool = False) -> Dict[str, Any]:
        if not self.configured():
            raise LeanIRError("not_configured",
                              "missing " + ", ".join(self.missing()))
        with self._lock:
            fingerprint = self._fingerprint_now()
            if not force and fingerprint == self._fingerprint and self.pages():
                return self.health()
            reader = self._run("reader.py", "--write", "--all")
            if reader.returncode != 0:
                self._last_error = (reader.stderr or reader.stdout or
                                    "reader.py exited %d" % reader.returncode)[-2000:]
                raise LeanIRError("reader_failed", self._last_error, 500)
            # Glossary is additive: a project without closure still has pages.
            glossary = self._run("glossary.py", "--write")
            if glossary.returncode != 0 and not self.pages():
                self._last_error = (glossary.stderr or glossary.stdout or
                                    "glossary.py exited %d" % glossary.returncode)[-2000:]
                raise LeanIRError("glossary_failed", self._last_error, 500)
            self._fingerprint = fingerprint
            self._last_error = ""
            self._last_run = time.time()
            return self.health()

    # ── read ─────────────────────────────────────────────────────────────
    def _readings(self) -> Path:
        return self.project / "Readings"

    def pages(self) -> list[Dict[str, Any]]:
        root = self._readings()
        if not root.is_dir():
            return []
        rows = []
        for path in sorted(root.glob("*.md")):
            if not PAGE_NAME.match(path.stem):
                continue
            try:
                raw = path.read_bytes()[:MAX_PAGE_BYTES]
            except OSError:
                continue
            text = raw.decode("utf-8", errors="replace")
            title = path.stem
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip() or title
                    break
            rows.append({"name": path.stem, "title": title, "text": text,
                         "bytes": len(raw)})
        return rows

    def page(self, name: str) -> Dict[str, Any]:
        if not PAGE_NAME.match(str(name or "")):
            raise LeanIRError("bad_page", "page name is not safe", 400)
        path = self._readings() / (str(name) + ".md")
        try:
            path.resolve().relative_to(self._readings().resolve())
        except (ValueError, OSError):
            raise LeanIRError("bad_page", "page name is not safe", 400)
        if not path.is_file():
            raise LeanIRError("page_not_found", str(name), 404)
        raw = path.read_bytes()[:MAX_PAGE_BYTES]
        return {"name": str(name), "text": raw.decode("utf-8", errors="replace"),
                "bytes": len(raw), "truncated": path.stat().st_size > MAX_PAGE_BYTES}

    def health(self) -> Dict[str, Any]:
        return {
            "configured": self.configured(),
            "missing": self.missing(),
            "ready": bool(self._fingerprint) and bool(self.pages()),
            "fingerprint": self._fingerprint,
            "last_run": self._last_run,
            "last_error": self._last_error,
            "pages": len(self.pages()),
            "tool": str(self.tool),
            "project": str(self.project),
        }


class Handler(BaseHTTPRequestHandler):
    server_version = "LeanIR/1"
    service: LeanIR

    def log_message(self, *_args):  # keep stdout for the operator
        return

    def _json(self, status: int, payload: Dict[str, Any]):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, error: LeanIRError):
        self._json(error.status, {"error": error.code, "detail": error.detail})

    def do_GET(self):
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/health":
                return self._json(200, self.service.health())
            if parsed.path == "/pages":
                return self._json(200, {"pages": self.service.pages()})
            if parsed.path == "/page":
                name = (parse_qs(parsed.query).get("name") or [""])[0]
                return self._json(200, self.service.page(name))
            self._json(404, {"error": "not_found", "detail": parsed.path})
        except LeanIRError as error:
            self._error(error)
        except subprocess.TimeoutExpired:
            self._error(LeanIRError("timeout", "reader.py timed out", 504))
        except OSError as error:
            self._error(LeanIRError("os_error", str(error), 500))

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path != "/warm":
            return self._json(404, {"error": "not_found", "detail": parsed.path})
        length = int(self.headers.get("Content-Length") or 0)
        if length:
            self.rfile.read(min(length, 4096))
        try:
            return self._json(200, self.service.warm(force=True))
        except LeanIRError as error:
            self._error(error)
        except subprocess.TimeoutExpired:
            self._error(LeanIRError("timeout", "reader.py timed out", 504))
        except OSError as error:
            self._error(LeanIRError("os_error", str(error), 500))


def serve(service: LeanIR, host: str, port: int) -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"service": service})
    server = ThreadingHTTPServer((host, int(port)), handler)
    return server


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True, help="lean-ir-tool checkout")
    parser.add_argument("--project", required=True, help="project with ir.toml")
    parser.add_argument("--python", default="python3")
    parser.add_argument("--gf", default=os.environ.get("GF_BIN", ""))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7711)
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()

    service = LeanIR(args.tool, args.project, python=args.python,
                     gf=args.gf or None, timeout=args.timeout)
    if args.warm:
        try:
            service.warm()
        except LeanIRError as error:
            print(json.dumps({"error": error.code, "detail": error.detail}))
            return 1
    server = serve(service, args.host, args.port)
    print(json.dumps({"listening": "http://%s:%d" % (args.host, args.port),
                      "health": service.health()}))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
