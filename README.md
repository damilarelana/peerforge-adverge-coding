# PeerForge Adverge Coding

<img src="docs/user-guide/images/readme-icon.svg" alt="PeerForge Adverge Coding icon" width="72">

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
- **Modes are explicit and bounded.** Nine selectable AC modes (solo, relay, convergence, sidekick, verifier, reviewer, sequential, phased, task-tree) sit beside the Batch/RSI/System capabilities; context and handoff budgets bound what later passes carry, and an unsupported mode is refused by name rather than silently substituted.
- **Verification precedes acceptance.** Deterministic AST, test, build and canary checks, patch-necessity reporting and quality/necessity gates run beside proof obligations. Formal proof acceptance requires kernel-checkable evidence (including `#print axioms` where applicable); Rocq4All is the default fail-closed warm kernel for exported Lean/Rocq proof artifacts, not a claim that every edit is formally proved.
- **Observability builds trust.** Surfaces distinguish measured data from declared or unbuilt capabilities, a missing store is an explicit absence rather than an empty success, and a budget stop is never reported as a completed task.

## Verification direction

Agent swarms hit three reliability limits: human review does not scale, LLM-as-judge is not a deterministic correctness check, and different swarm topologies make acceptance hard to compare. Unverified diversity can produce confident disagreement rather than trust, so the design needs a trust model rather than a bigger judge. The target reuses state-of-the-art formal verification — specification, consistency, soundness and completeness evidence — as the control plane instead of trying to invent one from scratch.

The target design is a **kernel-gated commit boundary**: humans own the specification; agents may explore in any topology; exported formal results are checked by a machine-checked kernel (Rocq4All for Lean/Rocq) before updating trusted state. This build ships deterministic AST/test/build/canary gates, proof obligations with evidence requirements, and the fail-closed Rocq4All proof-kernel path. It does not claim that every code change is formally proved or that the whole coding swarm is kernel-gated today.

The evaluation path is **specify → prove the bridge → kernel-check the result → benchmark**: zero-bypass safety for formal obligations, cost per accepted change against a baseline, and end-to-end speed with fail-fast checks and verified caches. These are proposed measures until their benchmarks run and record results.

## Interfaces — what to expect

| Interface | What you get |
|---|---|
| **Launcher (`coding` / `pf-coding`)** | TUI-first launcher: on an interactive TTY with no arguments it reuses or starts the local loopback service and opens the terminal console. Flags: `--tui`, `--gui`, `--web`, `--serve`, `--service URL`, `--no-start`, `--doctor`, `--once`, `--help`, `--version`. Autostart is user-owned (no sudo), bounded, locked and logged under the user state/cache; the service and runs stay alive after the TUI exits. The generated launchers `coding` and `pf-coding` are identical; the legacy `peerforge-adverge-coding` wrapper keeps its serve default plus `--tui` compatibility. |
| **Web GUI** | Overview, Work, Sources, Review, Runs, Quality, Cost, Settings and a live run composer with stage/utility controls. |
| **Native GUI** | A GTK/WebKit desktop window for the same console and local service; desktop entry **Coding (GUI)** (`coding --gui`). |
| **TUI** | A dependency-free native prompt-first terminal operator console (transcript, persistent bottom composer, compact header/footer, slash/overlay views and on-demand details) for inspection and controlled writes: Work composer/plan/run, live SSE activity with polling fallback, run/agent/artefact detail, review/quality/cost drill-downs, source text/link/file upload, pattern promote, advisory result-card review decisions, local-engine selection, read-only sanitation, and the provider routing overlay (bearer key from `ADVERGE_API_KEY` or the 0600 state key file, with a loopback `pf_console_session` cookie fallback when the installed service key is not readable; desktop entry **Coding (TUI)** (`coding --tui`), `coding --tui`, `pf-coding --tui`, `peerforge-adverge-coding --tui` or `python3 -m adverge.cli tui`; `--once` fixed snapshots; startup auto-restores saved UI state/selected run and auto-reattaches an active run stream). |
| **CLI** | Task runs, doctor, provider checks, research, source/settings utilities and documentation helpers. |

## Feature Overview (Birds-Eye View)

| Feature | What it does | Where to find it |
|---|---|---|
| Adversarial gate | Critics, content, math | CLI; auto gate |
| Gate repair | All findings re-enter stage | Automatic gate |
| Evidence gate | Content + executable math checks | Automatic gate |
| Strategy status | Read-only lead panel | CLI; TUI |
| Lit. provenance | Citation audit + eval tables | CLI; Review |
| Coding modes | Solo, relay, convergence, etc. | Work composer |
| Task tree | Lead/helper board + safety | Task Tree |
| Swarm activity | Bounded activity + map | Runs → Graph |
| Swarm control | Topologies + shared stream | Work composer |
| Context field | Anchors, gists, recall | Task context |
| Verification | AST/test/build gates | Quality; Review |
| Providers | Models, engines, routes | Settings → Providers |
| Mode plan | Roles, calls, cost, stages | Composer; Overview |
| Consoles | TUI-first CLI, GUI, native | App menu; Terminal |
| Console shell | Closable typed inspector | All consoles |
| Runs/exports | Queue, logs, cards, files | Runs; result card |
| Sources | Files, symbols, graphs, inject | Sources; Settings |
| Task planning | Brief, plan, coverage, tools | Composer; run plan |
| Research path | Retrieval, verify, judge | Research; Quality |
| Memory/metrics | Lessons, context, metrics | Memory; Runs |
| Security | Keys, policy, IAM, reroute | Settings; Doctor |
| Data clean | 30-day trash + delete | Settings → Data clean |
| Packaging/UIs | TUI CLI, GUI, native, .deb | Releases |

## User guide

- [Task Tree and coordination](docs/swarm_tasktree.md) · [Study learnings](docs/learnings/swarm-team-scaling-learnings.md) · [Architecture](docs/ARCHITECTURE.md)
- [Interactive guide (HTML)](docs/user-guide/index.html)
- [Guide (PDF)](docs/user-guide/user-guide.pdf)
- [Markdown guide](docs/user-guide/USER-GUIDE.md) · [Generated reference](docs/user-guide/reference.html)

<img src="docs/user-guide/images/readme-user-guide.png" alt="PeerForge Adverge Coding user guide sample page" width="760">

## Architecture

<img src="docs/user-guide/images/readme-architecture.svg" alt="Verification and publication architecture: existing plan/generate/critique/revise loop preserved, Strategy/Publication Co-Lead, gate, stacked verification, stage-owned repair, published vs withheld" width="900">

## Workflow — from task to verified change

<img src="docs/user-guide/images/readme-workflow.svg" alt="Coding workflow from task intake through routing, isolated agent passes, verification, stage-owned repair and final output" width="900">

## Requirements and installation

### System requirements

- **Platform:** Debian/Ubuntu **amd64**, systemd, Python 3.10+. No developer
  checkout, developer virtualenv or host `/home` data is required; other
  architectures and non-systemd hosts are not supported by the packaged units.
- **OS dependencies:** no manual `pip` or `apt` installation is required. The
  `.deb` bundles the pinned Python runtime closure under
  `/opt/peerforge-adverge-coding/site-packages`; `apt` resolves GTK/WebKit,
  ffmpeg, Cairo/Pango and the declared Playwright/Chromium system libraries in
  one transaction.
- **Default-enabled auto-provisioned tooling:** the package installs
  `peerforge-coding-tools-provision.service`; it auto-provisions **Playwright
  1.65.2 + Chromium 159.0.8154.6** (browser revision 1255), **Manim Community
  0.22.1**, **Lean 4.36.0 + Lake**, **Z3 4.15.4**, and **cvc5 1.1.2** into
  root-owned read-only `/opt/peerforge-tools` with `/usr/local/bin` wrappers.
  Every adopted workflow tool is default-enabled; no user opt-in or manual
  installation is required. `Recommends: peerforge-adverge` supplies the shared
  AutoSim and Rocq4All services and their enabled provisioners.
- **Network and offline behaviour:** first provisioning needs network access.
  Offline/failed downloads never fail `dpkg`; the renderer reports a typed
  `unavailable` state and retries on the next boot or with
  `sudo systemctl start peerforge-coding-tools-provision.service`.
- **Credentials and optional limits:** the end user supplies their own provider
  keys/Ollama endpoint; no key is packaged. Lean IR is project-scoped and not a
  global service. Playwright/Chromium may also be installed manually at the
  pinned version; exact links/commands are in
  `docs/installation.md#system-requirements`.
- **Data locations:** installed code is read-only under
  `/opt/peerforge-adverge-coding`; service state is
  `/var/lib/peerforge-adverge-coding`; user run state is
  `$XDG_STATE_HOME/peerforge-adverge-coding` (default
  `~/.local/state/peerforge-adverge-coding`); auto-provisioned tools are
  read-only under `/opt/peerforge-tools`; provider secrets are
  `~/.config/peerforge/secrets.env` (mode 0600) or
  `/etc/peerforge/secrets.env`.
- **Verification boundary:** validated on an installed Debian/Ubuntu host; a
  pristine clean-VM install is the reference deployment target before fleet
  rollout.
- **Install from release:**

1. Download the latest `.deb` and checksum file.
2. Optionally verify with `sha256sum -c`.
3. Install (one transaction; dependencies are resolved automatically):

   ```bash
   sudo apt install ./peerforge-adverge-coding_<version>_amd64.deb
   ```

4. Open **Coding (TUI)** from your applications menu (or run `coding` / `pf-coding` in a terminal), or open **Coding (GUI)** / `coding --gui`. `coding --web` opens the web console; `coding --doctor` reports service, paths and auth source without printing keys. The **Guide** in the app covers setup, providers and troubleshooting.

## Run from source

From the application root:

```bash
python3 -m pip install -r requirements.txt
python3 -m adverge.cli doctor --all
python3 -m adverge.launcher --tui
# or: python3 -m adverge.cli serve ; python3 -m adverge.cli tui
```

Open <http://localhost:8765>.

## Literature provenance

- CLI `adverge literature check|curate|validate|list|show|status` and API routes `/api/v3/literature/*` audit references/claims and curate schema-first datasets.
- Provenance records the source file, row/column or PDF bounding box, and a verbatim verified quote; model judges cannot invent quotes or values.
- See [docs/literature_provenance.md](docs/literature_provenance.md).

## Adversarial code review

- The `.deb` installs `coding-adversarial` (`pf-coding-adversarial`) and exposes `coding adversarial` / `adverge adversarial`; the packaged contract `docs/adversarial_contract.md` loads by default and `--artifact-file` reviews a delivered file without a git checkout.
- Critic lanes follow configured provider mappings (`adversarial`/`workflow`, harness bindings, saved records, active policy), resolve stored id/env-name credentials and `$PEERFORGE_SECRETS`/`~/.config/peerforge/secrets.env`/`/etc/peerforge/secrets.env`/process env, and fall back across usable routes; no external harness command or `/usr/local` install is required. Without a usable provider the result is `NEEDS_REVIEW`, never a fabricated PASS.
- Completed runs automatically receive an adversarial review receipt under the task directory; `FAIL`/`NEEDS_REVIEW` block acceptance with a structured blocker. `--provider off`, `--critic lane=COMMAND` and `ADVERGE_ADVERSARIAL_AUTO=0` remain available; see [docs/adversarial_code_review.md](docs/adversarial_code_review.md).


## Your data and privacy

- Your tasks, sources, generated runs, settings and outputs stay on this computer.
- API keys are stored locally and are never included in the app package.
- Nothing you add is uploaded to this repository.
- Upgrading or reinstalling does not remove your data.
- AI-generated code and reviews may be wrong. Review changes and run your own checks before relying on them.

## Documentation

- Open **Guide** in the app for setup, exact data locations, feature help and troubleshooting.
- Release notes, packages and checksums are on the [Releases](https://github.com/damilarelana/peerforge-adverge-coding/releases) page.
