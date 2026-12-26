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

## Boundaries

- Live metadata lookup requires network access; use `--offline` for deterministic local checks.
- PDF bounding boxes are produced only for `.pdf` cells; other formats carry file/row/column provenance.
- The model judge is optional and never fabricates a quote or value.
