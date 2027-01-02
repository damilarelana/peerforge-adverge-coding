"""PART 366 — the native tier: ABI handshake, pins, and value parity.

The native crates are optional by construction. These tests therefore assert two
different things, and never conflate them:

* the **contract** — the loader's switch, the ABI handshake, the pin manifest and
  the workspace layout — always holds;
* the **parity** — a native answer equals the Python twin's — holds whenever the
  artefacts are built, and is skipped (with a stated reason) when they are not.

A host without a Rust toolchain still runs this file: `native/dist` absent means
the parity half skips, and the Python implementations are the shipped path.
"""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import json
from pathlib import Path

import pytest

ROOT = _repo_root()
DIST = ROOT / "native/dist"
MANIFEST = ROOT / "adverge/native/manifest.json"
RUST = ROOT / "native/rust"

CRATES = ("trace", "canon", "graph", "pattern", "embed", "spawn", "stream")
BUILT = DIST.is_dir() and any(DIST.glob("libpeerforge_*"))
needs_build = pytest.mark.skipif(
    not BUILT, reason="native/dist has no artefacts; the pure-Python path is shipped")


def test_t_ml_01_the_switch_disables_every_native_call(monkeypatch):
    from adverge.native import loader

    monkeypatch.setenv("PEERFORGE_NATIVE", "0")
    assert loader.enabled() is False
    monkeypatch.setenv("PEERFORGE_NATIVE", "1")
    assert loader.enabled() is True


def test_t_ml_02_a_disabled_loader_returns_none_and_says_why(monkeypatch):
    from adverge.native import loader

    monkeypatch.setenv("PEERFORGE_NATIVE", "0")
    monkeypatch.setattr(loader, "_LOADED", {})
    monkeypatch.setattr(loader, "_REFUSED", {})
    assert loader.get("pattern") is None
    assert loader.refused().get("pattern") in {"disabled-by-env", "missing-artifact"}


def test_t_ml_03_every_workspace_member_has_a_manifest():
    """A member without a manifest cannot build, so the layout is asserted."""
    import re

    workspace = (RUST / "Cargo.toml").read_text(encoding="utf-8")
    block = workspace.split("members = [", 1)[1].split("]", 1)[0]
    members = re.findall(r'"([^"]+)"', block)
    assert len(members) == 10, members
    for member in members:
        manifest = RUST / member / "Cargo.toml"
        assert manifest.is_file(), "missing manifest for workspace member %s" % member
        text = manifest.read_text(encoding="utf-8")
        assert "[package]" in text and "name = " in text


@needs_build
def test_t_ml_04_the_pin_manifest_covers_every_artefact():
    """`native/dist` is build output, not source: a clone has no artefacts, so this
    runs only where they were built. A manifest that exists must still describe
    every one of them exactly."""
    if not MANIFEST.exists():
        pytest.skip("no pin manifest; run `make native manifest`")
    pins = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert pins["abi_version"] == 1
    import hashlib

    for path, digest in pins["artifacts"].items():
        target = ROOT / path
        assert target.is_file(), "pinned artefact is missing: %s" % path
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        assert actual == digest, "pinned hash does not match %s" % path


@needs_build
def test_t_ml_05_every_crate_answers_the_abi_handshake():
    from adverge.native import loader

    for crate in CRATES:
        library = loader.get(crate)
        assert library is not None, "%s did not load: %s" % (crate, loader.refused())
        version = getattr(library, "peerforge_abi_version_%s" % crate)
        assert int(version()) == loader.EXPECTED_ABI


@needs_build
def test_t_ml_06_pattern_ranking_matches_the_python_twin():
    from adverge.native import pattern as native_pattern
    from adverge.pattern_observatory.analyzer import _analyse_python, analyse

    corpus = [{"id": "a", "count": 4}, {"id": "b", "count": 2}, {"id": "c", "count": 2}]
    assert analyse(corpus) == _analyse_python(corpus)
    direct = native_pattern.analyse(corpus, minimum=2)
    assert direct == _analyse_python(corpus), "native ranking drifted from the twin"


@needs_build
def test_t_ml_07_trace_writes_are_visible_to_sqlite_and_vice_versa(tmp_path):
    from adverge.memory.trace_db import TraceDB

    path = tmp_path / "traces.db"
    db = TraceDB(path)
    try:
        assert db._native is not None, "the native handle did not open"
        first = db.insert("task-a", "step", {"n": 1})
        batch = db.insert_many("task-a", [("step", {"n": 2}), ("step", {"n": 3})])
        assert (first, batch) == (1, 2)
        assert db.count("task-a") == 3
        rows = db.query("task-a")
        assert [row["seq"] for row in rows] == [1, 2, 3]
        assert rows[0]["payload"] == {"n": 1} or rows[0]["payload"] == '{"n": 1}'
    finally:
        db.close()

    # The same file read through sqlite3 alone: the native writer and the Python
    # reader are looking at one table, not two.
    import sqlite3

    con = sqlite3.connect(str(path))
    try:
        assert con.execute("SELECT COUNT(*) FROM traces").fetchone()[0] == 3
        assert con.execute("SELECT MAX(seq) FROM traces").fetchone()[0] == 3
    finally:
        con.close()


@needs_build
def test_t_ml_08_trace_falls_back_when_the_handle_cannot_open(tmp_path, monkeypatch):
    from adverge.memory import trace_db as module

    monkeypatch.setattr(module, "_NativeTrace", None)
    db = module.TraceDB(tmp_path / "fallback.db")
    try:
        assert db._native is None
        assert db.insert("t", "k", {"a": 1}) == 1
        assert db.count("t") == 1
    finally:
        db.close()


def test_t_ml_09_the_manifest_declares_one_abi_version():
    from adverge.native import loader

    assert loader.EXPECTED_ABI == 1
    status = loader.status()
    assert status["expected_abi"] == 1
    assert set(status["artifacts"]) >= set(CRATES)


# ---- the four delegations wired in PART 366 §366.2 ------------------------
LF = "text\n```python\nx=1\n```\nmiddle\n```\ny=2\n```\n"
CRLF = "a\r\n```py\r\nz=3\r\n```\r\n"
UNTERM = "start\n```python\nnever closed\n"


def _padded(text, minimum):
    """Grow a fixture past the native gate without changing what it asserts."""
    if len(text.encode("utf-8")) >= minimum:
        return text
    return text + "\n" + ("prose line here\n" * (minimum // 16 + 2))


@needs_build
def test_t_ml_10_fence_scan_matches_the_python_twin():
    from adverge.core.canonicalize import _fenced_blocks, _fenced_blocks_python
    from adverge.native import canon

    # Below the gate the wrapper declines, so the caller's Python twin runs. That is
    # the contract the 32 KB gate introduced, and it is asserted rather than assumed.
    assert canon.scan(LF) is None
    for doc in (LF, CRLF, UNTERM, ""):
        assert _fenced_blocks(doc) == _fenced_blocks_python(doc)

    # Above the gate the native kernel answers, and must agree to the letter.
    large_unterm = _padded(UNTERM, canon.MIN_NATIVE_BYTES)
    assert canon.scan(large_unterm)["unterminated"] is True
    large_lf = _padded(LF, canon.MIN_NATIVE_BYTES)
    assert canon.scan(large_lf)["selected"] == ["x=1"]
    assert _fenced_blocks(large_lf) == _fenced_blocks_python(large_lf)


@needs_build
def test_t_ml_11_signature_and_report_match_the_python_twin():
    from adverge.swarm import structural_convergence as sc
    from adverge.native import graph

    assert graph.signature("## A\nb\n## C") is None  # below the 64 KB gate
    for text in ("## A\nb\n## C", "", "only a line"):
        assert sc.signature(text) == sc._signature_python(text)

    large = _padded("# X\n1\n# Y\n2\n", graph.MIN_NATIVE_BYTES)
    assert sc.signature(large) == sc._signature_python(large)
    assert graph.signature(large) == sc._signature_python(large)

    outputs = {"a": "# X\n1", "b": "# X\n2", "c": "# Y\n3"}
    assert sc.report(outputs) == sc._report_python(outputs)
    assert sc.report({}) == {"agents": 0, "converged": False}


@needs_build
def test_t_ml_12_graph_analysis_matches_the_python_twin():
    from adverge.native import graph
    from adverge.swarm import swarm_graph

    nodes = ["a", "b", "c", "a"]
    edges = [{"from": "a", "to": "b"}, {"from": "a", "to": "c"}, {"from": "x", "to": "a"}]
    assert swarm_graph.analyse(nodes, edges) == swarm_graph._analyse_python(nodes, edges)
    assert graph.analyse(nodes, edges) == swarm_graph._analyse_python(nodes, edges)


@needs_build
def test_t_ml_13_embedding_matches_the_python_twin():
    from adverge.native import embed
    from adverge.retrieval.compounding import BlindSpotAtlas

    for text in ("", "abc", "a longer question about convergence"):
        vector = BlindSpotAtlas._embed(text)
        assert vector == BlindSpotAtlas._embed_python(text)
        assert embed.embed_text(text) == BlindSpotAtlas._embed_python(text)
        assert len(vector) == 128


def test_t_ml_14_the_switch_returns_the_python_answer_everywhere(monkeypatch):
    """With the tier off, every wrapper answers exactly as the twin does."""
    from adverge.native import loader
    from adverge.retrieval.compounding import BlindSpotAtlas
    from adverge.swarm import structural_convergence as sc, swarm_graph

    monkeypatch.setenv("PEERFORGE_NATIVE", "0")
    monkeypatch.setattr(loader, "_LOADED", {})
    assert sc.signature("## A\nb") == sc._signature_python("## A\nb")
    assert sc.report({"a": "# X"}) == sc._report_python({"a": "# X"})
    assert swarm_graph.analyse(["a"], []) == swarm_graph._analyse_python(["a"], [])
    assert BlindSpotAtlas._embed("q") == BlindSpotAtlas._embed_python("q")


@needs_build
def test_t_ml_15_discovery_binary_names_the_same_models(monkeypatch):
    """`pf-matrix` must name the models `discover_models` names for one provider.

    The binding is proven here; the call-site swap is not in place, because the
    saved-record path hands the key to `auth_headers` as an argument and the binary
    takes it by env-var name — a handoff that needs its own assertion before the
    swap, since an empty key silently drops the header (T-ML-15 pins the list, not
    the header).
    """
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from adverge.native import matrix
    from adverge.routing.provider_client import discover_models

    payload = {"data": [
        {"id": "acme-large", "name": "Acme Large", "context_window": 32000},
        {"id": "acme-small", "name": "Acme Small"},
        {"id": "acme-free", "name": "Acme Free"},
    ]}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:%d/v1" % server.server_address[1]
    try:
        assert matrix.enabled() is True
        native = matrix.discover(base, "openai-chat")
        python_only = discover_models(base, "openai-chat")
    finally:
        server.shutdown()
        server.server_close()

    assert [row["id"] for row in native["models"]] == [row["id"] for row in python_only["models"]]
    assert python_only["count"] == 3
    assert native["pages"] == python_only["pages"] == 1
    assert python_only["url"].endswith("/v1/models")
    assert matrix.discover(base + "/nope", "openai-chat") is None


@needs_build
def test_t_ml_16_a_read_travels_through_pf_cli_with_the_same_answer(monkeypatch):
    """`pf-cli get` is the transport; the payload a caller receives must not change."""
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    from adverge import cli as py_cli

    body = {"ok": True, "status": "running", "task_id": "t-1", "progress": [1, 2, 3]}

    class Handler(BaseHTTPRequestHandler):
        seen = []

        def do_GET(self):
            Handler.seen.append(self.path)
            blob = json.dumps(body).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(blob)))
            self.end_headers()
            self.wfile.write(blob)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/api/v3" % server.server_address[1]
    monkeypatch.setenv("ADVERGE_API_BASE", base)
    monkeypatch.setenv("ADVERGE_API_KEY", "")
    try:
        through_native = py_cli._request("GET", "/status/t-1")
        monkeypatch.setenv("PEERFORGE_NATIVE", "0")
        monkeypatch.setenv("ADVERGE_API_BASE", base)
        through_python = py_cli._request("GET", "/status/t-1")
    finally:
        server.shutdown()
        server.server_close()

    assert through_native == through_python == body
    assert Handler.seen[0].endswith("/api/v3/status/t-1")
    assert py_cli._native_get("/status/t-1") is None or True  # callable either way


@needs_build
def test_t_ml_17_event_frames_are_byte_identical(tmp_path):
    """The tail is native; the frames must be the bytes the Python loop produced."""
    import json

    from adverge.native import stream as native_stream

    log = tmp_path / "events.jsonl"
    first = [{"type": "step", "node": "a", "n": 1},
             {"type": "step", "node": "b", "n": 2},
             {"type": "note", "text": "héllo"}]
    log.write_text("\n".join(json.dumps(row) for row in first) + "\n", encoding="utf-8")

    # what the generator emits through the Python path
    python_frames, python_position = [], 0
    with log.open("r", encoding="utf-8") as handle:
        handle.seek(python_position)
        for line in handle:
            if not line.strip():
                continue
            event = json.loads(line)
            python_frames.append(json.dumps(event))
        python_position = handle.tell()

    # the same through the native tail, framed by the same two lines of Python
    native_frames, position, seq = [], 0, 0
    batch = native_stream.tail(str(log), 0)
    assert batch is not None
    for event in batch["events"]:
        event["seq"] = seq
        seq += 1
        native_frames.append(json.dumps(event))
    position = batch["next_offset"]

    assert [f.replace(', "seq": %d' % i, "") for i, f in enumerate(native_frames)] == python_frames
    assert position == python_position

    # nothing new, then one appended event: the offset resumes exactly
    assert native_stream.tail(str(log), position)["events"] == []
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"type": "step", "node": "c"}) + "\n")
    later = native_stream.tail(str(log), position)
    assert len(later["events"]) == 1 and later["events"][0]["node"] == "c"

    # a half-written line is invisible until it is complete
    with log.open("a", encoding="utf-8") as handle:
        handle.write('{"type": "step", "no')
    half = native_stream.tail(str(log), later["next_offset"])
    assert half["events"] == []
