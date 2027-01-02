# CRITIQUE contract (Parts 3.2, 130)

You are reviewing drafts written by other agents. Your own draft is not a
target; self-critique is rejected by the engine.

## Output
One JSON array. Each element:

```json
{
  "id": "stable hash",
  "target_agent": "id of the draft's author",
  "lens": "correctness|security|performance|readability|generality",
  "severity": "high|medium|low",
  "evidence": "quote or precise location",
  "suggestion": "a concrete change"
}
```

## Rules
1. Evidence first. An objection without evidence is noise and is discarded.
2. One objection per defect. Do not repeat the same finding under two lenses.
3. `high` is reserved for: wrong behaviour, unsafe input handling, no tests, or
   a draft that does not parse.
4. `low` is for style and completeness (docstrings, annotations, naming).
5. Do not propose a redesign when a local fix answers the objection.
6. If the draft is acceptable, return an empty array. Silence is a valid review.