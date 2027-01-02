# Literature provenance: citation audit and dataset curation

The coding application carries the same portable `adverge.literature` engine used by the research suite, focused on **evidence reports and benchmark/eval datasets**.

## What it does

- **Citation audit** extracts references and attributed in-text claims from Markdown, text, DOCX and PDF reports, verifies bibliographic fields against Crossref/OpenAlex (or offline), and indexes local/open-access full text by `[section, paragraph, sentence]`.
- **Dataset curation** takes a schema-first dataset definition, parses CSV/TSV/XLSX/PDF/DOCX/JSON/text inputs, and preserves each extracted value's source file, sheet/row/column, PDF bounding box (for PDF only) and verified verbatim quote. Unverified or missing values remain explicit warnings, never invented values.
- **Evidence rule**: an optional model judge may return only a verdict and coordinates; verbatim quotes always come from the resolved local index or source cell. `UNVERIFIED`, `NO_FULLTEXT`, `INCONCLUSIVE` and `SKIPPED` stay explicit.

## Surfaces

- CLI: `adverge literature check <report>`, `curate --schema <schema.json> <source...>`, `validate --schema`, `list`, `show`, `status`.
- Service API (API key/session protected): `GET /api/v3/literature/status`, `GET /api/v3/literature/citations/list`, `GET /api/v3/literature/datasets/list`, `POST /api/v3/literature/citations/{check,get}`, `POST /api/v3/literature/datasets/{curate,get}`. Uploads are base64 JSON files bounded by the shared handler; callers never pass arbitrary filesystem paths.
- State: bounded to the latest 100 runs per kind under the product state root (`ADVERGE_STATE_DIR/literature`, or `PF_LITERATURE_ROOT` when set).

## Workflow

1. Check the report or evidence dossier before promotion:
   `adverge literature check report.md`.
2. Curate benchmark/evaluation tables with an explicit schema and inspect warnings for missing or unverified cells:
   `adverge literature curate --schema eval_schema.json evals/`.
3. Keep the resulting JSON artifact next to the report or eval record; the API list/get endpoints page back saved runs.

## Reliability

- A cited DOI that resolves to an unrelated work still triggers a title search;
  a wrong DOI is reported as `MAJOR_INCONSISTENCY` with a `DOI differs` note
  against the correct `matched_record`.
- Non-paper classification (dataset/software/blog/website/documentation) uses
  venue and URL evidence, not title keywords, so an article about a database is
  still verified.
- Reference parsing accepts author-year and trailing-year citations, strips
  `DOI:` labels from pages, and stops the bibliography at the next Markdown
  heading.
- Reference author matching accepts trailing initials without a comma
  (`Boiko DA`, `Wang Q.`, `Navarro-Vázquez A.`), Crossref `article-number`
  fills missing pages, and peer-review/decision records are excluded from
  title-search candidates. Transient network/429/5xx failures retry three times
  before `UNVERIFIED`; entries missing metadata available from the matched
  record are flagged `MINOR_INCONSISTENCY`.
- Adversarial critic lanes retry truncated or non-JSON replies (up to five
  attempts with a strict-JSON reminder and raised temperature, plus one
  review-layer retry) so a malformed reply does not drop a lane from 3/3.

## Stage-scoped repair

`adverge/literature/repair.py` routes citation-audit, dataset-curation and
adversarial findings to the owning stage (`dataset`, `references`,
`integrity_screen`, `claims`), builds a stage packet with the task/contract,
canonical upstream evidence, the stage's original output and structured
problems + suggested solutions, and re-enters only that stage. Untouched stages
stay byte-identical; each revision keeps one lineage (parent/child hashes,
resolved/new/persistent tickets, changed stages) and stops on PASS, no progress
or a repeated artifact hash. Reference entries render from the audit's matched
record (unverified entries end with `UNVERIFIED (metadata unconfirmed).` and
withhold DOI URLs), dataset quotes upgrade to verbatim row slices without
touching values, and integrity indicators (GRIM with printed scale, duplicates,
p-value clustering, unverifiable references, itemized unsupported attributions,
row-citation support, raw-data absence) are computed deterministically.
`route_adversarial_report` also accepts optional `default_stage` and
`stage_map` so a pipeline can route generic findings to its own owning stage id;
deterministic, security and provenance findings still escalate.

**Automatic pipeline wiring.** `run_pipeline` calls
`adverge/pipeline/gate_repair.py` after a blocking workflow-gate receipt. The
reviewed final artifact (including `final/stage_output.md`) routes findings to
the owning `revise` stage via `adverge/pipeline/stage_owner.py`, which re-enters
`adverge.phases.model_revise.revise` with the original output and structured
tickets (problem, clause, evidence, suggested solution), rewrites only that
artifact, re-runs the gate in bounded rounds (default 2; config
`adversarial_gate.repair.max_rounds`, opt-out `repair.enabled: false`), records
`repair_lineage.json`, and restores the best revision or keeps the block on
no progress/escalation. Findings stay fail-closed for security, deterministic
vetoes and unavailable critic lanes.

Repair lineage records also carry a `claim_ledger` (claim status vocabulary and
provenance closure) and receipt-bound `retractions` for rejected stage
candidates. Retractions use structured reason codes plus executable evidence
receipts; free-form causal narratives are rejected.

## Boundaries

- Live metadata lookup requires network access; use `--offline` for deterministic local checks.
- PDF bounding boxes are produced only for `.pdf` cells; other formats carry file/row/column provenance.
- The model judge is optional and never fabricates a quote or value.
