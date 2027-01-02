/* PeerForge Adverge — Part 341 surface: Work (INV-5021).
 *
 * The only surface that submits a run. The AC modes are one select plus the
 * route parameter, never ten independent tab views. The chain mode
 * (swarm_sequential) additionally reads its ordered steps from the sequential
 * status route, because its truth is a chain record, not a phase graph. Live
 * events use the shell's SSE-over-fetch client; polling is the visible fallback.
 *
 * Part 347 §347.5.1: the composer carries a reference row. Adding a reference
 * opens the shared ingest component in place, so the draft is never abandoned
 * and the surface is never unmounted. INV-5056 fixes the row's contents.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;
  var DRAFT_KEY = "pf.work.draft";

  /* Events that mean the run's own state changed. The stream carries work
     events, so the run's status has to be re-read when one of these lands.
     `run_finished` is the event the engine actually emits at the end; it was
     missing, so the last re-read was the FINAL_OUTPUT graph_transition — sent
     before the task row was written as completed. A solo run then showed
     RUNNING and "no output file" until the page was reloaded. */
  var RUN_STATE_EVENTS = /^(run_started|run_blocked|run_failed|run_completed|run_cancelled|run_timeout|run_finished|graph_transition|phase|meta)$/;
  var TERMINAL_EVENTS = /^(run_failed|run_completed|run_cancelled|run_timeout|run_finished)$/;

  function readDraft() {
    try { return global.sessionStorage ? (global.sessionStorage.getItem(DRAFT_KEY) || "") : ""; }
    catch (ignored) { return ""; }
  }
  function writeDraft(value) {
    try { if (global.sessionStorage) global.sessionStorage.setItem(DRAFT_KEY, value); }
    catch (ignored) { /* draft is best-effort */ }
  }
  function clearDraft() {
    try { if (global.sessionStorage) global.sessionStorage.removeItem(DRAFT_KEY); }
    catch (ignored) { /* nothing */ }
  }
  function idempotencyKey() {
    if (global.crypto && typeof global.crypto.randomUUID === "function") return global.crypto.randomUUID();
    return "pf-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  }

  /* Part 350 §350.7 — the ledger, not a JSON dump. Pure so the shape is
   * testable without a run: newest first, five columns, at most 200 rows. */
  function ledgerRows(events, limit) {
    var cap = typeof limit === "number" ? limit : 200;
    return (events || []).slice(-cap).reverse().map(function (event) {
      var e = event || {};
      return {
        time: K.fmtTime(e.timestamp || e.at || e.ts),
        kind: e.kind || e.type || e.event || "system",
        severity: e.severity || (e.level === "error" ? "error" : e.level === "warn" ? "warn" : "info"),
        message: String(e.message || e.msg || e.detail || "").slice(0, 120) || "—",
        ref: e.ref || e.task_id || e.source_id || e.agent || "—",
        raw: e
      };
    });
  }

  /* A step's failure is sometimes a code and a message (the runner records
   * `{code, message}`), never a JS "[object Object]". */
  function errorText(value) {
    if (value === null || value === undefined || value === "") return "—";
    if (typeof value === "string" || typeof value === "number") return String(value);
    if (typeof value === "object") {
      var code = value.code ? String(value.code) : "";
      var message = value.message ? String(value.message) : "";
      if (code && message) return code + ": " + message;
      return code || message || "—";
    }
    return String(value);
  }

  /* v1.5 — the chain mode's ordered record, mapped to the six columns Work
   * shows. Pure: a node harness feeds a payload in and asserts the mapping
   * without a DOM. Unknown facts stay an em dash; no step is invented when the
   * runner recorded none, and the phase graph is never used as a substitute. */
  function sequentialRows(payload) {
    var steps = payload && Array.isArray(payload.steps) ? payload.steps : [];
    return steps.map(function (step) {
      var s = step || {};
      var commit = s.commit === null || s.commit === undefined ? "" : String(s.commit);
      var lift = s.lift;
      return {
        n: s.n === null || s.n === undefined || s.n === "" ? "—" : String(s.n),
        agent: s.agent || "—",
        decision: s.decision || "—",
        commit: commit ? commit.slice(0, 7) : "—",
        lift: typeof lift === "number" ? K.fmtNumber(lift, 2)
          : lift === null || lift === undefined || lift === "" ? "—" : String(lift),
        error: errorText(s.error)
      };
    });
  }

  /* The chain's own words: status, stop reason, winner, spawned and skipped
   * harnesses, and the failure if one is recorded. The status route counts the
   * harnesses (ints) while a fixture may name them (array); both render, and an
   * empty list is "—", never a fabricated zero. */
  function sequentialFacts(payload) {
    function list(value) {
      if (Array.isArray(value)) return value.length ? value.join(", ") : "—";
      if (typeof value === "number") return String(value);
      return "—";
    }
    var p = payload || {};
    var facts = [
      ["Status", p.status || "—"],
      ["Stop reason", p.stop_reason || "—"],
      ["Winner", p.winner || "—"],
      ["Spawned", list(p.spawned_harnesses)],
      ["Skipped", list(p.skipped_harnesses)]
    ];
    if (p.failed_step !== null && p.failed_step !== undefined && p.failed_step !== "") {
      facts.push(["Failed step", String(p.failed_step)]);
    }
    if (p.error) facts.push(["Error", errorText(p.error)]);
    return facts;
  }

  function mount(host, ctx) {
    var route = ctx.route;
    var registry = ctx.registry || PF.registry;
    var alive = true;
    var stream = null;
    var poller = null;
    var state = {
      tab: "summary",
      taskId: null,
      status: null,
      events: [],
      submitting: false,
      starting: false,
      startingAt: null,
      submitError: null,
      cancelNote: null,
      connection: "unknown",
      activeRun: null,
      activeRunId: null,
      activeRunStatus: null,
      activeRunEvents: [],
      activeRunStream: null,
      exportError: null,
      sources: [],
      pickerOpen: false,
      pickerNode: null,
      refsNotice: null,
      artefacts: null,
      artefactsError: null,
      artefactsPending: false,
      artefactsReloaded: null,
      modeFacts: null,
      modeError: null,
      agentPlan: null,
      agentPlanError: null,
      agentPlanLoaded: false,
      stageModes: readStageModes(),
      utility: readUtility(),
      utilityModes: readUtilityModes(),
      recent: [],
      recentError: null,
      recentLoaded: false,
      /* v1.5 chain mode. The record belongs to the runner; this surface only
       * reads it from the sequential status route. */
      sequential: null,
      sequentialError: null,
      sequentialMissing: false,
      sequentialPending: false,
      sequentialLoaded: false,
      sequentialTaskId: null
    };

    var PENDING_KEY = "pf.work.pendingSources";
    var STAGE_MODE_KEY = "pf.work.stageModes";
    var UTILITY_KEY = "pf.work.utility";
    var UTILITY_MODE_KEY = "pf.work.utilityModes";
    var STAGE_MODE_STAGES = ["critique", "revise"];
    var UTILITY_MODE_STAGES = ["query_understanding", "decision_model",
                               "audit", "autosim"];

    function readUtility() {
      try {
        var raw = sessionStorage.getItem(UTILITY_KEY);
        return raw === null ? true : raw === "1";
      } catch (ignored) { return true; }
    }

    function writeUtility(value) {
      try { sessionStorage.setItem(UTILITY_KEY, value ? "1" : "0"); }
      catch (ignored) { /* private mode keeps the in-memory value */ }
    }

    function readUtilityModes() {
      try {
        var raw = JSON.parse(sessionStorage.getItem(UTILITY_MODE_KEY) || "{}");
        return raw && typeof raw === "object" ? raw : {};
      } catch (ignored) { return {}; }
    }

    function writeUtilityModes(value) {
      try { sessionStorage.setItem(UTILITY_MODE_KEY, JSON.stringify(value || {})); }
      catch (ignored) { /* private mode keeps the in-memory value */ }
    }

    function utilityOverrides() {
      var out = {};
      if (state.utility === false) return out;
      UTILITY_MODE_STAGES.forEach(function (stage) {
        var value = state.utilityModes && state.utilityModes[stage];
        if (value) out[stage] = value;
      });
      return out;
    }

    function readStageModes() {
      try {
        var raw = JSON.parse(sessionStorage.getItem(STAGE_MODE_KEY) || "{}");
        return raw && typeof raw === "object" ? raw : {};
      } catch (ignored) { return {}; }
    }

    function writeStageModes(value) {
      try { sessionStorage.setItem(STAGE_MODE_KEY, JSON.stringify(value || {})); }
      catch (ignored) { /* private mode keeps the in-memory value */ }
    }

    function stageOverrides() {
      var out = {};
      STAGE_MODE_STAGES.forEach(function (stage) {
        var value = state.stageModes && state.stageModes[stage];
        if (value) out[stage] = value;
      });
      return out;
    }

    function effectiveStageMode(stage) {
      var value = state.stageModes && state.stageModes[stage];
      return value || (route && route.sub) || "swarm_convergence";
    }

    function modeShape(id) {
      var label = id;
      (registry.MODES || []).forEach(function (mode) {
        if (mode.id === id) label = mode.label;
      });
      var shape = registry.MODE_SHAPES && registry.MODE_SHAPES[id];
      if (id === "swarm_solo") return label + " — deterministic fallback, no model call";
      return label + " — " + (shape || "shape not declared");
    }

    function stageModePreviewText() {
      return "Model calls per stage — " + STAGE_MODE_STAGES.map(function (stage) {
        return stage + ": " + modeShape(effectiveStageMode(stage));
      }).join(" · ") + " · deterministic AST/test/canary gates always run.";
    }

    function stageModeField(modes) {
      var preview = K.el(ctx, "p", {
        cls: "pf-muted pf-micro", "data-testid": "stage-mode-preview",
        text: stageModePreviewText()
      });
      var rows = STAGE_MODE_STAGES.map(function (stage) {
        var select = K.el(ctx, "select", {
          cls: "pf-select", "data-stage-mode": stage,
          "aria-label": stage + " stage mode"
        }, [K.el(ctx, "option", { value: "", text: "inherit global mode" })].concat(
          modes.map(function (mode) {
            return K.el(ctx, "option", { value: mode.id, text: mode.label });
          })));
        select.value = (state.stageModes && state.stageModes[stage]) || "";
        select.addEventListener("change", function () {
          state.stageModes = state.stageModes || {};
          if (select.value) state.stageModes[stage] = select.value;
          else delete state.stageModes[stage];
          writeStageModes(state.stageModes);
          preview.textContent = stageModePreviewText();
        });
        return K.el(ctx, "label", { cls: "pf-row pf-row--between" }, [
          K.el(ctx, "span", { cls: "pf-muted", text: stage }),
          select
        ]);
      });
      var utilityBox = K.el(ctx, "input", {
        type: "checkbox", id: "pf-work-utility"
      }, []);
      utilityBox.checked = !!state.utility;
      var utilityRows = UTILITY_MODE_STAGES.map(function (stage) {
        var select = K.el(ctx, "select", {
          cls: "pf-select", "data-utility-mode": stage,
          "aria-label": "utility " + stage + " mode"
        }, [K.el(ctx, "option", { value: "", text: "inherit utility mode" })].concat(
          modes.map(function (mode) {
            return K.el(ctx, "option", { value: mode.id, text: mode.label });
          })));
        select.value = (state.utilityModes && state.utilityModes[stage]) || "";
        select.disabled = !state.utility;
        select.addEventListener("change", function () {
          state.utilityModes = state.utilityModes || {};
          if (select.value) state.utilityModes[stage] = select.value;
          else delete state.utilityModes[stage];
          writeUtilityModes(state.utilityModes);
        });
        return K.el(ctx, "label", { cls: "pf-row pf-row--between" }, [
          K.el(ctx, "span", { cls: "pf-muted", text: "utility: " + stage }),
          select
        ]);
      });
      utilityBox.addEventListener("change", function () {
        state.utility = !!utilityBox.checked;
        writeUtility(state.utility);
        utilityRows.forEach(function (row) {
          var select = row.querySelector("select");
          if (select) select.disabled = !state.utility;
        });
      });
      var utilityRow = K.el(ctx, "label", {
        cls: "pf-row pf-row--between", for: "pf-work-utility"
      }, [
        K.el(ctx, "span", {
          cls: "pf-muted",
          title: "Off runs query-understanding and helper calls as Swarm · Solo through the mapped harness; on uses the selected mode or utility override.",
          text: "AC for utilities (query understanding, audit, autosim)"
        }),
        utilityBox
      ]);
      var details = K.el(ctx, "details", { cls: "pf-stage-modes" }, [
        K.el(ctx, "summary", { cls: "pf-muted", text: "Stage modes (model layers)" }),
        preview
      ].concat(rows).concat([utilityRow]).concat(utilityRows));
      return details;
    }

    function rowsOf(data) {
      if (Array.isArray(data)) return data;
      if (!data || typeof data !== "object") return [];
      var names = ["items", "sources", "results"];
      for (var i = 0; i < names.length; i += 1) {
        if (Array.isArray(data[names[i]])) return data[names[i]];
      }
      return [];
    }

    function runFromRoute(nextRoute) {
      var query = (nextRoute && nextRoute.query) || {};
      return query.run ? String(query.run) : null;
    }

    /* v1.5 — only the chain mode has an ordered record to read. The route names
     * it while composing; the run's own mode names it once a run is open. */
    function sequentialMode() {
      var routeMode = route && route.sub;
      var statusMode = state.status && state.status.mode;
      return routeMode === "swarm_sequential" || statusMode === "swarm_sequential";
    }

    function resetSequential() {
      state.sequential = null;
      state.sequentialError = null;
      state.sequentialMissing = false;
      state.sequentialPending = false;
      state.sequentialLoaded = false;
      state.sequentialTaskId = null;
    }

    /* The chain record is the runner's, not this surface's: it is read from the
     * status route the runner serves, never rebuilt from the phase graph and
     * never guessed from events. The route answers an idle payload when no
     * sequential run exists, so "no chain recorded" is a fact, not an error. */
    function loadSequential(force) {
      if (!alive) return;
      if (!force && (state.sequentialPending || state.sequentialLoaded)) return;
      state.sequentialPending = true;
      state.sequentialError = null;
      state.sequentialLoaded = true;
      var forTaskId = state.sequentialTaskId = state.taskId;
      var path = "/sequential/status";
      if (state.taskId) path += "?task_id=" + encodeURIComponent(state.taskId);
      K.get(ctx, path).then(function (res) {
        if (!alive) return;
        /* A read that lands after the route moved must not label one run with
         * another run's chain; the render that follows the move will ask again. */
        if (state.taskId !== forTaskId) return;
        state.sequentialPending = false;
        if (res.ok) {
          state.sequential = res.data && typeof res.data === "object" ? res.data : null;
          state.sequentialMissing = false;
          state.sequentialError = state.sequential ? null : { status: 0, error: "not-an-object" };
        } else if (res.status === 404 && forTaskId) {
          /* The route 404s one concrete run only when that run wrote no chain
           * record. That is "no chain recorded", not a transport failure. */
          state.sequential = null;
          state.sequentialMissing = true;
          state.sequentialError = null;
        } else {
          state.sequential = null;
          state.sequentialMissing = false;
          state.sequentialError = { status: res.status || 0, error: res.error || "http" };
        }
        render();
      });
    }

    function closeLive() {
      if (stream) { try { stream.close(); } catch (ignored) { /* nothing */ } stream = null; }
      if (poller) { try { poller.close(); } catch (ignored) { /* nothing */ } poller = null; }
    }

    /* The composer's always-visible strip has two sources: the run this surface
     * started (state.status/state.events) and a run that was already active when
     * the page loaded. The latter is read through the same status route and
     * event stream; it is not a second status projection. */
    function statusIsLive(status) {
      var s = status || {};
      if (s.terminal === true) return false;
      return /^(queued|running|active|in_progress)$/i.test(String(s.status || ""));
    }

    function closeActiveRun() {
      if (state.activeRunStream) {
        try { state.activeRunStream.close(); } catch (ignored) { /* nothing */ }
        state.activeRunStream = null;
      }
      state.activeRun = null;
      state.activeRunId = null;
      state.activeRunStatus = null;
      state.activeRunEvents = [];
    }

    function refreshActiveStatus(id) {
      if (!alive || !id || state.activeRunId !== id) return;
      ctx.api.status(id).then(function (res) {
        if (!alive || state.activeRunId !== id) return;
        if (res.ok) state.activeRunStatus = res.data || {};
        if (!statusIsLive(state.activeRunStatus)) {
          if (state.activeRunStream) {
            try { state.activeRunStream.close(); } catch (ignored) { /* nothing */ }
            state.activeRunStream = null;
          }
        }
        render();
      });
    }

    function startActiveRun(row) {
      var id = row && (row.task_id || row.id);
      if (!id || state.activeRunId === id) return;
      closeActiveRun();
      state.activeRun = row;
      state.activeRunId = String(id);
      state.activeRunStatus = null;
      state.activeRunEvents = [];
      refreshActiveStatus(state.activeRunId);
      if (!ctx.api.streamEvents) { render(); return; }
      state.activeRunStream = ctx.api.streamEvents(state.activeRunId, {
        onEvent: function (event) {
          if (!alive || state.activeRunId !== id) return;
          state.activeRunEvents.push(event || {});
          var kind = String((event && (event.type || event.event)) || "");
          if (RUN_STATE_EVENTS.test(kind) || TERMINAL_EVENTS.test(kind)) {
            refreshActiveStatus(id);
          }
          render();
        },
        onError: function () {
          if (!alive || state.activeRunId !== id) return;
          render();
        }
      });
      render();
    }

    function activeRunFromRows(rows) {
      for (var i = 0; i < rows.length; i += 1) {
        var row = rows[i] || {};
        if (statusIsLive({ status: row.status, terminal: false })) return row;
      }
      return null;
    }


    function openRun(taskId, nextMode) {
      if (!taskId) return;
      var same = state.taskId === taskId;
      state.taskId = taskId;
      if (!same) {
        state.starting = false;
        state.startingAt = null;
        closeActiveRun();
      }
      if (nextMode) route = { sub: nextMode, query: route ? route.query : {} };
      if (!same) {
        closeLive();
        state.events = [];
        state.status = null;
        state.artefacts = null;
        state.artefactsError = null;
        state.artefactsPending = false;
        state.artefactsReloaded = null;
        resetSequential();
      }
      refreshStatus();
      loadArtefacts();
      if (!same) startStream();
    }

    /* A run that has not written its directory yet answers 404 for this read.
     * That is the run being early, not the console being broken, so retry while
     * it is still going and say "not yet" rather than leaving a dead
     * "unavailable" section behind for the rest of the visit. Once the run ends
     * the section is read one last time (see refreshStatus). */
    var TERMINAL_STATES = ["completed", "failed", "cancelled", "blocked", "timeout",
      "error", "winner_selected", "interrupted", "no_improvement", "no_lift"];

    function runIsTerminal() {
      var status = state.status || {};
      if (typeof status.terminal === "boolean") { return status.terminal; }
      return TERMINAL_STATES.indexOf(String(status.status || "")) >= 0;
    }

    function loadArtefacts(attempt) {
      if (!state.taskId) return;
      var tries = typeof attempt === "number" ? attempt : 0;
      K.get(ctx, "/run/" + encodeURIComponent(state.taskId) + "/artefacts").then(function (res) {
        if (!alive) return;
        if (res.ok) {
          state.artefacts = res.data || null;
          state.artefactsError = null;
          state.artefactsPending = false;
          render();
          return;
        }
        if (res.status === 404 && !runIsTerminal() && tries < 5) {
          state.artefactsPending = true;
          state.artefactsError = null;
          render();
          global.setTimeout(function () {
            if (alive) loadArtefacts(tries + 1);
          }, 1500);
          return;
        }
        state.artefactsPending = false;
        state.artefactsError = res;
        state.artefacts = null;
        render();
      });
    }

    /* The right column at Rest is not an empty box: it carries the submit
     * checklist and the last few runs, which is what an operator asks next. */
    function loadRecent(force) {
      if (state.recentLoaded && !force) return;
      state.recentLoaded = true;
      K.get(ctx, "/tasks").then(function (res) {
        if (!alive) return;
        if (!res.ok) { state.recentError = res; state.recent = []; }
        else {
          var rows = res.data;
          if (!Array.isArray(rows)) rows = (res.data && (rows.tasks || rows.items || rows.runs)) || [];
          state.recent = rows.slice(0, 6);
          state.recentError = null;
          /* The strip under the composer must show a run that was already
           * active when this page loaded, not only one submitted here. */
          if (!state.taskId && !state.starting) {
            var active = activeRunFromRows(rows);
            if (active) startActiveRun(active);
            else if (state.activeRunId) closeActiveRun();
          }
        }
        render();
      });
    }

    function composeBand() {
      var facts = state.modeFacts || {};
      var routes = facts.routable !== undefined ? facts.routable : null;
      var total = facts.total !== undefined ? facts.total : null;
      var draft = readDraft();
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      return K.band(ctx, [
        cell("draft", draft.length ? K.fmtNumber(draft.length) : "—",
          "of 20,000 characters", draft.trim() ? "ok" : "warn"),
        cell("references", String(state.sources.length),
          state.sources.length ? "attached" : "optional", "ok"),
        cell("routes", routes === null ? "—" : routes + "/" + total,
          routes === 0 ? "run will not dispatch" : "schedulable",
          routes === 0 ? "fail" : routes === null ? "muted" : routes < total ? "warn" : "ok"),
        cell("recent runs", state.recentLoaded ? String(state.recent.length) : "—",
          state.recentError ? "unavailable" : "from /tasks",
          state.recentError ? "warn" : "ok")
      ], { label: "Composer readiness" });
    }

    function submitChecklist() {
      var warning = routingWarning();
      var filled = readDraft().trim().length > 0;
      var refs = state.sources.length;
      var descriptionRow = K.healthRow(ctx, {
        tone: filled ? "ok" : "warn",
        mark: filled ? "[ok]" : "[—]",
        label: "Task description",
        meta: filled ? readDraft().length + " / 20000 chars" : "required"
      });
      descriptionRow.setAttribute("data-check", "description");
      var referenceRow = K.healthRow(ctx, {
        tone: refs ? "ok" : "neutral",
        mark: refs ? "[ok]" : "[—]",
        label: "Reference material",
        meta: refs ? refs + (refs === 1 ? " item" : " items") : "none attached"
      });
      referenceRow.setAttribute("data-check", "references");
      var routingRow = K.healthRow(ctx, {
        tone: warning ? (warning.blocking ? "fail" : "warn") : "ok",
        mark: warning ? (warning.blocking ? "[FAIL]" : "[warn]") : "[ok]",
        label: "Harness routing",
        meta: warning ? warning.text : "every enabled harness has a route"
      });
      routingRow.setAttribute("data-check", "routing");
      /* The routing rows say every harness has a provider and a model. That is
         true and it is not the whole story: offline, the spawner never calls any
         of them, and a task the deterministic harness cannot synthesise becomes a
         fail-closed stub. Say which engine this console runs before the operator
         spends a submission finding out (Part 371). */
      var facts = state.modeFacts || {};
      var live = String(facts.agent_mode || "offline").toLowerCase() === "http";
      /* "No model is called" is true in two very different consoles: one with no
         usable provider, and one whose providers are ready but which is running
         the offline engine by default. Naming only the mode sent the operator to
         the wrong variable, so the row names whichever one is actually missing. */
      var providers = facts.providers || {};
      var ready = Number(providers.ready || 0);
      var missing = Array.isArray(providers.missing_keys) ? providers.missing_keys : [];
      var missingText = missing.length
        ? "set " + missing.slice(0, 2).join(" or ")
          + (missing.length > 2 ? " (and " + (missing.length - 2) + " more)" : "")
        : "";
      var engineRow = K.healthRow(ctx, {
        tone: live ? "ok" : "warn",
        mark: live ? "[ok]" : "[warn]",
        label: "Engine",
        meta: live ? "live — the route answers"
          : ready
            ? "offline — no model is called; a provider is ready, set ADVERGE_AGENT_MODE=http"
            : "offline — no model is called; no provider key"
              + (missingText ? " — " + missingText : "")
      });
      engineRow.setAttribute("data-check", "engine");
      engineRow.setAttribute("title", live
        ? "ADVERGE_AGENT_MODE=http: each agent turn goes to its routed provider."
        : ready
          ? "ADVERGE_AGENT_MODE is not \"http\", so the routes below never ask a model. "
            + String(ready) + " of " + String(providers.total || 0) + " providers ready: "
            + "set ADVERGE_AGENT_MODE=http and restart."
          : "No provider record can answer: " + (missingText || "add a provider record")
            + ". ADVERGE_AGENT_MODE is not \"http\" either, so no model is called.");
      var rows = [descriptionRow, referenceRow, routingRow, engineRow];
      return K.region(ctx, {
        key: "submit-checklist",
        label: "SUBMIT CHECKLIST",
        count: "4 facts",
        purpose: "What the engine will read before it dispatches this task.",
        body: K.el(ctx, "div", { cls: "pf-health" }, rows),
        footer: "Offline, the engine writes deterministic drafts and no model is called; "
          + "a missing reference is not an error, it changes what the agents can ground "
          + "their answer in."
      });
    }

    function recentRegion() {
      if (state.recentError) {
        return K.region(ctx, {
          key: "recent-runs", label: "RECENT RUNS", count: "unavailable",
          purpose: "The last runs this engine recorded.",
          body: K.error(ctx, state.recentError, "/tasks", loadRecent, { flat: true })
        });
      }
      if (!state.recent.length) {
        return K.region(ctx, {
          key: "recent-runs", label: "RECENT RUNS", count: "none",
          purpose: "The last runs this engine recorded.",
          body: K.empty(ctx, state.recentLoaded ? "No runs recorded yet." : "Reading the run list…")
        });
      }
      return K.region(ctx, {
        key: "recent-runs",
        label: "RECENT RUNS",
        count: "last " + state.recent.length,
        purpose: "Open a run to read its phases, events, and files.",
        body: K.table(ctx, [
          { key: "task_id", label: "Run", node: function (row) {
              var id = row.task_id || row.id || "";
              return K.el(ctx, "a", {
                href: "#/work/" + encodeURIComponent(
                  registry.modeRoute(row.mode) || "swarm_convergence") + "?run=" + encodeURIComponent(id),
                cls: "pf-truncate",
                text: String(id).slice(0, 12)
              });
            } },
          { key: "status", label: "Status", node: function (row) {
              return K.badge(ctx, row.status || "unknown", K.statusKind(row.status));
            } },
          { key: "cost", label: "Cost", align: "right", format: function (row) {
              return typeof row.cost_usd === "number" ? K.fmtMoney(row.cost_usd) : "—";
            } }
        ], state.recent, { caption: "Recent runs" }),
        footer: "Source: /tasks; counts are the recorded ledger, not an estimate."
      });
    }

    function routingRegion() {
      var facts = state.modeFacts;
      if (!facts || !facts.statuses) {
        return K.region(ctx, {
          key: "work-routing", label: "HARNESS ROUTING", count: "unavailable",
          purpose: "Which harness the engine will try, and why it may not be schedulable.",
          body: K.empty(ctx, state.modeError
            ? "Routing status could not be read."
            : "Reading harness routes…")
        });
      }
      var ids = Object.keys(facts.statuses);
      var rows = ids.map(function (id) {
        var s = facts.statuses[id] || {};
        return {
          id: id,
          provider: s.route_provider || "—",
          model: s.route_model || "—",
          key: s.key_state || "—",
          schedulable: s.schedulable ? "yes" : "no",
          reason: s.last_error || (s.schedulable ? "—" : "not schedulable"),
          raw: s
        };
      });
      var blocked = rows.filter(function (row) { return row.schedulable === "no"; }).length;
      return K.region(ctx, {
        key: "work-routing",
        label: "HARNESS ROUTING",
        count: (facts.routable || 0) + "/" + (facts.total || 0) + " schedulable",
        purpose: "Every harness the engine may dispatch, its route, and the measured reason it is blocked.",
        body: K.table(ctx, [
          { key: "id", label: "Harness" },
          { key: "provider", label: "Provider" },
          { key: "model", label: "Model" },
          { key: "key", label: "Key", node: function (row) {
              var tone = row.raw.key_state === "present" ? "ok"
                : row.raw.key_required && row.raw.key_state === "missing" ? "fail" : "muted";
              return K.badge(ctx, row.key, tone);
            } },
          { key: "schedulable", label: "Route", node: function (row) {
              return K.badge(ctx, row.schedulable === "yes" ? "routable" : "blocked",
                row.schedulable === "yes" ? "ok" : "fail");
            } },
          { key: "reason", label: "Reason" }
        ], rows, { caption: "Harness routes", dense: true }),
        footer: blocked
          ? blocked + " " + ctx.dom.plural(blocked, "harness is", "harnesses are") +
            " blocked; a run still dispatches to the rest."
          : "Every enabled harness is routable."
      });
    }

    /* Part 349 §349.5.5 — the composer restates a run-blocking fact at Rest.
     * In offline mode keys are not required, so the warning is not raised for
     * a missing key that the engine would never read. */
    function loadModeFacts() {
      K.get(ctx, "/settings/harness-status").then(function (res) {
        if (!alive) return;
        state.modeFacts = res.ok ? (res.data || null) : null;
        state.modeError = res.ok ? null : res;
        render();
      });
    }

    /* AG5 — the composer shows only the compact plan summary and links to the
     * Agents editor. It never duplicates the editor and never writes a plan. */
    function loadAgentPlan() {
      if (state.agentPlanLoaded) return;
      K.get(ctx, "/agent-plan").then(function (res) {
        if (!alive) return;
        state.agentPlanLoaded = true;
        state.agentPlan = res.ok ? (res.data || null) : null;
        state.agentPlanError = res.ok ? null : res;
        render();
      });
    }

    function planSummary(modeId) {
      if (state.agentPlanError) return "Plan agents · unavailable";
      if (!state.agentPlan) return "Plan agents · loading";
      var plan = null;
      (state.agentPlan.modes || []).forEach(function (row) {
        if (row.mode === modeId) plan = row;
      });
      if (!plan) return "Plan agents · no saved plan";
      var selected = plan.selected || [];
      var bits = [selected.length + (selected.length === 1 ? " agent" : " agents")];
      if (plan.sequence && plan.sequence.length) bits.push("sequence " + plan.sequence.join(" → "));
      else if (selected.length) bits.push(selected.join(" → "));
      bits.push(plan.source === "mode-default" ? "saved default"
        : plan.source === "session-override" ? "override" : "defaults");
      return bits.join(" · ");
    }

    function routingWarning() {
      var facts = state.modeFacts;
      if (!facts || !facts.statuses) return null;
      var ids = Object.keys(facts.statuses);
      if (!ids.length) return null;
      var blocked = ids.filter(function (id) {
        var row = facts.statuses[id] || {};
        return row.schedulable !== true;
      });
      if (!blocked.length) return null;
      if (blocked.length === ids.length) {
        return { blocking: true, text: "No harness has a route; fix it in Providers & routing." };
      }
      return {
        blocking: false,
        text: blocked.length + " of " + ids.length +
          " harnesses are not schedulable; the run will use the other " +
          (ids.length - blocked.length) + "."
      };
    }

    function addSource(id, title, status) {
      if (!id) return;
      var present = state.sources.some(function (s) { return s.id === id; });
      if (present) return;
      if (state.sources.length >= 8) {
        state.refsNotice = "Eight references is the per-run limit; remove one to add another.";
        return;
      }
      state.sources.push({ id: id, title: title || id, status: status || "ready" });
      state.refsNotice = null;
      state.pickerNode = null;
    }

    function removeSource(id) {
      state.sources = state.sources.filter(function (s) { return s.id !== id; });
      state.refsNotice = null;
      state.pickerNode = null;
    }

    /* The library's "Add to Work" hands over through sessionStorage so the two
     * surfaces need no shared object; the key is read once and cleared. */
    function hydratePending() {
      var raw = null;
      try { raw = global.sessionStorage ? global.sessionStorage.getItem(PENDING_KEY) : null; }
      catch (ignored) { raw = null; }
      if (!raw) return;
      try { global.sessionStorage.removeItem(PENDING_KEY); } catch (ignored) { /* nothing */ }
      var ids = [];
      try { ids = JSON.parse(raw) || []; } catch (ignored) { ids = []; }
      ids.slice(0, 8).forEach(function (id) {
        K.get(ctx, "/sources/" + encodeURIComponent(id)).then(function (res) {
          if (!alive || !res.ok) return;
          var item = res.data || {};
          addSource(item.id || id, item.title || item.name || id, item.status);
          render();
        });
      });
    }

    function modeLabel(id) {
      var canonical = registry.modeRoute ? (registry.modeRoute(id) || id) : id;
      var modes = registry.MODES || [];
      for (var i = 0; i < modes.length; i += 1) if (modes[i].id === canonical) return modes[i].label;
      return canonical || "unknown";
    }

    function eventsList() {
      if (!state.events.length) return K.empty(ctx, "No live events yet.");
      return K.el(ctx, "ol", { cls: "pf-stack", "data-testid": "run-events" }, state.events.slice(-40).map(function (event) {
        var type = event.type || event.event || "event";
        var at = event.timestamp || event.at || event.ts;
        return K.el(ctx, "li", { cls: "pf-row" }, [
          K.badge(ctx, type, K.statusKind(type)),
          K.el(ctx, "span", { cls: "pf-muted", text: K.fmtTime(at) }),
          K.el(ctx, "span", { cls: "pf-truncate", text: JSON.stringify(event).slice(0, 240) })
        ]);
      }));
    }

    /* Part 350 §350.6 — the run's inputs. Every id the composer sent keeps its
     * row; a skipped source is shown with its reason, never omitted. */
    function filesTable() {
      var artefactsFiles = state.artefacts && state.artefacts.files;
      var rows = (artefactsFiles && artefactsFiles.sources)
        || (state.status && (state.status.sources || state.status.inputs)) || [];
      if (!rows.length) return K.empty(ctx, "No references were selected for this run.");
      return K.table(ctx, [
        { key: "name", label: "Name", format: function (r) { return r.title || r.name || r.id || "—"; } },
        { key: "kind", label: "Kind", format: function (r) { return r.kind || r.type || "—"; } },
        { key: "bytes", label: "Bytes", format: function (r) { return typeof r.bytes === "number" ? K.fmtNumber(r.bytes) : "—"; } },
        { key: "read", label: "Read", format: function (r) { return typeof r.chars === "number" && r.chars > 0 ? K.fmtNumber(r.chars) : "—"; } },
        { key: "status", label: "Status", format: function (r) { return r.status || "read"; } },
        { key: "source", label: "Source", format: function (r) { return r.scope === "discovered" ? "discovered" : "curated"; } }
      ], rows, { caption: "Files this run reads", rowTestId: "run-source" });
    }

    function generatedTable() {
      var files = (state.artefacts && state.artefacts.files
        && state.artefacts.files.generated) || [];
      if (!files.length) return K.empty(ctx, "This run has not written any files yet.");
      return K.table(ctx, [
        { key: "path", label: "Path", format: function (row) { return row.path || row.name || "—"; } },
        { key: "kind", label: "Kind" },
        { key: "bytes", label: "Bytes", format: function (row) {
            return typeof row.bytes === "number" ? K.fmtNumber(row.bytes) : "—";
          } },
        { key: "added_at", label: "Written", format: function (row) { return K.fmtTime(row.added_at); } }
      ], files.slice(0, 200), { caption: "Files this run wrote" });
    }

    function mapShape(status) {
      var text = String(status || "unknown").toLowerCase();
      if (/completed|passed|ok|success/.test(text)) return "circle";
      if (/active|running|progress|queued|pending/.test(text)) return "diamond";
      if (/failed|error|blocked|timeout|cancelled/.test(text)) return "square";
      return "ring";
    }

    function edgePair(edge) {
      if (Array.isArray(edge)) return [edge[0], edge[1]];
      if (edge && typeof edge === "object") {
        return [edge.from || edge.source || edge[0], edge.to || edge.target || edge[1]];
      }
      return ["", ""];
    }

    /* A bounded, plain 2D DOM map of the run's own execugraph. The table below
       stays the accessible list fallback; no 3D, no animation, no invented
       layout and every label goes through textContent. */
    function workflowMap(workflow) {
      var allNodes = Array.isArray(workflow.nodes) ? workflow.nodes : [];
      var allEdges = Array.isArray(workflow.edges) ? workflow.edges : [];
      var nodes = allNodes.slice(0, 24);
      var edges = allEdges.slice(0, 40);
      var transport = state.connection === "live" ? "live"
        : (state.connection === "polling" ? "polling" : "recorded");
      var nodeEls = nodes.map(function (node, index) {
        var status = String(node && node.status || "unknown");
        return K.el(ctx, "li", {
          cls: "pf-map__node",
          "data-testid": "workflow-map-node",
          "data-node-id": String(node && node.id !== undefined ? node.id : index),
          "data-status": status,
          "data-shape": mapShape(status)
        }, [
          K.el(ctx, "span", { cls: "pf-map__shape", "aria-hidden": "true" }),
          K.el(ctx, "span", { cls: "pf-map__label", text: String(node && node.id !== undefined ? node.id : "node") }),
          K.badge(ctx, status, K.statusKind(status))
        ]);
      });
      var edgeEls = edges.map(function (edge) {
        var pair = edgePair(edge);
        return K.el(ctx, "li", {
          cls: "pf-map__edge",
          "data-testid": "workflow-map-edge",
          text: String(pair[0] || "?") + " → " + String(pair[1] || "?")
        });
      });
      var truncated = allNodes.length > nodes.length || allEdges.length > edges.length;
      return K.el(ctx, "div", {
        cls: "pf-map",
        "data-testid": "workflow-map",
        "data-transport": transport
      }, [
        K.el(ctx, "p", { cls: "pf-muted", text:
          "Bounded map: " + nodes.length + " of " + allNodes.length + " nodes, " +
          edges.length + " of " + allEdges.length + " edges · " +
          transport + " · " + (state.events || []).length + " events observed." }),
        nodeEls.length
          ? K.el(ctx, "ol", { cls: "pf-map__nodes", "aria-label": "Workflow nodes" }, nodeEls)
          : K.empty(ctx, "No workflow nodes recorded."),
        edgeEls.length
          ? K.el(ctx, "ul", { cls: "pf-map__edges", "aria-label": "Workflow edges" }, edgeEls)
          : K.el(ctx, "p", { cls: "pf-muted", text: "No workflow edges recorded." }),
        truncated
          ? K.el(ctx, "p", { cls: "pf-muted", text: "Map capped; the table below lists every recorded node." })
          : K.el(ctx, "p", { cls: "pf-muted", text: "The table below is the accessible list fallback." })
      ]);
    }

    function workflowView() {
      var workflow = (state.artefacts && state.artefacts.workflow) || null;
      if (!workflow || !workflow.nodes || !workflow.nodes.length) {
        return K.empty(ctx, "No workflow graph was recorded for this run.");
      }
      var metrics = workflow.metrics || {};
      var metricRows = Object.keys(metrics).sort().map(function (key) {
        return { key: key, value: String(metrics[key]) };
      });
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        workflowMap(workflow),
        metricRows.length ? K.table(ctx, [
          { key: "key", label: "Measure" },
          { key: "value", label: "Value" }
        ], metricRows, { caption: "Workflow metrics" }) : null,
        K.table(ctx, [
          { key: "id", label: "Node" },
          { key: "kind", label: "Kind" },
          { key: "status", label: "Status", node: function (row) {
              return K.badge(ctx, row.status || "unknown", K.statusKind(row.status));
            } },
          { key: "dependencies", label: "Depends on", format: function (row) {
              return Array.isArray(row.dependencies) && row.dependencies.length
                ? row.dependencies.join(", ") : "—";
            } }
        ], workflow.nodes, { caption: "Workflow nodes" }),
        K.el(ctx, "p", { cls: "pf-region__footer", text:
          "Edges: " + (workflow.edges || []).length +
          "; every node and edge comes from execugraph.json, not a layout guess." })
      ]);
    }

    function agentsView() {
      var rows = (state.artefacts && state.artefacts.subagents) || [];
      if (!rows.length) {
        return K.empty(ctx, "This run recorded no agent membership. The result is not labelled adversarial.");
      }
      return K.table(ctx, [
        { key: "agent_id", label: "Agent" },
        { key: "harness", label: "Harness" },
        { key: "state", label: "State", node: function (row) {
            return K.badge(ctx, row.state || "unknown", K.statusKind(row.state));
          } },
        { key: "rounds", label: "Rounds" },
        { key: "passed", label: "Passed" },
        { key: "failed", label: "Failed" },
        { key: "drafts", label: "Latest draft", format: function (row) {
            return Array.isArray(row.drafts) && row.drafts.length
              ? row.drafts[row.drafts.length - 1] : "—";
          } }
      ], rows, { caption: "Subagents in this run" });
    }

    function eventLedger() {
      var rows = ledgerRows(state.events, 200);
      if (!rows.length) return K.empty(ctx, "No events match these filters.");
      return K.table(ctx, [
        { key: "time", label: "Time", node: function (row) {
            return K.el(ctx, "span", {
              cls: "pf-mono",
              title: row.raw && (row.raw.timestamp || row.raw.at || row.raw.ts) || "",
              text: K.ago(row.raw && (row.raw.timestamp || row.raw.at || row.raw.ts))
            });
          } },
        { key: "kind", label: "Kind" },
        { key: "severity", label: "Severity", node: function (row) {
            return K.badge(ctx, row.severity, row.severity);
          } },
        { key: "message", label: "Message" },
        { key: "ref", label: "Ref" }
      ], rows, { caption: "Event ledger, newest first" });
    }

    function tabBar() {
      var tabs = [["summary", "Summary"], ["files", "Files"], ["events", "Events"],
        ["workflow", "Workflow"], ["agents", "Agents"]];
      var bar = K.el(ctx, "div", { cls: "pf-providers__tabs", role: "tablist" }, tabs.map(function (pair) {
        var button = K.el(ctx, "button", {
          type: "button",
          role: "tab",
          cls: "pf-tab" + (state.tab === pair[0] ? " pf-tab--active" : ""),
          "aria-selected": state.tab === pair[0] ? "true" : "false",
          "tabindex": state.tab === pair[0] ? "0" : "-1",
          text: pair[1]
        });
        ctx.dom.on(button, "click", function () { state.tab = pair[0]; render(); });
        return button;
      }));
      ctx.dom.on(bar, "keydown", function (event) {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        if (!event.target || event.target.getAttribute("role") !== "tab") return;
        var ids = tabs.map(function (pair) { return pair[0]; });
        var index = ids.indexOf(state.tab);
        if (index < 0) index = 0;
        var next = -1;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          next = (index + 1) % ids.length;
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          next = (index - 1 + ids.length) % ids.length;
        } else if (event.key === "Home") {
          next = 0;
        } else if (event.key === "End") {
          next = ids.length - 1;
        }
        if (next < 0) return;
        event.preventDefault();
        state.tab = ids[next];
        render();
      });
      return bar;
    }

    function phaseTimeline() {
      var progress = (state.status && state.status.progress) || [];
      if (!progress.length) return eventsList();
      return K.el(ctx, "ol", { cls: "pf-timeline", "data-testid": "run-phases" },
        progress.map(function (node) {
          return K.el(ctx, "li", { cls: "pf-timeline__item" }, [
            K.el(ctx, "span", { cls: "pf-timeline__dot", "data-state": node.status || "unknown", "aria-hidden": "true" }),
            K.el(ctx, "span", { cls: "pf-timeline__name", text: node.node || "—" }),
            K.badge(ctx, node.status || "unknown", K.statusKind(node.status))
          ]);
        }));
    }

    function verificationSummary() {
      var verification = state.artefacts && state.artefacts.verification;
      if (!verification || !verification.items || !verification.items.length) {
        return K.empty(ctx, "No verification result yet.");
      }
      var summary = verification.summary || {};
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "div", { cls: "pf-grid pf-grid--4" }, [
          K.kpi(ctx, "Checks", K.fmtNumber(summary.total)),
          K.kpi(ctx, "Passed", K.fmtNumber(summary.passed)),
          K.kpi(ctx, "Failed", K.fmtNumber(summary.failed), { warn: summary.failed > 0 }),
          K.kpi(ctx, "Pass rate", typeof summary.total === "number" && summary.total
            ? Math.round((summary.passed || 0) / summary.total * 100) + "%" : "—")
        ]),
        K.table(ctx, [
          { key: "agent", label: "Agent" },
          { key: "round", label: "Round" },
          { key: "pytest", label: "pytest", format: function (row) {
              return row.pytest === 0 ? "pass" : row.pytest === null ? "—" : "fail";
            } },
          { key: "mypy_exit", label: "mypy", format: function (row) {
              return row.mypy_exit === 0 ? "pass" : row.mypy_exit === null ? "—" : "fail";
            } },
          { key: "coverage_line", label: "Coverage", format: function (row) {
              return typeof row.coverage_line === "number"
                ? Math.round(row.coverage_line * 100) + "%" : "—";
            } }
        ], verification.items.slice(0, 100), { caption: "Verification results" })
      ]);
    }

    /* Part 371 §371.2 — what the run wrote as its answer.
     *
     * The header badge reports the state the run reached; "winner_selected" is a
     * stage outcome (one draft beat the others), not a deliverable. This read
     * carries both facts, so the page can state what the winner actually is: a
     * real output, a fail-closed placeholder, or nothing at all. */
    var DELIVERABLE_TONE = { ok: "ok", unverified: "warn", no_passing_checks: "danger",
      placeholder: "danger", absent: "danger" };

    function deliverable() {
      var d = (state.artefacts && state.artefacts.deliverable) || null;
      if (d && state.artefacts) {
        d.handoff = state.artefacts.handoff || null;
        d.task_plan = state.artefacts.task_plan || null;
      }
      return d;
    }

    function deliverableVerdict() {
      var d = deliverable();
      if (!d || d.state === "ok") return null;
      var checks = d.checks || {};
      var label = d.state === "placeholder" ? "placeholder output"
        : d.state === "absent" ? "no output file"
        : d.state === "no_passing_checks"
          ? (checks.failed || 0) + " of " + (checks.total || 0) + " checks failed"
          : "no checks recorded";
      return { label: label, tone: DELIVERABLE_TONE[d.state] || "danger" };
    }

    function deliverableCount() {
      var d = deliverable();
      if (!d) return state.artefactsPending ? "not written yet" : "unread";
      if (!d.path) return "no final file";
      return d.path + (typeof d.bytes === "number" ? " · " + K.fmtNumber(d.bytes) + " B" : "");
    }

    function deliverableView() {
      var d = deliverable();
      if (!d) {
        if (state.artefactsPending) {
          return K.empty(ctx, "This run has not written its files yet. "
            + "The section fills itself in when it does.");
        }
        return K.empty(ctx, "The run's files have not been read yet.");
      }
      var rows = d.path ? [{ path: d.path, bytes: d.bytes, added_at: d.added_at }] : [];
      var engine = (state.artefacts && state.artefacts.engine) || {};
      /* Offline is a fact about the engine, not about this run: it means the
         generate lane's output *is* the deterministic harness's output, so a task
         the harness cannot synthesize is a stub every time. Saying it only in the
         note would read as a burst of bad luck. */
      var offline = engine.agent_mode && engine.agent_mode !== "http";
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.button(ctx, "View final output", openFinalOutput,
            { primary: finalReady(d), disabled: !finalReady(d),
              testId: "deliverable-view" }),
          K.el(ctx, "span", { cls: "pf-muted", text: d.state || "unknown" })
        ]),
        K.el(ctx, "p", { cls: "pf-purpose", "data-state": d.state, text: d.note || "" }),
        rows.length ? K.table(ctx, [
          { key: "path", label: "File" },
          { key: "bytes", label: "Bytes", format: function (row) {
              return typeof row.bytes === "number" ? K.fmtNumber(row.bytes) : "—";
            } },
          { key: "added_at", label: "Written", format: function (row) {
              return row.added_at ? K.fmtTime(row.added_at) : "—";
            } }
        ], rows, { caption: "The file this run wrote as its answer" }) : null,
        offline && (d.state === "placeholder" || d.state === "absent")
          ? K.el(ctx, "p", { cls: "pf-purpose", "data-state": "warn", text:
            "This console runs agents offline — " + (engine.source || "ADVERGE_AGENT_MODE") +
            " is not \"http\" — so a draft is the deterministic harness's own output, never a "
            + "model's. Set ADVERGE_AGENT_MODE=http and give each agent a provider route to "
            + "have a model write the draft." })
          : null
      ]);
    }

    /* The final output, in a modal the operator can actually read.
     *
     * The run page carried the path and a state word but no reader: the
     * document row's text was not in the manifest and the deliverable read
     * stopped at 4 000 characters used for placeholder detection. The answer
     * was on disk and unreachable. This viewer uses the same document contract
     * the other products do: title, state, checks, the text, Download/Copy. */
    var finalDialog = null;

    function finalText(d) {
      return d && typeof d.text === "string" ? d.text : "";
    }

    var FORMAL_BY_EXTENSION = {
      lean: { lang: "lean", label: "Lean 4" },
      v: { lang: "coq", label: "Coq" },
      thy: { lang: "isabelle", label: "Isabelle" },
      agda: { lang: "agda", label: "Agda" },
      smt2: { lang: "smt2", label: "SMT-LIB" },
      tla: { lang: "tla", label: "TLA+" }
    };

    function formalFromName(name) {
      var match = /\.([A-Za-z0-9]+)$/.exec(String(name || ""));
      return match ? (FORMAL_BY_EXTENSION[match[1].toLowerCase()] || null) : null;
    }

    function formalArtifactFiles() {
      return (state.artefacts && state.artefacts.files &&
        state.artefacts.files.formal) || [];
    }

    function finalReady(d) {
      return !!(d && d.path && finalText(d)) || formalArtifactFiles().length > 0;
    }

    function formalOnlyDeliverable() {
      var files = formalArtifactFiles();
      if (!files.length) return null;
      var first = files[0] || {};
      return { path: first.path || null, name: first.name || null,
        bytes: first.bytes, state: "unverified", text: "",
        is_placeholder: false, checks: {}, note:
          "This run wrote no answer file; the formal artifacts it did write are shown as recorded.",
        formal: first.lang ? { lang: first.lang, label: first.label } : null,
        gloss: first.gloss || "" };
    }

    /* The shared final-output canvas (pf-final-canvas.js) reads the run's own
     * record: the answer as structured content, the recorded phases as a
     * pipeline, the event tail as a terminal log and the verification rows as
     * findings. Every field here is a read; nothing is invented, and an absent
     * section stays absent rather than becoming an empty promise. A tree that
     * did not load the module keeps the plain reader below. */
    function finalCanvasModel(d) {
      var Canvas = global.PFFinalCanvas;
      if (!Canvas) return null;
      var text = finalText(d);
      var handoff = d.handoff || {};
      var artifacts = state.artefacts || {};
      var generated = (artifacts.files && artifacts.files.generated) || [];
      var formalFiles = (artifacts.files && artifacts.files.formal) || [];
      var verification = artifacts.verification || {};
      var items = verification.items || [];
      var summary = verification.summary || {};
      var progress = (state.status && state.status.progress) || [];
      var stages = progress.map(function (node, index) {
        return {
          id: String(node.node || "phase-" + index),
          label: String(node.node || "phase"),
          status: String(node.status || "unknown")
        };
      });
      var events = (state.events || []).map(function (event) {
        var e = event || {};
        var detail = e.detail && e.detail !== e.message ? String(e.detail) : "";
        return {
          at: e.timestamp || e.at || e.ts,
          stage: String(e.stage || e.kind || e.type || "run"),
          level: String(e.level || e.severity || "info"),
          message: String(e.message || e.msg || e.detail || ""),
          detail: detail
        };
      }).concat((handoff.events || []).map(function (event) {
        var e = event || {};
        return {
          at: e.at,
          stage: "handoff",
          level: e.event === "handoff.audit" && String(e.message || "").indexOf("FAIL") >= 0
            ? "warn" : "info",
          message: String(e.message || e.event || "handoff"),
          detail: String(e.detail || "")
        };
      }));
      var findings = items.map(function (row) {
        var failed = row.pytest !== 0 && row.pytest !== null;
        return {
          id: String(row.id || row.agent),
          title: String(row.agent || "agent") + " · " + String(row.round || "round"),
          meta: row.pytest === 0 ? "pytest pass" : row.pytest === null ? "not run" : "pytest fail",
          tone: failed ? "warn" : "ok"
        };
      });
      var gaps = items.filter(function (row) {
        return row.pytest !== 0 || row.mypy_exit !== 0;
      }).map(function (row) {
        return {
          id: "gap-" + String(row.id || row.agent),
          title: String(row.agent || "agent") + " unverified",
          meta: row.pytest === null || row.mypy_exit === null
            ? "a check was not recorded" : "a check failed",
          tone: "warn"
        };
      });
      function findRow(id) {
        return items.filter(function (row) { return String(row.id || row.agent) === String(id); })[0] || {};
      }
      function paneFindings(id) {
        var row = findRow(id);
        var blocks = [
          { type: "paragraph", text: "Agent " + String(row.agent || "—") +
            " round " + String(row.round || "—") + "." },
          { type: "table", head: ["Check", "Result"], rows: [
            ["pytest", row.pytest === 0 ? "pass" : row.pytest === null ? "not run" : "fail"],
            ["mypy", row.mypy_exit === 0 ? "pass" : row.mypy_exit === null ? "not run" : "fail"],
            ["coverage (line)", typeof row.coverage_line === "number"
              ? Math.round(row.coverage_line * 100) + "%" : "—"]
          ] }
        ];
        return { blocks: blocks, evidence: [
          "verification/" + String(row.id || "") + ".json",
          "updated " + String(row.updated_at || "—")
        ] };
      }
      function paneGaps(id) {
        var row = findRow(String(id).replace(/^gap-/, ""));
        return { blocks: [{ type: "paragraph", text:
          "This row is open: " + (row.pytest !== 0 ? "pytest did not pass. " : "") +
          (row.mypy_exit !== 0 ? "mypy did not pass. " : "") +
          "No result is inferred beyond what the record holds." }],
          evidence: ["verification/" + String(row.id || "") + ".json"] };
      }
      var blocks = [];
      var handoffLabels = {
        bundle: "inputs sealed; PRD pending",
        frozen: "PRD frozen; audit pending",
        audited: "PRD frozen; structure audit passed",
        failed: "PRD frozen; audit failed"
      };
      if (handoff.state && handoff.state !== "none") {
        blocks.push({ type: "callout", tone: handoff.state === "failed" ? "warn" : "info",
          text: "Handoff: " + (handoffLabels[handoff.state] || handoff.state) +
            (handoff.consumer ? " · consumer " + handoff.consumer : "") +
            ". Semantic reconciliation remains manual." });
      }
      var route = d.route || (state.status && state.status.route) || null;
      if (route) {
        blocks.push({ type: "callout", tone: "info",
          text: "Route: " + String(route.domain || "domain not recorded") +
            " · " + String(route.intent || "intent not recorded") +
            " · sources: " + ((route.sources || []).join(", ") || "none applicable") +
            (route.note ? " — " + String(route.note) : "") });
      }
      var formal = d.formal || formalFromName(d.name || d.path);
      if (text) {
        if (formal) {
          blocks.push({ type: "paragraph", text: formal.label + " source · " +
            String(d.path || d.name || "") });
          blocks.push({ type: "code", lang: formal.lang, text: text,
            gloss: d.gloss || "" });
        } else {
          blocks.push({ type: "markdown", text: text });
        }
      }
      var otherFormal = formalFiles.filter(function (row) {
        return String(row.path || "") !== String(d.path || "");
      }).slice(0, 3);
      if (!text && otherFormal.length) {
        blocks.push({ type: "callout", tone: "warn",
          text: "No answer file. The formal artifacts below are the recorded output." });
      }
      otherFormal.forEach(function (row) {
        blocks.push({ type: "paragraph", text: String(row.label || "Formal") +
          " artifact · " + String(row.path || row.name || "") });
        blocks.push({ type: "code", lang: String(row.lang || ""),
          text: String(row.text || ""), gloss: row.gloss || "" });
        if (row.truncated) {
          blocks.push({ type: "callout", tone: "warn",
            text: "This artifact was truncated for the reader; the file on disk is complete." });
        }
      });
      if (formal || otherFormal.length) {
        blocks.push({ type: "callout", tone: "info",
          text: "Rendered as recorded. No English gloss or proof pass is implied." });
      }
      blocks.push({ type: "callout", tone: d.state === "ok" ? "info" : "warn",
        text: String(d.note || "") });
      return {
        title: "Final output",
        subtitle: String(d.path || "no file") +
          (typeof d.bytes === "number" ? " · " + K.fmtNumber(d.bytes) + " B" : ""),
        meta: [String(d.state || "unknown"),
          formal ? formal.label : "",
          typeof summary.passed === "number" && typeof summary.total === "number"
            ? summary.passed + "/" + summary.total + " checks" : "",
          d.truncated ? "truncated" : ""].filter(Boolean).join(" · "),
        blocks: blocks,
        markdown: formal ? "```" + formal.lang + "\n" + text + "\n```" : text,
        taskPlan: d.task_plan || null,
        stem: (d.name || "final-output").replace(/\.md$/, ""),
        stages: stages,
        events: events,
        metrics: {
          events: events.length,
          phases: progress.length,
          checks: summary.total,
          passed: summary.passed,
          failed: summary.failed,
          files: generated.length
        },
        artifacts: generated.concat(handoff.prd_url ? [{
          path: "handoff/HANDOFF_PRD.md", name: "HANDOFF_PRD.md",
          kind: "document", title: "Handoff PRD", url: handoff.prd_url
        }] : []).map(function (row) {
          return { id: row.path, kind: "document", title: row.title || row.name || row.path,
                   caption: String(row.path || ""), status: String(row.kind || ""),
                   mime: "text/plain", url: row.url || "" };
        }),
        panes: {
          findings: { label: "Findings", list: findings, render: paneFindings },
          activity: { label: "Activity", empty: "No run event has been recorded yet.",
            list: events.map(function (event, index) {
              return { id: "event-" + index, title: String(event.message || "event"),
                       meta: String(event.stage || "") + " · " + String(event.level || "") };
            }),
            render: function (id) {
              var index = Number(String(id).replace(/^event-/, "")) || 0;
              var event = events[index] || {};
              return { blocks: [{ type: "paragraph", text: String(event.message || "") },
                { type: "paragraph", text: String(event.detail || "") }],
                evidence: [String(event.stage || "run")] };
            } },
          gaps: { label: "Gaps", list: gaps, empty: "No open check was recorded.",
                  render: paneGaps }
        },
        onCitation: null,
        print: true
      };
    }

    function closeFinalOutput() {
      if (!finalDialog) return;
      try { finalDialog.close(); } catch (ignored) {
        finalDialog.remove();
        finalDialog = null;
      }
    }

    function downloadFinal(d) {
      var text = finalText(d);
      if (!text || !global.Blob || !global.URL) return;
      var blob = new global.Blob([text], { type: "text/markdown;charset=utf-8" });
      var url = global.URL.createObjectURL(blob);
      var link = global.document.createElement("a");
      link.href = url;
      link.download = d.name || "final-output.md";
      global.document.body.appendChild(link);
      link.click();
      link.remove();
      global.setTimeout(function () { global.URL.revokeObjectURL(url); }, 1000);
    }

    function copyFinal(d, button) {
      var text = finalText(d);
      if (!text) return;
      var done = function (ok) {
        if (!button) return;
        var before = button.textContent;
        button.textContent = ok ? "Copied" : "Copy failed";
        global.setTimeout(function () { button.textContent = before; }, 1600);
      };
      if (global.navigator && global.navigator.clipboard &&
          typeof global.navigator.clipboard.writeText === "function") {
        global.navigator.clipboard.writeText(text).then(function () { done(true); },
          function () { done(false); });
        return;
      }
      done(false);
    }

    function openFinalOutput() {
      var d = deliverable() || formalOnlyDeliverable();
      if (!d) return;
      /* The shared canvas leads when it loaded. The plain reader below is the
       * fallback for a tree that did not ship the module; it is not dead code
       * and it is not a second implementation of the same answer. */
      var canvasModel = finalCanvasModel(d);
      if (canvasModel && global.PFFinalCanvas) {
        global.PFFinalCanvas.open(canvasModel);
        return;
      }
      if (finalDialog) { finalDialog.focus(); return; }
      var doc = global.document;
      var dialog = doc.createElement("dialog");
      dialog.className = "pf-final";
      dialog.setAttribute("aria-labelledby", "pf-final-title");
      dialog.setAttribute("aria-describedby", "pf-final-meta");
      dialog.setAttribute("data-testid", "final-dialog");

      var head = doc.createElement("div");
      head.className = "pf-final__head";
      var titleBox = doc.createElement("div");
      titleBox.className = "pf-final__title-box";
      var title = doc.createElement("h2");
      title.className = "pf-final__title";
      title.setAttribute("id", "pf-final-title");
      title.textContent = "Final output";
      titleBox.appendChild(title);
      var meta = doc.createElement("p");
      meta.className = "pf-final__meta";
      meta.setAttribute("id", "pf-final-meta");
      var bits = [d.path || "no file"];
      if (typeof d.bytes === "number") bits.push(K.fmtNumber(d.bytes) + " B");
      bits.push(String(d.state || "unknown"));
      if (d.checks && typeof d.checks.passed === "number" && typeof d.checks.total === "number") {
        bits.push(d.checks.passed + "/" + d.checks.total + " checks");
      }
      if (d.truncated) bits.push("truncated");
      meta.textContent = bits.join(" · ");
      titleBox.appendChild(meta);
      head.appendChild(titleBox);

      var actions = doc.createElement("div");
      actions.className = "pf-final__actions";
      var download = doc.createElement("button");
      download.type = "button";
      download.className = "pf-btn";
      download.textContent = "Download .md";
      download.disabled = !finalText(d);
      download.addEventListener("click", function () { downloadFinal(d); });
      actions.appendChild(download);
      var copy = doc.createElement("button");
      copy.type = "button";
      copy.className = "pf-btn";
      copy.textContent = "Copy";
      copy.disabled = !finalText(d);
      copy.addEventListener("click", function () { copyFinal(d, copy); });
      actions.appendChild(copy);
      head.appendChild(actions);
      var close = doc.createElement("button");
      close.type = "button";
      close.className = "pf-final__close";
      close.setAttribute("aria-label", "Close final output");
      close.textContent = "×";
      close.addEventListener("click", closeFinalOutput);
      head.appendChild(close);
      dialog.appendChild(head);

      var body = doc.createElement("div");
      body.className = "pf-final__body";
      if (finalText(d)) {
        var pre = doc.createElement("pre");
        pre.className = "pf-final__text";
        pre.textContent = finalText(d);
        body.appendChild(pre);
      } else {
        var empty = doc.createElement("p");
        empty.className = "pf-final__empty";
        empty.textContent = d.note || "This run has no final output to read.";
        body.appendChild(empty);
      }
      dialog.appendChild(body);
      var note = doc.createElement("p");
      note.className = "pf-final__note";
      note.textContent = (d.note || "") + (d.note ? " " : "") +
        "Esc closes · resize from the corner";
      dialog.appendChild(note);

      dialog.addEventListener("cancel", function (event) {
        event.preventDefault();
        closeFinalOutput();
      });
      dialog.addEventListener("close", function () {
        dialog.remove();
        finalDialog = null;
      });
      doc.body.appendChild(dialog);
      finalDialog = dialog;
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
      close.focus();
    }

    var finalOpened = {};

    /* A run that finishes while the page is open should not leave the operator
     * hunting for the answer: open once per task, and only for a real output.
     * A placeholder or an absent file keeps the modal closed — the page already
     * names that state in the dock. */
    function maybeAutoOpenFinal() {
      var d = deliverable();
      if (!state.taskId || !finalReady(d) || d.state !== "ok") return;
      if (finalOpened[state.taskId]) return;
      finalOpened[state.taskId] = true;
      openFinalOutput();
    }

    /* The chain is not composed here: Work submits one description and one
     * mode, while the ordered sequence is an argument to the runner. Saying so
     * is the honest alternative to a sequence strip this surface does not own. */
    var SEQUENTIAL_INPUT = "The ordered sequence is a CLI input: adverge run --sequence a,b,c --mode swarm_sequential. Apply the result with adverge apply <task_id>.";

    function sequentialTable(rows) {
      return K.table(ctx, [
        { key: "n", label: "Step", width: "56px" },
        { key: "agent", label: "Agent" },
        { key: "decision", label: "Decision" },
        { key: "commit", label: "Commit" },
        { key: "lift", label: "Lift", align: "right" },
        { key: "error", label: "Error" }
      ], rows, { caption: "Sequential steps, in order" });
    }

    function sequentialBody() {
      var payload = state.sequential;
      if (state.sequentialError) {
        return [
          K.error(ctx, state.sequentialError, "/api/v3/sequential/status"),
          K.el(ctx, "p", { cls: "pf-dim", "data-testid": "sequential-unavailable",
            text: "Chain status unavailable: the runner did not answer; this region invents none." })
        ];
      }
      if (state.sequentialPending && !payload) {
        return [K.el(ctx, "p", { cls: "pf-muted", "data-testid": "sequential-pending",
          text: "Reading the chain record…" })];
      }
      if (state.sequentialMissing) {
        return [
          K.empty(ctx, "No chain recorded."),
          K.el(ctx, "p", { cls: "pf-muted", "data-testid": "sequential-empty",
            text: "No sequential chain record: the runner wrote none." }),
          K.el(ctx, "p", { cls: "pf-dim", text: SEQUENTIAL_INPUT })
        ];
      }
      if (!payload || payload.task_id === null || payload.task_id === undefined) {
        return [
          K.empty(ctx, "No chain recorded."),
          K.el(ctx, "p", { cls: "pf-muted", "data-testid": "sequential-empty",
            text: "No chain record yet. Ordered steps appear when one runs." }),
          K.el(ctx, "p", { cls: "pf-dim", text: SEQUENTIAL_INPUT })
        ];
      }
      var rows = sequentialRows(payload);
      var children = [K.kv(ctx, sequentialFacts(payload))];
      if (rows.length) {
        children.push(sequentialTable(rows));
      } else if (payload.running) {
        children.push(K.el(ctx, "p", { cls: "pf-muted", "data-testid": "sequential-empty",
          text: "The chain is running; no step is recorded yet." }));
      } else {
        children.push(K.el(ctx, "p", { cls: "pf-muted", "data-testid": "sequential-empty",
          text: "No chain recorded: the run wrote no ordered step." }));
      }
      children.push(K.el(ctx, "p", { cls: "pf-dim", text: SEQUENTIAL_INPUT }));
      return children;
    }

    function sequentialRegion() {
      var rows = sequentialRows(state.sequential);
      var count = rows.length
        ? rows.length + (rows.length === 1 ? " step" : " steps")
        : state.sequentialError ? "status unavailable" : "no chain";
      return K.region(ctx, {
        key: "work-sequential",
        label: "SEQUENTIAL CHAIN",
        count: count,
        purpose: "The chain mode's ordered steps, committed between passes, read from the runner's chain record.",
        actions: [K.button(ctx, "Refresh chain", function () { loadSequential(true); }, { ghost: true })],
        body: K.el(ctx, "div", { cls: "pf-stack", "data-testid": "sequential-chain" }, sequentialBody()),
        footer: "Source: GET /api/v3/sequential/status; a step the runner did not record is not shown."
      });
    }

    /* The run's evidence strip. It is the same renderer the composer uses, so
     * "what is happening now" has one grammar and one set of words. The tabs
     * below still hold the full ledger, files, workflow and agents. */
    function runHrefFor(status) {
      var mode = (status && status.mode) || (route && route.sub) || "swarm_convergence";
      var canonical = registry.modeRoute ? (registry.modeRoute(mode) || mode) : mode;
      return "#/work/" + encodeURIComponent(canonical) + "?run=" +
        encodeURIComponent(state.taskId || (status && status.task_id) || "");
    }

    function activityDock() {
      var d = deliverable();
      var verdict = deliverableVerdict();
      return K.runActivity(ctx, {
        status: state.status || {},
        taskId: state.taskId,
        startedAt: state.startingAt,
        events: state.events,
        connection: state.connection,
        href: state.taskId ? runHrefFor(state.status) : "",
        final: state.taskId ? {
          ready: finalReady(d),
          text: d ? (d.label || d.path || d.title || "final deliverable")
            : "No final file yet",
          badge: verdict ? { label: verdict.label, tone: verdict.tone } : null,
          onView: openFinalOutput
        } : null,
        testId: "run-activity"
      });
    }

    /* The composer's strip, always visible under the start control. Before the
     * response lands it says exactly what it is waiting for; after the run is
     * open the page switches to the same strip at the top of the detail. */
    function composerActivity() {
      if (state.starting) {
        return K.runActivity(ctx, {
          starting: true,
          startedAt: state.startingAt,
          events: state.events,
          connection: state.connection,
          testId: "composer-run-activity"
        });
      }
      if (state.activeRunId) {
        var status = state.activeRunStatus
          || { status: (state.activeRun && state.activeRun.status) || "unknown" };
        return K.runActivity(ctx, {
          status: status,
          taskId: state.activeRunId,
          startedAt: status.started_at || status.created_at
            || (state.activeRun && (state.activeRun.started_at || state.activeRun.created_at)),
          events: state.activeRunEvents,
          connection: "live",
          href: "#/work/" + encodeURIComponent(
            registry.modeRoute((status.mode || (state.activeRun && state.activeRun.mode)) || "swarm_convergence")
            || "swarm_convergence") + "?run=" + encodeURIComponent(state.activeRunId),
          note: "Run already active when this page loaded.",
          testId: "composer-run-activity"
        });
      }
      return K.runActivity(ctx, { idle: true, testId: "composer-run-activity" });
    }

    function runDetail() {
      var s = state.status || {};
      var status = s.status || (state.taskId ? "submitted" : "idle");
      var progress = (state.status && state.status.progress) || [];
      var done = progress.filter(function (node) {
        return node && node.status === "completed";
      }).length;
      var terminal = (typeof s.terminal === "boolean")
        ? s.terminal
        : ["completed", "failed", "cancelled", "blocked", "timeout",
           "error", "winner_selected", "interrupted", "no_improvement", "no_lift"].indexOf(status) >= 0;
      var transport = terminal ? "Recorded"
        : state.connection === "live" ? "Live"
        : state.connection === "polling" ? "Polling" : "Unknown";
      var verdict = deliverableVerdict();
      var final = (state.artefacts && state.artefacts.deliverable) || null;
      var children = [
        activityDock(),
        runCells(s),
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.badge(ctx, status, K.statusKind(status)),
          verdict ? K.badge(ctx, verdict.label, verdict.tone) : null,
          K.button(ctx, "Final output", openFinalOutput,
            { primary: finalReady(final), disabled: !finalReady(final),
              testId: "run-final-view" }),
          K.el(ctx, "span", { cls: "pf-muted", text: "mode " + modeLabel(s.mode || (route && route.sub)) }),
          K.el(ctx, "span", { cls: "pf-dim", text: transport }),
          progress.length ? K.el(ctx, "span", { cls: "pf-dim", text: done + "/" + progress.length + " phases" }) : null,
          s.updated_at ? K.el(ctx, "span", { cls: "pf-dim", text: "updated " + K.fmtTime(s.updated_at) }) : null
        ]),
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.button(ctx, "Stop run", async function () {
            if (!state.taskId) return;
            if (!(await PF.dialog.confirm({
              title: "Stop this run?",
              body: "Stop this run? Work already accepted is kept; a stopped run is not a failed one.",
              confirmLabel: "Stop run",
              danger: true
            }))) return;
            ctx.api.stop(state.taskId).then(function (res) {
              if (!alive) return;
              if (!res.ok) {
                /* The server refuses a run that already ended and names its
                   status; that sentence is more use than "Stop failed". */
                var detail = res.data && res.data.detail;
                state.submitError = detail || ("Stop failed (" + (res.status || res.error) + ")");
              } else if (res.data && res.data.note) {
                state.submitError = null;
                state.cancelNote = res.data.note;
              }
              refreshStatus();
            });
          }, { danger: true, disabled: !state.taskId ||
            (typeof s.cancellable === "boolean" ? !s.cancellable : [
              "completed", "failed", "cancelled", "blocked", "timeout", "error",
              "winner_selected", "interrupted"
            ].indexOf(status) >= 0) }),
          K.button(ctx, "Export", function () {
            if (!state.taskId) return;
            ctx.api.exportSession(state.taskId).then(function (res) {
              if (!alive) return;
              if (!res.ok) { state.exportError = "Export unavailable (" + (res.status || res.error) + ")"; render(); return; }
              download(res.data);
            });
          }),
          K.button(ctx, "Refresh", refreshStatus)
        ]),
        tabBar()
      ];
      /* The chain record is one region above the tab set: it is the run's
       * primary artefact for the chain mode, so it stays visible whichever tab
       * is open and is never reconstructed from the phase graph below it. */
      if (sequentialMode()) children.splice(children.length - 1, 0, sequentialRegion());
      if (state.tab === "files") {
        var sourceRows = (state.artefacts && state.artefacts.files
          && state.artefacts.files.sources) || s.sources || s.inputs || [];
        /* What the run wrote comes first: an operator arriving from "See every
           file" is asking what the work produced, and "No references were
           selected" as the first block answers a question they did not ask. */
        children.push(K.region(ctx, {
          key: "run-generated", label: "FILES THIS RUN WROTE",
          count: ((state.artefacts && state.artefacts.files
            && state.artefacts.files.generated) || []).length + " files",
          purpose: "The drafts, tests, and final output this run produced.",
          body: generatedTable(),
          footer: "Source: tasks/<id>/work and tasks/<id>/final; paths are relative to the run."
        }));
        children.push(K.region(ctx, {
          key: "run-files", label: "FILES THIS RUN READS", count: sourceRows.length + " sources",
          purpose: "What the run was given. A source with no text is stored and skipped, never read as empty.",
          body: filesTable(),
          footer: "Read = characters offered to the digest. A source with no text is stored and skipped."
        }));
      } else if (state.tab === "events") {
        children.push(K.region(ctx, {
          key: "run-events", label: "EVENTS", count: "newest first",
          purpose: "The run's record. Five columns; a payload is behind More, never on the first paint.",
          body: eventLedger(),
          footer: "Source: the run's event stream; newest 200 of the current filter."
        }));
      } else if (state.tab === "workflow") {
        children.push(K.region(ctx, {
          key: "run-workflow", label: "WORKFLOW", count: "execugraph",
          purpose: "The nodes the run executed, a bounded map, and the measured graph metrics.",
          body: workflowView(),
          footer: "Source: tasks/<id>/execugraph.json; the table is the accessible list fallback."
        }));
      } else if (state.tab === "agents") {
        children.push(K.region(ctx, {
          key: "run-agents", label: "AGENTS", count: "membership",
          purpose: "Who participated, their state, and the verification rounds they produced.",
          body: agentsView(),
          footer: "Source: membership.json and verification/*.json; nothing here is recomputed."
        }));
      } else {
        children.push(K.region(ctx, {
          key: "run-deliverable", label: "WHAT THIS RUN DELIVERED",
          count: deliverableCount(),
          purpose: "The file this run wrote as its answer, and whether the deterministic checks passed on it.",
          actions: [K.button(ctx, "See every file", function () {
            state.tab = "files";
            render();
          })],
          body: deliverableView(),
          footer: "Source: tasks/<id>/final; the drafts each agent wrote are on the Files tab."
        }));
        var flow = progressFlow(s);
        if (flow) {
          children.push(K.region(ctx, {
            key: "run-flow", label: "DATA FLOW",
            count: ((s.progress || []).length) + " nodes",
            purpose: "Where this run's work went, stage by stage.",
            body: flow,
            footer: "Source: execugraph.json; a stage with no recorded node is absent, not zero."
          }));
        }
        children.push(K.region(ctx, {
          key: "run-event-density", label: "EVENT TIMELINE",
          count: (state.events || []).length + " events",
          purpose: "Event volume for the last hour; tone is the worst severity in the minute.",
          body: (state.events || []).length
            ? eventTimeline()
            : K.empty(ctx, "No events have arrived yet."),
          footer: "Source: the same event stream the ledger reads."
        }));
        children.push(
          K.region(ctx, {
            key: "run-phases", label: "PHASE TIMELINE", count: ((state.status && state.status.progress) || []).length + " nodes",
            purpose: "Every phase the run recorded, newest state last.",
            body: phaseTimeline(),
            footer: "Source: execugraph.json; a missing node is absent, never invented."
          }),
          K.region(ctx, {
            key: "run-verification", label: "VERIFICATION",
            count: ((state.artefacts && state.artefacts.verification
              && state.artefacts.verification.items) || []).length + " checks",
            purpose: "What the deterministic checks said; unknown is never a pass.",
            body: verificationSummary(),
            footer: "Source: verification/*.json; each row is one agent and round."
          }),
          K.card(ctx, "Cost", costBlock(s))
        );
      }
      /* Part 351 §351.4 — a destructive control carries a hint. The action row
       * is [Stop, Export, Refresh]; the strip and totals band sit above it. */
      if (children[2] && children[2].childNodes && children[2].childNodes[0]) {
        ctx.dom.hint(children[2].childNodes[0], "Stops the run; the draft and its evidence are kept");
      }
      if (state.submitError) children.unshift(K.error(ctx, { status: 0, error: state.submitError }, "/api/v3/run"));
      if (state.cancelNote) children.unshift(K.el(ctx, "p", { cls: "pf-muted", text: state.cancelNote }));
      if (state.exportError) children.push(K.error(ctx, { status: 0, error: state.exportError }, "/api/v3/session/{id}/export"));
      if (state.artefactsError) {
        children.push(K.error(ctx, state.artefactsError,
          "/api/v3/run/" + state.taskId + "/artefacts", loadArtefacts,
          { flat: true }));
      }
      return K.el(ctx, "div", { cls: "pf-stack" }, children);
    }

    function verificationBlock(status) {
      var v = status.verification || status.verify || status.results;
      if (!v || typeof v !== "object") return K.empty(ctx, "No verification result yet.");
      var keys = Object.keys(v).slice(0, 12);
      return K.table(ctx, [
        { key: "k", label: "Check" },
        { key: "v", label: "Value", format: function (row) {
          var value = row.v;
          if (value === null || value === undefined) return "—";
          if (typeof value === "object") return JSON.stringify(value).slice(0, 120);
          return String(value);
        } }
      ], keys.map(function (k) { return { k: k, v: v[k] }; }), { caption: "Verification result" });
    }

    function costBlock(status) {
      var tokens = status.tokens;
      var tokenValue = "—";
      if (typeof tokens === "number") tokenValue = K.fmtNumber(tokens);
      else if (tokens && typeof tokens === "object") {
        var total = typeof tokens.total === "number" ? tokens.total
          : (Number(tokens.input || 0) + Number(tokens.output || 0));
        tokenValue = K.fmtNumber(total) + " (" + K.fmtNumber(tokens.input || 0) +
          " in / " + K.fmtNumber(tokens.output || 0) + " out)";
      }
      var elapsed = status.elapsed_ms;
      if (elapsed === undefined && typeof status.duration_ms === "number") {
        elapsed = status.duration_ms;
      }
      var rows = [
        { label: "Tokens", value: tokenValue },
        { label: "Spend", value: typeof status.cost_usd === "number" ? K.fmtMoney(status.cost_usd) : "—" },
        { label: "Elapsed", value: typeof elapsed === "number" ? K.fmtNumber(elapsed) + " ms" : "—" }
      ];
      return K.table(ctx, [
        { key: "label", label: "Measure" },
        { key: "value", label: "Value" }
      ], rows, { caption: "Run cost and duration" });
    }

    /* Part 362 §362.12 — the run's own dense projection. These helpers read
     * only /status, /run/{id}/artefacts, and the event stream; they never
     * recompute a ledger fact in the browser. */
    function runCells(status) {
      var progress = (status && status.progress) || [];
      var done = progress.filter(function (node) {
        return node && node.status === "completed";
      }).length;
      var failed = progress.filter(function (node) {
        return node && /fail|error|timeout|blocked/i.test(String(node.status || ""));
      }).length;
      var tokens = status && status.tokens;
      var tokenTotal = typeof tokens === "number" ? tokens
        : tokens && typeof tokens === "object"
          ? (typeof tokens.total === "number" ? tokens.total
            : Number(tokens.input || 0) + Number(tokens.output || 0))
          : null;
      var files = (state.artefacts && state.artefacts.files) || {};
      var generated = (files.generated || []).length;
      var checks = (state.artefacts && state.artefacts.verification
        && state.artefacts.verification.summary) || {};
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", {
          cls: "pf-band__cell",
          "data-tone": tone || "muted"
        }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      /* Four run-critical facts at rest: state, progress, spend and checks.
       * Tokens and written-file counts are ledger detail; they stay available
       * behind one collapsed Diagnostics disclosure rather than in the band an
       * operator reads on every visit. */
      var critical = K.band(ctx, [
        /* The band's cells are numbers; a status is a word with no break in it,
           and `winner_selected` at display size used to paint over the cell
           beside it. It reads with its underscores as spaces — the exact token
           is on the badge in the row below — so a narrow window wraps it between
           two words instead of cutting it mid-word. */
        cell("status", String((status && status.status) || "—").replace(/_/g, " "),
          state.connection || "unknown",
          /fail|error|blocked|timeout/i.test(String((status && status.status) || ""))
            ? "fail"
            : /interrupt|warn|stale|degraded|partial/i.test(String((status && status.status) || ""))
              ? "warn"
              : status && status.status ? "ok" : "muted"),
        cell("phases", progress.length ? done + "/" + progress.length : "—",
          failed ? failed + " failed" : "recorded nodes",
          failed ? "fail" : progress.length ? "ok" : "muted"),
        cell("cost", typeof (status && status.cost_usd) === "number"
          ? K.fmtMoney(status.cost_usd) : "—", "ledger", "ok"),
        cell("checks", checks.total === undefined ? "—"
          : (checks.passed || 0) + "/" + checks.total,
          checks.failed ? checks.failed + " failed" : "verification",
          checks.failed ? "fail" : checks.total ? "ok" : "muted")
      ], { label: "Run totals" });
      var diagnostics = K.el(ctx, "details", {
        cls: "pf-diagnostics",
        "data-testid": "run-diagnostics"
      }, [
        K.el(ctx, "summary", { cls: "pf-diagnostics__summary", text: "Diagnostics" }),
        K.el(ctx, "div", { cls: "pf-diagnostics__body" }, [
          K.band(ctx, [
            cell("tokens", tokenTotal === null ? "—" : K.fmtNumber(tokenTotal),
              tokens && tokens.input !== undefined
                ? K.fmtNumber(tokens.input) + " in · " + K.fmtNumber(tokens.output) + " out"
                : "not reported", tokenTotal === null ? "muted" : "ok"),
            cell("files", String(generated), "written", generated ? "ok" : "muted")
          ], { label: "Run diagnostics" })
        ])
      ]);
      return K.el(ctx, "div", { cls: "pf-stack" }, [critical, diagnostics]);
    }

    function stageOf(node) {
      var name = String(node || "").toUpperCase();
      if (name.indexOf("INGEST") >= 0 || name === "START") return "INGESTION";
      if (name.indexOf("VERIFY") >= 0 || name.indexOf("CRITIQUE") >= 0 ||
          name.indexOf("REVISE") >= 0) return "VERIFY";
      if (name.indexOf("FINAL") >= 0 || name.indexOf("OUTPUT") >= 0 ||
          name.indexOf("PUBLISH") >= 0) return "FINAL";
      if (name.charAt(0) === "S" || name.indexOf("GENERATE") >= 0 ||
          name.indexOf("DRAFT") >= 0) return "GENERATE";
      return "OTHER";
    }

    function progressFlow(status) {
      var progress = (status && status.progress) || [];
      if (!progress.length) return null;
      var stages = {
        INGESTION: { key: "INGESTION", label: "Ingest", total: 0, completed: 0 },
        GENERATE: { key: "GENERATE", label: "Generate", total: 0, completed: 0 },
        VERIFY: { key: "VERIFY", label: "Verify", total: 0, completed: 0 },
        FINAL: { key: "FINAL", label: "Publish", total: 0, completed: 0 },
        OTHER: { key: "OTHER", label: "Other", total: 0, completed: 0 }
      };
      progress.forEach(function (node) {
        var stage = stages[stageOf(node && node.node)];
        stage.total += 1;
        if (node && node.status === "completed") stage.completed += 1;
      });
      var list = ["INGESTION", "GENERATE", "VERIFY", "FINAL"]
        .map(function (key) { return stages[key]; })
        .filter(function (stage) { return stage.total > 0; });
      list.forEach(function (stage) {
        stage.sub = stage.completed + "/" + stage.total + " complete";
        stage.tone = stage.completed === stage.total ? "ok" : "warn";
      });
      return K.flow(ctx, list, { label: "Run data flow" });
    }

    function eventTimeline() {
      var buckets = [];
      var now = Date.now();
      var width = 60;
      for (var i = 0; i < width; i += 1) {
        buckets.push({ minute: i, total: 0, ok: 0, warn: 0, fail: 0, info: 0 });
      }
      (state.events || []).forEach(function (event) {
        var raw = event && (event.timestamp || event.at || event.ts);
        var stamp = raw ? Date.parse(raw) : NaN;
        if (!isFinite(stamp)) return;
        var index = width - 1 - Math.floor((now - stamp) / 60000);
        if (index < 0 || index >= width) return;
        var bucket = buckets[index];
        var kind = String(event.type || event.kind || event.event || "").toLowerCase();
        bucket.total += 1;
        if (/fail|error|abort|cancel|timeout/i.test(kind)) bucket.fail += 1;
        else if (/warn|retry|skip|stale/i.test(kind)) bucket.warn += 1;
        else if (/complete|finish|winner|pass/i.test(kind)) bucket.ok += 1;
        else bucket.info += 1;
      });
      return K.timeline(ctx, buckets, {
        label: "Run event volume, last 60 minutes",
        startLabel: "60m ago",
        endLabel: "now"
      });
    }

    function runInspector(status) {
      if (!ctx.inspect) return;
      var progress = (status && status.progress) || [];
      var done = progress.filter(function (node) {
        return node && node.status === "completed";
      }).length;
      var files = (state.artefacts && state.artefacts.files) || {};
      ctx.inspect([
        { title: "Run scope", rows: [
          ["run", state.taskId || "—"],
          ["mode", registry.modeRoute((status && status.mode) || route.sub)
            || (status && status.mode) || route.sub || "—"],
          ["status", (status && status.status) || "—"],
          ["connection", state.connection || "unknown"]
        ] },
        { title: "Run record", rows: [
          ["phases", progress.length ? done + "/" + progress.length : "—"],
          ["sources", (files.sources || []).length],
          ["written", (files.generated || []).length],
          ["events", (state.events || []).length]
        ] },
        { title: "Next", prose:
          "Review the result in Review, compare the checks in Quality, and read the ledger cost in Cost. This run is the shared key for all three." }
      ], "run " + (state.taskId || ""));
    }

    function download(data) {
      try {
        if (!global.Blob || !global.URL || !ctx.doc.createElement) return;
        var blob = new global.Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        var url = global.URL.createObjectURL(blob);
        var link = ctx.doc.createElement("a");
        link.href = url;
        link.download = "run-" + (state.taskId || "export") + ".json";
        ctx.doc.body.appendChild(link);
        link.click();
        ctx.doc.body.removeChild(link);
        global.setTimeout(function () { global.URL.revokeObjectURL(url); }, 1000);
      } catch (ignored) {
        state.exportError = "Export could not be downloaded in this environment.";
        render();
      }
    }

    function refreshStatus() {
      if (!alive || !state.taskId) return;
      ctx.api.status(state.taskId).then(function (res) {
        if (!alive) return;
        if (res.ok) {
          state.status = res.data || {};
          if (state.status.status && state.connection === "unknown") state.connection = "live";
          /* A terminal run reloads once even when an earlier read succeeded:
             the file the run wrote as its answer appears at the end, so an
             artifact list captured while the run was going can be non-null
             and still empty. This must sit outside `if (!state.artefacts)`. */
          if (runIsTerminal()) {
            if (state.artefactsReloaded !== state.taskId) {
              state.artefactsReloaded = state.taskId;
              loadArtefacts();
            }
          } else if (!state.artefacts && !state.artefactsError && !state.artefactsPending) {
            loadArtefacts();
          }
        }
        render();
      });
    }

    function startPolling() {
      if (!state.taskId || poller) return;
      state.connection = "polling";
      render();
      poller = ctx.api.poll(state.taskId, {
        onState: function (result) {
          if (!alive) return;
          if (result.ok && result.state) state.status = result.state;
          else if (!result.ok) state.connection = "offline";
          render();
        }
      });
    }

    function startStream() {
      if (!state.taskId) return;
      if (!ctx.api.streamEvents) { startPolling(); return; }
      stream = ctx.api.streamEvents(state.taskId, {
        onOpen: function () { if (alive) { state.connection = "live"; render(); } },
        onEvent: function (event) {
          if (!alive) return;
          state.events.push(event || {});
          var kind = String((event && (event.type || event.event)) || "");
          if (event && (event.type === "status" || event.event === "status") && event.data) state.status = event.data;
          else if (event && TERMINAL_EVENTS.test(kind)) {
            /* The terminal event is authoritative for the word, but the task
               row can be written a moment later. Paint the terminal state now
               and re-read twice: the first read may still see `running`. */
            var statusWord = String(event.status || "").trim() ||
              (kind === "run_finished" || kind === "run_completed" ? "completed" : "failed");
            state.status = Object.assign({}, state.status || {}, {
              status: statusWord, terminal: true
            });
            loadArtefacts();
            global.setTimeout(function () { if (alive) refreshStatus(); }, 600);
            global.setTimeout(function () { if (alive) refreshStatus(); }, 2400);
            /* The first read may not have the answer yet; 900 ms is after the
             * 600 ms re-read and after the file write in every measured run. */
            global.setTimeout(function () { if (alive) maybeAutoOpenFinal(); }, 900);
          } else if (event && RUN_STATE_EVENTS.test(kind)) {
            /* The event stream carries work events, not the run's own state.
               A run that blocks or finishes emits run_blocked, graph_transition
               and phase — never "status" — so state.status kept the frame
               fetched at page load: the run page read RUNNING and "STATUS live"
               an hour after /api/v3/status/<id> had said blocked, and the phase
               timeline counted the empty progress array it had captured then.
               Re-read the run's state when one of those events arrives. */
            refreshStatus();
          }
          render();
        },
        onError: function () {
          if (!alive) return;
          state.connection = "polling";
          startPolling();
        }
      });
    }

    function submit(description, mode, topology) {
      if (String(mode || "") === "swarm_sequential") {
        /* The chain needs an ordered sequence; this form has no field for it.
         * Refusing here keeps a dead run out of the queue and names the real
         * entry point. */
        state.submitError = SEQUENTIAL_INPUT;
        render();
        return;
      }
      var warning = routingWarning();
      if (warning && warning.blocking) {
        state.submitError = warning.text;
        render();
        return;
      }
      if (!description.trim()) { state.submitError = "Task description is required."; render(); return; }
      if (description.length > 20000) { state.submitError = "Task description exceeds 20,000 characters."; render(); return; }
      closeActiveRun();
      state.starting = true;
      state.startingAt = Date.now();
      state.submitting = true;
      state.submitError = null;
      if (ctx.dock && typeof ctx.dock.setActivity === "function") {
        ctx.dock.setActivity({
          submitting: true,
          starting: true,
          startingAt: state.startingAt,
          mode: mode,
          taskId: null,
          queuedTaskId: null
        });
      }
      render();
      var readyIds = state.sources.filter(function (s) {
        return !s.status || s.status === "ready";
      }).map(function (s) { return s.id; });
      var stage_modes = stageOverrides();
      var payload = {
        task_description: description,
        session_config: { mode: mode }
      };
      if (topology) payload.session_config.topology = topology;
      if (Object.keys(stage_modes).length) payload.session_config.stage_modes = stage_modes;
      var utility_modes = utilityOverrides();
      if (Object.keys(utility_modes).length) payload.session_config.utility_modes = utility_modes;
      payload.session_config.ac_scope = { utility: state.utility !== false };
      if (readyIds.length) payload.source_ids = readyIds;
      ctx.api.submit(payload, { idempotencyKey: idempotencyKey() }).then(function (res) {
        if (!alive) return;
        state.submitting = false;
        state.starting = false;
        if (!res.ok) {
          state.startingAt = null;
          state.submitError = "Submit failed (" + (res.status || res.error) + ")";
          if (ctx.dock && typeof ctx.dock.setActivity === "function") {
            ctx.dock.setActivity({
              submitting: false, starting: false, startingAt: null, mode: null,
              taskId: null, queuedTaskId: null
            });
          }
          render();
          return;
        }
        var data = res.data || {};
        state.taskId = data.task_id || data.id || null;
        state.status = data;
        state.events = [];
        state.artefacts = null;
        clearDraft();
        if (ctx.dock && typeof ctx.dock.setActivity === "function") {
          ctx.dock.setActivity({
            submitting: false,
            starting: false,
            startingAt: null,
            mode: mode,
            taskId: state.taskId,
            queuedTaskId: state.taskId,
            queuedMode: mode
          });
          if (typeof ctx.dock.refresh === "function") ctx.dock.refresh();
        }
        if (state.taskId) { startStream(); refreshStatus(); loadArtefacts(); }
        else {
          state.submitError = "The engine accepted the request but returned no run id.";
          state.startingAt = null;
        }
        render();
      });
    }

    function chipRow() {
      if (!state.sources.length) {
        return K.el(ctx, "span", { cls: "pf-dim", text: "No references attached; the agents generate from the description alone." });
      }
      return K.el(ctx, "span", { cls: "pf-chips", "aria-label": "Attached references" },
        state.sources.map(function (source) {
          var remove = K.el(ctx, "button", {
            type: "button",
            cls: "pf-chip__remove",
            "aria-label": "Remove " + source.title,
            text: "×"
          });
          ctx.dom.hint(remove, "Detach from this run; it stays in your library");
          ctx.dom.on(remove, "click", function () { removeSource(source.id); render(); });
          return K.el(ctx, "span", { cls: "pf-chip", "data-id": source.id }, [
            K.el(ctx, "span", { cls: "pf-chip__label", text: source.title }),
            remove
          ]);
        }));
    }

    function buildPicker() {
      var node = K.el(ctx, "div", { cls: "pf-picker" });
      var listHost = K.el(ctx, "div", { "data-testid": "picker-list" });
      var ingestHost = K.el(ctx, "div", { "data-testid": "picker-ingest" });

      ctx.dom.mount(node, K.region(ctx, {
        key: "work-picker",
        label: "REFERENCES",
        count: state.sources.length + " attached",
        purpose: "Attached references are read before the agents generate, for this run only unless you keep them.",
        body: K.el(ctx, "div", { cls: "pf-stack" }, [
          listHost,
          K.disclosure(ctx, {
            key: "work-picker-new",
            label: "Add new references",
            body: ingestHost
          })
        ])
      }));

      if (PF.components && PF.components.ingest) {
        PF.components.ingest.mount(ingestHost, ctx, {
          host: "drawer",
          scope: "run",
          onCommitted: function (items) {
            items.forEach(function (item) { addSource(item.id, item.title, item.status); });
            render();
          }
        });
      }

      K.get(ctx, "/sources?status=ready&page_size=50").then(function (res) {
        if (!alive) return;
        var rows = res.ok ? rowsOf(res.data) : [];
        /* A reference that extracted nothing cannot contribute to the prompt,
         * so it is not offered. The count is stated rather than silently
         * dropped (Part 347 §347.5.6). */
        var unreadable = rows.filter(function (row) {
          return row.extract && row.extract.chars === 0;
        }).length;
        rows = rows.filter(function (row) {
          return !(row.extract && row.extract.chars === 0);
        });
        if (!rows.length) {
          ctx.dom.mount(listHost, K.el(ctx, "p", { cls: "pf-dim", text: unreadable
            ? "No readable references yet: " + unreadable + " " +
              ctx.dom.plural(unreadable, "stored item", "stored items") +
              " yielded no text."
            : "No ready references in the library yet." }));
          return;
        }
        ctx.dom.mount(listHost, K.table(ctx, [
          { key: "pick", label: "Use", node: function (row) {
            var box = K.el(ctx, "input", { type: "checkbox", "aria-label": "Attach " + (row.title || row.id) });
            box.checked = state.sources.some(function (s) { return s.id === row.id; });
            ctx.dom.on(box, "change", function () {
              if (box.checked) addSource(row.id, row.title || row.name || row.id, row.status);
              else removeSource(row.id);
              render();
            });
            return box;
          } },
          { key: "name", label: "Name", format: function (row) { return row.title || row.name || row.id; } },
          { key: "kind", label: "Kind" },
          { key: "status", label: "Status", format: function (row) { return row.status || "unknown"; } }
        ], rows, { caption: "References available to attach" }));
      });

      return node;
    }

    function referencesBlock() {
      var host = K.el(ctx, "div", { cls: "pf-refs", "data-testid": "references" });

      var toggle = K.button(ctx, state.pickerOpen ? "Close references" : "Add references", function () {
        state.pickerOpen = !state.pickerOpen;
        render();
      }, { ghost: true });
      ctx.dom.hint(toggle, "Attach files, links, or notes the agents read first");

      var row = K.el(ctx, "div", { cls: "pf-row pf-row--between" }, [chipRow(), toggle]);
      var children = [row];
      if (state.refsNotice) children.push(K.el(ctx, "p", { cls: "pf-field__error", text: state.refsNotice }));
      ctx.dom.mount(host, K.el(ctx, "div", { cls: "pf-stack" }, children));

      if (state.pickerOpen) {
        if (!state.pickerNode) state.pickerNode = buildPicker();
        host.appendChild(state.pickerNode);
      }
      return host;
    }

    function composer() {
      var description = K.el(ctx, "textarea", {
        cls: "pf-textarea",
        id: "pf-task-description",
        rows: "8",
        maxlength: "20000",
        "aria-label": "Task description",
        placeholder: "Describe the task. The mode decides how many agents and verification rounds run.",
        "data-testid": "task-description"
      });
      description.value = readDraft();
      description.addEventListener("input", function () {
        writeDraft(description.value);
        var value = description.value;
        var count = ctx.dom.qs(host, "[data-testid=task-count]");
        if (count) count.textContent = value.length + " / 20000";
        var row = ctx.dom.qs(host, '[data-check="description"]');
        if (row) {
          var filled = value.trim().length > 0;
          row.setAttribute("data-tone", filled ? "ok" : "warn");
          var mark = ctx.dom.qs(row, ".pf-health__mark");
          var meta = ctx.dom.qs(row, ".pf-health__meta");
          if (mark) mark.textContent = filled ? "[ok]" : "[—]";
          if (meta) { meta.textContent = filled ? value.length + " / 20000 chars" : "required"; meta.title = meta.textContent; }
        }
      });
      description.addEventListener("keydown", function (event) {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
          event.preventDefault();
          submit(description.value, select.value, topoSelect.value);
        }
      });

      var modes = registry.MODES || [];
      var select = K.el(ctx, "select", {
        cls: "pf-select", id: "pf-mode", "data-testid": "mode-select",
        "aria-label": "Mode"
      }, modes.map(function (mode) {
        return K.el(ctx, "option", {
          value: mode.id,
          text: mode.label,
          title: mode.note + (registry.MODE_SHAPES && registry.MODE_SHAPES[mode.id]
            ? " — " + registry.MODE_SHAPES[mode.id] : "")
        });
      }));
      select.value = route && route.sub && registry.isMode(route.sub) ? route.sub : "swarm_convergence";
      select.addEventListener("change", function () {
        ctx.navigate("work", select.value);
      });

      var topoSelect = K.el(ctx, "select", {
        cls: "pf-select", id: "pf-topology", "data-testid": "topology-select",
        "aria-label": "Swarm topology"
      }, [
        { value: "", text: "Topology: config default (mesh for convergence)" },
        { value: "complete", text: "Complete — all-pairs synchronous barrier" },
        { value: "mesh", text: "Mesh — peer-to-peer graph" },
        { value: "federated", text: "Federated — mesh inside, complete across" },
        { value: "parallel_paths", text: "Parallel paths — complete + mesh, same-member reconciliation" },
        { value: "ring", text: "Ring — directed neighbour cycle" },
        { value: "star", text: "Star — hub and spoke" },
        { value: "debate", text: "Debate — blind opening, crux, blind judge" }
      ].map(function (row) {
        return K.el(ctx, "option", { value: row.value, text: row.text });
      }));

      var warning = routingWarning();
      var count = K.el(ctx, "span", { cls: "pf-dim", "data-testid": "task-count", text: readDraft().length + " / 20000" });
      var blocked = !!(warning && warning.blocking);
      /* The chain mode's ordered sequence is an argument this form cannot
       * carry, so the form states that and refuses to submit a run the runner
       * would reject for a missing sequence. */
      var needsSequence = !!(route && route.sub === "swarm_sequential");
      var SEQUENCE_NOTE_ID = "pf-sequence-cli-note";
      var submitButton = K.button(ctx, state.submitting ? "Submitting…" : "Submit task", function () {
        submit(description.value, select.value, topoSelect.value);
      }, { primary: true, disabled: state.submitting || blocked || needsSequence, testId: "submit-task" });
      if (blocked) ctx.dom.hint(submitButton, "No harness has a route; fix it in Providers & routing");
      if (needsSequence) {
        /* C-05: a disabled control must explain itself, and the explanation is
         * the visible CLI note rendered below — not a tooltip a screen reader
         * never announces. aria-disabled makes the state explicit for AT even
         * though the native disabled attribute already blocks activation. */
        submitButton.setAttribute("aria-disabled", "true");
        submitButton.setAttribute("aria-describedby", SEQUENCE_NOTE_ID);
        submitButton.setAttribute("title", "Disabled: " + SEQUENTIAL_INPUT);
      }
      var warningState = warning
        ? (warning.blocking ? "fail" : "warn")
        : "ok";
      var children = [
        K.field(ctx, "Task description", description,
          "Required. Ctrl+Enter submits; Enter inserts a newline.", null, {
            health: description.value.trim() ? "ok" : null,
            state: description.value.trim() ? "filled" : "empty",
            reason: description.value.trim()
              ? description.value.length + " / 20000 characters."
              : "Required. Ctrl+Enter submits."
          }),
        referencesBlock(),
        K.field(ctx, "Mode", select, "Nine AC modes. The mode is part of the URL, e.g. #/work/swarm_convergence.", null, {
          health: warningState,
          state: warning && warning.blocking ? "blocked" : warning ? "degraded" : "ready",
          reason: warning ? warning.text : "Every enabled harness has a route."
        }),
        K.el(ctx, "div", { cls: "pf-row pf-row--between", "data-testid": "agent-plan-summary-row" }, [
          K.el(ctx, "span", { cls: "pf-muted", "data-testid": "agent-plan-summary",
            text: planSummary(select.value) }),
          K.button(ctx, "Plan agents", function () {
            ctx.navigate("settings", "agents", { mode: select.value });
          }, { ghost: true, testId: "plan-agents" })
        ]),
        stageModeField(modes),
        warning ? K.el(ctx, "p", {
          cls: warning.blocking ? "pf-notice" : "pf-muted",
          "data-kind": warning.blocking ? "blocking" : null,
          role: "status",
          text: warning.text
        }) : null,
        needsSequence ? K.el(ctx, "p", {
          cls: "pf-notice",
          "data-kind": "blocking",
          role: "status",
          id: SEQUENCE_NOTE_ID,
          "data-testid": "sequence-cli-notice",
          text: SEQUENTIAL_INPUT
        }) : null,
            K.el(ctx, "div", { cls: "pf-row pf-row--between" }, [topoSelect, count, submitButton])
      ];
      if (state.submitError) children.push(K.el(ctx, "p", { cls: "pf-field__error", text: state.submitError }));
      return K.card(ctx, "Compose", K.el(ctx, "div", { cls: "pf-stack" }, children), {
        meta: "The draft is kept in sessionStorage until submit or discard."
      });
    }

    /* A capability route keeps its old URL but renders its entry point, not a
     * mode form. Batch/RSI/System compose runs; submitting one as a task would
     * be a control the backend would have to reinterpret. */
    function capabilityCard(capability) {
      var back = K.button(ctx, "Choose an AC mode", function () {
        ctx.navigate("work", "swarm_convergence");
      }, { ghost: true, testId: "capability-back" });
      return K.card(ctx, capability.label + " — integral capability",
        K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "p", { cls: "pf-muted", text: capability.note + "." }),
          K.el(ctx, "p", {
            cls: "pf-notice",
            "data-testid": "capability-notice",
            role: "status",
            text: capability.label + " is not an AC mode, so the composer does not "
              + "submit it. Run it with: " + capability.entry
          }),
          K.el(ctx, "div", { cls: "pf-row pf-row--between" }, [
            K.el(ctx, "code", { text: capability.entry }), back])
        ]),
        { meta: "The AC selector offers the current AC modes; capabilities compose runs." });
    }

    function render() {
      if (!alive) return;
      /* The chain record is loaded only for the chain mode: every other mode
       * keeps the read budget of the surface it always had. */
      if (sequentialMode()) loadSequential();
      var detail = state.taskId
        ? runDetail()
        : K.el(ctx, "div", { cls: "pf-stack" }, [submitChecklist(), recentRegion()]);
      if (state.taskId) {
        runInspector(state.status);
      } else if (ctx.inspect) {
        var warning = routingWarning();
        ctx.inspect([
          { title: "Compose scope", rows: [
            ["draft", readDraft().length + " chars"],
            ["references", state.sources.length + " attached"],
            ["mode", (route && route.sub) || "swarm_convergence"],
            ["routes", state.modeFacts
              ? (state.modeFacts.routable || 0) + "/" + (state.modeFacts.total || 0)
              : "—"]
          ] },
          { title: "Next", prose: warning
            ? warning.text
            : "Submit, then read the run's phases, events, workflow, and files. The run is the shared key for Review, Quality, and Cost." }
        ], "composer");
      }
      var capability = route && route.sub && registry.isCapability
        ? registry.capabilityFor(route.sub) : null;
      var composerChildren;
      if (capability && !state.taskId) {
        composerChildren = [composeBand(), capabilityCard(capability), routingRegion()];
      } else {
        composerChildren = [
          composeBand(),
          K.el(ctx, "div", { cls: "pf-grid pf-grid--2 pf-grid--top" }, [
            K.el(ctx, "div", { cls: "pf-stack" }, [composer(), composerActivity()]),
            detail
          ]),
          routingRegion()
        ];
        /* The chain mode's record sits under the composer it cannot be expressed
         * in: the ordered sequence is a CLI argument, so the region states that
         * and shows the latest chain instead of pretending a select is enough. */
        if (sequentialMode() && !state.taskId) composerChildren.push(sequentialRegion());
      }
      ctx.dom.mount(host, K.section(
        ctx,
        state.taskId ? "Run " + state.taskId : "Work",
        state.taskId
          ? [detail]
          : composerChildren,
        {
          status: state.taskId
            ? K.badge(ctx, (state.status && state.status.status) || "submitted",
                      K.statusKind(state.status && state.status.status))
            : K.badge(ctx, "Ready", "info"),
          updatedAt: state.status && state.status.updated_at
            ? Date.parse(state.status.updated_at) || Date.now()
            : Date.now(),
          purpose: state.taskId
            ? "One run's measured record: phases, data flow, events, files, workflow, and agents."
            : (capability
              ? "A capability's entry point. It composes runs; it is not an AC mode."
              : "Compose one task, attach references, choose a mode, and read the run's measured record.")
        }
      ));
    }

    hydratePending();
    loadModeFacts();
    loadAgentPlan();
    loadRecent();
    render();
    var clockTimer = global.setInterval(function () {
      if (alive) K.updateRunClocks(host, Date.now());
    }, 1000);
    var queriedRun = runFromRoute(route);
    if (queriedRun) openRun(queriedRun, route && route.sub);
    else if (state.taskId) { startStream(); refreshStatus(); loadArtefacts(); }

    return {
      update: function (nextRoute) {
        var previous = route;
        route = nextRoute;
        var wanted = runFromRoute(nextRoute);
        var previousRun = runFromRoute(previous);
        if (wanted && wanted !== previousRun) {
          openRun(wanted, nextRoute && nextRoute.sub);
        } else if (!wanted && previousRun) {
          /* Leaving a run for the composer closes the stream and clears the
           * selection. A mode change and a removed ?run= are both exits. */
          closeLive();
          state.taskId = null;
          state.status = null;
          state.artefacts = null;
          state.artefactsError = null;
          state.events = [];
          state.connection = "unknown";
          resetSequential();
          loadRecent(true);
          render();
        } else if (!wanted && previous && previous.sub !== nextRoute.sub) {
          state.taskId = null;
          state.status = null;
          state.artefacts = null;
          state.artefactsError = null;
          resetSequential();
          loadRecent(true);
          render();
        } else {
          render();
        }
      },
      unmount: function () {
        alive = false;
        if (clockTimer !== null) global.clearInterval(clockTimer);
        closeLive();
        closeActiveRun();
        if (ctx.dock && typeof ctx.dock.setActivity === "function") {
          ctx.dock.setActivity({
            submitting: false, starting: false, startingAt: null, mode: null,
            taskId: null, queuedTaskId: null
          });
        }
      }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["work"] = {
    mount: mount,
    ledgerRows: ledgerRows,
    sequentialRows: sequentialRows,
    sequentialFacts: sequentialFacts
  };
})(typeof window !== "undefined" ? window : globalThis);
