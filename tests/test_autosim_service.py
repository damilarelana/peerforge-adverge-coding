"""Warm AutoSim broker contract (``adverge-autosim-service/1``)."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest

from adverge import autosim_service as module


@pytest.fixture()
def fake_autosim(tmp_path):
    path = tmp_path / "autosim"
    path.write_text("""#!/bin/sh
case "$1" in
  --version) echo "9.9.9"; exit 0 ;;
  viz) echo "AutoSim viewer: http://127.0.0.1:8781/"; sleep 30; exit 0 ;;
  run) echo "fake run: $*"; sleep 5; exit 0 ;;
esac
exit 0
""", encoding="utf-8")
    path.chmod(0o755)
    return path


def _serve(broker):
    server = module.make_server(broker, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_health_is_loopback_and_versioned(fake_autosim, tmp_path):
    broker = module.Broker(str(fake_autosim), state_dir=tmp_path / "state")
    server, thread = _serve(broker)
    try:
        client = module.Client("http://127.0.0.1:%d" % broker.port, broker.token)
        status, payload = client.health()
        assert status == 200
        assert payload["ready"] is True
        assert payload["autosim"] == "9.9.9"
        assert payload["schema"] == module.SCHEMA
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def test_mutations_require_the_token(fake_autosim, tmp_path):
    broker = module.Broker(str(fake_autosim), state_dir=tmp_path / "state")
    server, thread = _serve(broker)
    try:
        bad = module.Client("http://127.0.0.1:%d" % broker.port, "wrong")
        status, payload = bad.stop_viewer()
        assert status == 401
        assert "token" in payload["error"].lower()
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def test_viewer_starts_and_stops(fake_autosim, tmp_path):
    broker = module.Broker(str(fake_autosim), state_dir=tmp_path / "state")
    run = tmp_path / "run"; run.mkdir()
    server, thread = _serve(broker)
    try:
        client = module.Client("http://127.0.0.1:%d" % broker.port, broker.token)
        status, payload = client.viewer(run)
        assert status == 200 and payload["url"] == "http://127.0.0.1:8781/"
        status, payload = client.stop_viewer()
        assert status == 200
        assert broker._viewer is None
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def test_run_is_explicit_and_reports_completion(fake_autosim, tmp_path):
    broker = module.Broker(str(fake_autosim), state_dir=tmp_path / "state")
    app = tmp_path / "app"; app.mkdir()
    server, thread = _serve(broker)
    try:
        client = module.Client("http://127.0.0.1:%d" % broker.port, broker.token)
        status, payload = client.run(app, "damped_wave", iterations=1)
        assert status == 201
        run_id = payload["id"]
        deadline = time.monotonic() + 8
        row = None
        while time.monotonic() < deadline:
            status, row = client.status(run_id)
            if row["status"] != "running":
                break
            time.sleep(0.1)
        assert row["status"] == "completed"
        assert "fake run" in row["log_tail"]
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)


def test_invalid_paths_are_refused(fake_autosim, tmp_path):
    broker = module.Broker(str(fake_autosim), state_dir=tmp_path / "state")
    server, thread = _serve(broker)
    try:
        client = module.Client("http://127.0.0.1:%d" % broker.port, broker.token)
        assert client.viewer(tmp_path / "missing")[0] == 400
        assert client.run(tmp_path / "missing", "damped_wave")[0] == 400
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=2)
