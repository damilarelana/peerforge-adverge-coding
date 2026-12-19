# PeerForge Adverge Coding

[![Release v9.10.95](https://img.shields.io/badge/release-v9.10.95-2563eb)](https://github.com/damilarelana/peerforge-adverge-coding/releases/latest)
[![Python 3](https://img.shields.io/badge/python-3-3776AB?logo=python&logoColor=white)](#run-from-source)
[![Platform](https://img.shields.io/badge/platform-Linux%20(Debian%20%2F%20Ubuntu)-f59e0b)](#install-from-a-release)
[![Docs](https://img.shields.io/badge/docs-HTML%20%2B%20PDF-0f766e)](#user-guide)
[![Tests](https://img.shields.io/badge/tests-passing-16a34a)](#run-from-source)
[![Local-first](https://img.shields.io/badge/local--first-private%20data-111827)](#your-data-and-privacy)

A local-first multi-agent coding assistant that plans, reviews and verifies changes before you accept them.

It is a **meta-harness for code changes**: it treats harness choice and model choice as separate routing levers, uses selectable adversarial modes to generate, critique and review a change, and requires deterministic verification before acceptance. The aim is confidence per accepted change, not just a lower token price. An efficiency receipt reports cost per accepted/delivered artifact only when usage, pricing and an acceptance verdict are measured; unmeasured values stay marked as `not measured`.

<img src="docs/user-guide/images/readme-console.png" alt="PeerForge Adverge Coding console" width="900">

## Design intent

- **Harness diversity and model diversity are separate levers.** Provider records, harness mappings and mode plans choose which harness and which model perform each stage instead of assuming one route fits every task.
- **Modes are explicit and bounded.** Eight selectable AC modes (solo, relay, convergence, sidekick, verifier, reviewer, sequential, phased) sit beside the Batch/RSI/System capabilities; context and handoff budgets bound what later passes carry, and an unsupported mode is refused by name rather than silently substituted.
- **Verification precedes acceptance.** Deterministic AST, test, build and canary checks, patch-necessity reporting and quality/necessity gates run beside proof obligations. Formal proof acceptance requires kernel-checkable evidence (including `#print axioms` where applicable); Rocq4All is the default fail-closed warm kernel for exported Lean/Rocq proof artifacts, not a claim that every edit is formally proved.
- **Observability builds trust.** Surfaces distinguish measured data from declared or unbuilt capabilities, a missing store is an explicit absence rather than an empty success, and a budget stop is never reported as a completed task.

## Verification direction

Agent swarms hit three reliability limits: human review does not scale, LLM-as-judge is not a deterministic correctness check, and different swarm topologies make acceptance hard to compare. Unverified diversity can produce confident disagreement rather than trust, so the design needs a trust model rather than a bigger judge. The target reuses state-of-the-art formal verification — specification, consistency, soundness and completeness evidence — as the control plane instead of trying to invent one from scratch.

The target design is a **kernel-gated commit boundary**: humans own the specification; agents may explore in any topology; exported formal results are checked by a machine-checked kernel (Rocq4All for Lean/Rocq) before updating trusted state. This build ships deterministic AST/test/build/canary gates, proof obligations with evidence requirements, and the fail-closed Rocq4All proof-kernel path. It does not claim that every code change is formally proved or that the whole coding swarm is kernel-gated today.

The evaluation path is **specify → prove the bridge → kernel-check the result → benchmark**: zero-bypass safety for formal obligations, cost per accepted change against a baseline, and end-to-end speed with fail-fast checks and verified caches. These are proposed measures until their benchmarks run and record results.

## Interfaces — what to expect

| Interface | What you get |
|---|---|
| **Web GUI** | Overview, Work, Sources, Review, Runs, Quality, Cost, Settings and a live run composer with stage/utility controls. |
| **Native GUI** | A GTK/WebKit desktop window for the same console and local service. |
| **TUI** | A read-only terminal launcher for inspection; edits and runs use the web console or CLI. |
| **CLI** | Task runs, doctor, provider checks, research, source/settings utilities and documentation helpers. |

## Feature Overview (Birds-Eye View)

| Feature | What it does | Where to find it |
|---|---|---|
| Multi-agent coding modes | Runs selectable adversarial workflows: solo, relay, convergence, sidekick, verifier, reviewer, sequential and phased, with batch/RSI/System capability modes. | Work composer; CLI `run` |
| Verification and proof gates | Runs deterministic AST, test, build and canary checks, quality/necessity gates, proof obligations and receipted formal checks; Rocq4All is the default warm kernel over exported proofs, AC-mode agnostic and fail-closed. | Review, Quality, Run results |
| Providers and routing | Manages provider records, model lists, local engines, harness bindings, budget-aware routing and AutoSim agent defaults with local API compatibility. | Settings → Providers; Connections |
| Agent plan and mode visibility | Shows the selected mode plan, role pools, expected calls/cost, stage/utility overrides and last-run facts before dispatch. | Work composer; Overview |
| Consoles and surfaces | Provides work, source, review, runs, quality, cost, memory/knowledge, security and observability surfaces in one console. | Web/native GUI |
| Runs, output and exports | Tracks queued/running/completed tasks, live logs, trace/metrics, result cards and an answer-first final-output reader with Markdown/HTML/JSON/PDF exports. | Runs; result card |
| Sources and workspace | Opens a local source workspace with files, symbols/graphs, context injection and an optional design workspace with exact path display. | Sources; Settings |
| Task understanding and local tools | Builds a task brief/plan with tool coverage and offers local document/PDF/code helpers with deterministic checks. | Composer; run plan |
| Measured research path | Supports retrieval, source registry, verifier/critic loops, recall and target metrics, microarchitecture probes and research reports. | Research; Quality |
| Memory, knowledge and observability | Keeps memory/lessons, selective context loading, compaction and knowledge pages, with pinned evidence and health/quality telemetry. | Memory; Quality; Runs |
| Security, policy and resilience | Applies local key storage, typed decisions, policy/IAM checks, kill-switch controls, structured rerouting and harness-bundle checks. | Settings; Security; Doctor |
| Interfaces and installation | Ships the web console, native window, read-only TUI/CLI and Linux `.deb` package with release checksums. | App menu, browser, terminal, Releases |

## User guide

- [Interactive guide (HTML)](docs/user-guide/index.html)
- [Guide (PDF)](docs/user-guide/user-guide.pdf)
- [Markdown guide](docs/user-guide/USER-GUIDE.md) · [Generated reference](docs/user-guide/reference.html)

<img src="docs/user-guide/images/readme-user-guide.png" alt="PeerForge Adverge Coding user guide sample page" width="760">

## Architecture

<img src="docs/user-guide/images/readme-architecture.svg" alt="High-level architecture: console, local service, orchestration engine, verification gates and providers" width="900">

## Workflow — from task to verified change

<img src="docs/user-guide/images/readme-workflow.svg" alt="Coding workflow from task intake through routing, isolated agent passes, verification and final output" width="900">

## Install from a release

Linux `.deb` packages and checksums are published on the [Releases](https://github.com/damilarelana/peerforge-adverge-coding/releases) page.

1. Download the latest `.deb` and checksum file.
2. Optionally verify with `sha256sum -c`.
3. Install:

   ```bash
   sudo dpkg -i peerforge-adverge-coding_<version>_all.deb
   sudo apt-get install -f
   ```

4. Open **PeerForge Adverge Coding** from your applications menu or start the installed service. The **Guide** in the app covers setup, providers and troubleshooting.

## Run from source

From the application root:

```bash
python3 -m pip install -r requirements.txt
python3 -m adverge.cli doctor --all
python3 -m adverge.cli serve
```

Open <http://localhost:8765>.

## Your data and privacy

- Your tasks, sources, generated runs, settings and outputs stay on this computer.
- API keys are stored locally and are never included in the app package.
- Nothing you add is uploaded to this repository.
- Upgrading or reinstalling does not remove your data.
- AI-generated code and reviews may be wrong. Review changes and run your own checks before relying on them.

## Documentation

- Open **Guide** in the app for setup, exact data locations, feature help and troubleshooting.
- Release notes, packages and checksums are on the [Releases](https://github.com/damilarelana/peerforge-adverge-coding/releases) page.
