"""Charts, diagrams, particles, calibration, arena, audits, sentinel."""
from __future__ import annotations

import pytest

from adverge.subsystems.axelrod_arena import (always, grim_trigger, play,
                                              tit_for_tat, tournament)
from adverge.subsystems.diagram_design import Node, crosses, layer
from adverge.subsystems.graphify_diagram import ident, mermaid, validate
from adverge.subsystems.jev_calibration import Prediction, calibration
from adverge.subsystems.lieflat_charts import Series, as_text, build
from adverge.subsystems.lieflat_charts_diagram import assert_safe, bar_chart
from adverge.subsystems.particle_filter import Filter
from adverge.subsystems.ponytail_audit import audit as audit_generality
from adverge.subsystems.sentinel import Sentinel
from adverge.subsystems.tirx_detector import detect, signature


def test_chart_model_validates_and_renders_text():
    chart = build(Series("coverage", [0.8, 0.9, 0.95], unit="ratio"),
                  labels=["a", "b", "c"])
    assert chart["min"] == 0.8 and chart["max"] == 0.95
    assert chart["total"] == 2.65
    text = as_text(chart)
    assert "coverage (ratio)" in text and "#" in text
    with pytest.raises(ValueError):
        build(Series("bad", [0.5, float("nan")]))
    with pytest.raises(ValueError):
        build(Series("empty", []))
    with pytest.raises(ValueError):
        build(Series("x", [1, 2]), labels=["only-one"])


def test_svg_chart_is_escaped_and_safe():
    svg = bar_chart(build(Series("runs", [1, 2]), labels=["a", "<b>"]))
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert "&lt;b&gt;" in svg
    assert assert_safe(svg) is True
    with pytest.raises(ValueError):
        bar_chart({"values": [], "labels": []})


def test_diagram_layering_and_cycles():
    nodes = [Node("a"), Node("b"), Node("c")]
    report = layer(nodes, [("a", "b"), ("b", "c")])
    assert report["ok"] is True
    assert report["depth"] == {"a": 0, "b": 1, "c": 2}
    assert report["layers"][2] == ["c"]
    assert crosses([("a", "c")], report["depth"]) == 1
    cyclic = layer(nodes, [("a", "b"), ("b", "a")])
    assert cyclic["ok"] is False
    unknown = layer(nodes, [("a", "ghost")])
    assert unknown["ok"] is False


def test_mermaid_sanitises_identifiers_and_labels():
    text = mermaid([("a", 'A "quoted"'), ("bad id!", "Bad")],
                   [("a", "bad id!")])
    assert "flowchart LR" in text
    assert 'bad_id["Bad"]' in text
    assert "a --> bad_id" in text
    assert validate(text)["ok"] is True
    assert ident("") == "node"
    assert "'quoted'" in text  # a double quote inside a label becomes a single one
    with pytest.raises(ValueError):
        mermaid([], [], direction="XX")
    assert validate("not a chart")["ok"] is False


def test_particle_filter_normalises_and_resamples():
    particle_filter = Filter(seed=5)
    particle_filter.add("A", 3.0)
    particle_filter.add("B", 1.0)
    normalised = particle_filter.normalise()
    assert [round(row.weight, 2) for row in normalised] == [0.75, 0.25]
    belief = particle_filter.belief()
    assert belief["top"] == "A"
    first = [row.hypothesis for row in particle_filter.resample()]
    assert len(first) == 2
    with pytest.raises(ValueError):
        Filter().add("zero", -1.0)
    empty = Filter()
    empty.add("x", 0.0)
    with pytest.raises(ValueError):
        empty.normalise()


def test_calibration_ece():
    assert calibration([])["ok"] is False
    confident = [Prediction(0.95, correct=(index < 5)) for index in range(10)]
    report = calibration(confident)
    assert report["n"] == 10
    assert report["ece"] > 0.4
    assert report["ok"] is False
    calibrated = [Prediction(0.5, correct=(index % 2 == 0)) for index in range(10)]
    assert calibration(calibrated)["ece"] == 0.0
    with pytest.raises(ValueError):
        Prediction(1.5, True)


def test_arena_matches_and_tournament():
    match = play(tit_for_tat(), always("C"), rounds=10)
    assert match["left_score"] == 30 and match["right_score"] == 30
    assert match["winner"] == "tie"
    beaten = play(grim_trigger(), always("D"), rounds=5)
    assert beaten["right_score"] > beaten["left_score"]
    report = tournament([always("C"), always("D"), tit_for_tat()], rounds=5)
    assert report["winner"] == "always-D"
    assert len(report["matches"]) == 3
    with pytest.raises(ValueError):
        play(always("C"), always("C"), rounds=0)


def test_generality_audit_finds_unused_parameters_and_todos():
    source = ("def f(used, unused):\n"
              "    # TODO: remove the flag\n"
              "    return used\n")
    report = audit_generality(source)
    kinds = {row["kind"] for row in report["findings"]}
    assert kinds == {"unused-parameter", "todo"}
    assert report["count"] == 2
    assert audit_generality("def g(x):\n    return x\n")["ok"] is True
    assert audit_generality("def broken(:\n")["ok"] is False


def test_repetition_detection_and_sentinel_limits():
    calls = [{"tool": "read", "path": "a"}] * 3 + [{"tool": "write", "path": "b"}]
    report = detect(calls, threshold=3)
    assert report["repeated"] is True
    assert report["wasted_calls"] == 2
    assert detect(calls, threshold=4)["repeated"] is False
    assert signature({"a": 1}) == signature({"a": 1})
    with pytest.raises(ValueError):
        detect(calls, threshold=1)

    sentinel = Sentinel(max_seconds=10, max_output_bytes=100)
    with pytest.raises(ValueError):
        sentinel.observe(now=1)
    sentinel.start(100)
    assert sentinel.observe(now=105, output_bytes=50)["state"] == "ok"
    assert sentinel.observe(now=115, output_bytes=1)["state"] == "stalled"
    quick = Sentinel(max_seconds=100, max_output_bytes=10)
    quick.start(0)
    assert quick.observe(now=1, output_bytes=20)["state"] == "runaway"
