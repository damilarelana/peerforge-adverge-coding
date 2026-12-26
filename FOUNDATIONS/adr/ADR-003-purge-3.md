# ADR-003: remove PURGED-AGENT-3

Status: accepted. Authority: E-PURGE-582.

The agy family identifier is recorded only as a redaction marker. The canonical pool is the ten-agent allowlist in Part 3.1.1; any non-canonical agent id is rejected by validate_pool().
