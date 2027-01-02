"""The local task classifier: subject, intent, brief, and the keyword floor."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def _repo_root(fallback_depth: int):
    _file = Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file():
            return _candidate
    return _file.parents[fallback_depth]


ROOT = _repo_root(1)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.phases import query_understanding as q  # noqa: E402

CONFIG = json.loads((ROOT / "adverge" / "config.json").read_text(encoding="utf-8"))


def _block():
    value = dict(CONFIG["query_understanding"])
    value["enabled"] = True
    return value


def test_the_deterministic_floor_names_a_medical_subject(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "off")
    result = q.understand("build a medical device animation for a clinic",
                          {"query_understanding": _block()})
    assert result["subject"] == "biomedical"
    assert result["subject_medical"] is True
    assert result["subject_source"] == "keyword"
    assert result["method"] == "keyword"


def test_a_general_subject_is_filled_by_the_model(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "on")
    domains = _block()["domains"]
    candidate = domains[1]
    monkeypatch.setattr(q, "_ask_local", lambda question, block, known, config=None: {
        "answer": {"domain": candidate, "intent": "creative", "coverage":
                   "focused", "ambiguous": False, "confidence": 0.8,
                   "senses": [], "reason": "a creative brief"},
        "decision": {"model": "fake", "provider": "test", "attempts": []},
    })
    monkeypatch.setattr(q, "probe_medical", lambda question, block: {
        "answer": "no", "confidence": 0.9, "status": "ok"})
    result = q.understand("storyboard a cartoon", {"query_understanding": _block()})
    assert result["subject"] == candidate
    assert result["intent"] == "creative"
    assert result["subject_source"] == "model"


def test_a_positive_keyword_subject_is_not_overruled(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "on")
    candidate = _block()["domains"][1]
    monkeypatch.setattr(q, "_ask_local", lambda question, block, known, config=None: {
        "answer": {"domain": candidate, "intent": "creative", "coverage":
                   "focused", "ambiguous": False, "confidence": 0.9,
                   "senses": [], "reason": ""},
        "decision": {"model": "fake", "provider": "test", "attempts": []},
    })
    monkeypatch.setattr(q, "probe_medical", lambda question, block: {})
    result = q.understand("medical device animation", {"query_understanding": _block()})
    assert result["subject"] == "biomedical"


def test_the_binary_probe_can_mark_a_medical_subject(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "on")
    monkeypatch.setattr(q, "_ask_local", lambda question, block, known, config=None: {
        "answer": None, "decision": {"attempts": []}})
    monkeypatch.setattr(q, "probe_medical", lambda question, block: {
        "answer": "yes", "confidence": 0.96, "status": "ok"})
    result = q.understand("summary of the Garou versus Saitama fight",
                          {"query_understanding": _block()})
    assert result["subject_medical"] is True


def test_the_brief_names_the_subject_without_the_request_frame(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "off")
    result = q.understand(
        "please give me a short summary of the Garou versus Saitama fight",
        {"query_understanding": _block()})
    assert result["brief"]["search_query"].lower().startswith("garou")
    assert "garou" in [x.lower() for x in result["brief"]["entities"]]
    assert result["brief"]["intent"] == result["intent"]


def test_an_off_vocabulary_domain_keeps_the_usable_read():
    from adverge.phases import decision_models as dm

    domains = list(_block()["domains"])
    payload = json.dumps({
        "domain": "math", "intent": "explanation", "coverage": "broad",
        "ambiguous": False, "confidence": 1.0, "senses": [],
        "reason": "A proof about integers."})
    answer = dm.parse_answer(payload, domains)
    assert answer is not None
    assert answer["domain"] == "general"
    assert answer["domain_unknown"] == "math"
    assert answer["intent"] == "explanation"


def test_the_workflow_model_answers_before_the_local_chain(monkeypatch):
    """The understanding runs on the AC mode's own model when configured."""
    from adverge.inference import chat
    from adverge.phases import decision_models as dm

    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "on")
    seen = {}

    def fake_record(config):
        return ({"id": "p1", "base_url": "http://127.0.0.1:1", "model": "m1"},
                "p1", "m1", "key")

    def fake_complete(record, prompt, **kw):
        seen["kw"] = kw
        return {"text": '{"domain": "software", "intent": "code", '
                        '"coverage": "focused", "confidence": 0.9, '
                        '"ambiguous": false, "senses": [], "reason": "a program", '
                        '"executor": "code"}', "model": "m1"}

    monkeypatch.setattr(dm, "_workflow_record", fake_record)
    monkeypatch.setattr(chat, "complete", fake_complete)
    monkeypatch.setattr(dm, "_call_ollama",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("local chain used")))

    block = dict(_block())
    block["use_workflow_model"] = True
    result = q.understand("write a python parser", {"query_understanding": block})
    assert result["method"] == "decision_model"
    assert result["decision"]["harness"] == "workflow"
    assert result["executor"] == "code"
    assert seen["kw"]["json_object"] is True


def test_the_workflow_model_is_opt_in(monkeypatch):
    """A config without the key keeps the local-only chain (old behaviour)."""
    from adverge.phases import decision_models as dm

    monkeypatch.setattr(dm, "_workflow_record",
                        lambda config: ({"id": "p1"}, "p1", "m", "k"))
    calls = []
    monkeypatch.setattr(dm, "_call_ollama",
                        lambda *a, **k: (calls.append(1) or (
                            '{"domain": "software", "intent": "code", "coverage": '
                            '"focused", "confidence": 0.7, "ambiguous": false, '
                            '"senses": [], "reason": "x"}', "ok", "")))
    result = dm.classify("write a parser", {"models": [{"id": "m", "rank": 1}]},
                         ["software", "general"], config={"query_understanding": {}})
    assert result["answer"]["method"] == "decision_model"
    assert all(row.get("harness") != "workflow" for row in result["attempts"])
    assert calls


def test_the_executor_floor_reads_the_wording_without_a_model():
    off = {"query_understanding": dict(_block(), enabled=False)}
    sim = q.understand("simulate a damped travelling wave", off)
    assert sim["executor"] == "simulation"
    assert sim["executor_source"] == "keyword"
    code = q.understand("write a python parser for CSV", off)
    assert code["executor"] == "code"
    assert q.understand("explain the sum of two odd integers", off)["executor"] == "research"


def test_the_executor_floor_beats_a_model_that_misreads_it(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "on")
    monkeypatch.setattr(q, "_ask_local",
                        lambda question, block, known, config=None: {
                            "answer": {"domain": "software", "intent": "code",
                                       "coverage": "focused", "executor": "code",
                                       "ambiguous": False, "confidence": 0.8,
                                       "senses": [], "reason": "x"},
                            "decision": {}})
    monkeypatch.setattr(q, "probe_medical", lambda question, block: {})
    result = q.understand("simulate a damped wave from these measurements",
                          {"query_understanding": _block()})
    assert result["executor"] == "simulation"
    assert result["executor_source"] == "keyword"


def test_short_keywords_match_whole_words_only():
    block = {"subject_keywords": {
        "machine_learning": ["ai"],
        "humanities": ["art"],
    }}
    assert q._subject_by_keywords("air quality monitoring", block) == "general"
    assert q._subject_by_keywords("write an article about flowers", block) == "general"
    assert q._subject_by_keywords("AI model safety", block) == "machine_learning"
    assert q._subject_by_keywords("art history", block) == "humanities"


def test_every_domain_has_a_keyword_rule():
    block = _block()
    assert set(block["domains"]) - {"general"} <= set(block["subject_keywords"])


def test_business_and_language_keywords_work_on_the_floor(monkeypatch):
    monkeypatch.setenv("PEERFORGE_QUERY_UNDERSTANDING", "off")
    block = {"query_understanding": _block()}
    assert q.understand("pricing strategy for a startup", block)["subject"] == "business"
    assert q.understand("typescript type safety", block)["subject"] == "software"
