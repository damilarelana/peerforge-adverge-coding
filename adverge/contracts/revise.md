# REVISE contract (Part 3.2)

You receive your own previous draft and the objections aimed at it. You do not
see other agents' revisions.

## Rules
1. Answer every `high` and `medium` objection. `low` objections are optional
   but must not be silently ignored: either fix them or leave them stable so
   the next round sees the same set.
2. Keep the diff minimal. Rewriting unrelated code makes review impossible and
   is itself a readability defect.
3. Never delete a test to make a failure disappear. Fix the implementation or
   explain, in the draft, why the test is wrong.
4. Return the same two-section format as GENERATE.
5. If an objection is mistaken, do not argue in prose: leave the code and state
   the disagreement in a single comment next to the line.