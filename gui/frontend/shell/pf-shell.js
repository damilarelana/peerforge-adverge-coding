/* PeerForge Adverge — Part 341 §341.17.9 — shell composition root + API client.
 *
 * Two responsibilities, both of which exist so that no surface has to solve
 * them again:
 *
 *   1. Build the frame: navigation, the surface host, the status bar, the help
 *      drawer, and the keyboard map. Mount exactly one surface at a time.
 *   2. Provide a single API client with one failure convention, so a surface
 *      never sees a thrown promise and never invents its own error shape.
 *
 * ---------------------------------------------------------------------------
 * Why the event stream is read with fetch() instead of EventSource
 * ---------------------------------------------------------------------------
 * `GET /api/v3/events/{task_id}` is declared with
 * `dependencies=[Depends(require_api_key)]`, i.e. it authenticates with an
 * `Authorization: Bearer <key>` request header. The browser `EventSource`
 * constructor cannot set request headers — that is a platform limitation, not
 * an oversight in the client. Using EventSource therefore guarantees a 401 and
 * a stream that reconnects forever in silence.
 *
 * Three ways out exist. Sending the key as a query parameter would put the
 * credential in server logs, proxy logs, and Referer headers: rejected.
 * Disabling auth on the stream would make every run's event log world
 * readable: rejected. The remaining option — and the one implemented here — is
 * to read the SSE body from a normal `fetch()` response, which does support
 * headers, and parse the `data:` frames incrementally. It is ~40 lines, it
 * keeps the server contract unchanged, and it is the only option that does not
 * weaken authentication (§341.8.4).
 *
 * When the stream cannot be established or dies mid-run, the shell falls back
 * to polling `GET /api/v3/status/{task_id}` on an interval and says "Polling"
 * in the status bar instead of "Live". Degraded is visible; silent is not.
 *
 * No DOM access at module load: everything happens inside createShell().
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  var DEFAULT_BASE = "/api/v3";
  var DEFAULT_TIMEOUT = 15000;
  var POLL_MS = 2000;

  /* ---------------------------------------------------------------------- */
  /* API client                                                             */
  /* ---------------------------------------------------------------------- */

  function createApi(options) {
    var opts = options || {};
    var base = (opts.base || DEFAULT_BASE).replace(/\/+$/, "");
    var apiKey = opts.apiKey || null;
    var fetchImpl = opts.fetchImpl || (global.fetch ? global.fetch.bind(global) : null);
    var timeoutMs = typeof opts.timeoutMs === "number" ? opts.timeoutMs : DEFAULT_TIMEOUT;
    var Clock = opts.clock || { now: function () { return Date.now(); } };
    var AbortCtl = opts.AbortController || global.AbortController || null;

    function url(path) {
      if (/^https?:\/\//i.test(path)) return path;
      return base + (path.charAt(0) === "/" ? path : "/" + path);
    }

    function headers(extra) {
      var h = { Accept: "application/json" };
      if (apiKey) h.Authorization = "Bearer " + apiKey;
      if (extra) Object.keys(extra).forEach(function (k) { h[k] = extra[k]; });
      return h;
    }

    /* request() never throws and never returns a bare promise rejection.
     * Result shape: {ok, status, data, error, at}
     *   error is one of: "no-fetch" | "timeout" | "network" | "http" | "json" | "aborted"
     */
    function request(method, path, body, requestOptions) {
      var rOpts = requestOptions || {};
      var at = Clock.now();
      if (!fetchImpl) {
        return Promise.resolve({ ok: false, status: 0, data: null, error: "no-fetch", at: at });
      }
      var controller = AbortCtl ? new AbortCtl() : null;
      var timer = null;
      var init = {
        method: method,
        headers: headers(rOpts.headers),
        credentials: rOpts.credentials || "same-origin"
      };
      if (body !== undefined && body !== null) {
        if (typeof FormData !== "undefined" && body instanceof FormData) {
          init.body = body;
          delete init.headers["Content-Type"];
        } else if (typeof body === "string") {
          init.body = body;
          init.headers["Content-Type"] = "application/json";
        } else {
          init.body = JSON.stringify(body);
          init.headers["Content-Type"] = "application/json";
        }
      }
      if (controller) init.signal = controller.signal;

      var timeout = typeof rOpts.timeoutMs === "number" ? rOpts.timeoutMs : timeoutMs;
      var timerPromise = new Promise(function (resolve) {
        if (!controller || timeout <= 0) return;
        timer = global.setTimeout(function () {
          try { controller.abort(); } catch (ignored) { /* already settled */ }
          resolve({ ok: false, status: 0, data: null, error: "timeout", at: at });
        }, timeout);
      });

      var fetchPromise = fetchImpl(url(path), init).then(function (response) {
        return response.text().then(function (text) {
          var data = null;
          if (text) {
            try { data = JSON.parse(text); } catch (error) { data = null; }
          }
          if (!response.ok) {
            return {
              ok: false,
              status: response.status,
              data: data,
              error: "http",
              retryAfter: response.headers && response.headers.get
                ? response.headers.get("Retry-After")
                : null,
              at: at
            };
          }
          if (text && data === null) {
            return { ok: false, status: response.status, data: null, error: "json", at: at };
          }
          return { ok: true, status: response.status, data: data, error: null, at: at };
        });
      }).catch(function (error) {
        var aborted = error && (error.name === "AbortError" || /abort/i.test(String(error.name)));
        return {
          ok: false,
          status: 0,
          data: null,
          error: aborted ? "aborted" : "network",
          at: at
        };
      });

      var settled = controller
        ? Promise.race([fetchPromise, timerPromise])
        : fetchPromise;

      return settled.then(function (result) {
        if (timer !== null) global.clearTimeout(timer);
        return result;
      });
    }

    function get(path, requestOptions) { return request("GET", path, null, requestOptions); }
    function post(path, body, requestOptions) { return request("POST", path, body, requestOptions); }

    /* --- discovery --- */
    function info() { return get("/info"); }
    function capabilities() { return get("/capabilities"); }
    function health() { return get("/health", { timeoutMs: 5000 }); }
    function schema() { return get("/schema"); }
    function queueDepth() { return get("/queue/depth", { timeoutMs: 5000 }); }
    function modes() { return get("/modes"); }
    function agents() { return get("/agents"); }

    /* --- tasks --- */
    function tasks() { return get("/tasks"); }
    function status(taskId) {
      if (!taskId) return Promise.resolve({ ok: false, status: 0, data: null, error: "http", at: Clock.now() });
      return get("/status/" + encodeURIComponent(taskId), { timeoutMs: 8000 });
    }
    function result(taskId) {
      return get("/result/" + encodeURIComponent(taskId));
    }
    function submit(payload, submitOptions) {
      var sOpts = submitOptions || {};
      var headers = {};
      if (sOpts.idempotencyKey) headers["Idempotency-Key"] = sOpts.idempotencyKey;
      return post("/run", payload, { headers: headers });
    }
    function stop(taskId) { return post("/stop/" + encodeURIComponent(taskId), null); }
    function exportSession(taskId) {
      return get("/session/" + encodeURIComponent(taskId) + "/export", { timeoutMs: 30000 });
    }
    function startRsi(payload) { return post("/rsi/start", payload); }
    function releaseGate(benchmarkDir) { return post("/release-gate", { benchmark_dir: benchmarkDir }, { timeoutMs: 120000 }); }

    /* --- event stream over fetch (see the header comment) --- */
    function streamEvents(taskId, handlers) {
      var h = handlers || {};
      var onEvent = typeof h.onEvent === "function" ? h.onEvent : function () {};
      var onError = typeof h.onError === "function" ? h.onError : function () {};
      var onOpen = typeof h.onOpen === "function" ? h.onOpen : function () {};
      var controller = AbortCtl ? new AbortCtl() : null;
      var stopped = false;

      var start = Promise.resolve();
      if (!fetchImpl) {
        onError({ error: "no-fetch" });
        return { close: function () {}, done: Promise.resolve() };
      }

      var done = fetchImpl(url("/events/" + encodeURIComponent(taskId)), {
        method: "GET",
        headers: headers({ Accept: "text/event-stream" }),
        credentials: "same-origin",
        signal: controller ? controller.signal : undefined
      }).then(function (response) {
        if (!response.ok) {
          onError({ error: "http", status: response.status });
          return null;
        }
        onOpen();
        if (!response.body || typeof response.body.getReader !== "function") {
          onError({ error: "no-stream" });
          return null;
        }
        var reader = response.body.getReader();
        var decoder = new TextDecoder("utf-8");
        var buffer = "";

        function pump() {
          if (stopped) return Promise.resolve();
          return reader.read().then(function (chunk) {
            if (chunk.done) return null;
            buffer += decoder.decode(chunk.value, { stream: true });
            /* SSE frames are separated by a blank line. Only complete frames
             * are parsed, so a frame split across two TCP chunks is not
             * corrupted — this is the bug that makes hand-rolled SSE parsers
             * drop events under load. */
            var split;
            while ((split = buffer.indexOf("\n\n")) >= 0) {
              var frame = buffer.slice(0, split);
              buffer = buffer.slice(split + 2);
              frame.split("\n").forEach(function (line) {
                if (line.indexOf("data:") !== 0) return;
                var payload = line.slice(5);
                if (payload.charAt(0) === " ") payload = payload.slice(1);
                if (!payload) return;
                var parsed;
                try { parsed = JSON.parse(payload); } catch (error) { return; }
                onEvent(parsed);
              });
            }
            return pump();
          });
        }
        return pump();
      }).catch(function (error) {
        if (stopped) return null;
        var aborted = error && (error.name === "AbortError" || /abort/i.test(String(error.name)));
        if (!aborted) onError({ error: "network" });
        return null;
      });

      return {
        close: function () {
          stopped = true;
          if (controller) { try { controller.abort(); } catch (ignored) { /* nothing */ } }
        },
        done: start.then(function () { return done; })
      };
    }

    /* Poll a task until it reaches a terminal state. Used as the streaming
     * fallback and by surfaces that only need the final state. */
    function poll(taskId, handlers) {
      var h = handlers || {};
      var onState = typeof h.onState === "function" ? h.onState : function () {};
      var interval = typeof h.intervalMs === "number" ? h.intervalMs : POLL_MS;
      var maxAttempts = typeof h.maxAttempts === "number" ? h.maxAttempts : 0;
      var attempts = 0;
      var stopped = false;
      var timer = null;

      var TERMINAL = ["completed", "failed", "cancelled", "blocked", "timeout", "error",
        "winner_selected", "interrupted", "no_improvement", "no_lift"];

      function tick() {
        if (stopped) return;
        attempts += 1;
        status(taskId).then(function (res) {
          if (stopped) return;
          if (!res.ok) {
            onState({ ok: false, error: res.error, attempts: attempts });
          } else {
            onState({ ok: true, state: res.data, attempts: attempts });
            if (res.data && TERMINAL.indexOf(res.data.status) >= 0) return;
          }
          if (maxAttempts && attempts >= maxAttempts) return;
          timer = global.setTimeout(tick, interval);
        });
      }

      tick();
      return {
        close: function () { stopped = true; if (timer !== null) global.clearTimeout(timer); }
      };
    }

    return {
      base: base,
      request: request,
      get: get,
      post: post,
      info: info,
      capabilities: capabilities,
      health: health,
      schema: schema,
      queueDepth: queueDepth,
      modes: modes,
      agents: agents,
      tasks: tasks,
      status: status,
      result: result,
      submit: submit,
      stop: stop,
      exportSession: exportSession,
      startRsi: startRsi,
      releaseGate: releaseGate,
      streamEvents: streamEvents,
      poll: poll
    };
  }

  /* ---------------------------------------------------------------------- */
  /* Shell                                                                  */
  /* ---------------------------------------------------------------------- */

  var SHORTCUT_SURFACES = ["overview", "work", "sources", "review", "runs", "quality", "cost", "settings"];

  /* Part 362 §362.4.2 — each rail row names the work it owns in one line.
   * A hint is not a second label and not a sentence. */
  var SURFACE_HINT = {
    overview: "state · runs · next",
    work: "compose · run · ledger",
    sources: "library · add · patterns",
    review: "queue · history · chats",
    runs: "all · graph · time-travel",
    quality: "invariants · checks",
    cost: "spend · budget · pareto",
    settings: "appearance · providers · data"
  };

  /* ---------------------------------------------------------------------- */
  /* Lower-left progress dock — pure page/view + measured-state derivation  */
  /* ---------------------------------------------------------------------- */

  function dockShortId(value) {
    var text = String(value || "").trim();
    return text.length > 12 ? text.slice(0, 12) + "…" : text;
  }

  /* The dock always names the page and the view the operator is looking at.
   * The route's query is part of the view: Work without ?run= is the composer,
   * with ?run= it is a run detail; Runs without a selected run is the list. */
  function dockView(route) {
    var r = route || {};
    var surface = String(r.surface || "overview");
    var sub = String(r.sub || (surface === "overview" ? "home" : ""));
    var query = r.query || {};
    var runId = query.run ? String(query.run) : "";
    var itemId = query.item ? String(query.item) : "";
    var view = sub || "page";
    var label = surface + (sub ? " · " + sub : "");
    if (surface === "work") {
      if (runId) {
        view = "run";
        label = "work · " + (sub || "run") + " · run " + dockShortId(runId);
      } else {
        view = "composer";
        label = "work · " + (sub || "composer") + " · compose";
      }
    } else if (surface === "runs") {
      if (runId || itemId) {
        view = "detail";
        label = "runs · " + (runId ? "run " + dockShortId(runId)
          : "item " + dockShortId(itemId));
      } else {
        view = "list";
        label = "runs · " + (sub || "all") + " · list";
      }
    } else if (surface === "sources") {
      view = sub === "add" ? "add" : (sub === "patterns" ? "patterns" : "library");
      label = "sources · " + view;
    } else if (surface === "review") {
      view = sub || "queue";
      label = "review · " + view + (itemId ? " · item " + dockShortId(itemId) : "");
    } else if (surface === "quality" || surface === "cost" ||
               surface === "overview" || surface === "settings") {
      view = sub || (surface === "overview" ? "home" : "page");
      label = surface + " · " + view;
    } else {
      view = sub || "page";
      label = surface + (sub ? " · " + sub : "");
    }
    return {
      surface: surface,
      sub: sub,
      view: view,
      label: label,
      runId: runId,
      itemId: itemId
    };
  }

  function dockKindOf(status) {
    var statusKey = String(status || "").trim().toLowerCase();
    if (/^(completed|complete|ok|success|passed|done|ready|stored|saved|accepted|applied|promoted|winner_selected|kept)$/.test(statusKey)) {
      return "done";
    }
    if (/^(running|active|in_progress|started|starting|uploading)$/.test(statusKey)) {
      return "running";
    }
    if (/^(failed|fail|error|timeout|blocked|halted|rejected)$/.test(statusKey)) {
      return "failed";
    }
    if (/^(cancelled|canceled|stopped|skipped|interrupted|reverted|duplicate)$/.test(statusKey)) {
      return "stopped";
    }
    return "pending";
  }

  function dockProgressFromSegments(segments, unitWord) {
    if (!segments || !segments.length) return null;
    var counts = { done: 0, running: 0, failed: 0, stopped: 0, pending: 0 };
    var runningNode = "";
    var failedNode = "";
    segments.forEach(function (seg) {
      var kind = seg.kind || dockKindOf(seg.status);
      if (!Object.prototype.hasOwnProperty.call(counts, kind)) kind = "pending";
      counts[kind] += 1;
      if (kind === "running" && !runningNode) runningNode = String(seg.node || "");
      if (kind === "failed" && !failedNode) failedNode = String(seg.node || "");
    });
    var total = segments.length;
    var word = unitWord || (total === 1 ? "phase" : "phases");
    var valuetext = counts.done + " of " + total + " " + word + " complete";
    if (counts.failed) valuetext += " · " + counts.failed + " failed";
    if (counts.stopped) valuetext += " · " + counts.stopped + " stopped";
    if (counts.running) valuetext += " · " + counts.running + " running";
    return {
      total: total,
      done: counts.done,
      running: counts.running,
      failed: counts.failed,
      stopped: counts.stopped,
      pending: counts.pending,
      text: counts.done + "/" + total,
      valuetext: valuetext,
      segments: segments,
      current: runningNode || failedNode || ""
    };
  }

  function dockProgressFromNodes(progress, unitWord) {
    var rows = Array.isArray(progress) ? progress : [];
    var segments = [];
    rows.forEach(function (row, index) {
      if (!row || typeof row !== "object") return;
      var node = String(row.node || row.label || row.id || ("phase " + (index + 1)));
      var status = String(row.status || "pending");
      segments.push({ node: node, status: status, kind: dockKindOf(status) });
    });
    return dockProgressFromSegments(segments, unitWord);
  }

  function dockProgressFromSequential(payload) {
    if (!payload || !Array.isArray(payload.steps)) return null;
    var segments = payload.steps.map(function (step, index) {
      var s = step || {};
      var n = s.n !== null && s.n !== undefined && s.n !== "" ? String(s.n) : String(index + 1);
      var agent = String(s.agent || "step");
      var decision = String(s.decision || "").toLowerCase();
      var status = "pending";
      if (s.error || decision === "failed") status = "failed";
      else if (/^(skipped|stopped|rejected)$/.test(decision)) status = "stopped";
      else if (decision || s.commit) status = "completed";
      return { node: n + " " + agent, status: status, kind: dockKindOf(status) };
    });
    return dockProgressFromSegments(segments, "steps");
  }

  function dockProgressFromIngest(ingest) {
    if (!ingest || !ingest.active || !Array.isArray(ingest.rows) || !ingest.rows.length) {
      return null;
    }
    var segments = ingest.rows.map(function (row, index) {
      var r = row || {};
      var status = String(r.status || "staged");
      var kind = status === "queued" ? "done" : dockKindOf(status);
      if (kind === "pending" && status === "staged") kind = "pending";
      return {
        node: String(r.name || r.title || ("item " + (index + 1))),
        status: status,
        kind: kind
      };
    });
    return dockProgressFromSegments(segments, "items");
  }

  function dockTimeMs(value) {
    if (value === null || value === undefined || value === "") return null;
    if (typeof value === "number") {
      if (!isFinite(value) || value <= 0) return null;
      return value > 1e11 ? value : value * 1000;
    }
    var parsed = Date.parse(String(value));
    return isNaN(parsed) ? null : parsed;
  }

  function dockElapsedMs(run, status, now) {
    var source = status || run || {};
    var ms = null;
    if (run && typeof run.elapsed_ms === "number") ms = run.elapsed_ms;
    else if (typeof source.elapsed_ms === "number") ms = source.elapsed_ms;
    else if (typeof source.duration_ms === "number") ms = source.duration_ms;
    if (ms !== null && isFinite(ms)) return Math.max(0, ms);
    var started = dockTimeMs(source.started_at || source.created_at || source.started ||
      (run && (run.started_at || run.created_at || run.started)));
    if (started === null) return null;
    var active = !!(run && (run.live || /^(queued|starting|running|active|in_progress|cancelling)$/i
      .test(String(run.status || ""))));
    if (!active) return null;
    return Math.max(0, now - started);
  }

  function dockElapsedText(ms) {
    if (typeof ms !== "number" || !isFinite(ms) || ms < 0) return "";
    var total = Math.floor(ms / 1000);
    var h = Math.floor(total / 3600);
    var m = Math.floor((total % 3600) / 60);
    var s = total % 60;
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return h > 0 ? h + ":" + p2(m) + ":" + p2(s) : p2(m) + ":" + p2(s);
  }

  function dockStatusWord(raw, liveFlag) {
    var statusKey = String(raw || "").trim().toLowerCase();
    if (statusKey === "queued" || statusKey === "submitted" || statusKey === "pending") {
      return { word: "Queued", tone: "live", live: true };
    }
    if (statusKey === "starting") return { word: "Starting", tone: "live", live: true };
    if (statusKey === "running" || statusKey === "active" || statusKey === "in_progress" || statusKey === "started") {
      return { word: "Running", tone: "live", live: true };
    }
    if (statusKey === "cancelling" || statusKey === "stopping") {
      return { word: "Cancelling", tone: "live", live: true };
    }
    if (statusKey === "completed" || statusKey === "winner_selected" || statusKey === "no_improvement" ||
        statusKey === "no_lift" || statusKey === "ok" || statusKey === "success") {
      return { word: "Completed", tone: "ok", live: false };
    }
    if (statusKey === "failed" || statusKey === "error") {
      return { word: "Failed", tone: "fail", live: false };
    }
    if (statusKey === "blocked") return { word: "Blocked", tone: "fail", live: false };
    if (statusKey === "timeout") return { word: "Timed out", tone: "fail", live: false };
    if (statusKey === "cancelled" || statusKey === "canceled" || statusKey === "stopped") {
      return { word: "Cancelled", tone: "warn", live: false };
    }
    if (statusKey === "interrupted") {
      return { word: "Interrupted", tone: "warn", live: false };
    }
    if (statusKey === "partial") {
      return { word: "Partially completed", tone: "warn", live: false };
    }
    if (statusKey) {
      return {
        word: statusKey.charAt(0).toUpperCase() + statusKey.slice(1).replace(/_/g, " "),
        tone: liveFlag ? "live" : "idle",
        live: !!liveFlag
      };
    }
    if (liveFlag) return { word: "Running", tone: "live", live: true };
    return null;
  }

  /* Pure dock model. Every input is a real payload the shell already reads:
   * the active/queued /tasks row, /status/{id}, /sequential/status, the runtime
   * chip, or the Work/ingest surface's own submitting state. When no measured
   * done/total exists, progress is null (no invented percentage or 0/0). */
  function dockModel(input) {
    var o = input || {};
    var view = dockView(o.route || {});
    var now = typeof o.now === "number" ? o.now : Date.now();
    var activity = o.activity || {};
    var run = o.run || null;
    var sequential = o.sequential || null;
    var runtime = o.runtime || null;
    var ingest = o.ingest || null;
    var runtimeUnits = runtime && runtime.runtime && Array.isArray(runtime.runtime.units)
      ? runtime.runtime.units : [];
    var liveUnit = null;
    runtimeUnits.forEach(function (unit) {
      if (liveUnit || !unit) return;
      if (/^(queued|running|stopping|active)$/i.test(String(unit.state || ""))) liveUnit = unit;
    });
    var runtimeLive = !!liveUnit || !!(runtime && runtime.runtime &&
      Number(runtime.runtime.live) > 0);

    function result(extra) {
      var base = {
        context: view.label,
        view: view,
        state: "idle",
        stateWord: "No active task",
        tone: "idle",
        live: false,
        runId: "",
        mode: "",
        status: "idle",
        progress: null,
        count: "",
        stage: "",
        elapsedMs: null,
        elapsedText: "",
        valuetext: "No active task"
      };
      Object.keys(extra || {}).forEach(function (key) { base[key] = extra[key]; });
      return base;
    }

    if (activity.submitting || activity.starting) {
      return result({
        state: "live",
        stateWord: "Starting",
        tone: "live",
        live: true,
        runId: activity.taskId ? String(activity.taskId) : "",
        mode: activity.mode ? String(activity.mode) : "",
        status: "starting",
        stage: "waiting for the run id",
        valuetext: "Starting"
      });
    }

    if (run) {
      var response = dockStatusWord(run.status, run.live === true);
      var id = String(run.task_id || run.id || "");
      var mode = String(run.mode || "");
      var progress = null;
      if (mode === "swarm_sequential" && sequential) {
        progress = dockProgressFromSequential(sequential);
      }
      if (!progress) progress = dockProgressFromNodes(run.progress, "phases");
      if (!progress && sequential && sequential.task_id &&
          String(sequential.task_id) === id) {
        progress = dockProgressFromSequential(sequential);
      }
      var stage = "";
      if (progress && progress.current) stage = progress.current;
      if (!stage && run.step && run.step.node) stage = String(run.step.node);
      if (mode === "swarm_sequential" && sequential &&
          sequential.failed_step !== null && sequential.failed_step !== undefined) {
        stage = "failed step " + sequential.failed_step +
          (stage ? " · " + stage : "");
      }
      if (!stage && liveUnit) stage = String(liveUnit.label || liveUnit.kind || "runtime activity");
      if (!stage && progress && !progress.running && !response) {
        stage = progress.current || "";
      }
      var live = response ? response.live : !!(run.live || runtimeLive);
      if (mode === "swarm_sequential" && sequential && sequential.running === true) {
        live = true;
      }
      var stateWord = response ? response.word : (live ? "Running" : "Recorded");
      var tone = response ? response.tone : (live ? "live" : "idle");
      if (live && tone !== "fail" && tone !== "warn") tone = "live";
      var elapsedMs = dockElapsedMs(run, run, now);
      return result({
        state: live ? "live" : (tone === "ok" ? "ok" : tone),
        stateWord: stateWord,
        tone: tone,
        live: live,
        runId: id,
        mode: mode,
        status: String(run.status || ""),
        progress: progress,
        count: progress ? progress.text : "",
        stage: stage,
        elapsedMs: elapsedMs,
        elapsedText: dockElapsedText(elapsedMs),
        valuetext: progress ? progress.valuetext : stateWord
      });
    }

    if (activity.queuedTaskId &&
        (!activity.queuedAt || now - Number(activity.queuedAt) <= 20000)) {
      return result({
        state: "live",
        stateWord: "Queued",
        tone: "live",
        live: true,
        runId: String(activity.queuedTaskId),
        mode: activity.queuedMode ? String(activity.queuedMode) : "",
        status: "queued",
        stage: "waiting for a worker",
        valuetext: "Queued"
      });
    }

    if (ingest && ingest.active) {
      var ingestProgress = dockProgressFromIngest(ingest);
      if (ingestProgress) {
        var ingestStage = ingest.current ? String(ingest.current)
          : (ingestProgress.current || "");
        return result({
          state: "live",
          stateWord: "Ingesting",
          tone: "live",
          live: true,
          status: "ingesting",
          progress: ingestProgress,
          count: ingestProgress.text,
          stage: ingestStage,
          valuetext: ingestProgress.valuetext
        });
      }
    }

    if (runtimeLive) {
      var unitLabel = liveUnit ? String(liveUnit.label || liveUnit.kind || "runtime activity") : "";
      return result({
        state: "live",
        stateWord: "Running",
        tone: "live",
        live: true,
        runId: runtime && runtime.task ? String(runtime.task) : "",
        stage: unitLabel,
        valuetext: "Running"
      });
    }

    return result({});
  }

  function createShell(options) {
    var opts = options || {};
    var win = opts.win || global;
    var doc = opts.doc || win.document;
    if (!doc) throw new Error("PF.shell: a document is required");

    var dom = PF.dom;
    var registry = PF.registry;
    var focus = PF.focus;
    var errors = PF.errors;
    if (!dom || !registry) throw new Error("PF.shell: pf-dom.js and pf-registry.js must load first");

    var problems = registry.validateRegistry();
    if (problems.length) {
      /* A malformed registry is a build error. Throwing here means it is caught
       * by the boot sequence and shown, instead of producing a shell whose
       * navigation silently omits a surface. */
      throw new Error("PF.shell: registry invalid — " + problems.join("; "));
    }

    /* --- state --- */
    var store = PF.store.createStore({
      surface: "overview",
      sub: "home",
      mode: "swarm_convergence",
      connection: "unknown",
      health: null,
      info: null,
      queue: null,
      spend: null,
      persistence: null,
      errorCount: 0,
      lastError: null,
      route: null
    });

    var boundary = errors.createBoundary({
      store: store,
      onFatal: function (entry) {
        if (win.console && win.console.error) win.console.error("PF fatal:", entry.where, entry.message);
      }
    });

    var api = opts.api || createApi({ apiKey: opts.apiKey, base: opts.base, fetchImpl: opts.fetchImpl });

    /* --- frame --- */
    var root = dom.h(doc, "div", { cls: "pf-shell", id: "pf-shell" });

    var skipLink = dom.h(doc, "a", {
      cls: "pf-skip-link",
      href: "#pf-surface-host",
      text: "Skip to content"
    });

    var nav = dom.h(doc, "nav", {
      cls: "pf-nav",
      id: "pf-nav",
      "aria-label": "Surfaces"
    });

    var navButtons = registry.SURFACES.map(function (surface, index) {
      var badge = dom.h(doc, "span", {
        cls: "pf-nav__badge",
        "data-tone": "muted",
        hidden: true
      });
      var button = dom.h(doc, "button", {
        type: "button",
        cls: "pf-nav__item",
        "data-surface": surface.id,
        "aria-current": "false",
        "aria-label": surface.ariaLabel,
        "data-focus-key": "nav-" + surface.id
      }, [
        dom.h(doc, "span", {
          cls: "pf-nav__num",
          text: (index + 1 < 10 ? "0" : "") + (index + 1)
        }),
        dom.h(doc, "span", { cls: "pf-nav__label", text: surface.title }),
        badge,
        dom.h(doc, "span", {
          cls: "pf-nav__hint",
          text: SURFACE_HINT[surface.id] || surface.defaultSub
        })
      ]);
      dom.on(button, "click", function () { navigate(surface.id, surface.defaultSub); });
      dom.append(nav, button);
      button.__pfBadge = badge;
      return button;
    });

    var inspectorButton = dom.h(doc, "button", {
      type: "button",
      cls: "pf-shortcut",
      "data-testid": "inspector-toggle",
      "aria-pressed": "true",
      "aria-controls": "pf-inspector",
      "data-focus-key": "nav-inspector",
      text: "Inspector"
    });

    var themeButton = dom.h(doc, "button", {
      type: "button",
      cls: "pf-shortcut",
      "data-testid": "theme-toggle",
      "aria-label": "Switch to light theme",
      "data-focus-key": "nav-theme",
      text: "Theme"
    });

    var helpButton = dom.h(doc, "button", {
      type: "button",
      cls: "pf-shortcut",
      "data-testid": "help-open",
      "aria-haspopup": "dialog",
      "aria-controls": "pf-help-drawer",
      "aria-label": "Open help",
      "data-focus-key": "nav-help",
      text: "Help"
    });

    /* The header carries the always-visible liveness fact. The status bar
       repeats it in dense form; this is the one place a first-time operator
       can read "is the daemon alive, and when did it last answer". */
    var connectionDot = dom.h(doc, "span", {
      cls: "pf-dot", "data-state": "unknown", "aria-hidden": "true"
    });
    var connectionText = dom.h(doc, "span", {
      cls: "pf-header__state-text", "data-testid": "header-connection", text: "Connecting"
    });
    var updatedText = dom.h(doc, "span", {
      cls: "pf-header__updated", "data-testid": "header-updated", text: "updated —"
    });
    var headerStatus = dom.h(doc, "div", {
      cls: "pf-header__status", role: "group",
      "aria-label": "Service liveness"
    }, [connectionDot, connectionText, updatedText]);

    var brandVersion = dom.h(doc, "span", {
      cls: "pf-brand__version", "data-testid": "brand-version", text: "v9.10"
    });

    /* Breadcrumb: app / surface · sub. The only one-line statement of place. */
    var crumbHere = dom.h(doc, "span", {
      cls: "pf-crumb__here",
      "data-testid": "header-crumb",
      text: "overview · home"
    });
    var crumb = dom.h(doc, "span", { cls: "pf-crumb", "aria-label": "Current location" }, [
      dom.h(doc, "span", { text: "Ṣètò" }),
      dom.h(doc, "span", { cls: "pf-crumb__sep", text: "/" }),
      crumbHere
    ]);

    /* Context facts: label above value, no boxes. Part 362 §362.4.1. */
    var contextCells = {};
    function contextCell(key, label) {
      var value = dom.h(doc, "span", { cls: "pf-context__value", text: "—" });
      var cell = dom.h(doc, "span", {
        cls: "pf-context__cell",
        "data-cell": key,
        "data-tone": "muted"
      }, [
        dom.h(doc, "span", { cls: "pf-context__label", text: label }),
        value
      ]);
      contextCells[key] = { cell: cell, value: value };
      return cell;
    }
    var context = dom.h(doc, "div", {
      cls: "pf-context",
      role: "group",
      "aria-label": "Workspace context"
    }, [
      contextCell("mode", "mode"),
      contextCell("queue", "queue"),
      contextCell("spend", "spend"),
      contextCell("agents", "agents"),
      contextCell("run", "run"),
      contextCell("health", "health")
    ]);

    var shortcutNodes = [];
    function shortcut(label, surface, sub) {
      var node = dom.h(doc, "button", {
        type: "button",
        cls: "pf-shortcut",
        "data-surface": surface,
        text: label
      });
      dom.on(node, "click", function () { navigate(surface, sub); });
      shortcutNodes.push(node);
      return node;
    }
    var shortcuts = dom.h(doc, "div", { cls: "pf-shortcuts", "aria-label": "Shortcuts" }, [
      shortcut("Overview", "overview", "home"),
      shortcut("Runs", "runs", "all"),
      /* Same landing as the rail row: both read the registry default, so the
       * two Settings entries can never point at different pages. */
      shortcut("Settings", "settings", registry.getSurface("settings").defaultSub)
    ]);

    var header = dom.h(doc, "header", { cls: "pf-header" }, [
      dom.h(doc, "span", { cls: "pf-header__brand" }, [
        dom.h(doc, "span", { cls: "pf-brand__mark", "aria-hidden": "true", text: "◈" }),
        dom.h(doc, "span", { cls: "pf-brand__name", text: "Ṣètò" }),
        brandVersion
      ]),
      /* Location is already carried by the selected rail row, the active
       * sub-view tab and the descriptive page heading; the header crumb just
       * printed the same two labels a fourth time. */
      context,
      dom.h(doc, "div", { cls: "pf-header__right" }, [
        dom.h(doc, "a", {
          cls: "pf-shortcut",
          href: "/docs/user-guide/",
          title: "User guide — illustrated walkthrough, printable PDF, Markdown and generated reference",
          text: "Guide"
        }),
        shortcuts,
        headerStatus,
        inspectorButton,
        themeButton,
        helpButton
      ])
    ]);

    /* --- rail: the full navigation, and the facts that do not fit the bar. */
    var railFacts = {};
    function railFact(key, label) {
      var value = dom.h(doc, "dd", { cls: "pf-fact__value", text: "—" });
      var row = dom.h(doc, "div", { cls: "pf-fact", "data-fact": key }, [
        dom.h(doc, "dt", { cls: "pf-fact__key", text: label }),
        value
      ]);
      railFacts[key] = { row: row, value: value };
      return row;
    }
    var railFactsList = dom.h(doc, "dl", { cls: "pf-facts" }, [
      railFact("mode", "mode"),
      railFact("queue", "queue"),
      railFact("spend", "spend"),
      railFact("agents", "agents"),
      railFact("connection", "connection"),
      railFact("route", "route")
    ]);

    var railRoute = dom.h(doc, "b", { text: "#/overview/home" });
    var railFoot = dom.h(doc, "div", { cls: "pf-rail__foot" }, [
      dom.h(doc, "div", {}, ["route ", railRoute]),
      dom.h(doc, "div", {}, ["v9.10 · local only · keys write-only, never displayed"])
    ]);

    /* Lower-left progress dock: page/view context always, measured progress
     * only from real payloads. Its node lives inside this rail so it needs no
     * new frontend module (the inventory is closed at 33). */
    var dockRun = null;
    var dockSequential = null;
    var dockRuntime = null;
    var dockActivity = {
      submitting: false,
      starting: false,
      startingAt: null,
      mode: null,
      taskId: null,
      queuedTaskId: null,
      queuedMode: null,
      queuedAt: null,
      ingest: null
    };
    var dockSpinner = dom.h(doc, "span", {
      cls: "pf-progress-dock__spinner", "aria-hidden": "true"
    });
    dockSpinner.hidden = true;
    var dockDot = dom.h(doc, "span", {
      cls: "pf-progress-dock__dot", "data-state": "idle", "aria-hidden": "true"
    });
    var dockContext = dom.h(doc, "span", {
      cls: "pf-progress-dock__context", "data-testid": "dock-context",
      text: "overview · home"
    });
    var dockState = dom.h(doc, "span", {
      cls: "pf-progress-dock__state", "data-testid": "dock-state",
      text: "No active task"
    });
    var dockCount = dom.h(doc, "span", {
      cls: "pf-progress-dock__count", "data-testid": "dock-count"
    });
    var dockStage = dom.h(doc, "span", {
      cls: "pf-progress-dock__stage", "data-testid": "dock-stage"
    });
    var dockElapsed = dom.h(doc, "span", {
      cls: "pf-progress-dock__elapsed", "data-testid": "dock-elapsed"
    });
    var dockMeta = dom.h(doc, "div", {
      cls: "pf-progress-dock__meta"
    }, [dockCount, dockStage, dockElapsed]);
    dockMeta.hidden = true;
    var dockTrackHost = dom.h(doc, "div", {
      cls: "pf-progress-dock__track-host", "data-testid": "dock-track-host"
    });
    var dock = dom.h(doc, "section", {
      cls: "pf-progress-dock",
      id: "pf-progress-dock",
      "data-testid": "progress-dock",
      "data-state": "idle",
      role: "status",
      "aria-live": "polite",
      "aria-label": "Task progress"
    }, [
      dom.h(doc, "div", { cls: "pf-progress-dock__head" }, [
        dockSpinner, dockDot, dockContext, dockState
      ]),
      dockMeta,
      dockTrackHost
    ]);

    var rail = dom.h(doc, "aside", {
      cls: "pf-rail",
      id: "pf-rail",
      "aria-label": "Workspace navigation"
    }, [
      dom.h(doc, "div", { cls: "pf-rail__scroll" }, [
        dom.h(doc, "div", { cls: "pf-rail__label" }, [
          "Surfaces",
          dom.h(doc, "span", { text: "alt 1–8" })
        ]),
        nav,
        dom.h(doc, "hr", { cls: "pf-rail__rule" }),
        dom.h(doc, "div", { cls: "pf-rail__label" }, [
          "Context facts",
          dom.h(doc, "span", { text: "live" })
        ]),
        railFactsList
      ]),
      dock,
      railFoot
    ]);

    var host = dom.h(doc, "main", {
      cls: "pf-surface-host",
      id: "pf-surface-host",
      tabindex: "-1",
      role: "main",
      "aria-label": "Surface content"
    });

    /* Part 362 §362.5.8 — the persistent typed inspector. The surface host
     * owns the work; this pane owns provenance, boundary, scope, health, and
     * the latest measured read. A surface may add selection-scoped sections
     * through ctx.inspect(); it may never move a fact here that the focus
     * pane needs to explain itself. */
    var inspectorBody = dom.h(doc, "div", { cls: "pf-inspector__body" });
    var inspectorClose = dom.h(doc, "button", {
      type: "button",
      cls: "pf-inspector__close",
      "data-testid": "inspector-close",
      "aria-label": "Close inspector",
      title: "Close the inspector — the middle pane takes the width back; choosing a surface reopens it",
      text: "✕"
    });
    var inspector = dom.h(doc, "aside", {
      cls: "pf-inspector",
      id: "pf-inspector",
      "aria-label": "Inspector"
    }, [
      dom.h(doc, "div", { cls: "pf-inspector__head" }, [
        dom.h(doc, "span", { cls: "pf-inspector__title", text: "Inspector" }),
        dom.h(doc, "span", { cls: "pf-inspector__eyebrow", text: "typed" }),
        inspectorClose
      ]),
      inspectorBody
    ]);

    var railResizer = dom.h(doc, "div", {
      cls: "pf-resizer", id: "pf-resizer-rail", role: "separator",
      "aria-orientation": "vertical", "aria-label": "Resize left pane",
      title: "Drag to resize · double-click to reset"
    });
    var inspectorResizer = dom.h(doc, "div", {
      cls: "pf-resizer", id: "pf-resizer-inspector", role: "separator",
      "aria-orientation": "vertical", "aria-label": "Resize right pane",
      title: "Drag to resize · double-click to reset"
    });
    var body = dom.h(doc, "div", { cls: "pf-shell__body" }, [rail, railResizer, host, inspectorResizer, inspector]);
    (function initResizers() {
      var limits = { rail: [200, 480], inspector: [240, 540] };
      var keys = { rail: "pf-coding.rail-w", inspector: "pf-coding.inspector-w" };
      function get(k) { try { return Number(win.localStorage.getItem(k) || 0); } catch (e) { return 0; } }
      function save(k, v) { try { win.localStorage.setItem(k, String(v)); } catch (e) { /* private */ } }
      function apply(name, width) {
        var prop = name === "rail" ? "--pf-rail-w" : "--pf-inspector-w";
        if (!width) { body.style.removeProperty(prop); return; }
        var b = limits[name];
        body.style.setProperty(prop, Math.max(b[0], Math.min(b[1], Math.round(width))) + "px");
      }
      function wire(handle, name, pane, sign) {
        apply(name, get(keys[name]));
        handle.addEventListener("dblclick", function () { save(keys[name], 0); apply(name, 0); });
        handle.addEventListener("pointerdown", function (ev) {
          if (win.matchMedia && win.matchMedia("(max-width: 1280px)").matches) return;
          ev.preventDefault();
          var startX = ev.clientX, startWidth = pane.getBoundingClientRect().width;
          handle.classList.add("dragging");
          if (handle.setPointerCapture) handle.setPointerCapture(ev.pointerId);
          function move(e) { apply(name, startWidth + (e.clientX - startX) * sign); }
          function up() {
            handle.classList.remove("dragging");
            var raw = parseInt(body.style.getPropertyValue(name === "rail" ? "--pf-rail-w" : "--pf-inspector-w"), 10);
            if (raw) save(keys[name], raw);
            handle.removeEventListener("pointermove", move);
            handle.removeEventListener("pointerup", up);
            handle.removeEventListener("pointercancel", up);
          }
          handle.addEventListener("pointermove", move);
          handle.addEventListener("pointerup", up);
          handle.addEventListener("pointercancel", up);
        });
      }
      wire(railResizer, "rail", rail, 1);
      wire(inspectorResizer, "inspector", inspector, -1);
    })();
    var inspectorExtras = [];
    var inspectorSelection = null;
    var inspectorPanel = null;
    var currentRoute = { surface: "overview", sub: "home" };

    /* The inspector is closed by the reader, not by navigation. `inspectorOpen`
     * is the pane's own state: closing persists per browser and clears the
     * pane so no surface is described by stale facts. A refresh or poll that
     * re-paints the same route keeps it closed; navigating to another surface,
     * or a genuine new selection (ctx.inspect with a different selection),
     * reopens it because the facts belong to the new selection. */
    var INSPECTOR_CLOSED_KEY = "pf-inspector-closed";
    var inspectorOpen = true;
    var inspectorClosedRoute = null;
    var inspectorClosedPanel = null;
    var inspectorRouteInitialized = false;

    function inspectorRouteKey(route) {
      var r = route || currentRoute || {};
      return String(r.surface || "") + "/" + String(r.sub || "");
    }
    function inspectorStoredClosed() {
      try {
        return !!(win.localStorage && win.localStorage.getItem(INSPECTOR_CLOSED_KEY) === "1");
      } catch (ignored) { return false; }
    }
    function inspectorStoreClosed(closed) {
      try {
        if (win.localStorage) {
          win.localStorage.setItem(INSPECTOR_CLOSED_KEY, closed ? "1" : "0");
        }
      } catch (ignored) { /* persistence is best-effort */ }
    }
    function syncInspectorChrome() {
      doc.documentElement.setAttribute("data-inspector", inspectorOpen ? "open" : "closed");
      inspectorButton.setAttribute("aria-pressed", inspectorOpen ? "true" : "false");
      inspectorButton.setAttribute("aria-label",
        inspectorOpen ? "Hide the inspector" : "Show the inspector");
    }
    function openInspector() {
      if (inspectorOpen && doc.documentElement.getAttribute("data-inspector") !== "closed") return;
      inspectorOpen = true;
      inspectorClosedRoute = null;
      inspectorClosedPanel = null;
      inspectorStoreClosed(false);
      syncInspectorChrome();
    }
    function closeInspector() {
      if (!inspectorOpen) return;
      inspectorOpen = false;
      inspectorClosedRoute = inspectorRouteKey(currentRoute);
      inspectorClosedPanel = inspectorSelection || null;
      inspectorStoreClosed(true);
      syncInspectorChrome();
      /* Clear the pane so stale facts cannot linger behind a closed panel. */
      inspectorExtras = [];
      inspectorSelection = null;
      dom.mount(inspectorBody, []);
    }
    if (inspectorStoredClosed()) {
      inspectorOpen = false;
      inspectorClosedPanel = undefined;
      doc.documentElement.setAttribute("data-inspector", "closed");
      inspectorButton.setAttribute("aria-pressed", "false");
      inspectorButton.setAttribute("aria-label", "Show the inspector");
    }

    function inspectorSection(title, bodyNode, meta) {
      return dom.h(doc, "section", {
        cls: "pf-insp__section",
        "data-section": title.toLowerCase()
      }, [
        dom.h(doc, "h4", { cls: "pf-insp__title" }, [
          dom.h(doc, "span", { text: title }),
          meta ? dom.h(doc, "span", { text: meta }) : null
        ]),
        bodyNode
      ]);
    }

    function inspectorRows(rows) {
      var list = dom.h(doc, "dl", { cls: "pf-kv pf-insp__kv" });
      (rows || []).forEach(function (row) {
        if (!row) return;
        var pair = Array.isArray(row) ? row : [row.label, row.value];
        var tone = Array.isArray(row) && row[2] ? row[2].tone : null;
        list.appendChild(dom.h(doc, "div", { cls: "pf-kv__row pf-insp__row" }, [
          dom.h(doc, "dt", { cls: "pf-kv__key pf-insp__key", text: pair[0] }),
          dom.h(doc, "dd", {
            cls: "pf-kv__value pf-insp__value",
            "data-tone": tone || null,
            text: pair[1] === null || pair[1] === undefined ? "—" : String(pair[1])
          })
        ]));
      });
      return list;
    }

    function inspectorProse(value) {
      return dom.h(doc, "p", { cls: "pf-insp__prose", text: value || "—" });
    }

    function inspectorFlow(surfaceId) {
      var list = dom.h(doc, "div", { cls: "pf-insp__flow" });
      registry.FLOW_ORDER.forEach(function (id) {
        var surface = registry.getSurface(id);
        if (!surface) return;
        var current = id === surfaceId;
        var item = dom.h(doc, "a", {
          href: "#/" + id + "/" + surface.defaultSub,
          cls: "pf-insp__flow-item",
          "data-current": current ? "true" : null
        }, [
          dom.h(doc, "span", { cls: "pf-insp__flow-num", text: ("0" + surface.order).slice(-2) }),
          dom.h(doc, "span", { cls: "pf-insp__flow-label", text: surface.title }),
          dom.h(doc, "span", {
            cls: "pf-insp__flow-state",
            text: current ? "here" :
              (registry.FLOW_LINKS[surfaceId] || []).indexOf(id) >= 0 ? "downstream" : ""
          })
        ]);
        list.appendChild(item);
      });
      if (surfaceId === "settings") {
        list.appendChild(dom.h(doc, "p", { cls: "pf-insp__note", text:
          "Settings sits outside the chain: it configures stages and writes no run data." }));
      }
      return list;
    }

    function renderInspector() {
      if (!inspectorOpen) return;
      var surface = registry.getSurface(currentRoute.surface) || registry.NOT_FOUND;
      var storeState = store.getState();
      var connection = storeState.connection || "unknown";
      var health = storeState.health || {};
      var queue = storeState.queue || {};
      var agents = storeState.agents || {};
      var spend = storeState.spend || {};
      var at = health.at ? clockText(health.at).replace("updated ", "") : "—";
      var sections = [];

      sections.push({
        title: "Provenance",
        meta: "measured · config",
        node: inspectorRows([
          ["surface", surface.id],
          ["route", "#/" + currentRoute.surface + "/" + currentRoute.sub],
          ["reads", (surface.reads || []).length + " " +
            dom.plural((surface.reads || []).length, "endpoint", "endpoints")],
          ["writes", (surface.writes || []).length
            ? (surface.writes || []).length + " " +
              dom.plural((surface.writes || []).length, "endpoint", "endpoints")
            : "none"]
        ])
      });

      sections.push({ title: "Boundary", node: inspectorProse(surface.boundary) });

      sections.push({
        title: "Scope",
        node: inspectorRows([
          ["surface", surface.title],
          ["sub", currentRoute.sub],
          ["selection", inspectorSelection || "none"]
        ])
      });

      sections.push({
        title: "Flow",
        meta: "upstream · downstream",
        node: inspectorFlow(surface.id)
      });

      sections.push({
        title: "Health",
        meta: "live",
        node: inspectorRows([
          ["connection", connection, { tone: connection === "live" ? "ok" : "warn" }],
          ["daemon", health.status || "—", {
            tone: /fail|error|offline/i.test(String(health.status || "")) ? "fail"
              : health.status ? "ok" : "muted"
          }],
          ["queue", (queue.depth !== undefined ? queue.depth : "—") + " / " +
            (queue.max_depth !== undefined ? queue.max_depth : "—")],
          ["agents", (agents.present !== undefined ? agents.present : "—") + " / " +
            (agents.configured !== undefined ? agents.configured : "—")],
          ["spend", spend.usd !== undefined ? "$" + Number(spend.usd).toFixed(4) : "—"]
        ])
      });

      sections.push({
        title: "Latest",
        node: inspectorRows([
          ["updated", at],
          ["version", (storeState.info && storeState.info.version) || "—"],
          ["route", "#/" + currentRoute.surface + "/" + currentRoute.sub]
        ])
      });

      /* A surface may replace a default section by using its title, or insert
       * a new selection section before HEALTH. Replacing is how Settings keeps
       * one SCOPE instead of the shell's SCOPE plus the surface's copy. */
      (inspectorExtras || []).forEach(function (extra) {
        if (!extra || !extra.title) return;
        var bodyNode = extra.prose
          ? inspectorProse(extra.prose)
          : inspectorRows(extra.rows || []);
        var wanted = String(extra.title).toLowerCase();
        var replaced = false;
        for (var i = 0; i < sections.length; i += 1) {
          if (sections[i].title.toLowerCase() === wanted) {
            sections[i] = { title: extra.title, meta: extra.meta, node: bodyNode };
            replaced = true;
            break;
          }
        }
        if (!replaced) {
          var healthIndex = sections.length;
          for (var j = 0; j < sections.length; j += 1) {
            if (sections[j].title === "Health") { healthIndex = j; break; }
          }
          sections.splice(healthIndex, 0, {
            title: extra.title, meta: extra.meta, node: bodyNode
          });
        }
      });

      dom.mount(inspectorBody, sections.map(function (section) {
        return inspectorSection(section.title, section.node, section.meta);
      }));
    }

    function setInspector(sections, selection) {
      if (!inspectorOpen) {
        var routeKey = inspectorRouteKey(currentRoute);
        var selected = selection || null;
        if (inspectorClosedRoute === routeKey) {
          if (inspectorClosedPanel === undefined) {
            /* First paint after a persisted close: adopt the surface's
             * selection label and stay closed. */
            inspectorClosedPanel = selected;
            return;
          }
          if (inspectorClosedPanel === selected) return;
        }
        openInspector();
      }
      inspectorExtras = Array.isArray(sections) ? sections : [];
      inspectorSelection = selection || null;
      inspectorPanel = selection || null;
      renderInspector();
    }

    var routeAnnouncer = dom.h(doc, "div", {
      cls: "pf-visually-hidden",
      role: "status",
      "aria-live": "polite",
      "aria-atomic": "true"
    });

    /* --- inline help (Part 347 §347.4) --------------------------------
     * One popover for the whole document. A control carrying `data-hint`
     * shows its sentence on focus immediately and on hover after 400 ms.
     * `pf-hint-text` is the node every hinted control points at with
     * aria-describedby, so assistive technology gets the sentence with no
     * pointer event at all.
     */
    var hintText = dom.h(doc, "span", { cls: "pf-visually-hidden", id: "pf-hint-text" });
    var hintPopover = dom.h(doc, "div", {
      cls: "pf-hint-popover",
      id: "pf-hint-popover",
      role: "tooltip",
      hidden: true
    });
    var hintTimer = null;
    var hintOwner = null;

    function hintTargetOf(node) {
      var current = node;
      while (current && current !== doc.body) {
        if (current.getAttribute && current.getAttribute("data-hint")) return current;
        current = current.parentNode;
      }
      return null;
    }

    function placeHint(target) {
      var box = target.getBoundingClientRect ? target.getBoundingClientRect() : null;
      if (!box) return;
      var view = doc.defaultView || win;
      var width = view.innerWidth || 0;
      hintPopover.style.left = Math.max(8, Math.min(box.left, width - 288)) + "px";
      hintPopover.style.top = (box.bottom + 6) + "px";
    }

    function showHint(target) {
      if (!target) return;
      var message = target.getAttribute("data-hint") || "";
      if (!message) return;
      hintOwner = target;
      hintText.textContent = message;
      hintPopover.textContent = message;
      hintPopover.hidden = false;
      placeHint(target);
    }

    function hideHint() {
      hintOwner = null;
      if (hintTimer !== null) { global.clearTimeout(hintTimer); hintTimer = null; }
      hintPopover.hidden = true;
      hintText.textContent = "";
    }

    function onHintFocus(event) { showHint(hintTargetOf(event.target)); }
    function onHintBlur(event) {
      if (!event.relatedTarget || !hintTargetOf(event.relatedTarget)) hideHint();
    }
    function onHintOver(event) {
      var target = hintTargetOf(event.target);
      if (!target || target === hintOwner) return;
      if (hintTimer !== null) global.clearTimeout(hintTimer);
      hintTimer = global.setTimeout(function () { showHint(target); }, 400);
    }
    function onHintOut(event) {
      if (hintTimer !== null) { global.clearTimeout(hintTimer); hintTimer = null; }
      if (!hintTargetOf(event.relatedTarget)) hideHint();
    }
    function onHintKey(event) {
      if (event.key === "Escape" && hintOwner) { event.stopPropagation(); hideHint(); }
    }
    doc.addEventListener("focusin", onHintFocus);
    doc.addEventListener("focusout", onHintBlur);
    doc.addEventListener("mouseover", onHintOver);
    doc.addEventListener("mouseout", onHintOut);
    doc.addEventListener("keydown", onHintKey);

    var statusBar = PF.statusbar.createStatusBar({ doc: doc, dom: dom });
    /* The runtime chip polls the replayed event log; started with the bar so
     * the status-bar module itself keeps its no-DOM-at-load contract. The dock
     * subscribes to that same payload rather than adding a second poll. */
    if (PF.runtimeChip && PF.runtimeChip.subscribe) {
      PF.runtimeChip.subscribe(function (payload) {
        dockRuntime = payload || null;
        renderDock();
      });
    }
    if (PF.runtimeChip && PF.runtimeChip.last) {
      dockRuntime = PF.runtimeChip.last() || null;
    }
    if (PF.runtimeChip && PF.runtimeChip.refresh) {
      PF.runtimeChip.refresh();
      var runtimeTimer = setInterval(PF.runtimeChip.refresh, 3000);
      if (typeof window !== "undefined") {
        window.addEventListener("beforeunload", function () {
          clearInterval(runtimeTimer);
        });
      }
    }
    var help = PF.help.createHelpDrawer({ doc: doc, dom: dom, focus: focus });

    dom.append(root, [
      skipLink,
      header,
      body,
      routeAnnouncer,
      statusBar.el,
      hintText,
      hintPopover,
      help.backdrop,
      help.panel
    ]);

    /* --- routing --- */
    var router = PF.router.createHashRouter({
      win: win,
      onRoute: function (route) { render(route); }
    });

    var mounted = null;      /* {id, surface, controller} */
    var mountedToken = 0;

    function surfaceModule(id) {
      var all = PF.surfaces || {};
      return all[id] || null;
    }

    function announce(message) {
      dom.setText(routeAnnouncer, message);
    }

    function renderDock() {
      var model = dockModel({
        route: currentRoute,
        run: dockRun,
        sequential: dockSequential,
        runtime: dockRuntime,
        activity: dockActivity,
        ingest: dockActivity.ingest,
        now: Date.now()
      });
      dock.setAttribute("data-state", model.tone || "idle");
      dom.setText(dockContext, model.context);
      dockContext.title = model.context;
      dom.setText(dockState, model.stateWord);
      dockState.setAttribute("data-tone", model.tone || "idle");
      dockState.setAttribute("title", model.runId ? "run " + model.runId : "");
      dockSpinner.hidden = !model.live;
      dockDot.hidden = !!model.live;
      dockDot.setAttribute("data-state", model.tone || "idle");
      dom.setText(dockCount, model.count || "");
      dom.setText(dockStage, model.stage || "");
      dom.setText(dockElapsed, model.elapsedText || "");
      dockMeta.hidden = !(model.count || model.stage || model.elapsedText);
      dom.clear(dockTrackHost);
      if (model.progress) {
        var track = dom.h(doc, "div", {
          cls: "pf-progress-dock__track",
          role: "progressbar",
          "aria-label": model.context + " progress",
          "aria-valuemin": "0",
          "aria-valuemax": String(model.progress.total),
          "aria-valuenow": String(model.progress.done),
          "aria-valuetext": model.progress.valuetext
        });
        var segments = dom.h(doc, "div", {
          cls: "pf-progress-dock__segments",
          "aria-hidden": "true"
        });
        model.progress.segments.forEach(function (seg) {
          segments.appendChild(dom.h(doc, "span", {
            cls: "pf-progress-dock__segment",
            "data-kind": seg.kind,
            "data-status": seg.status,
            title: seg.node + ": " + seg.status
          }));
        });
        track.appendChild(segments);
        dockTrackHost.appendChild(track);
      }
    }

    var dockApi = {
      setActivity: function (patch) {
        var p = patch || {};
        ["submitting", "starting", "startingAt", "mode", "taskId",
         "queuedTaskId", "queuedMode"].forEach(function (key) {
          if (Object.prototype.hasOwnProperty.call(p, key)) dockActivity[key] = p[key];
        });
        if (Object.prototype.hasOwnProperty.call(p, "queuedTaskId") && p.queuedTaskId) {
          dockActivity.queuedAt = Date.now();
        }
        if (p.queuedTaskId === null || p.queuedTaskId === "") {
          dockActivity.queuedAt = null;
        }
        renderDock();
      },
      setIngest: function (payload) {
        dockActivity.ingest = payload && payload.active ? payload : null;
        renderDock();
      },
      refresh: function () { refreshRun(); }
    };

    function setNav(surfaceId) {
      navButtons.forEach(function (button) {
        var isCurrent = button.getAttribute("data-surface") === surfaceId;
        button.setAttribute("aria-current", isCurrent ? "page" : "false");
        button.setAttribute("data-active", isCurrent ? "true" : "false");
      });
      shortcutNodes.forEach(function (node) {
        var isCurrent = node.getAttribute("data-surface") === surfaceId;
        node.setAttribute("data-active", isCurrent ? "true" : "false");
      });
    }

    /* Part 362 §362.4.1 — one line of place: breadcrumb, rail footer, and the
     * route fact. Updated on every route change, before the surface mounts. */
    function setRouteChrome(route) {
      var surface = route.surface || "overview";
      var sub = route.sub || "home";
      currentRoute = {
        surface: surface,
        sub: sub,
        query: route.query || {},
        mode: route.mode || null
      };
      // Browser history and assistive tech need a route-specific title, not the
      // single shell title that every hash route used to inherit.
      var surfaceRecord = PF.registry && PF.registry.getSurface
        ? PF.registry.getSurface(surface) : null;
      var surfaceTitle = surfaceRecord && surfaceRecord.title
        ? surfaceRecord.title : surface;
      document.title = surfaceTitle + " · " + sub + " — Ṣètò";
      dom.setText(crumbHere, surface + " · " + sub);
      var href = "#/" + surface + "/" + sub;
      dom.setText(railRoute, href);
      if (railFacts.route) dom.setText(railFacts.route.value, href.replace("#/", ""));
      setNav(surface);
      renderDock();
      if (dockRun && String(dockRun.mode) === "swarm_sequential") {
        refreshDockSequential(dockRun.id);
      }
    }

    function unmountCurrent() {
      if (!mounted) return;
      var previous = mounted;
      mounted = null;
      boundary.run("unmount:" + previous.id, function () {
        if (previous.controller && typeof previous.controller.unmount === "function") {
          previous.controller.unmount();
        }
      });
    }

    function render(route) {
      var token = mountedToken + 1;
      mountedToken = token;
      var routeKey = inspectorRouteKey(route);
      if (!inspectorRouteInitialized) {
        inspectorRouteInitialized = true;
        if (!inspectorOpen) inspectorClosedRoute = routeKey;
      } else if (!inspectorOpen && inspectorClosedRoute !== routeKey) {
        /* A genuine surface navigation reopens the pane; a refresh of the
         * same route does not. */
        openInspector();
      }
      inspectorExtras = [];
      inspectorSelection = null;
      setRouteChrome(route);
      renderInspector();

      if (mounted && mounted.id === route.surface && mounted.controller &&
          typeof mounted.controller.update === "function") {
        /* Same surface, different sub: let it update in place so scroll
         * position and internal filters survive a tab change (§341.2.6). */
        store.dispatch({
          type: "route/changed",
          patch: {
            surface: route.surface,
            sub: route.sub,
            mode: route.mode || store.getState().mode || null,
            route: route
          }
        });
        /* The surface reads ctx.route when it re-renders; a stale ctx is how
         * the page eyebrow said "providers" on the appearance page. */
        if (mounted.ctx) mounted.ctx.route = route;
        boundary.run("update:" + mounted.id, function () {
          mounted.controller.update(route, store.getState());
        });
        announce(route.surface + ", " + route.sub);
        return;
      }

      var savedFocus = focus && focus.save ? focus.save(doc) : null;
      unmountCurrent();
      setNav(route.surface);

      store.dispatch({
        type: "route/changed",
        patch: {
          surface: route.surface,
          sub: route.sub,
          mode: route.mode || store.getState().mode || null,
          route: route
        }
      });

      var id = route.surface === "not-found" ? "not-found" : route.surface;
      var module = surfaceModule(id);

      var ctx = {
        doc: doc,
        dom: dom,
        store: store,
        api: api,
        registry: registry,
        focus: focus,
        errors: errors,
        navigate: navigate,
        help: help,
        inspect: setInspector,
        dock: dockApi,
        kit: PF.kit,
        announce: announce,
        boundary: boundary,
        route: route
      };

      if (!module || typeof module.mount !== "function") {
        /* Missing module is a build error, not a user error. Say which file is
         * missing so the report is actionable instead of "something broke". */
        var missing = registry.getSurface(id) || registry.NOT_FOUND;
        dom.mount(host, errors.renderFallback(doc, dom, {
          where: id,
          message: "The surface module for '" + id + "' is not loaded. Expected " +
            (missing && missing.owner ? missing.owner : "a surface module") + ".",
          stack: null
        }, { onHome: function () { navigate("overview", "home"); } }));
        announce("This surface is unavailable");
        return;
      }

      var result = boundary.run("mount:" + id, function () {
        return module.mount(host, ctx);
      });

      if (!result.ok) {
        dom.mount(host, errors.renderFallback(doc, dom, result.error, {
          onRetry: function () { render(route); },
          onHome: function () { navigate("overview", "home"); }
        }));
        announce("This surface failed to load");
        return;
      }

      mounted = { id: id, surface: route.surface, controller: result.value || null, ctx: ctx };

      if (token === mountedToken) {
        var landing = dom.qs(host, "[data-autofocus]") || host;
        if (savedFocus && savedFocus.key) focus.restore(doc, host, savedFocus, landing);
        else if (landing.focus) landing.focus({ preventScroll: true });
        announce(route.surface + ", " + route.sub);
      }
    }

    function navigate(surface, sub, query) {
      return router.navigate(surface, sub, query);
    }

    /* --- keyboard map --- */
    function onKeydown(event) {
      if (!event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === "h" || event.key === "H") {
        event.preventDefault();
        help.toggle();
        return;
      }
      var digit = parseInt(event.key, 10);
      if (!isNaN(digit) && digit >= 1 && digit <= SHORTCUT_SURFACES.length) {
        event.preventDefault();
        var id = SHORTCUT_SURFACES[digit - 1];
        var surface = registry.getSurface(id);
        navigate(id, surface ? surface.defaultSub : "home");
      }
    }

    dom.on(helpButton, "click", function () { help.toggle(); });

    /* Close from the pane header or the rail shortcut; reopen with the
     * shortcut or by selecting another surface/selection. */
    dom.on(inspectorButton, "click", function () {
      if (inspectorOpen) {
        closeInspector();
      } else {
        openInspector();
        renderInspector();
      }
    });
    dom.on(inspectorClose, "click", function () { closeInspector(); });
    if (inspectorOpen) inspectorButton.setAttribute("aria-label", "Hide the inspector");

    function currentTheme() {
      var value = doc.documentElement.getAttribute("data-theme");
      return value === "light" ? "light" : "dark";
    }

    function applyTheme(theme) {
      var next = theme === "light" ? "light" : "dark";
      doc.documentElement.setAttribute("data-theme", next);
      doc.documentElement.style.colorScheme = next;
      themeButton.setAttribute("aria-label",
        next === "light" ? "Switch to dark theme" : "Switch to light theme");
      try {
        var raw = win.localStorage ? win.localStorage.getItem("pf.preferences") : null;
        var payload = raw ? JSON.parse(raw) : {};
        var prefs = payload && payload.state && typeof payload.state === "object"
          ? payload.state : (payload || {});
        prefs.theme = next;
        if (win.localStorage) {
          win.localStorage.setItem("pf.preferences", JSON.stringify({
            v: 1, at: Date.now(), state: prefs
          }));
        }
      } catch (ignored) {
        /* Preferences are best-effort; the theme still applies for this view. */
      }
    }

    themeButton.setAttribute("aria-label",
      currentTheme() === "light" ? "Switch to dark theme" : "Switch to light theme");
    dom.on(themeButton, "click", function () {
      applyTheme(currentTheme() === "light" ? "dark" : "light");
    });

    /* --- live status --- */
    var healthTimer = null;
    var queueTimer = null;
    var runTimer = null;
    var providersTimer = null;
    var spendTimer = null;
    var agentsTimer = null;
    var infoTimer = null;
    var disposed = false;

    function Clock_now() { return Date.now(); }

    function pad2(value) { return (value < 10 ? "0" : "") + value; }

    function clockText(at) {
      if (typeof at !== "number" || !isFinite(at)) return "updated —";
      var date = new Date(at);
      if (isNaN(date.getTime())) return "updated —";
      return "updated " + pad2(date.getHours()) + ":" + pad2(date.getMinutes()) +
        ":" + pad2(date.getSeconds());
    }

    function updateHeader(state) {
      var connection = (state && state.connection) || "unknown";
      var label = connection === "live" ? "Live"
        : connection === "offline" ? "Offline"
        : connection === "polling" ? "Polling" : "Connecting";
      dom.setText(connectionText, label);
      connectionDot.setAttribute("data-state", connection);
      var at = state && state.health && state.health.at ? state.health.at : null;
      dom.setText(updatedText, clockText(at));
      updatedText.setAttribute("title", at
        ? "Last successful health read; the status bar repeats this fact"
        : "Health has not answered yet");

      /* Context facts are the dense projection of the same store the status
       * bar reads. A cell is a measured value or an em dash; it is never a
       * fabricated zero (Part 362 §362.5.1, INV-5296). */
      var mode = (state && state.mode) || "—";
      var q = state && state.queue;
      var queueTextValue = q && typeof q.depth === "number"
        ? String(q.depth) + "/" + (typeof q.max_depth === "number" ? q.max_depth : "—")
        : "—";
      var queueTone = q && typeof q.depth === "number" && typeof q.max_depth === "number" &&
        q.max_depth > 0 && q.depth >= q.max_depth ? "warn" : "muted";
      var spend = state && state.spend;
      var spendTextValue = spend && typeof spend.usd === "number"
        ? "$" + spend.usd.toFixed(spend.usd !== 0 && Math.abs(spend.usd) < 1 ? 4 : 2)
        : "—";
      var spendTone = spend && typeof spend.usd === "number" && typeof spend.budget === "number" &&
        spend.budget > 0 && spend.usd / spend.budget >= 0.9 ? "warn" : "muted";
      var pool = state && state.agents;
      var agentsTextValue = pool && typeof pool.present === "number"
        ? pool.present + "/" + pool.configured : "—";
      var run = state && state.run;
      var runTextValue = run && run.id ? String(run.id).slice(0, 18) : "idle";
      var healthStatus = state && state.health && state.health.status
        ? String(state.health.status) : "—";
      var healthTone = /fail|error|offline/i.test(healthStatus) ? "fail"
        : /warn|degraded/i.test(healthStatus) ? "warn"
        : healthStatus === "—" ? "muted" : "ok";

      function setCell(key, textValue, tone) {
        var entry = contextCells[key];
        if (!entry) return;
        dom.setText(entry.value, textValue);
        entry.cell.setAttribute("data-tone", tone || "muted");
      }
      setCell("mode", String(mode), "teal");
      setCell("queue", queueTextValue, queueTone);
      setCell("spend", spendTextValue, spendTone);
      setCell("agents", agentsTextValue,
        pool && pool.present < pool.configured ? "warn" : "muted");
      setCell("run", runTextValue, run && run.id ? "teal" : "muted");
      setCell("health", healthStatus, healthTone);

      function setFact(key, textValue, tone) {
        var entry = railFacts[key];
        if (!entry) return;
        dom.setText(entry.value, textValue);
        entry.row.setAttribute("data-tone", tone || "muted");
      }
      setFact("mode", String(mode), "teal");
      setFact("queue", queueTextValue, queueTone);
      setFact("spend", spendTextValue, spendTone);
      setFact("agents", agentsTextValue,
        pool && pool.present < pool.configured ? "warn" : "muted");
      setFact("connection", label.toLowerCase(),
        connection === "live" ? "ok" : connection === "offline" ? "fail" : "warn");
      renderInspector();
    }

    function refreshInfo() {
      if (disposed) return;
      boundary.runAsync("info", function () { return api.info(); }).then(function (res) {
        if (disposed) return;
        if (res.ok && res.value && res.value.ok && res.value.data) {
          var data = res.value.data;
          store.dispatch({ type: "info/updated", patch: { info: data } });
          if (data.version) dom.setText(brandVersion, "v" + data.version);
        }
      });
    }

    function refreshHealth() {
      if (disposed) return;
      boundary.runAsync("health", function () { return api.health(); }).then(function (res) {
        if (disposed) return;
        if (res.ok && res.value && res.value.ok) {
          var data = res.value.data || {};
          store.dispatch({
            type: "health/updated",
            patch: {
              connection: "live",
              health: { status: data.status || "unknown", version: data.version || "—", at: res.value.at }
            }
          });
        } else {
          store.dispatch({ type: "health/failed", patch: { connection: "offline" } });
        }
      });
    }

    function refreshQueue() {
      if (disposed) return;
      boundary.runAsync("queue", function () { return api.queueDepth(); }).then(function (res) {
        if (disposed) return;
        if (res.ok && res.value && res.value.ok && res.value.data) {
          store.dispatch({
            type: "queue/updated",
            patch: {
              queue: {
                depth: Number(res.value.data.depth) || 0,
                max_depth: Number(res.value.data.max_depth) || 0
              }
            }
          });
        }
      });
    }

    function refreshSpend() {
      if (disposed) return;
      boundary.runAsync("spend", function () {
        return api.get("/cost/summary?window=today");
      }).then(function (res) {
        if (disposed) return;
        if (!(res.ok && res.value && res.value.ok && res.value.data)) return;
        var data = res.value.data;
        var usd = typeof data.spend_usd === "number" ? data.spend_usd
          : (typeof data.total_usd === "number" ? data.total_usd : null);
        if (usd === null) return;
        var budget = data.budget && typeof data.budget.usd === "number"
          ? data.budget.usd : null;
        store.dispatch({
          type: "spend/updated",
          patch: { spend: { usd: usd, budget: budget,
                            window: data.window || "today",
                            at: res.value.at || Clock_now() } }
        });
      });
    }

    function refreshAgents() {
      if (disposed) return;
      boundary.runAsync("agents", function () { return api.agents(); }).then(function (res) {
        if (disposed) return;
        if (!(res.ok && res.value && res.value.ok && res.value.data)) return;
        var rows = res.value.data.agents || [];
        if (!rows.length) return;
        var present = rows.filter(function (row) {
          return row && row.schedulable === true;
        }).length;
        var blocked = rows.filter(function (row) {
          return row && row.schedulable === false;
        })[0];
        store.dispatch({
          type: "agents/updated",
          patch: {
            agents: {
              present: present,
              configured: rows.length,
              worst: blocked ? "blocked" : null,
              at: res.value.at || Clock_now()
            }
          }
        });
      });
    }

    /* Part 351 §351.2 — the run cell. One list read, not an SSE client of its
     * own: the status bar shows that a run is live and links to it; the run
     * detail owns streaming. A missing running row clears the cell, so a
     * finished run never lingers as if it were still spending. */
    function taskRowsOf(data) {
      return Array.isArray(data) ? data
        : (data && (data.tasks || data.items || data.runs)) || [];
    }

    function activeRunOf(data) {
      var rows = taskRowsOf(data);
      for (var i = 0; i < rows.length; i += 1) {
        var row = rows[i] || {};
        var status = String(row.status || "").toLowerCase();
        if (status === "running" || status === "active") return row;
      }
      return null;
    }

    function queuedRunOf(data) {
      var rows = taskRowsOf(data);
      for (var i = 0; i < rows.length; i += 1) {
        var row = rows[i] || {};
        if (String(row.status || "").toLowerCase() === "queued") return row;
      }
      return null;
    }

    function runFromRow(row, at) {
      var id = row && (row.task_id || row.id) || null;
      return {
        id: id,
        task_id: id,
        mode: row && row.mode ? row.mode : null,
        started_at: row ? (row.started_at || row.created_at || row.started || null) : null,
        status: row && row.status ? row.status : "running",
        progress: row && Array.isArray(row.progress) ? row.progress : [],
        step: row && row.step ? row.step : null,
        elapsed_ms: row && typeof row.elapsed_ms === "number" ? row.elapsed_ms : null,
        live: row ? row.live === true : false,
        lifecycle: row && row.lifecycle ? row.lifecycle : null,
        at: at || Clock_now()
      };
    }

    function mergeRunStatus(base, data) {
      var next = {};
      Object.keys(base || {}).forEach(function (key) { next[key] = base[key]; });
      var d = data || {};
      if (d.task_id || d.id) next.id = d.task_id || d.id;
      if (d.mode) next.mode = d.mode;
      if (d.status) next.status = d.status;
      if (d.started_at || d.created_at || d.started) {
        next.started_at = d.started_at || d.created_at || d.started;
      }
      if (Array.isArray(d.progress)) next.progress = d.progress;
      if (d.step) next.step = d.step;
      if (typeof d.elapsed_ms === "number") next.elapsed_ms = d.elapsed_ms;
      else if (typeof d.duration_ms === "number") next.elapsed_ms = d.duration_ms;
      if (d.lifecycle) next.lifecycle = d.lifecycle;
      if (typeof d.terminal === "boolean") next.live = !d.terminal;
      next.at = Clock_now();
      return next;
    }

    function refreshDockSequential(taskId) {
      if (disposed) return;
      var path = "/sequential/status" +
        (taskId ? "?task_id=" + encodeURIComponent(String(taskId)) : "");
      boundary.runAsync("dock-sequential", function () {
        return api.get(path);
      }).then(function (res) {
        if (disposed) return;
        var data = res.ok && res.value && res.value.ok && res.value.data;
        dockSequential = data && typeof data === "object" ? data : null;
        renderDock();
      });
    }

    function refreshRun() {
      if (disposed) return;
      boundary.runAsync("run", function () { return api.tasks(); }).then(function (res) {
        if (disposed) return;
        var answered = !!(res.ok && res.value && res.value.ok);
        var rows = answered ? taskRowsOf(res.value.data) : [];
        var row = answered ? activeRunOf(res.value.data) : null;
        var queued = answered && !row ? queuedRunOf(res.value.data) : null;
        var dockRow = row || queued;
        if (row) {
          var run = runFromRow(row, res.value.at);
          dockRun = run;
          if (dockActivity.queuedTaskId &&
              String(dockActivity.queuedTaskId) === String(run.id)) {
            dockActivity.queuedTaskId = null;
            dockActivity.queuedAt = null;
          }
          store.dispatch({
            type: "run/updated",
            patch: {
              run: {
                id: run.id,
                mode: run.mode || null,
                started_at: run.started_at || null,
                status: run.status || "running",
                progress: run.progress,
                step: run.step,
                elapsed_ms: run.elapsed_ms,
                live: run.live,
                lifecycle: run.lifecycle,
                at: run.at
              }
            }
          });
          var activeId = run.id;
          boundary.runAsync("dock-status", function () { return api.status(activeId); })
            .then(function (statusRes) {
              if (disposed || !dockRun || String(dockRun.id) !== String(activeId)) return;
              if (!(statusRes.ok && statusRes.value && statusRes.value.ok &&
                    statusRes.value.data)) return;
              dockRun = mergeRunStatus(dockRun, statusRes.value.data);
              renderDock();
            });
          if (String(run.mode || "") === "swarm_sequential") {
            refreshDockSequential(run.id);
          }
        } else if (answered) {
          if (dockRow) {
            dockRun = runFromRow(dockRow, res.value.at);
            if (dockActivity.queuedTaskId &&
                String(dockActivity.queuedTaskId) === String(dockRun.id)) {
              dockActivity.queuedTaskId = null;
              dockActivity.queuedAt = null;
            }
            dockSequential = null;
          } else {
            dockRun = null;
            dockSequential = null;
            if (dockActivity.queuedTaskId) {
              var finished = null;
              for (var i = 0; i < rows.length; i += 1) {
                var candidate = rows[i] || {};
                if (String(candidate.task_id || candidate.id) ===
                    String(dockActivity.queuedTaskId)) {
                  finished = candidate;
                  break;
                }
              }
              if (finished) {
                dockRun = runFromRow(finished, res.value.at);
                dockActivity.queuedTaskId = null;
                dockActivity.queuedAt = null;
              }
            }
          }
          store.dispatch({ type: "run/cleared", patch: { run: null } });
        }
        renderDock();
      });
    }

    /* Part 349 §349.5.5 — the providers chip is a projection of the same
     * harness-status read the Providers surface uses. routable/total is all the
     * bar needs; a failed read leaves the cell absent rather than warning. */
    function refreshProviders() {
      if (disposed) return;
      boundary.runAsync("providers", function () {
        return api.get("/settings/harness-status");
      }).then(function (res) {
        if (disposed) return;
        if (!(res.ok && res.value && res.value.ok && res.value.data)) return;
        var statuses = res.value.data.statuses || {};
        var ids = Object.keys(statuses);
        if (!ids.length) return;
        var routable = 0;
        ids.forEach(function (id) {
          var row = statuses[id] || {};
          if (row.schedulable === true) routable += 1;
        });
        store.dispatch({
          type: "providers/updated",
          patch: {
            providers: { ready: routable, total: ids.length, at: res.value.at || Clock_now() }
          }
        });
      });
    }

    /* Status bar is driven by the store, not by direct calls, so any surface
     * that dispatches spend or error information updates it for free. */
    store.subscribe(function (s) { return s; }, function (state) {
      boundary.run("statusbar:update", function () { statusBar.update(state); });
      boundary.run("header:update", function () { updateHeader(state); });
      renderDock();
    });
    updateHeader(store.getState());
    renderDock();

    return {
      root: root,
      host: host,
      store: store,
      api: api,
      router: router,
      help: help,
      boundary: boundary,
      dock: dockApi,
      navigate: navigate,
      renderNow: function () { return router.handle(); },
      start: function () {
        doc.addEventListener("keydown", onKeydown);
        router.start();
        if (opts.poll !== false) {
          refreshInfo();
          refreshHealth();
          refreshQueue();
          refreshRun();
          refreshProviders();
          refreshSpend();
          refreshAgents();
          healthTimer = global.setInterval(refreshHealth, 10000);
          queueTimer = global.setInterval(refreshQueue, 4000);
          runTimer = global.setInterval(refreshRun, 5000);
          providersTimer = global.setInterval(refreshProviders, 15000);
          spendTimer = global.setInterval(refreshSpend, 30000);
          agentsTimer = global.setInterval(refreshAgents, 15000);
          infoTimer = global.setInterval(refreshInfo, 60000);
        }
        return this;
      },
      stop: function () {
        disposed = true;
        doc.removeEventListener("keydown", onKeydown);
        doc.removeEventListener("focusin", onHintFocus);
        doc.removeEventListener("focusout", onHintBlur);
        doc.removeEventListener("mouseover", onHintOver);
        doc.removeEventListener("mouseout", onHintOut);
        doc.removeEventListener("keydown", onHintKey);
        hideHint();
        router.stop();
        if (healthTimer !== null) global.clearInterval(healthTimer);
        if (queueTimer !== null) global.clearInterval(queueTimer);
        if (runTimer !== null) global.clearInterval(runTimer);
        if (providersTimer !== null) global.clearInterval(providersTimer);
        if (spendTimer !== null) global.clearInterval(spendTimer);
        if (agentsTimer !== null) global.clearInterval(agentsTimer);
        if (infoTimer !== null) global.clearInterval(infoTimer);
        help.hide();
        unmountCurrent();
      }
    };
  }

  PF.api = { createApi: createApi };
  PF.shell = {
    createShell: createShell,
    SHORTCUT_SURFACES: SHORTCUT_SURFACES,
    dockView: dockView,
    dockModel: dockModel,
    dockProgressFromNodes: dockProgressFromNodes,
    dockProgressFromSequential: dockProgressFromSequential,
    dockProgressFromIngest: dockProgressFromIngest,
    dockKindOf: dockKindOf,
    dockElapsedText: dockElapsedText
  };
})(typeof window !== "undefined" ? window : globalThis);
