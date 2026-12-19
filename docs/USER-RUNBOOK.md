# peerforge-adverge-coding — Where things live (user runbook)

Status of the job: the eight-surface rail at the top shell; statusbar cell (live); Runs surface (/runs) for per-task state; Overview artefacts panel. pollMs perf budget is in Settings>Advanced (default 2000); a stalled engine looks like an idle UI — there is no explicit "still alive" pulse.
Results of the last run: surfaced per surface — artefacts + deliverables downloads on the Work surface; Quality surface invariant tables; Cost surface tables. There is no single /results destination yet.
Directive chat: n/a — directives flow through the orchestrator jobs, not a chat. The Help drawer lists topics; Advanced settings>Advanced is the expert config (raw effective-config JSON with expert-notice caveat).

Honesty caveats:
- Only source change this session: compact-density --pf-fs-micro 8.5px->9px (visible only at compact density; matches live spec's explicit 9px elsewhere). ENTIRELY a font-scope change; zero behavioural change.
- Spec fence copies were NOT touched — this repo has no spec fence on shell.css (spec md5s do differ live vs archive because of PART 377; shell.css is not spec-fenced; audit scripts in this repo are advisory, not blocking gates).
- Installed deb (9.10.15) lags repo; dist/peerforge-adverge-coding_9.10.16_*.deb is being built in background — verify before installing; install requires your own approval.
- Gate: scripts/verify_ui_contract.py --strict passes (this change).
