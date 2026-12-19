# Service and toolchain audit — coding

## Service

| unit | user | port | app path | state |
|---|---|---|---|---|
| `peerforge-adverge-coding.service` | `peerforge` | 8765 | `/opt/peerforge-adverge-coding` | enabled + active |

The unit uses `ProtectSystem=strict`, `ProtectHome=read-only`, private tmp and
explicit writable paths. App payload is root-owned/readable.

## Writable paths

- `/opt/peerforge-adverge-coding/tasks`
- `/opt/peerforge-adverge-coding/ledger`
- `/opt/peerforge-adverge-coding/adverge/knowledge`
- `/opt/peerforge-adverge-coding/adverge/memory`

All are owned by `peerforge`. The service needs no Lean, Manim or Playwright
path; no research-only toolchain is injected into this unit.

## Segmented paths

The app path is coding-specific (`/opt/peerforge-adverge-coding`); no generic
`/opt/peerforge` tool path is used by the service. The shared Ollama endpoint is
the only cross-app dependency.

## Shared inference dependency

Ollama is the only shared long-running dependency. It runs as `ollama` on
`127.0.0.1:11434`, store `/usr/share/ollama/.ollama/models`. The service users
`peerforge` and `alice` both reach `/api/tags` successfully; no app needs a
per-repo GPU engine.

## Audit commands

```bash
systemctl list-unit-files | grep -E 'peerforge|ollama'
systemctl show <unit> -p User -p Group -p ExecStart -p WorkingDirectory -p Environment
ss -ltnp | grep -E ':(8593|8765|9182|11434)'
```

## Secret handling

`/etc/default/peerforge-deepseek` is root-only (0600), injected with systemd
`EnvironmentFile`; no key is in the repo or logs.
