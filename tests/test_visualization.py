"""Visualization, overlay, project, and archify contracts (Parts 120, 205, 220, 223, 346)."""
from __future__ import annotations

import json

import pytest

from adverge.overlays.import_graph import ImportGraph, blast_radius, build, cycles
from adverge.overlays.overlay_engine import Overlay, OverlayEngine, OverlayError
from adverge.project.experiment_tree import ExperimentTree, Node, TreeError
from adverge.project.project import Project, ProjectError, ProjectRegistry
from adverge.subsystems.archify_bridge import ArchifyError, build as archify_build
from adverge.subsystems.archify_bridge import to_html, write
from adverge.visualization.metric_layers import (Layer, budget_layer, classify_many,
                                                 complexity_layer, coverage_layer)
from adverge.visualization.overlays import blast_radius_overlay, build as build_view
from adverge.visualization.overlays import cognitive_load


def test_import_graph_resolves_and_detects_cycles(tmp_path):
    (tmp_path / "a.py").write_text("import b\n")
    (tmp_path / "b.py").write_text("import a\n")
    (tmp_path / "c.py").write_text("import nonexistent_dependency\n")
    graph = build(tmp_path)
    assert graph.edges["a"] == {"b"}
    found = cycles(graph)
    assert found and set(found[0]) == {"a", "b"}
    report = blast_radius(graph, "b", depth=1)
    assert "a" in report["affected"]
    with pytest.raises(KeyError):
        blast_radius(graph, "zzz")
    assert graph.to_dict()["nodes"] == ["a", "b", "c"]


def test_overlay_engine_rejects_routes_and_isolates_errors():
    engine = OverlayEngine([
        Overlay("rings", "Blast radius", lambda subject: len(subject)),
        Overlay("boom", "Broken", lambda subject: 1 / 0),
    ])
    result = engine.apply(["a", "b"])
    assert result["layers"] == {"rings": 2}
    assert "boom" in result["errors"]
    assert engine.list(enabled_only=True)[0]["id"] == "boom"
    engine.enable("boom", False)
    assert engine.apply([])["layers"] == {"rings": 0}
    with pytest.raises(OverlayError):
        Overlay("bad", "route", lambda subject: None, route="/x")
    with pytest.raises(OverlayError):
        engine.register(Overlay("rings", "dup", lambda subject: 0))
    with pytest.raises(OverlayError):
        engine.enable("missing")


def test_metric_layers_classify_with_bands():
    value = coverage_layer().classify(0.91)
    assert value["label"] == "good" and value["colour"].startswith("#")
    assert coverage_layer().classify(0.6)["label"] == "warn"
    assert coverage_layer().classify(-1)["value"] == 0.0
    assert complexity_layer().classify(9)["label"] == "warn"
    assert budget_layer().classify(0.95)["label"] == "bad"
    assert complexity_layer().classify(3)["label"] == "good"
    report = classify_many([coverage_layer(), complexity_layer()],
                           {"coverage_line": 0.9, "cyclomatic_complexity": 3})
    assert report["ok"] is True
    partial = classify_many([coverage_layer()], {})
    assert partial["ok"] is False and partial["missing"] == ["coverage_line"]
    with pytest.raises(ValueError):
        Layer("", "metric")


def test_blast_radius_and_cognitive_load_overlays(tmp_path):
    (tmp_path / "a.py").write_text("import b\n")
    (tmp_path / "b.py").write_text("import c\n")
    (tmp_path / "c.py").write_text("x = 1\n")
    graph = build(tmp_path)
    overlay = blast_radius_overlay(graph, "c", depth=2)
    assert overlay["overlay"] == "blast-radius"
    assert overlay["rings"][0]["nodes"] == ["b"]
    load = cognitive_load({"panels": 4, "columns": 3, "controls": 10, "links": 20})
    assert load["overlay"] == "cognitive-load"
    assert load["label"] in ("moderate", "dense", "light", "overloaded")
    with pytest.raises(ValueError):
        cognitive_load({"panels": -1})
    view = build_view({"id": "v1", "counts": {"panels": 1}}, graph=graph)
    assert view["count"] == 1


def test_experiment_tree_roundtrip_and_errors():
    tree = ExperimentTree()
    tree.add(Node("root", kind="experiment"))
    tree.add(Node("a", parent="root"))
    tree.add(Node("b", parent="root"))
    tree.add(Node("a1", parent="a"))
    assert [node.id for node in tree.roots()] == ["root"]
    assert [node.id for node in tree.children("root")] == ["a", "b"]
    assert tree.path("a1") == ["root", "a", "a1"]
    assert tree.depth("a1") == 2
    assert [node.id for node in tree.leaves()] == ["a1", "b"]
    tree.update_status("a1", "completed")
    restored = ExperimentTree.from_dict(tree.to_dict())
    assert restored.get("a1").status == "completed"
    with pytest.raises(TreeError):
        tree.add(Node("a", parent="root"))
    with pytest.raises(TreeError):
        tree.add(Node("orphan", parent="ghost"))
    with pytest.raises(TreeError):
        tree.path("ghost")
    with pytest.raises(TreeError):
        ExperimentTree.from_dict({"nodes": [{"id": "x", "parent": "ghost"}]})


def test_project_registry_contains_paths(tmp_path):
    project = Project(id="p1", name="Demo", root=tmp_path)
    assert project.resolve("a/b.txt") == (tmp_path / "a" / "b.txt").resolve()
    registry = ProjectRegistry()
    registry.add(project)
    assert registry.get("p1") is project
    assert registry.counts() == {"active": 1}
    retired = registry.retire("p1", "finished")
    assert retired.status == "retired"
    assert registry.list(status="retired")[0]["id"] == "p1"
    with pytest.raises(ProjectError):
        registry.add(project)
    with pytest.raises(ProjectError):
        registry.require("missing")
    with pytest.raises(ProjectError):
        registry.retire("p1", "")
    with pytest.raises(ProjectError):
        Project(id="p2", name="Bad", root=tmp_path / "absent")


def test_archify_builds_validates_and_writes(tmp_path):
    nodes = [{"id": "a", "label": "Alpha", "type": "feature"},
             {"id": "b", "label": "Beta"}]
    document = archify_build(nodes, [{"from": "a", "to": "b"}], title="Demo")
    assert document["palette"]["primary"] == "#4DD0E1"
    json_path = write(document, tmp_path / "demo.json")
    assert json.loads(json_path.read_text())["title"] == "Demo"
    html_path = write(document, tmp_path / "demo.html")
    assert "#4DD0E1" in html_path.read_text()
    with pytest.raises(ArchifyError):
        archify_build([], [], title="empty")
    with pytest.raises(ArchifyError):
        archify_build([{"id": "a"}, {"id": "a"}], [], title="dup")
    with pytest.raises(ArchifyError):
        archify_build([{"id": "a"}], [{"from": "a", "to": "ghost"}], title="bad edge")
    assert "<svg" in to_html(document)