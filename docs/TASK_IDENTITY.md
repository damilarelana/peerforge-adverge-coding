# Task identity in coding — scan-only

Coding does not ingest arbitrary user documents; its task identity is the
task/workspace path plus the materialised tree. The identity is **scan-only**:
it hashes observed files and repository state for reporting, and does not merge
or rename tasks. This is documented parity with A6/A8/A9; no hidden mutation is
performed by identity inspection.
