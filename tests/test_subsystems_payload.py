"""Blind payloads, discovery, fork/flush, particles, critiques, traces."""
from __future__ import annotations

import pytest

from adverge.subsystems.blind_payload import blind, require_clean
from adverge.subsystems.diagram_agent import Component, plan as plan_diagram
from adverge.subsystems.discovery_sources import Registry, Source
from adverge.subsystems.fork_and_flush import flush, snapshot
from adverge.subsystems.swarm_convergence import FullAC
from adverge.subsystems.particle_verifier import verify as verify_particles
from adverge.subsystems.speculative_critique import applicable, require
from adverge.subsystems.tirx_harness import Fixture, evaluate
from adverge.subsystems.trace_maze_map import build, to_dot


def test_blind_payload_strips_identity_and_detects_paths():
    # A build-host path is what must be stripped; `/opt/...` is an installed
    # path and deliberately not a leak.
    payload = {"agent": "critic-1", "model": "flash",
               "body": {"finding": "off by one in /home/alice/project"},
               "meta": {"root": "/home/alice/project"}}
    result = blind(payload)
    assert "agent" not in result.body and "model" not in result.body
    assert result.body["body"]["finding"].startswith("off by one")
    assert "/home/alice/project" in result.leaks  # a path inside the body
    assert "meta" not in result.body or "root" not in result.body.get("meta", {})
    assert result.clean is False
    with pytest.raises(ValueError):
        require_clean(payload)
    clean = require_clean({"body": {"finding": "off by one"}})
    assert clean["clean"] is True


def test_discovery_sources_validate_scheme_and_address():
    source = Source("arxiv", "https://export.arxiv.org/api", "primary", ("papers",))
    assert source.as_dict()["trust"] == "primary"
    with pytest.raises(ValueError):
        Source("bad", "ftp://example.org/x")
    with pytest.raises(ValueError):
        Source("local", "http://127.0.0.1/x")
    with pytest.raises(ValueError):
        Source("bad-trust", "https://example.org", "vibes")
    registry = Registry()
    registry.add(source)
    registry.add(Source("blog", "https://example.org/feed", "secondary", ("papers",)))
    assert len(registry.list()) == 2
    assert [row["id"] for row in registry.enabled_for("papers")] == ["arxiv", "blog"]
    with pytest.raises(ValueError):
        registry.add(source)


def test_fork_and_flush_detects_a_moved_base(tmp_path):
    (tmp_path / "a.txt").write_text("base")
    snap = snapshot(tmp_path)
    ok = flush(snap, {"a.txt": b"new", "b.txt": b"added"})
    assert ok["ok"] is True and sorted(ok["flushed"]) == ["a.txt", "b.txt"]
    assert (tmp_path / "a.txt").read_bytes() == b"new"

    stale = snapshot(tmp_path)
    (tmp_path / "a.txt").write_text("moved by someone else")
    conflict = flush(stale, {"a.txt": b"mine"})
    assert conflict["ok"] is False
    assert conflict["conflicts"][0]["reason"] == "modified since fork"
    assert (tmp_path / "a.txt").read_text() == "moved by someone else"

    removed = snapshot(tmp_path)
    (tmp_path / "b.txt").unlink()
    gone = flush(removed, {"b.txt": b"recreated"})
    assert gone["ok"] is False
    assert gone["conflicts"][0]["reason"] == "deleted since fork"


def test_particle_verification_thresholds():
    strong = [("fixed", 0.8), ("other", 0.1), ("third", 0.05), ("fourth", 0.05)]
    report = verify_particles(strong, claim="fixed", threshold=0.7)
    assert report["verdict"] == "supported"
    weak = [("fixed", 0.1), ("other", 0.7), ("third", 0.1), ("fourth", 0.1)]
    assert verify_particles(weak, claim="fixed", threshold=0.7)["verdict"] == "refuted"
    few = [("fixed", 0.9), ("other", 0.1)]
    assert verify_particles(few, claim="fixed")["verdict"] == "inconclusive"
    assert verify_particles([("fixed", 0.0)], claim="fixed")["verdict"] == "inconclusive"


def test_speculative_critique_is_registered_before_the_change():
    report = applicable(["control", "button"])
    assert [row["id"] for row in report["critiques"]] == ["C-DEAD"]
    assert report["unchecked"] == []
    mixed = applicable(["control", "sprocket"])
    assert mixed["unchecked"] == ["sprocket"]
    with pytest.raises(ValueError):
        require(["control", "sprocket"])
    assert len(require(["fix"])) == 1


def test_tirx_harness_scores_labelled_fixtures():
    repeated = [{"tool": "read", "path": "a"}] * 3
    fixtures = [Fixture("loop", repeated, True),
                Fixture("progress", [{"tool": "read", "path": str(index)}
                                     for index in range(3)], False)]
    report = evaluate(fixtures, threshold=3)
    assert report["true_positive"] == 1 and report["true_negative"] == 1
    assert report["ok"] is True
    wrong = evaluate([Fixture("miss", repeated, False)], threshold=3)
    assert wrong["false_positive"] == 1 and wrong["ok"] is False


def test_trace_maze_maps_events_and_marks_unplaced():
    events = [{"kind": "generate", "detail": "a"},
              {"kind": "critique", "detail": "b"},
              {"kind": "generate", "detail": "a"},
              {"nothing": "here"}]
    maze = build(events)
    assert maze.unplaced == [3]
    assert len(maze.nodes) == 2
    assert maze.nodes["generate:a"]["visits"] == 2
    assert maze.edges == [{"from": "generate:a", "to": "critique:b"},
                          {"from": "critique:b", "to": "generate:a"}]
    dot = to_dot(maze)
    assert dot.startswith("digraph trace {") and '->' in dot


def test_full_ac_plan_and_round_validation():
    strategy = FullAC(rounds=3, min_critics=2)
    plan = strategy.plan()
    assert plan["phases"] == ["generate", "critique", "revise", "verify"]
    assert strategy.validate_round({}) == [
        "no drafts", "fewer than 2 critics", "verification did not run"]
    ok = strategy.validate_round({"drafts": [1], "critics": ["a", "b"],
                                  "verification": {"ok": True}})
    assert ok == []
    with pytest.raises(ValueError):
        FullAC(rounds=0)
    with pytest.raises(ValueError):
        FullAC(rounds=3, tiebreak_round=4)


def test_diagram_plan_groups_sections_and_edges():
    components = [Component("ui", "Interface", ["api"]),
                  Component("api", "API", [], section="backend"),
                  Component("db", "DB", ["api"], section="backend")]
    plan = plan_diagram(components)
    assert plan["ok"] is True
    assert plan["edges"] == [("api", "ui"), ("api", "db")]
    assert plan["sections"]["backend"] == ["api", "db"]
    broken = plan_diagram([Component("ui", depends_on=["ghost"])])
    assert broken["ok"] is False
    assert "ghost" in broken["problems"][0]["problem"]
    with pytest.raises(ValueError):
        plan_diagram(components, direction="XX")
