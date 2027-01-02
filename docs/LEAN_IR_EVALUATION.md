# Checked-Lean evaluation — coding

**Source:** `pengzhang91/lean-ir-tool`, the IR Tool that renders a Lean
statement into checked English and re-parses it back to Lean so the kernel can
compare the re-rendered proposition with the original type. The pipeline is
generate (export type → select grammar rule → write English) and check (parse
IR → write Lean P′ → kernel proves P′ ≡ P).

## What coding already has

`adverge/proof/proof_adapter.py` is the formal-proof seam. It already refuses to
treat a prover exit code as a verdict: `proved` requires exit 0, no blockers, a
receipt for the main theorem, and a matching expected statement. It records
`state`, `reasons`, `receipt`, `statement_checked` and `statement_matches`.

The gap was the **projection**: `phases/verify.py` collapsed that object to
`proof_all_passed` and discarded the checked-state. A reader could not tell
"the theorem failed" from "the theorem was never checked" or "the receipt is
missing".

## Adopted

The pattern, not the tool: **a checked-state is evidence, not a boolean**. The
verification record now carries

```json
"proof": {
  "required": true,
  "available": true,
  "state": "proved | failed | unverifiable | timeout | spawn_error | not_required",
  "verified": true,
  "statement_checked": true,
  "statement_matches": true,
  "receipt_present": true,
  "reasons": []
}
```

`proof_all_passed` remains for compatibility and is still derived from
`state == "proved" and verified is true`. A missing receipt stays
`unverifiable`, never `proved`.

## Adopted — direct rendering

The final-output canvas names formal code instead of treating it as anonymous
text. A Markdown fence with `lean`, `coq`, `isabelle`, `agda`, `smt2` or `tla`
gets a **Lean 4 / Coq / Isabelle / Agda / SMT-LIB / TLA+** label above the
source, and a deliverable whose extension is `.lean`, `.v`, `.thy`, `.agda`,
`.smt2` or `.tla` is wrapped as a code block rather than dumped as raw text.
A formal file under `final/` or `work/` is shown beside the answer (64 KiB and
8-file bounds), and `final/stage_output.md` is preferred over mtime so a proof
written after the answer cannot replace it.

This is rendering, not translation: the reader shows the formal source as it
was recorded. It does not claim an English gloss, because the IR Tool is not
installed and its round-trip check did not run. A Lean block is honest source;
an unverified paraphrase labelled "checked" would not be.

**Service check (2026-12-11).** The upstream IR Tool was run from a temporary
checkout against its own `examples/first`: `lake build` passed, `reader.py
--write --all` reported **2/2 readings checked**, 1/1 negative control rejected
and 1/1 variant accepted. GF 3.12 came from the upstream Ubuntu 24.04 package;
the host already had Lean 4.36. The tool is project-scoped: it reads a
project-specific `ir.toml`, `Tables/` and compiled Lean project. The local
service wrapper is `scripts/lean_ir_service.py`; it runs that CLI once, caches
`Readings/*.md` by a fingerprint of those inputs, and serves `/health`, `/warm`,
`/pages` and `/page` on loopback. It deliberately has no arbitrary-Lean
endpoint: a request without a configured project is a typed refusal.

## Rejected

- **Lean IR as a local service dependency in every repo.** Four of the five
  repos contain no Lean artifact and no formal claim. Coding has Lean fixtures
  and an optional prover, but the IR tool has no stable local service contract,
  no packaged runtime here, and would add Lean + GF to every install for a
  capability that only a proof run could use.
- **Harness-level wrapping.** Running a translator around every harness call
  would add latency and would imply a proof the harness did not produce. The
  proof seam is the right boundary; a model prompt is not a Lean statement.
- **Interaction-level wrapping across AC modes.** A translated statement does
  not improve debate, convergence, or a harness change; it only helps a human
  read a formal artifact. Coupling it to AC modes would make the mode matrix
  heavier without a checked claim.
- **Workflow-level wrapping.** The workflow already has a verification phase
  and a refusal vocabulary. A second checker outside that phase would create
  two authorities for "verified".
- **Auto-translating ordinary prose.** The tool's guarantee comes from Lean
  checking the round-trip. Without Lean, an English rephrasing is an
  unverified model output and must not be labelled checked.

## What would change the decision

A production Lean artifact in a run, a stable local HTTP/CLI contract for the
tool, and a measured operator need for an English gloss. Direct source rendering
is already in place; an English gloss remains a separate, explicit step. Until
then the existing proof seam is the honest boundary.
