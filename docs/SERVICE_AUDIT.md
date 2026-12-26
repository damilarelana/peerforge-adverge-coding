# Service and toolchain audit — coding

## Service

| unit | user | port | app path | state |
|---|---|---|---|---|
| `peerforge-adverge-coding.service` | `peerforge` | 8765 | `/opt/peerforge-adverge-coding` | enabled + active |
| `peerforge-autosim.service` + provision unit | `peerforge`/`root` | 8795 | `/opt/peerforge-autosim` | enabled by research package; coding postinst enables/starts when present |
| `peerforge-rocq4all.service` + provision unit | `peerforge`/`root` | 8796 | `/opt/rocq4all` | enabled by research package; coding postinst enables/starts when present |

The unit uses `ProtectSystem=strict`, `ProtectHome=read-only`, private tmp and
an explicit writable state root. The installed payload under
`/opt/peerforge-adverge-coding` is root-owned/readable and is not in
`ReadWritePaths`.

## Writable paths

- `/var/lib/peerforge-adverge-coding` (tasks, ledger, knowledge, memory,
  provider records and config live here; owned by `peerforge`)

The service needs no Lean, Manim or Playwright path; no research-only toolchain
is injected into this unit.

## Segmented paths

The app path is coding-specific (`/opt/peerforge-adverge-coding`); no generic
`/opt/peerforge` tool path is used by the service. The shared Ollama endpoint is
the only cross-app dependency.

## Shared auto-provisioned workflow services

`peerforge-adverge` is in `Recommends` (apt installs recommends by default). It
owns the pinned auto-provisioners for AutoSim and Rocq4All; coding's postinst
enables/starts any shared provision/service units that are installed and never
fails when the research package is absent. Both runtimes are downloaded/built
on demand into root-owned `/opt`, with state under `/var/lib/peerforge-*`.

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
