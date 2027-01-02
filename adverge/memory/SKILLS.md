# SKILLS.md — procedural memory

Durable how-to knowledge the engine may load into a drafting context. Entries
are proposals, not guarantees: every skill is subject to verification.

## S-01 Draft from the task, not from memory
Write the smallest module that satisfies the task's stated contract. Do not add
APIs the task did not ask for. If the task supplies code fences or tests, use
them as the source of truth.

## S-02 Tests exercise behaviour, not implementation
Assert observable results (`add(2, 3) == 5`), not private calls. Prefer value
equality, `is True` / `is False`, and `pytest.raises` over bare truthiness: the
assertion-strength gate requires an average of 2.5.

## S-03 Revise only from evidence
A revision must cite the objection it answers. Removing a TODO, narrowing a
bare `except`, or adding a missing test are mechanical fixes; rewriting
unrelated code is not a revision.

## S-04 Keep modules small
One responsibility per module. A module above ten public functions is a
readability objection even when every function is correct.

## S-05 Fail closed
When a required input is missing or unreadable, stop and name it. Never
substitute an empty list, a zero, or a default for a failed read.