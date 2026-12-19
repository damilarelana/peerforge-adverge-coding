"""The coding memory index reaches the prompt through the spec's loader."""

from __future__ import annotations

from pathlib import Path

from adverge.phases.agent_spawner import MEMORY_MARKER, _with_memory
from adverge.subsystems.selective_memory_loader import SelectiveMemoryLoader


def _memory_dir(root: Path) -> Path:
    directory = root / "adverge" / "memory"
    directory.mkdir(parents=True)
    (directory / "MEMORY_INDEX.yaml").write_text(
        "version: 1\nentries:\n"
        "  - id: mem-001\n"
        "    title: the run strip owns the final output action\n"
        "    category: ui\n"
        "    confidence: 0.99\n"
        "    state: accepted\n"
        "    tags: run strip final output\n"
        "    text: Render View final output from the shared strip.\n"
        "  - id: mem-002\n"
        "    title: old run strip\n"
        "    category: ui\n"
        "    confidence: 0.99\n"
        "    state: superseded\n"
        "    tags: run strip\n"
        "    text: This was replaced.\n"
        "  - id: mem-003\n"
        "    title: low confidence\n"
        "    category: ui\n"
        "    confidence: 0.1\n"
        "    state: accepted\n"
        "    tags: run strip\n"
        "    text: Not strong enough to carry.\n",
        encoding="utf-8",
    )
    return directory


def test_the_loader_carries_only_relevant_accepted_notes(tmp_path):
    directory = _memory_dir(tmp_path)
    text = SelectiveMemoryLoader(directory).load_for_task(
        "the run strip final output action")
    assert "Render View final output" in text
    assert "This was replaced" not in text
    assert "Not strong enough" not in text
    assert "MEMORY_INDEX.yaml" in text


def test_a_category_filter_excludes_a_foreign_note(tmp_path):
    directory = _memory_dir(tmp_path)
    text = SelectiveMemoryLoader(directory).load_for_task(
        "the run strip final output action", category="security")
    assert "Render View final output" not in text


def test_memory_context_is_carried_once_and_fenced(tmp_path):
    task_dir = tmp_path / "tasks" / "t1"
    task_dir.mkdir(parents=True)
    (task_dir / "memory_context.txt").write_text(
        "<!-- MEMORY_INDEX.yaml -->\n- [accepted] a note", encoding="utf-8")
    prompt = "Do the task."
    once = _with_memory(prompt, task_dir)
    assert MEMORY_MARKER in once
    assert "<<<UNTRUSTED repository memory>>>" in once
    assert "<<<END UNTRUSTED>>>" in once
    assert _with_memory(once, task_dir) == once


def test_absent_memory_context_changes_no_prompt(tmp_path):
    assert _with_memory("Do the task.", tmp_path) == "Do the task."
