/* PeerForge Adverge — Part 341 surface: Runs (INV-5023).
 *
 * Every run, filterable and paged. Filters are URL-addressable. The table is
 * windowed at 60 rows; the graph/experiments/time-travel sub-views keep the
 * same data and provide a table fallback rather than a canvas-only view.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;
  var PAGE = 60;

  /* A run that has ended cannot receive a membership decision. The chain's own
   * terminal words are included because `no_improvement` is a successful chain
   * end, not a live run. */
  var TERMINAL_RUNS = ["completed", "failed", "cancelled", "blocked", "timeout",
    "error", "winner_selected", "interrupted", "no_improvement", "no_lift",
    "parked", "exhausted"];

  function runStateOf(state) {
    var detail = state && state.detail && state.detail.status;
    return String((detail && detail.status) || "");
  }

  function downloadTextFile(name, text) {
    var doc = global.document;
    if (!doc || !global.Blob || !global.URL) { return; }
    var blob = new global.Blob([String(text || "")], { type: "text/markdown;charset=utf-8" });
    var url = global.URL.createObjectURL(blob);
    var link = doc.createElement("a");
    link.href = url;
    link.download = name;
    doc.body.appendChild(link);
    link.click();
    link.remove();
    global.setTimeout(function () { global.URL.revokeObjectURL(url); }, 1000);
  }

  function downloadSvgFile(name, svg) {
    var doc = global.document;
    if (!doc || !global.Blob || !global.URL) { return; }
    var blob = new global.Blob([String(svg || "")], { type: "image/svg+xml;charset=utf-8" });
    var url = global.URL.createObjectURL(blob);
    var link = doc.createElement("a");
    link.href = url;
    link.download = name;
    doc.body.appendChild(link);
    link.click();
    link.remove();
    global.setTimeout(function () { global.URL.revokeObjectURL(url); }, 1000);
  }

  function advisoryPanel(ctx, figure, row) {
    var existing = figure.querySelector(".pf-advisory");
    if (existing) { existing.parentNode.removeChild(existing); }
    var panel = K.el(ctx, "div", { cls: "pf-advisory" }, [
      K.el(ctx, "p", { cls: "pf-advisory-badge",
        text: "Advisory only — nothing is accepted, rejected, deleted or rewritten." })
    ]);
    figure.appendChild(panel);
    return panel;
  }

  function recordAdvisory(ctx, panel, taskId, row, decision) {
    ctx.api.post("/result/" + encodeURIComponent(taskId) + "/review/decision",
                 { artifact_id: String(row.id || ""), decision: decision })
      .then(function (res) {
        if (!res.ok) { throw new Error((res.data && res.data.error) || "record failed"); }
        panel.appendChild(K.el(ctx, "p", { cls: "pf-advisory-row",
          text: "Recorded: " + decision + " (the artifact was not changed)." }));
      }).catch(function (error) {
        panel.appendChild(K.el(ctx, "p", { cls: "pf-advisory-row",
          text: "Decision not recorded: " + (error.message || "request failed") }));
      });
  }

  function reviewArtifact(ctx, figure, taskId, row, trigger) {
    var panel = advisoryPanel(ctx, figure, row);
    var busy = K.el(ctx, "p", { cls: "pf-advisory-row",
      text: "Reviewing the rendered artifact…" });
    panel.appendChild(busy);
    trigger.disabled = true;
    trigger.textContent = "Reviewing…";
    ctx.api.post("/result/" + encodeURIComponent(taskId) + "/review",
                 { artifact_id: String(row.id || "") })
      .then(function (res) {
        busy.remove();
        if (!res.ok) { throw new Error((res.data && res.data.error) || "review failed"); }
        if (res.data.unavailable) {
          panel.appendChild(K.el(ctx, "p", { cls: "pf-advisory-row",
            text: "Advisory review unavailable: " + String(res.data.reason || "unavailable") }));
          return;
        }
        var results = (res.data.review && res.data.review.results) || [];
        if (!results.length) {
          panel.appendChild(K.el(ctx, "p", { cls: "pf-advisory-row",
            text: "The model returned no typed decision; nothing is inferred." }));
        }
        results.forEach(function (result) {
          var confidence = result.confidence == null
            ? "no calibrated confidence"
            : Math.round(Number(result.confidence) * 100) + "%";
          panel.appendChild(K.el(ctx, "p", { cls: "pf-advisory-row",
            text: String(result.question || "question") + " — " +
              String(result.answer || result.status || "abstain") +
              " (" + confidence + ")" }));
        });
        var actions = K.el(ctx, "div", { cls: "pf-row" }, [
          K.button(ctx, "Acknowledge", function () {
            recordAdvisory(ctx, panel, taskId, row, "acknowledge");
          }, { small: true }),
          K.button(ctx, "Dismiss", function () {
            recordAdvisory(ctx, panel, taskId, row, "dismiss");
          }, { small: true })
        ]);
        panel.appendChild(actions);
      }).catch(function (error) {
        busy.remove();
        panel.appendChild(K.el(ctx, "p", { cls: "pf-advisory-row",
          text: "Advisory review failed: " + (error.message || "request failed") }));
      }).then(function () {
        trigger.disabled = false;
        trigger.textContent = "Review (advisory)";
      });
  }

  function renderRunArtifacts(ctx, artifacts, taskId) {
    var rows = Array.isArray(artifacts) ? artifacts : [];
    if (!rows.length) { return null; }
    var nodes = rows.map(function (row) {
      var mime = String(row.mime || "");
      var title = String(row.title || row.id || "Artifact");
      var caption = String(row.caption || "");
      if (mime.indexOf("svg") < 0) {
        return K.el(ctx, "div", { cls: "pf-dim", text: title + " — " + caption });
      }
      var svg = String(row.svg || "");
      var src = "";
      try {
        src = "data:image/svg+xml;base64," + global.btoa(unescape(encodeURIComponent(svg)));
      } catch (_err) { src = ""; }
      var figure = K.el(ctx, "figure", { cls: "pf-run-artifact" }, [
        K.el(ctx, "img", { src: src, alt: String(row.alt || title),
                           cls: "pf-run-artifact-art" }),
        K.el(ctx, "figcaption", { cls: "pf-dim", text: title + " — " + caption })
      ]);
      var reviewButton = K.button(ctx, "Review (advisory)", function () {
        reviewArtifact(ctx, figure, taskId, row, reviewButton);
      }, { small: true });
      var tools = K.el(ctx, "div", { cls: "pf-row" }, [
        K.button(ctx, "Save SVG", function () {
          downloadSvgFile(String(row.id || "run-figure") + ".svg", svg);
        }, { small: true }),
        reviewButton
      ]);
      figure.appendChild(tools);
      return figure;
    });
    return K.el(ctx, "div", { cls: "pf-stack" }, [
      K.el(ctx, "div", { cls: "pf-label", text: "Artifacts" })
    ].concat(nodes));
  }

  function rowsOf(data) {
    if (Array.isArray(data)) return data;
    if (!data || typeof data !== "object") return [];
    var keys = ["tasks", "items", "runs", "results"];
    for (var i = 0; i < keys.length; i += 1) if (Array.isArray(data[keys[i]])) return data[keys[i]];
    return [];
  }

  function mount(host, ctx) {
    var alive = true;
    var route = ctx.route;
    var state = { items: [], loading: true, error: null, selectedId: null, detail: null, detailError: null, page: 0,
      summary: null, cancelMsg: null,
      activityEvents: [], activityLive: false, activityStream: null,
      swarmActivity: null, swarmActivityError: null, swarmActivityLoading: false,
      members: null, membersError: null, membersLoading: false, withdrawReason: "", withdrawTarget: "", decisionMsg: null };

    function query() {
      return (route && route.query) || {};
    }

    /* Ledger rows may predate the swarm_* rename. Every read canonicalises the
     * id before it is rendered or used as a route. */
    function canonicalMode(value) {
      var reg = ctx.registry || PF.registry;
      return value && reg && reg.modeRoute ? (reg.modeRoute(value) || value) : value;
    }

    function filtered() {
      var q = query();
      var text = String(q.q || "").toLowerCase();
      var status = String(q.filter || "").toLowerCase();
      return state.items.filter(function (row) {
        if (status && String(row.status || "").toLowerCase() !== status) return false;
        if (text) {
          var hay = [row.task_id, row.id, row.mode, row.status, row.description].join(" ").toLowerCase();
          if (hay.indexOf(text) < 0) return false;
        }
        return true;
      });
    }

    function loadSwarmActivity() {
      state.swarmActivityLoading = true;
      state.swarmActivityError = null;
      K.get(ctx, "/runs/swarm-activity").then(function (res) {
        if (!alive) return;
        state.swarmActivityLoading = false;
        if (!res.ok) { state.swarmActivityError = res; state.swarmActivity = null; }
        else { state.swarmActivity = res.data || null; state.swarmActivityError = null; }
        render();
      });
    }

    function load() {
      state.loading = true;
      state.error = null;
      render();
      K.get(ctx, "/tasks").then(function (res) {
        if (!alive) return;
        state.loading = false;
        if (!res.ok) { state.error = res; state.items = []; }
        else { state.items = rowsOf(res.data); state.summary = res.data.summary || null; state.error = null; }
        render();
      });
      loadSwarmActivity();
    }

    function loadMembers(id) {
      state.members = null;
      state.membersError = null;
      state.membersLoading = true;
      K.get(ctx, "/membership/" + encodeURIComponent(id)).then(function (res) {
        if (!alive) return;
        state.membersLoading = false;
        if (!res.ok) { state.membersError = res; state.members = null; }
        else { state.members = res.data; state.membersError = null; }
        render();
      });
    }

    function statusIsLive(status) {
      var s = status || {};
      if (s.terminal === true) return false;
      return /^(queued|running|active|in_progress)$/i.test(String(s.status || ""));
    }

    function closeActivity() {
      if (state.activityStream) {
        try { state.activityStream.close(); } catch (ignored) { /* nothing */ }
        state.activityStream = null;
      }
    }

    /* Refresh the detail's status without discarding the event tail the strip
     * is showing. The stream carries work events, so a phase or run event is
     * the signal to re-read the status route. */
    function refreshActivityStatus(id) {
      if (!alive || state.selectedId !== id) return;
      K.get(ctx, "/status/" + encodeURIComponent(id)).then(function (res) {
        if (!alive || state.selectedId !== id) return;
        if (res.ok) {
          state.detail = state.detail || {};
          state.detail.status = res.data || {};
        }
        if (!statusIsLive(state.detail && state.detail.status)) {
          state.activityLive = false;
          closeActivity();
        }
        render();
      });
    }

    function startActivity(id, status) {
      closeActivity();
      state.activityEvents = [];
      state.activityLive = statusIsLive(status);
      if (!state.activityLive || !ctx.api.streamEvents) return;
      state.activityStream = ctx.api.streamEvents(id, {
        onEvent: function (event) {
          if (!alive || state.selectedId !== id) return;
          state.activityEvents.push(event || {});
          var kind = String((event && (event.type || event.event)) || "");
          if (/^(run_started|run_blocked|run_failed|run_completed|run_cancelled|run_timeout|run_finished|graph_transition|phase|meta|status)$/.test(kind)) {
            refreshActivityStatus(id);
          }
          render();
        },
        onError: function () {
          if (!alive || state.selectedId !== id) return;
          state.activityLive = false;
          render();
        }
      });
    }

    function loadDetail(id) {
      var same = state.selectedId === id;
      state.selectedId = id;
      closeActivity();
      if (!same) {
        state.detail = null;
        state.activityEvents = [];
        state.activityLive = false;
      }
      state.detailError = null;
      loadMembers(id);
      render();
      Promise.all([K.get(ctx, "/status/" + encodeURIComponent(id)), K.get(ctx, "/result/" + encodeURIComponent(id))])
        .then(function (results) {
          if (!alive) return;
          if (!results[0].ok && !results[1].ok) state.detailError = results[0];
          else state.detail = { status: results[0].ok ? results[0].data : null, result: results[1].ok ? results[1].data : null };
          render();
          if (results[0].ok) startActivity(id, results[0].data);
        });
    }

    function setQuery(patch) {
      var next = {};
      var current = query();
      Object.keys(current).forEach(function (k) { next[k] = current[k]; });
      Object.keys(patch).forEach(function (k) {
        if (patch[k] === "" || patch[k] === null) delete next[k];
        else next[k] = patch[k];
      });
      ctx.navigate("runs", route.sub || "all", next);
    }

    /* Part 348 §348.11.2 — the AGENTS region.
     *
     * Six columns at rest, one purpose sentence, a Details disclosure holding
     * the one withdraw control, and Continue/Pause in the header. With no run
     * selected it states that rather than inventing a pool.
     */
    function memberRows() {
      var data = state.members;
      if (!data || !Array.isArray(data.members)) return [];
      return data.members;
    }

    function poolSummary(rows) {
      var present = rows.filter(function (m) { return m.state === "active"; }).length;
      var order = ["quarantined", "failed", "withdrawn", "paused"];
      var worst = null;
      for (var i = 0; i < order.length; i += 1) {
        if (rows.some(function (m) { return m.state === order[i]; })) { worst = order[i]; break; }
      }
      return { present: present, configured: rows.length, worst: worst };
    }

    function decision(action) {
      if (!state.selectedId) return;
      if (TERMINAL_RUNS.indexOf(runStateOf(state)) >= 0) {
        state.decisionMsg = "This run has ended; no decision is recorded.";
        render();
        return;
      }
      ctx.api.post("/membership/" + encodeURIComponent(state.selectedId) + "/decision", { action: action })
        .then(function (res) {
          if (res && res.ok) {
            state.decisionMsg = (res.data && res.data.note) || "Decision recorded.";
          } else {
            state.decisionMsg = "Decision was not recorded (" + ((res && res.status) || "error") +
              (res && res.data && res.data.detail ? ": " + res.data.detail : "") + ").";
          }
          render();
        });
    }

    function withdrawControl(rows) {
      if (!rows.length) return K.el(ctx, "p", { cls: "pf-muted", text: "No member to withdraw." });
      var select = K.el(ctx, "select", { cls: "pf-select", "data-testid": "agents-withdraw-target",
        "aria-label": "Member to withdraw" },
        rows.map(function (m) {
          return K.el(ctx, "option", { value: m.agent_id, text: m.agent_id + " (" + (m.harness || "—") + ")" });
        }));
      select.value = state.withdrawTarget || rows[0].agent_id;
      select.addEventListener("change", function () { state.withdrawTarget = select.value; });
      var reason = K.el(ctx, "input", { cls: "pf-input", type: "text", placeholder: "Reason (required)",
        value: state.withdrawReason || "", "data-testid": "agents-withdraw-reason",
        "aria-label": "Withdrawal reason" });
      reason.addEventListener("input", function () { state.withdrawReason = reason.value; });
      var go = K.button(ctx, "Withdraw", function () {
        var why = String(state.withdrawReason || "").trim();
        var target = select.value;
        if (!why) { state.decisionMsg = "A reason is required to withdraw a member."; render(); return; }
        ctx.api.post("/membership/" + encodeURIComponent(state.selectedId) + "/" + encodeURIComponent(target) + "/withdraw",
          { reason: why, scope: "global" }).then(function (res) {
          state.decisionMsg = res && res.ok ? ("Withdrew " + target + ".") : ("Withdraw failed (" + ((res && res.status) || "error") + ").");
          state.withdrawReason = "";
          loadMembers(state.selectedId);
        });
      });
      K.hint(ctx, go, "Durable; restore it to bring the member back");
      return K.el(ctx, "div", { cls: "pf-row" }, [select, reason, go]);
    }

    function agentsPanel() {
      if (!state.selectedId) {
        return K.region(ctx, {
          key: "agents",
          label: "AGENTS",
          count: "no run selected",
          purpose: "Select a run to see which members generated it and which stopped.",
          body: K.empty(ctx, "Select a run to see its members."),
          footer: "Source: membership.json and withdrawals.json; nothing here is recomputed."
        });
      }
      if (state.membersLoading) {
        return K.region(ctx, { key: "agents", label: "AGENTS", count: "loading",
          purpose: "Reading the member list for this run.", body: K.loading(ctx, "Loading members…") });
      }
      if (state.membersError) {
        return K.region(ctx, { key: "agents", label: "AGENTS", count: "unavailable",
          purpose: "The member list could not be read; the run table below is unaffected.",
          body: K.error(ctx, state.membersError, "/api/v3/membership/" + state.selectedId,
            function () { loadMembers(state.selectedId); }) });
      }
      var rows = memberRows();
      if (!rows.length) {
        /* An empty membership is not an error, but on its own it is not
           information either. A run that blocked at the readiness gate never
           dispatches the pool, so "no members recorded" has to say that and
           point at the blocker — otherwise swarm_convergence looks like a pool of zero. */
        var runState = runStateOf(state);
        var stoppedEarly = /block|fail|cancel|timeout|error|no_improvement|no_lift/i.test(runState);
        return K.region(ctx, { key: "agents", label: "AGENTS", count: "empty",
          purpose: stoppedEarly
            ? "This run " + runState + " before any member was dispatched, so there is no pool to report."
            : "This run recorded no members, so the pool cannot be reported.",
          body: K.empty(ctx, stoppedEarly
            ? "Nothing was dispatched. The phase timeline names the blocker that stopped the run."
            : "No members recorded for this run."),
          footer: "Source: membership.json; nothing here is recomputed." });
      }
      var sum = poolSummary(rows);
      var ended = TERMINAL_RUNS.indexOf(runStateOf(state)) >= 0;
      var continueBtn = K.button(ctx, "Continue", function () { decision("continue"); });
      K.hint(ctx, continueBtn, "Records continue; it does not alter a run in flight");
      var pauseBtn = K.button(ctx, "Pause", function () { decision("pause"); });
      K.hint(ctx, pauseBtn, "Records pause; it does not stop a run in flight");
      var body = K.el(ctx, "div", { cls: "pf-stack" }, [
        state.decisionMsg ? K.el(ctx, "p", { cls: "pf-muted", text: state.decisionMsg }) : null,
        K.table(ctx, [
          { key: "agent_id", label: "Member" },
          { key: "harness", label: "Harness" },
          { key: "route", label: "Route", node: function (m) {
            return K.el(ctx, "span", { cls: "pf-row" }, [
              K.text((m.provider_id || "—") + "/" + (m.model_id || "—")),
              K.provenance(ctx, "config")
            ]);
          } },
          { key: "state", label: "State", node: function (m) {
            return K.el(ctx, "span", { cls: "pf-row" }, [
              K.text(m.state || "—"),
              K.provenance(ctx, "measured")
            ]);
          } },
          { key: "axis", label: "Axis", format: function (m) { return m.axis || "—"; } },
          { key: "decided_at", label: "Since", format: function (m) { return m.decided_at ? K.fmtTime(m.decided_at) : "—"; } }
        ], rows, { caption: "Agent pool for run " + state.selectedId, rowTestId: "agent-row" }),
        K.disclosure(ctx, { key: "agents-details", label: "Details", body: K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "p", { cls: "pf-muted", text: "Withdrawing keeps the route and the reason; restore brings the member back." }),
          withdrawControl(rows)
        ]) })
      ]);
      return K.region(ctx, {
        key: "agents",
        label: "AGENTS",
        count: sum.present + " of " + sum.configured + " present",
        purpose: ended
          ? "This run has ended (" + runStateOf(state) + "); no decision is pending."
          : (sum.worst ? "One or more members stopped; the result is labelled non-adversarial."
            : (sum.present === 0 ? "No member has reported participation yet."
              : "Every member is participating; agreement is adversarial.")),
        actions: ended ? [] : [continueBtn, pauseBtn],
        body: body,
        footer: "Source: membership.json and withdrawals.json; nothing here is recomputed."
      });
    }

    function toolbar() {
      var q = query();
      var search = K.el(ctx, "input", { cls: "pf-input", type: "search", placeholder: "Search runs", value: q.q || "", "data-testid": "runs-search", "aria-label": "Search runs" });
      search.addEventListener("input", function () {
        clearTimeout(search._timer);
        search._timer = global.setTimeout(function () { setQuery({ q: search.value }); }, 250);
      });
      /* The filter's vocabulary is the ledger's, not a hardcoded subset (Part
         374). The list used to offer seven statuses it guessed at, so a run in
         `winner_selected`, `timeout`, `error` or `stopped` could not be filtered
         at all, and the counts an operator needs before choosing were invisible.
         The options are now built from the rows in hand, most common first, each
         with its count; the current filter is kept even when the ledger has no
         such row, so a link cannot put the control in a state it cannot show. */
      var counts = {};
      (state.items || []).forEach(function (row) {
        var key = String(row.status || "unknown");
        counts[key] = (counts[key] || 0) + 1;
      });
      var keys = Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; });
      if (q.filter && keys.indexOf(q.filter) < 0) keys.push(q.filter);
      var status = K.el(ctx, "select", { cls: "pf-select", "data-testid": "runs-filter",
        "aria-label": "Filter runs by status",
        title: "Filter by the status each run recorded" }, [
        K.el(ctx, "option", { value: "", text: "All statuses (" + (state.items || []).length + ")" })
      ].concat(keys.map(function (key) {
        return K.el(ctx, "option", { value: key,
          text: key + " (" + (counts[key] === undefined ? 0 : counts[key]) + ")" });
      })));
      status.value = q.filter || "";
      status.addEventListener("change", function () { setQuery({ filter: status.value }); });
      /* No "Clear filters" button: "All statuses" and an empty search box are the
         two ways back, and the empty state offers the third. */
      return K.el(ctx, "div", { cls: "pf-row pf-row--between pf-toolbar" }, [
        K.el(ctx, "div", { cls: "pf-row pf-toolbar__fields" }, [search, status])
      ]);
    }

    function startedSub(r) {
      /* Where the run is, from its own graph. A queued row says what it waits
         for: a worker slot, and its place in the line. */
      if (r.waiting) {
        var w = r.waiting.workers || {};
        return "waiting for a worker (" + (w.busy || 0) + "/" + (w.slots || 0) + " busy)"
          + (r.waiting.position ? " · #" + r.waiting.position + " in line" : "");
      }
      if (r.step && r.step.node) {
        /* The node name is an engine identifier (`FINAL_OUTPUT`); clipped into
         * a 7.5rem line it read as `7/7 FINAL_OUTP…`, which is noise. The line
         * carries the position; the identifier stays in the title. */
        return "step " + r.step.index + " of " + r.step.total;
      }
      if (r.live) return "no stage recorded yet";
      return "no graph recorded";
    }

    function table() {
      if (state.loading) return K.loading(ctx, "Loading runs…");
      if (state.error) return K.error(ctx, state.error, "/api/v3/tasks", load);
      var rows = filtered();
      if (!rows.length) return K.empty(ctx, "No runs match these filters.", "Clear filters", function () { ctx.navigate("runs", "all"); });
      var start = state.page * PAGE;
      var pageRows = rows.slice(start, start + PAGE);
      var body = K.table(ctx, [
        { key: "task_id", label: "Run", node: function (r) {
            /* Eight characters of the id, the whole id on hover. The list is
               scanned, not read: a full UUID took a fifth of the table and
               pushed the last column off the edge. */
            var id = String(r.task_id || r.id || "—");
            var short = id.length > 12 ? id.slice(0, 8) : id;
            return K.el(ctx, "span", {}, [
              K.el(ctx, "span", { cls: "pf-cell__name pf-mono", text: short, title: id }),
              K.el(ctx, "span", { cls: "pf-cell__sub", text: canonicalMode(r.mode) || "—",
                                  title: canonicalMode(r.mode) || "—" })
            ]);
          } },
        { key: "status", label: "Status", node: function (r) {
            return K.badge(ctx, r.status || "unknown", K.statusKind(r.status));
          } },
        { key: "outcome", label: "Outcome", node: function (r) {
            /* What the run *delivered*, in one word. The status column says how
               the stage ended; this says whether anything came out of it — the
               difference between a hundred runs and a hundred attempts. */
            var o = r.outcome || {};
            var tone = o.state === "ok" ? "ok"
              : o.state === "placeholder" ? "fail"
              : (o.state === "no_passing_checks" || o.state === "unverified") ? "warn"
              : "muted";
            var why = o.note ? String(o.note) : "";
            var checks = r.checks && r.checks.total
              ? (r.checks.passed || 0) + " of " + r.checks.total + " " +
                ctx.dom.plural(r.checks.total, "deterministic check", "deterministic checks") +
                " passed"
              : "No deterministic check was recorded for this run";
            return K.el(ctx, "span", { cls: "pf-outcome", "data-tone": tone }, [
              K.el(ctx, "span", {
                cls: "pf-outcome__word",
                text: o.label || "—",
                title: why ? checks + " · " + why : checks
              }),
              /* Why it stopped, under the word it explains (Part 373). Only the
                 queue's own record earns a line: a cancellation names the stage
                 boundary it honoured and a failure names what ended it, so the
                 sentence differs row by row. A sentence composed from the
                 deliverable ("the generate lane could not draft this task") is
                 the same on every placeholder row — sixty of them down the
                 column is noise, so it stays on hover. */
              o.source === "queue" && why
                ? K.el(ctx, "span", {
                    cls: "pf-cell__sub pf-outcome__why",
                    text: why,
                    title: why
                  })
                : null
            ]);
          } },
        { key: "checks", label: "Checks", node: function (r) {
            /* Next to the status, not behind it: a run can end `winner_selected`
               with nothing passing, and this is the column that says so in the
               list an operator scans before opening anything. */
            var c = r.checks || {};
            if (!c.total) return K.el(ctx, "span", { cls: "pf-muted", text: "—" });
            var text = (c.passed || 0) + "/" + c.total;
            return K.el(ctx, "span", {
              cls: "pf-num",
              text: text,
              "data-tone": !c.passed && c.failed ? "fail" : c.failed ? "warn" : "ok",
              title: (c.failed || 0) + " " +
                ctx.dom.plural(c.failed || 0, "deterministic check", "deterministic checks") +
                " failed"
            });
          } },
        { key: "started", label: "Started", node: function (r) {
            /* MM-DD HH:MM in the list, the full stamp on hover and in the
               detail panel. Twenty characters of timestamp per row cost more
               width than the column next to it, and the year is never in
               question in a run list. */
            var full = K.fmtTime(r.started_at || r.created_at || r.started);
            var short = full.length > 16 ? full.slice(5, 16) : full;
            var sub = startedSub(r);
            var subTitle = r.step && r.step.node ? sub + " · " + r.step.node : sub;
            return K.el(ctx, "span", {}, [
              K.el(ctx, "span", { cls: "pf-cell__name", text: short, title: full }),
              /* The step line is the widest thing in the row; it is clipped so
                 the table keeps its six columns inside the pane (Part 374), and
                 the whole sentence is the title. */
              K.el(ctx, "span", { cls: "pf-cell__sub pf-runs-step", text: sub, title: subTitle })
            ]);
          } },
        { key: "duration", label: "Duration", node: function (r) {
            if (typeof r.elapsed_ms !== "number") return K.el(ctx, "span", { cls: "pf-num", text: "—" });
            var seconds = Math.round(r.elapsed_ms / 1000);
            var text = seconds < 60 ? seconds + "s"
              : (Math.floor(seconds / 60) + "m " + (seconds % 60) + "s");
            if (!r.live) return K.el(ctx, "span", { cls: "pf-num", text: text });
            return K.el(ctx, "span", {
              cls: "pf-num",
              text: text + " live",
              title: "Still in flight — this is the time since submission, not a final duration"
            });
          } }
      ], pageRows, {
        caption: "Runs",
        rowTestId: "run-row",
        dense: true,
        onRowClick: function (row) { loadDetail(row.task_id || row.id); }
      });
      var pageInfo = K.el(ctx, "div", { cls: "pf-row pf-row--between" }, [
        K.el(ctx, "span", { cls: "pf-muted", text: "Showing " + (start + 1) + "–" + Math.min(start + PAGE, rows.length) + " of " + rows.length }),
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.button(ctx, "Previous", function () { state.page = Math.max(0, state.page - 1); render(); }, { disabled: state.page === 0 }),
          K.button(ctx, "Next", function () { state.page += 1; render(); }, { disabled: start + PAGE >= rows.length })
        ])
      ]);
      return K.el(ctx, "div", { cls: "pf-stack" }, [body, pageInfo]);
    }

    /* One act, one route: POST /api/v3/stop/{id} answers with the status it
       wrote, so the sentence under the button is the server's, not a guess.
       A refusal carries the run's real status, which is the whole point. */
    async function cancelRun() {
      var id = state.selectedId;
      if (!id) return;
      if (!(await PF.dialog.confirm({
        title: "Stop this run?",
        body: "Stop run " + id + "? Work already accepted is kept.",
        confirmLabel: "Stop run",
        danger: true
      }))) return;
      ctx.api.stop(id).then(function (res) {
        if (!alive) return;
        if (!res.ok) {
          var detail = res.data && res.data.detail;
          state.cancelMsg = "Stop refused — " + (detail || res.error || ("HTTP " + res.status));
        } else {
          state.cancelMsg = (res.data && res.data.note) || "Cancelled.";
          state.page = 0;
          load();
          loadDetail(id);
        }
        render();
      });
    }

    function activityStripFor(runState) {
      return K.runActivity(ctx, {
        status: runState || {},
        taskId: state.selectedId,
        startedAt: runState && (runState.started_at || runState.created_at),
        events: state.activityEvents,
        connection: state.activityLive ? "live" : "recorded",
        emptyEvents: "No event tail on this surface; open the run in Work for its events.",
        testId: "runs-run-activity"
      });
    }

    function detailPanel() {
      if (!state.selectedId) return K.card(ctx, "Run detail", K.empty(ctx, "Select a run to inspect it."));
      if (state.detailError) return K.card(ctx, "Run detail", K.error(ctx, state.detailError, "/api/v3/status/" + state.selectedId, function () { loadDetail(state.selectedId); }));
      if (!state.detail) return K.card(ctx, "Run detail", K.loading(ctx, "Loading run…"));
      var s = state.detail.status || {};
      var r = state.detail.result || {};
      var metrics = s.graph_metrics || {};
      var verification = s.verification || null;
      var progress = Array.isArray(s.progress) ? s.progress : [];
      var done = progress.filter(function (node) {
        return node && node.status === "completed";
      }).length;
      var tokenValue = "—";
      if (s.tokens && typeof s.tokens === "object") {
        tokenValue = K.fmtNumber(Number(s.tokens.total || 0) ||
          (Number(s.tokens.input || 0) + Number(s.tokens.output || 0)));
      } else if (typeof s.tokens === "number") tokenValue = K.fmtNumber(s.tokens);
      var facts = [
        { label: "Status", value: s.status || "unknown" },
        { label: "Mode", value: canonicalMode(s.mode) || "—" },
        { label: "Started", value: K.fmtTime(s.started_at || s.created_at) },
        { label: "Duration", value: typeof s.duration_ms === "number"
          ? Math.round(s.duration_ms / 1000) + " s" : "—" },
        { label: "Tokens", value: tokenValue },
        { label: "Spend", value: typeof s.cost_usd === "number" ? K.fmtMoney(s.cost_usd) : "—" },
        { label: "Phases", value: progress.length ? done + "/" + progress.length : "—" },
        { label: "Verification", value: verification
          ? (verification.passed + "/" + verification.total + " passed") : "—" }
      ].map(function (row) { return { label: row.label, value: String(row.value) }; });
      var metricRows = Object.keys(metrics).sort().map(function (key) {
        return { label: key, value: String(metrics[key]) };
      });
      var output = r.output ? String(r.output).slice(0, 4000) : "";
      return K.card(ctx, "Run " + state.selectedId, K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.badge(ctx, s.status || "unknown", K.statusKind(s.status)),
          K.el(ctx, "span", { cls: "pf-dim", text: "source: status + result" })
        ]),
        activityStripFor(state.detail.status || {}),
        K.kv(ctx, facts.map(function (row) { return [row.label, row.value]; })),
        metricRows.length ? K.disclosure(ctx, {
          key: "runs-metrics",
          label: "Graph metrics",
          body: K.table(ctx, [
            { key: "label", label: "Measure" },
            { key: "value", label: "Value" }
          ], metricRows, { caption: "Graph metrics" })
        }) : null,
        output ? K.disclosure(ctx, {
          key: "runs-output",
          label: "Final output",
          body: K.el(ctx, "div", { cls: "pf-stack" }, [
            K.el(ctx, "pre", { cls: "pf-mono pf-output", text: output }),
            K.el(ctx, "div", { cls: "pf-row" }, [
              K.button(ctx, "Download .md", function () {
                downloadTextFile("run-" + String(state.selectedId || "output") + ".md", output);
              }, { small: true }),
              K.button(ctx, "Print / PDF", function () {
                if (global.print) { global.print(); }
              }, { small: true })
            ]),
            renderRunArtifacts(ctx, r.artifacts, state.selectedId)
          ])
        }) : null,
        K.el(ctx, "div", { cls: "pf-row" }, [
          /* One label with the registry: Runs' primaryAction is "Open run"
           * (pf-registry.js, INV-5023), so the control says the same words
           * instead of a second name for the same act (C-04). */
          K.button(ctx, "Open run", function () {
            ctx.navigate("work", canonicalMode(s.mode) || "swarm_convergence",
                         { run: state.selectedId });
          }, { primary: true }),
          K.button(ctx, "Refresh", function () { loadDetail(state.selectedId); }),
          K.button(ctx, "Stop run", cancelRun, {
            danger: true,
            disabled: ["queued", "running"].indexOf(String(s.status || "")) < 0
          })
        ]),
        state.cancelMsg ? K.el(ctx, "p", { cls: "pf-muted", text: state.cancelMsg }) : null
      ]));
    }

    function clearDetail() {
      closeActivity();
      state.activityEvents = [];
      state.activityLive = false;
      state.selectedId = null;
      state.detail = null;
      state.detailError = null;
      render();
    }

    function scopePanel() {
      var rows = filtered();
      return K.el(ctx, "div", { cls: "pf-pane pf-scope pf-stack" }, [
        K.el(ctx, "h3", { cls: "pf-pane__title", text: "Runs" }),
        K.el(ctx, "p", { cls: "pf-pane__note", text: "Filter runs. A row opens its detail below and in the inspector." }),
        toolbar(),
        K.kv(ctx, [
          ["Matching", rows.length],
          ["Selected", state.selectedId || "—"],
          ["Page", (state.page + 1) + " / " + Math.max(1, Math.ceil(rows.length / PAGE))]
        ]),
        state.selectedId
          ? K.button(ctx, "Show all runs", clearDetail, { ghost: true })
          : null
      ]);
    }

    function swarmActivityPanel() {
      if (state.swarmActivityError && !state.swarmActivity) {
        return K.region(ctx, {
          key: "swarm-activity",
          label: "SWARM ACTIVITY",
          count: "unavailable",
          purpose: "Bounded per-agent and system-wide activity over existing run records.",
          body: K.error(ctx, state.swarmActivityError, "/runs/swarm-activity", function () {
            loadSwarmActivity();
          }),
          footer: "A failed read is named, never rendered as zero activity."
        });
      }
      var payload = state.swarmActivity;
      if (!payload) {
        return K.region(ctx, {
          key: "swarm-activity",
          label: "SWARM ACTIVITY",
          count: "loading",
          purpose: "Bounded per-agent and system-wide activity over existing run records.",
          body: K.loading(ctx, "Reading swarm activity…")
        });
      }
      if (!payload.available) {
        return K.region(ctx, {
          key: "swarm-activity",
          label: "SWARM ACTIVITY",
          count: "unavailable",
          purpose: "Bounded per-agent and system-wide activity over existing run records.",
          body: K.empty(ctx, payload.detail || "No task with swarm activity records was found."),
          footer: "Source: /api/v3/runs/swarm-activity; task_id is optional."
        });
      }
      var summary = payload.summary || {};
      var agents = Array.isArray(payload.agents) ? payload.agents.slice(0, 12) : [];
      var phases = Array.isArray(payload.phases) ? payload.phases.slice(0, 12) : [];
      var activities = agents.map(function (row) {
        return {
          agent: String(row.agent || "unknown"),
          status: String(row.state || "unknown"),
          activity: Array.isArray(row.phases) ? row.phases.join(", ") : "—",
          count: String((row.invocations || 0) + (row.attempts || 0))
        };
      });
      var phaseRows = phases.map(function (row) {
        return {
          phase: String(row.phase || "unknown"),
          count: String(row.count || 0),
          ok: String(row.ok || 0),
          failed: String(row.failed || 0)
        };
      });
      var body = K.el(ctx, "div", { cls: "pf-stack", "data-testid": "swarm-activity-panel" }, [
        K.el(ctx, "p", { cls: "pf-muted",
          text: "Task " + String(payload.task_id || "—") + " · " +
            String(payload.mode || "mode unknown") + " · " +
            String(payload.status || "status unknown") +
            " · agents " + String(summary.agents || 0) +
            " · phases " + String(summary.phases || 0) }),
        agents.length ? K.table(ctx, [
          { key: "agent", label: "Agent" },
          { key: "status", label: "Status" },
          { key: "activity", label: "Activity" },
          { key: "count", label: "Count", align: "right" }
        ], activities, { caption: "Per-agent activity (bounded)" }) :
          K.empty(ctx, "No agent, attempt or invocation records for this task."),
        phaseRows.length ? K.table(ctx, [
          { key: "phase", label: "Phase" },
          { key: "count", label: "Calls", align: "right" },
          { key: "ok", label: "OK", align: "right" },
          { key: "failed", label: "Failed", align: "right" }
        ], phaseRows, { caption: "Activity by phase (bounded)" }) : null,
        Array.isArray(payload.unreadable) && payload.unreadable.length
          ? K.el(ctx, "p", { cls: "pf-notice", "data-kind": "blocking", role: "status",
              text: "Unreadable records: " + payload.unreadable.slice(0, 6)
                .map(function (item) { return String(item.source || "record"); }).join(", ") })
          : null
      ]);
      var refresh = K.button(ctx, state.swarmActivityLoading ? "Refreshing…" : "Refresh activity",
        function () { loadSwarmActivity(); }, { ghost: true,
          disabled: state.swarmActivityLoading, testId: "swarm-activity-refresh" });
      return K.region(ctx, {
        key: "swarm-activity",
        label: "SWARM ACTIVITY",
        count: String(summary.agents || 0) + " agents · " + String(summary.phases || 0) + " phases",
        purpose: "Bounded per-agent and system-wide activity over existing run records.",
        actions: [refresh],
        body: body,
        footer: "Source: /api/v3/runs/swarm-activity; unreadable records are named, never shown as zero."
      });
    }

    function subView() {
      var sub = (route && route.sub) || "all";
      if (sub === "graph") {
        return K.el(ctx, "div", { cls: "pf-stack" }, [
          K.card(ctx, "Swarm graph", K.el(ctx, "div", { cls: "pf-stack" }, [
            K.el(ctx, "p", { cls: "pf-muted", text: "The graph is an overlay on this table; the table is the accessible fallback." }),
            table()
          ]), { meta: "Graph data is the same run set" }),
          swarmActivityPanel()
        ]);
      }
      if (sub === "experiments") {
        return K.card(ctx, "Experiment tree", K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "p", { cls: "pf-muted", text: "Runs are grouped by task lineage. The table below is the fallback view." }),
          table()
        ]));
      }
      if (sub === "time-travel") {
        return K.card(ctx, "Time travel", K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "p", { cls: "pf-muted", text: "Select a run to inspect recorded state. Replay does not mutate the run." })
        ]));
      }
      return K.el(ctx, "div", { cls: "pf-stack" }, [agentsPanel(), table()]);
    }

    function subnav() {
      var active = (route && route.sub) || "all";
      return K.subnav(ctx, "runs", [
        { id: "all", label: "All runs" },
        { id: "graph", label: "Graph" },
        { id: "experiments", label: "Experiments" },
        { id: "time-travel", label: "Time travel" }
      ], active, { label: "Runs sub-views", primary: 3 });
    }

    function runsBand() {
      var all = state.items || [];
      var active = all.filter(function (row) {
        return /running|active|queued/i.test(String(row.status || ""));
      }).length;
      var failed = all.filter(function (row) {
        return /fail|error|blocked|timeout/i.test(String(row.status || ""));
      }).length;
      var delivered = state.summary && state.summary.outcomes
        ? Number(state.summary.outcomes.ok || 0)
        : all.filter(function (row) { return (row.outcome || {}).state === "ok"; }).length;
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      /* Four cells, not seven (Part 374). "matching" repeated the table caption
         it sits above, "completed" counted winner_selected beside the delivered
         cell that exists because those two differ, and "selected" restated the
         Inspector. What is left is the size of the ledger and the three states
         an operator acts on. */
      return K.band(ctx, [
        cell("recorded", String(all.length), "run ledger", "ok"),
        cell("active", String(active), active ? "in flight" : "none", active ? "teal" : "muted"),
        /* Delivered, not completed: the count of runs whose final file is a
           real output. Ninety-nine placeholders beside a hundred "completed"
           is the contradiction this cell exists to state. */
        cell("delivered", String(delivered), delivered ? "a real output" : "none",
          delivered ? "ok" : "fail"),
        cell("failed", String(failed), failed ? "needs a look" : "none", failed ? "fail" : "ok")
      ], { label: "Run totals" });
    }

    function renderInspector() {
      if (!ctx.inspect) return;
      var s = state.detail && state.detail.status;
      if (!state.selectedId || !s) {
        /* No scope block here (Part 375). The panel beside the table already
           shows recorded / matching / selected / page, and the Inspector's
           copy of the same four numbers was the fourth place on one screen to
           state the size of the ledger. The section that remains is the one
           that says what to do next, which appears nowhere else. */
        ctx.inspect([
          { title: "Next", prose:
            "Select a run to read its status, phases, cost, and links to Review, Quality, and Cost." }
        ], "runs");
        return;
      }
      var progress = s.progress || [];
      var done = progress.filter(function (node) { return node && node.status === "completed"; }).length;
      ctx.inspect([
        { title: "Run scope", rows: [
          ["run", state.selectedId],
          ["mode", canonicalMode(s.mode) || "—"],
          ["status", s.status || "unknown"],
          ["phases", progress.length ? done + "/" + progress.length : "—"]
        ] },
        { title: "Run ledger", rows: [
          ["cost", typeof s.cost_usd === "number" ? K.fmtMoney(s.cost_usd) : "—"],
          ["duration", typeof s.duration_ms === "number" ? Math.round(s.duration_ms / 1000) + "s" : "—"],
          ["verification", s.verification
            ? (s.verification.passed + "/" + s.verification.total) : "—"]
        ] },
        { title: "Next", prose:
          "Open the run in Work for its files and event ledger; Review, Quality, and Cost all key off this run id." }
      ], "run " + state.selectedId);
    }

    function render() {
      if (!alive) return;
      var visible = state.loading ? null : filtered();
      renderInspector();
      ctx.dom.mount(host, K.section(ctx, "Runs", [
        runsBand(),
        K.workbench(ctx, {
          scope: scopePanel(),
          focus: K.el(ctx, "div", { cls: "pf-stack" }, [
            subView(),
            state.selectedId ? detailPanel() : null
          ])
        })
      ], {
        nav: subnav(),
        status: K.badge(ctx, state.loading ? "Loading" : (visible.length + " runs"),
                        state.error ? "warn" : "info"),
        updatedAt: Date.now(),
        purpose: "Every run, filterable and paged. The table is the iteration log; the run detail is one click."
      }));
    }

    load();
    var clockTimer = global.setInterval(function () {
      if (alive) K.updateRunClocks(host, Date.now());
    }, 1000);

    return {
      update: function (nextRoute) {
        var prev = route;
        route = nextRoute;
        var prevQuery = (prev && prev.query) || {};
        var nextQuery = (route && route.query) || {};
        if ((prev && prev.sub !== route.sub) ||
            prevQuery.filter !== nextQuery.filter || prevQuery.q !== nextQuery.q) {
          state.page = 0;
        }
        render();
      },
      unmount: function () {
        alive = false;
        if (clockTimer !== null) global.clearInterval(clockTimer);
        closeActivity();
      }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["runs"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
