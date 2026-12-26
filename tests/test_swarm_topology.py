"""Shared swarm topology contract: complete/mesh/ring/star/debate.

The same module ships byte-identical in every harness; these tests pin its
deterministic pair sets, local-model concurrency policy, schedule overrides and
the thread-safe bounded stream.
"""
from __future__ import annotations

import json
import threading

import pytest

from adverge.swarm import topology as topo
from adverge.swarm.stream import SwarmStream


def test_names_aliases_and_refusals():
    assert topo.parse_topology("mesh").name == "mesh"
    assert topo.parse_topology("all-pairs").name == "complete"
    assert topo.parse_topology("hub").name == "star"
    assert topo.parse_topology({"name": "mesh", "mesh_degree": 2}).mesh_degree == 2
    with pytest.raises(topo.TopologyError):
        topo.parse_topology("not-a-topology")
    with pytest.raises(topo.TopologyError):
        topo.parse_topology({"name": "ring", "ring_direction": "sideways"})


def test_config_precedence():
    config = {"modes": {"swarm_convergence": {"topology": "ring"}}}
    assert topo.from_config({}, config, "swarm_convergence").name == "ring"
    assert topo.from_config({"topology": "star"}, config,
                            "swarm_convergence").name == "star"


def test_pair_sets_and_visibility():
    ids = ["a", "b", "c", "d"]
    assert len(topo.critique_pairs(ids, topo.parse_topology("complete"))) == 12
    assert len(topo.critique_pairs(ids, topo.parse_topology("mesh"))) == 12
    sparse = topo.critique_pairs(
        ids, topo.parse_topology({"name": "mesh", "mesh_degree": 2}))
    assert len(sparse) == 8
    ring = topo.critique_pairs(ids, topo.parse_topology("ring"))
    assert ring == [("a", "b"), ("b", "c"), ("c", "d"), ("d", "a")]
    reverse = topo.critique_pairs(
        ids, topo.parse_topology({"name": "ring", "ring_direction": "reverse"}))
    assert reverse == [("a", "d"), ("b", "a"), ("c", "b"), ("d", "c")]
    star = topo.parse_topology({"name": "star", "hub": "a"})
    assert len(topo.critique_pairs(ids, star)) == 6
    assert topo.visible_peers(ids, "a", star) == ["b", "c", "d"]
    assert topo.visible_peers(ids, "b", star) == ["a"]
    assert topo.critics_for(ids, "b", topo.parse_topology("ring")) == ["a"]


def test_federated_combines_complete_across_with_mesh_inside():
    ids = ["a", "b", "c", "d", "e", "f", "g", "h"]
    assert topo.parse_topology("hybrid").name == "federated"
    full = topo.parse_topology({"name": "federated", "subgroup_count": 2})
    groups = topo.federated_groups(ids, full)
    assert groups == [["a", "b", "c", "d"], ["e", "f", "g", "h"]]
    full_pairs = topo.critique_pairs(ids, full)
    complete_pairs = topo.critique_pairs(ids, topo.parse_topology("complete"))
    assert set(full_pairs) == set(complete_pairs)

    sparse = topo.parse_topology(
        {"name": "federated", "subgroup_count": 2, "mesh_degree": 2})
    sparse_pairs = topo.critique_pairs(ids, sparse)
    assert len(sparse_pairs) < len(complete_pairs)
    for critic in ids:
        for target in ids:
            if critic != target and (critic in groups[0]) != (target in groups[0]):
                assert (critic, target) in sparse_pairs
    assert ("a", "b") in sparse_pairs and ("b", "a") in sparse_pairs
    assert ("a", "d") in sparse_pairs and ("a", "c") not in sparse_pairs
    assert set(topo.visible_peers(ids, "a", sparse)) == {
        "b", "d", "e", "f", "g", "h"}
    assert set(topo.critics_for(ids, "e", sparse)) == {
        "f", "h", "a", "b", "c", "d"}
    graph = topo.topology_graph(ids, sparse)
    assert graph["subgroups"] == groups
    assert graph["edge_count"] == len(sparse_pairs)
    with pytest.raises(topo.TopologyError):
        topo.parse_topology({"name": "federated", "subgroup_count": 0})
    with pytest.raises(topo.TopologyError):
        topo.parse_topology({"name": "federated", "subgroups": []})


def test_parallel_paths_duplicates_full_roster_and_reconciles_per_member():
    ids = ["a", "b", "c", "d", "e", "f", "g", "h"]
    assert topo.parse_topology("dual").name == "parallel_paths"
    cfg = topo.parse_topology({"name": "parallel_paths", "mesh_degree": 2})
    path_a, path_b = topo.parallel_path_configs(cfg)
    assert (path_a.name, path_b.name) == ("complete", "mesh")
    assert topo.parallel_path_groups(ids, cfg) == (ids, ids)
    # Both branches run the full roster; the union graph is the complete pair
    # set because path_a is complete.
    complete_pairs = topo.critique_pairs(ids, topo.parse_topology("complete"))
    pairs = topo.critique_pairs(ids, cfg)
    assert set(pairs) == set(complete_pairs)
    assert set(topo.visible_peers(ids, "a", cfg)) == set(ids) - {"a"}
    graph = topo.topology_graph(ids, cfg)
    assert graph["merge"] == topo.PARALLEL_PATHS_MERGE
    assert graph["duplicated_members"] is True
    assert [row["name"] for row in graph["paths"]] == ["a", "b"]
    assert all(row["members"] == ids for row in graph["paths"])
    assert graph["paths"][0]["topology"] == "complete"
    assert graph["paths"][1]["topology"] == "mesh"
    assert graph["paths"][0]["edge_count"] == len(complete_pairs)
    assert graph["paths"][1]["edge_count"] == len(
        topo.critique_pairs(ids, path_b))
    with pytest.raises(topo.TopologyError):
        topo.parse_topology({"name": "parallel_paths", "path_a": "parallel_paths"})
    with pytest.raises(topo.TopologyError):
        topo.parse_topology(
            {"name": "parallel_paths", "subgroups": [["a"], ["b"]]})


def test_concurrency_policy_parallel_remote_serialized_local():
    mesh = topo.parse_topology("mesh")
    assert topo.resolve_concurrency(mesh, 4, []) == ("parallel", 4)
    assert topo.resolve_concurrency(mesh, 4, ["local-one"]) == ("serialized", 1)
    forced = topo.parse_topology({"name": "mesh", "concurrency": "serialized"})
    assert topo.resolve_concurrency(forced, 4, []) == ("serialized", 1)
    capped = topo.parse_topology({"name": "mesh", "parallel_cap": 2})
    assert topo.resolve_concurrency(capped, 5, []) == ("parallel", 2)


def test_local_skip_and_phase_schedule():
    pairs = topo.critique_pairs(["a", "b", "c"], topo.parse_topology("mesh"))
    filtered = topo.filter_pairs_for_local(pairs, ["b"], "skip")
    assert all("b" not in pair for pair in filtered)
    schedule = topo.parse_topology({
        "name": "mesh",
        "schedule": [{"phase": "critique", "topology": "ring"}]})
    assert schedule.for_phase("generate").name == "mesh"
    assert schedule.for_phase("critique").name == "ring"


def test_debate_protocol_suffix_is_debate_only():
    assert topo.phase_prompt_suffix(topo.parse_topology("mesh"), "critique") == ""
    assert "crux" in topo.phase_prompt_suffix(
        topo.parse_topology("debate"), "critique")


def test_stream_ordered_threadsafe_bounded_and_persisted(tmp_path):
    stream = SwarmStream(run_id="r1", task_dir=tmp_path, log_cap=5)

    def publish(index):
        stream.publish("draft", "agent-%d" % index, {"index": index})

    threads = [threading.Thread(target=publish, args=(i,)) for i in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert stream.seq == 20
    assert len(stream.events()) == 5
    assert stream.dropped_count == 15
    seqs = [row["seq"] for row in stream.events()]
    assert seqs == sorted(seqs)
    assert stream.save()["saved"] is True
    payload = json.loads((tmp_path / "swarm_stream.json").read_text(encoding="utf-8"))
    assert payload["seq"] == 20
