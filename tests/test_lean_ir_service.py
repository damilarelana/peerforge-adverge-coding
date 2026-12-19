"""The local Lean IR service: project-scoped, cached, bounded.

The upstream tool is a CLI over one project, not a daemon. These tests use a
fake tool that writes the same `Readings/*.md` shape, so the service's caching,
health, page reads and loopback HTTP contract are exercised without Lean or GF.
"""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from scripts import lean_ir_service as service


def _project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    (project / "Tables").mkdir(parents=True)
    (project / "ir.toml").write_text('root = "."\n', encoding="utf-8")
    (project / "Tables" / "Pages.tsv").write_text("Outputs\n", encoding="utf-8")
    return project


def _tool(tmp_path: Path) -> Path:
    tool = tmp_path / "tool"
    scripts = tool / "Scripts"
    scripts.mkdir(parents=True)
    (scripts / "reader.py").write_text(
        "from pathlib import Path\n"
        "root = Path('Readings')\n"
        "root.mkdir(exist_ok=True)\n"
        "(root / 'Outputs.md').write_text('# Outputs\\n\\nLet n be a natural number. Then n + 0 = n.\\n')\n",
        encoding="utf-8")
    (scripts / "glossary.py").write_text(
        "from pathlib import Path\n"
        "(Path('Readings') / 'Glossary.md').write_text('# Glossary\\n\\nDefinitions.\\n')\n",
        encoding="utf-8")
    return tool


@pytest.fixture()
def configured(tmp_path):
    return service.LeanIR(_tool(tmp_path), _project(tmp_path))


def test_health_is_not_ready_until_warmed(configured):
    health = configured.health()
    assert health["configured"] is True
    assert health["missing"] == []
    assert health["ready"] is False
    assert health["pages"] == 0


def test_warm_writes_and_caches_readings(configured):
    health = configured.warm()
    assert health["ready"] is True
    assert health["pages"] == 2
    rows = configured.pages()
    assert [row["name"] for row in rows] == ["Glossary", "Outputs"]
    assert "Then n + 0 = n" in configured.page("Outputs")["text"]


def test_a_bad_page_name_is_refused(configured):
    configured.warm()
    with pytest.raises(service.LeanIRError) as excinfo:
        configured.page("../secret")
    assert excinfo.value.code == "bad_page"
    assert excinfo.value.status == 400


def test_an_unconfigured_project_is_typed(tmp_path):
    unconfigured = service.LeanIR(tmp_path / "missing", tmp_path / "missing")
    health = unconfigured.health()
    assert health["configured"] is False
    assert "tool/Scripts/reader.py" in health["missing"]
    with pytest.raises(service.LeanIRError) as excinfo:
        unconfigured.warm()
    assert excinfo.value.code == "not_configured"


def test_the_http_contract_is_loopback_read_only(configured):
    configured.warm()
    server = service.serve(configured, "127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = "http://127.0.0.1:%d" % port
        health = json.loads(urllib.request.urlopen(base + "/health", timeout=5).read())
        assert health["ready"] is True
        pages = json.loads(urllib.request.urlopen(base + "/pages", timeout=5).read())
        assert [row["name"] for row in pages["pages"]] == ["Glossary", "Outputs"]
        page = json.loads(urllib.request.urlopen(base + "/page?name=Outputs", timeout=5).read())
        assert "natural number" in page["text"]
        warm = json.loads(urllib.request.urlopen(
            urllib.request.Request(base + "/warm", method="POST"), timeout=5).read())
        assert warm["ready"] is True
        with pytest.raises(urllib.error.HTTPError) as excinfo:
            urllib.request.urlopen(base + "/page?name=../secret", timeout=5)
        assert excinfo.value.code == 400
    finally:
        server.shutdown()
        server.server_close()
