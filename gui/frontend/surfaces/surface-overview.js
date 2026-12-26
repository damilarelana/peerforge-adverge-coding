/* PeerForge Adverge — Part 349 §349.4 surface: Overview (INV-5020,
 * INV-5168, INV-5169).
 *
 * Home is three regions at rest: a situation band of eight measures, the five
 * most recent runs, and a next region of at most three actions and two
 * notices. The first-run orientation is a conditional fourth region until it
 * is dismissed.
 *
 * It shows counts and links. It never embeds the Runs table, the Review queue,
 * the Fleet table, or another full surface (INV-5032).
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  var FRESH_MS = 15000;

  function arr(data, keys) {
    if (Array.isArray(data)) return data;
    if (!data || typeof data !== "object") return [];
    var names = keys || ["items", "tasks", "runs", "results", "data"];
    for (var i = 0; i < names.length; i += 1) {
      if (Array.isArray(data[names[i]])) return data[names[i]];
    }
    return [];
  }

  function num(value) {
    return typeof value === "number" && isFinite(value) ? value : null;
  }

  function dash() {
    return "—";
  }

  function fmtBytes(value) {
    var n = Number(value);
    if (!isFinite(n) || n < 0) return "—";
    var units = ["B", "KB", "MB", "GB", "TB"];
    var index = 0;
    while (n >= 1024 && index < units.length - 1) { n /= 1024; index += 1; }
    return (index === 0 ? String(Math.round(n)) : n.toFixed(1)) + " " + units[index];
  }

  function fmtDuration(seconds) {
    var total = Math.max(0, Math.round(Number(seconds) || 0));
    if (total < 60) return total + "s";
    var minutes = Math.floor(total / 60);
    if (minutes < 60) return minutes + "m " + (total % 60) + "s";
    return Math.floor(minutes / 60) + "h " + (minutes % 60) + "m";
  }

  function elapsed(seconds) {
    var total = Math.max(0, Math.floor(seconds));
    var h = Math.floor(total / 3600);
    var m = Math.floor((total % 3600) / 60);
    var s = total % 60;
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return h > 0 ? h + ":" + p2(m) + ":" + p2(s) : p2(m) + ":" + p2(s);
  }

  function mount(host, ctx) {
    var alive = true;
    var timer = null;
    var route = ctx.route;
    var state = {
      health: null, queue: null, tasks: [], reviews: null, agents: [],
      providers: null, spend: null, storage: null, ok: {}, at: {},
      observability: null, obsError: null
    };

    /* ---- situation band (§349.4.2) ------------------------------------ */

    /* One cell: a noun, a measured value, and an optional status word. The
     * whole cell is the link; a cell whose value is unknown renders — with
     * the reason in its title and never 0. */
    function bandCell(opts) {
      var kids = [
        K.el(ctx, "span", { cls: "pf-micro", text: opts.label }),
        K.el(ctx, "span", { cls: "pf-band__value", text: opts.value })
      ];
      if (opts.state) kids.push(K.el(ctx, "span", { cls: "pf-band__state", text: opts.state }));
      var cell = K.el(ctx, "a", {
        cls: "pf-band__cell",
        href: opts.href,
        "data-cell": opts.key,
        "data-tone": opts.tone || (opts.warn ? "warn" : null),
        "data-warn": opts.warn ? "true" : null
      }, kids);
      if (opts.unknown) cell.setAttribute("title", "Not measured");
      return cell;
    }

    function healthCell() {
      var h = state.ok.health ? state.health : null;
      var stale = h && h.at ? Date.now() - h.at > FRESH_MS : true;
      var extra = "";
      if (h && typeof h.uptime === "number" && !stale) {
        extra = "up " + fmtDuration(h.uptime);
      }
      return bandCell({
        key: "health",
        label: "health",
        value: h && h.status ? String(h.status) : dash(),
        state: h && stale ? "stale" : (h ? extra : "unknown"),
        href: "#/quality/invariants",
        tone: !h ? "muted" : stale ? "warn"
          : /fail|error|offline/i.test(String(h.status || "")) ? "fail"
          : /warn|degraded/i.test(String(h.status || "")) ? "warn" : "ok",
        warn: !!(h && stale),
        unknown: !h
      });
    }

    function queueCell() {
      var q = state.ok.queue ? state.queue : null;
      var depth = q ? num(q.depth) : null;
      var max = q ? num(q.max_depth) : null;
      var full = depth !== null && max !== null && max > 0 && depth >= max;
      return bandCell({
        key: "queue",
        label: "queue",
        value: depth === null ? dash() : depth + "/" + (max === null ? "—" : max),
        state: full ? "full" : "",
        href: "#/runs/all?filter=active",
        tone: depth === null ? "muted" : full ? "warn" : "ok",
        warn: full,
        unknown: depth === null
      });
    }

    function spendCell() {
      if (!state.ok.spend || !state.spend) {
        return bandCell({ key: "spend", label: "spend", value: dash(), href: "#/cost/today", unknown: true });
      }
      var usd = state.spend.total_usd;
      var budget = state.spend.budget && state.spend.budget.usd;
      var text = K.fmtMoney(usd);
      var warn = typeof budget === "number" && budget > 0 && usd / budget >= 0.9;
      return bandCell({
        key: "spend",
        label: "spend",
        value: text + (typeof budget === "number" ? " / " + K.fmtMoney(budget) : ""),
        state: typeof budget === "number" && budget > 0
          ? Math.round(usd / budget * 100) + "% of budget"
          : "today",
        href: "#/cost/today",
        tone: typeof usd !== "number" ? "muted" : warn ? "warn" : "ok",
        warn: warn,
        unknown: typeof usd !== "number"
      });
    }

    function reviewsCell() {
      var items = state.ok.reviews ? arr(state.reviews, ["items", "reviews", "queue"]) : null;
      var total = state.ok.reviews && state.reviews
        && typeof state.reviews.total === "number" ? state.reviews.total : null;
      var count = total !== null ? total : (items === null ? null : items.length);
      return bandCell({
        key: "reviews",
        label: "reviews",
        value: count === null ? dash() : String(count),
        state: count ? "pending" : "",
        href: "#/review/queue",
        tone: count === null ? "muted" : count ? "warn" : "ok",
        unknown: count === null
      });
    }

    function providerFacts() {
      if (!state.ok.providers || !state.providers) return null;
      var statuses = state.providers.statuses || {};
      var ids = Object.keys(statuses);
      if (!ids.length) return null;
      var routable = 0;
      var declared = 0;
      var present = 0;
      var sawKeyFlag = false;
      ids.forEach(function (id) {
        var row = statuses[id] || {};
        if (row.schedulable === true) routable += 1;
        if (typeof row.key_present === "boolean") {
          sawKeyFlag = true;
          declared += 1;
          if (row.key_present) present += 1;
        }
      });
      var keyRequired = state.providers && state.providers.key_required === true;
      return {
        ready: routable,
        total: ids.length,
        keys: sawKeyFlag && keyRequired ? present + "/" + declared
          : (keyRequired ? null : "not required"),
        keyRequired: keyRequired,
        keyPresent: present,
        keyDeclared: declared,
        agentMode: state.providers && state.providers.agent_mode
      };
    }

    function providersCell() {
      var p = providerFacts();
      return bandCell({
        key: "providers",
        label: "providers",
        value: p ? p.ready + "/" + p.total : dash(),
        state: p && p.ready < p.total ? "blocked" : (p ? "routable" : "unknown"),
        href: "#/settings/providers",
        tone: !p ? "muted" : p.ready === 0 ? "fail" : p.ready < p.total ? "warn" : "ok",
        warn: !!p && p.ready < p.total,
        unknown: !p
      });
    }

    function keysCell() {
      var p = providerFacts();
      return bandCell({
        key: "keys",
        label: "keys",
        value: p && p.keys ? p.keys : dash(),
        state: p && p.keyRequired && p.keyPresent < p.keyDeclared ? "missing" : "",
        href: "#/settings/providers?tab=status",
        tone: !(p && p.keys) ? "muted" : (p.keyRequired && p.keyPresent < p.keyDeclared) ? "fail" : "ok",
        warn: !!(p && p.keyRequired && p.keyPresent < p.keyDeclared),
        unknown: !(p && p.keys)
      });
    }

    function agentsCell() {
      if (!state.ok.agents) {
        return bandCell({ key: "agents", label: "agents", value: dash(), href: "#/overview/fleet", unknown: true });
      }
      var rows = state.agents;
      var total = rows.length;
      var present = 0;
      rows.forEach(function (a) {
        if (a && a.schedulable === true) present += 1;
        else if (a && !Object.prototype.hasOwnProperty.call(a, "schedulable")) {
          var s = String((a && a.status) || "").toLowerCase();
          if (s && s !== "failed" && s !== "offline" && s !== "error") present += 1;
        }
      });
      return bandCell({
        key: "agents",
        label: "agents",
        value: total ? present + "/" + total : dash(),
        state: total ? (present === total ? "ready" : "degraded") : "",
        href: "#/overview/fleet",
        tone: total === 0 ? "muted" : present < total ? "warn" : "ok",
        warn: total > 0 && present < total,
        unknown: total === 0
      });
    }

    function storageCell() {
      if (!state.ok.storage || !state.storage) {
        return bandCell({ key: "storage", label: "storage", value: dash(),
                          href: "#/settings/data", unknown: true });
      }
      var disk = state.storage.disk || {};
      var warn = typeof disk.used_percent === "number" && disk.used_percent >= 90;
      return bandCell({
        key: "storage",
        label: "storage",
        value: fmtBytes(state.storage.total_bytes),
        state: typeof disk.used_percent === "number"
          ? disk.used_percent + "% disk used" : "",
        href: "#/settings/data",
        tone: warn ? "warn" : "ok",
        warn: warn,
        unknown: false
      });
    }

    function diagnosticsDetails(cells) {
      return K.el(ctx, "details", {
        cls: "pf-diagnostics",
        "data-testid": "overview-diagnostics"
      }, [
        K.el(ctx, "summary", { cls: "pf-diagnostics__summary", text: "Diagnostics" }),
        K.el(ctx, "div", { cls: "pf-diagnostics__body" }, [
          K.el(ctx, "div", { cls: "pf-band" }, cells),
          K.el(ctx, "p", { cls: "pf-region__footer", text:
            "Counts only. None blocks a run; the four facts above are what an operator acts on." })
        ])
      ]);
    }

    function situationBand() {
      /* Four run-critical facts at rest: can it run, is it running, what does it
       * cost, and what needs review. Provider/key/agent/storage diagnostics live
       * behind one collapsed disclosure — they are available, not deleted. */
      var grid = K.el(ctx, "div", { cls: "pf-band" }, [
        healthCell(), queueCell(), spendCell(), reviewsCell()
      ]);
      var diagnostics = diagnosticsDetails([
        providersCell(), keysCell(), agentsCell(), storageCell()
      ]);
      var p = providerFacts();
      var note = null;
      if (p && p.total > 0 && p.ready === 0) {
        note = K.el(ctx, "p", { cls: "pf-band__note", "data-warn": "true" }, [
          K.el(ctx, "span", { text: "No harness has a route; a run will not dispatch. " }),
          K.el(ctx, "a", { href: "#/settings/providers?tab=checks", text: "Fix in Providers" })
        ]);
      }
      return K.region(ctx, {
        key: "situation",
        label: "SITUATION",
        count: "4 run facts · diagnostics · measured " + K.fmtClock(state.at.health || Date.now()),
        body: K.el(ctx, "div", { cls: "pf-stack" }, [grid, diagnostics, note]),
        footer: p && p.agentMode
          ? "Agent mode " + p.agentMode + ". Key presence is a fact about the server process."
          : "Every value is measured or shown as —; refresh every 10 s."
      });
    }

    /* ---- runs region (§349.4.3) --------------------------------------- */

    function durationText(row) {
      var start = Number(row.started_at || row.created_at || row.started);
      if (!isFinite(start) || !start) return dash();
      var end = Number(row.finished_at || row.ended_at || row.finished);
      var status = String(row.status || "").toLowerCase();
      if (!isFinite(end) || !end) {
        if (status === "running" || status === "active") end = Date.now() / 1000;
        else return dash();
      }
      return elapsed(end - start);
    }

    function runLink(row) {
      var mode = row.mode && row.mode !== "—" ? row.mode : "swarm_convergence";
      var id = String(row.task_id || row.id || "");
      /* Eight characters, the whole id on hover (Part 375). A full UUID is 36
         monospaced characters — 230 px of a 501 px pane — which pushed the
         recap table past its own edge on the page an operator sees first. The
         same rule the Runs ledger already applies. */
      return K.el(ctx, "a", {
        href: "#/work/" + encodeURIComponent(mode) + "?run=" + encodeURIComponent(id),
        cls: "pf-mono",
        text: id.length > 12 ? id.slice(0, 8) : (id || dash()),
        title: id
      });
    }

    function runsRegion() {
      var rows = state.tasks.slice(0, 5);
      var body;
      if (!rows.length) {
        body = K.empty(ctx, "No runs yet. Start one.", "Start a run", function () {
          ctx.navigate("work", "swarm_convergence");
        });
      } else {
        body = K.table(ctx, [
          { key: "task_id", label: "Run", node: function (row) { return runLink(row); } },
          { key: "mode", label: "Mode", format: function (r) { return r.mode || dash(); } },
          { key: "status", label: "Status", node: function (r) {
              return K.badge(ctx, r.status || "unknown", K.statusKind(r.status));
            } },
          { key: "started", label: "Started", format: function (r) { return K.fmtTime(r.started_at || r.created_at || r.started); } },
          { key: "duration", label: "Duration", node: function (r) {
              var ms = typeof r.duration_ms === "number" ? r.duration_ms / 1000 : null;
              return K.el(ctx, "span", { cls: "pf-num", text: ms === null ? durationText(r) : elapsed(ms) });
            } },
          { key: "cost", label: "Cost", node: function (r) {
              return K.el(ctx, "span", { cls: "pf-num", text: typeof r.cost_usd === "number" ? K.fmtMoney(r.cost_usd) : dash() });
            } }
        ], rows, { caption: "Five most recent runs", rowTestId: "recent-run" });
      }
      return K.region(ctx, {
        key: "runs",
        label: "RUNS",
        count: "last 5",
        purpose: "What ran recently, and what it cost.",
        body: body,
        footer: "Source: /tasks; costs are the ledger total, not an estimate."
      });
    }

    /* ---- next region (§349.4.4) --------------------------------------- */

    function notices() {
      var out = [];
      var p = providerFacts();
      if (p && p.total > 0 && p.ready === 0) {
        out.push({
          kind: "blocking",
          text: "No route: " + p.total + " harnesses have no key.",
          link: { href: "#/settings/providers?tab=checks", text: "Fix in Providers & routing" }
        });
      }
      var q = state.ok.queue ? state.queue : null;
      var depth = q ? num(q.depth) : null;
      var max = q ? num(q.max_depth) : null;
      if (depth !== null && max !== null && max > 0 && depth >= max) {
        out.push({ kind: "blocking", text: "Queue is full (" + depth + "/" + max + ").", link: { href: "#/runs/all?filter=active", text: "Open runs" } });
      }
      if (state.ok.spend && state.spend) {
        var usd = Number(state.spend.total_usd);
        var budget = state.spend.budget && Number(state.spend.budget.usd);
        if (isFinite(usd) && isFinite(budget) && budget > 0 && usd / budget >= 0.9) {
          out.push({
            kind: "blocking",
            text: "Budget at " + Math.round(usd / budget * 100) + "% of " + K.fmtMoney(budget) + ".",
            link: { href: "#/cost/budget", text: "Raise the budget" }
          });
        }
      }
      if (state.ok.storage && state.storage && state.storage.disk) {
        var used = Number(state.storage.disk.used_percent);
        if (isFinite(used) && used >= 90) {
          out.push({
            kind: "blocking",
            text: "Disk is " + used + "% full; new runs may not be able to write.",
            link: { href: "#/settings/data", text: "See storage" }
          });
        }
      }
      return out.slice(0, 2);
    }

    function nextRegion() {
      var pending = state.ok.reviews && state.reviews
        && typeof state.reviews.total === "number"
        ? state.reviews.total
        : (state.ok.reviews ? arr(state.reviews, ["items", "reviews", "queue"]).length : 0);
      var actions = [
        K.button(ctx, "Start a run", function () { ctx.navigate("work", "swarm_convergence"); }, { primary: true })
      ];
      if (pending > 0) {
        actions.push(K.button(ctx, "Review " + pending + (pending === 1 ? " item" : " items"), function () {
          ctx.navigate("review", "queue");
        }));
      }
      actions.push(K.button(ctx, "Open quality", function () { ctx.navigate("quality", "invariants"); }));

      var rows = notices().map(function (n) {
        return K.el(ctx, "div", { cls: "pf-notice", "data-kind": n.kind }, [
          K.el(ctx, "span", { text: n.text + " " }),
          K.el(ctx, "a", { href: n.link.href, text: n.link.text })
        ]);
      });

      var body = K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "div", { cls: "pf-row" }, actions.slice(0, 3))
      ].concat(rows));

      return K.region(ctx, {
        key: "next",
        label: "",
        pulse: true,
        count: actions.length + (actions.length === 1 ? " action" : " actions") +
          (rows.length ? " · " + rows.length + (rows.length === 1 ? " notice" : " notices") : ""),
        purpose: "The three things worth doing now, in order.",
        body: body
      });
    }

    /* ---- first run (§347.2.3) ----------------------------------------- */

    function preferences() {
      try {
        var raw = global.localStorage ? global.localStorage.getItem("pf.preferences") : null;
        return raw ? (JSON.parse(raw) || {}) : {};
      } catch (ignored) {
        return {};
      }
    }

    function orientationRegion() {
      var prefs = preferences();
      if (prefs && prefs.orientationDismissed) return null;

      var bullets = [
        "Several agents, best verified result.",
        "Reads your references first.",
        "Stops on a failed check.",
        "Records tokens and spend."
      ];
      var loop = K.el(ctx, "p", { cls: "pf-dim", text:
        "references → task → agents → verification → review → export" });

      var dismiss = K.button(ctx, "Got it", function () {
        try {
          var next = preferences();
          next.orientationDismissed = true;
          next.v = next.v || 1;
          if (global.localStorage) global.localStorage.setItem("pf.preferences", JSON.stringify(next));
        } catch (ignored) { /* the card returns next session */ }
        render();
      }, { ghost: true });

      return K.region(ctx, {
        key: "overview-orientation",
        label: "START HERE",
        count: null,
        purpose: "Attach references, describe the task, read the review.",
        actions: [dismiss],
        body: K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "ul", { cls: "pf-notes pf-notes--split" }, bullets.map(function (line) {
            return K.el(ctx, "li", { cls: "pf-notes__item", text: line });
          })),
          loop
        ])
      });
    }

    function subnav() {
      var active = (route && route.sub) || "home";
      return K.subnav(ctx, "overview", [
        { id: "home", label: "Home" },
        { id: "activity", label: "Activity" },
        { id: "fleet", label: "Fleet" }
      ], active, { label: "Overview sub-views", primary: 3 });
    }

    function renderHome() {
      var children = [];
      var orientation = orientationRegion();
      if (orientation) children.push(orientation);
      children.push(situationBand());
      children.push(K.el(ctx, "div", { cls: "pf-home-split" }, [
        runsRegion(),
        nextRegion()
      ]));
      var healthFresh = state.ok.health && state.at.health &&
        Date.now() - state.at.health <= FRESH_MS;
      var live = healthFresh
        ? K.badge(ctx, "Live", "ok")
        : K.badge(ctx, "Unavailable", "warn");
      ctx.dom.mount(host, K.section(ctx, "Overview", children, {
        status: live,
        nav: subnav(),
        updatedAt: state.at.health || Date.now(),
        purpose: "What can run, what is running, what needs you."
      }));
    }

    /* ---- sub-views ---------------------------------------------------- */

    /* ---- observability board (Part 362 §362.12) ---------------------- */

    function obsCell(opts) {
      var kids = [
        K.el(ctx, "span", { cls: "pf-micro", text: opts.label }),
        K.el(ctx, "span", { cls: "pf-band__value", text: opts.value }),
        opts.sub ? K.el(ctx, "span", { cls: "pf-band__state", text: opts.sub }) : null
      ];
      return K.el(ctx, "a", {
        cls: "pf-band__cell",
        href: opts.href || "#/overview/activity",
        "data-tone": opts.tone || "muted"
      }, kids);
    }

    function activityBand(obs, totals) {
      var checks = obs.checks || [];
      var failedCheck = checks.filter(function (row) {
        return row && row.tone === "fail";
      }).length;
      var warnCheck = checks.filter(function (row) {
        return row && row.tone === "warn";
      }).length;
      return K.band(ctx, [
        obsCell({ label: "runs", value: String(totals.runs || 0),
          sub: (totals.running || 0) + " active", tone: totals.running ? "teal" : "ok",
          href: "#/runs/all" }),
        obsCell({ label: "events", value: String(totals.events || 0),
          sub: (obs.window_minutes || 60) + "m window", tone: totals.events ? "ok" : "muted",
          href: "#/overview/activity" }),
        obsCell({ label: "failed", value: String(totals.failed || 0),
          sub: totals.failed ? "needs a look" : "none",
          tone: totals.failed ? "fail" : "ok", href: "#/runs/all?filter=failed" }),
        obsCell({ label: "interrupted", value: String(totals.interrupted || 0),
          sub: totals.interrupted ? "stopped mid-run" : "none",
          tone: totals.interrupted ? "warn" : "ok", href: "#/runs/all?filter=interrupted" }),
        obsCell({ label: "artefacts", value: String(totals.artefacts || 0),
          sub: fmtBytes(totals.artefact_bytes), tone: "ok", href: "#/runs/all" }),
        obsCell({ label: "phases", value: String(totals.phases || 0),
          sub: "measured nodes", tone: "ok", href: "#/runs/all" }),
        obsCell({ label: "checks",
          value: failedCheck ? String(failedCheck) : warnCheck ? String(warnCheck) : "0",
          sub: failedCheck ? "failing" : warnCheck ? "warnings" : "all ok",
          tone: failedCheck ? "fail" : warnCheck ? "warn" : "ok",
          href: "#/quality/invariants" }),
        obsCell({ label: "health", value: (state.health && state.health.status) || "—",
          sub: "daemon", tone: state.health ? "ok" : "muted", href: "#/quality/invariants" })
      ], { label: "Observability totals" });
    }

    function flowRegion(obs) {
      return K.region(ctx, {
        key: "obs-flow",
        label: "DATA FLOW",
        count: ((obs.totals && obs.totals.phases) || 0) + " measured nodes",
        purpose: "Where the work went: every stage count comes from each run's execugraph.",
        body: K.flow(ctx, obs.flow, { label: "Workflow data flow" }),
        footer: "A stage is a count of recorded nodes. An empty stage is '—', never a fabricated zero."
      });
    }

    function bucketClock(obs, index) {
      var start = Date.parse(obs.bucket_start || "");
      var step = (Number(obs.bucket_minutes) || 1) * 60000;
      if (!isFinite(start)) return "—";
      var date = new Date(start + index * step);
      function p2(n) { return (n < 10 ? "0" : "") + n; }
      return p2(date.getHours()) + ":" + p2(date.getMinutes());
    }

    function timelineRegion(obs) {
      var buckets = obs.buckets || [];
      var total = (obs.totals && obs.totals.events) || 0;
      return K.region(ctx, {
        key: "obs-timeline",
        label: "EVENT TIMELINE",
        count: total ? total + " events · " + (obs.window_minutes || 60) + "m" : "no events in window",
        purpose: "Event volume per " + (obs.bucket_minutes || 1) + "m bucket; bar tone is the worst severity.",
        body: total
          ? K.timeline(ctx, buckets, {
              label: "Event volume",
              startLabel: bucketClock(obs, 0),
              endLabel: bucketClock(obs, Math.max(0, buckets.length - 1)),
              bucketLabel: function (index) { return bucketClock(obs, index); }
            })
          : K.empty(ctx, "No event landed in this window. Widen the window or open a run."),
        footer: "Source: events.jsonl per run, read by /observability. Older events stay in each run's ledger."
      });
    }

    function jobsRegion(obs) {
      var rows = (obs.jobs || []).slice(0, 12);
      var body = rows.length ? K.table(ctx, [
        { key: "task_id", label: "Run", node: function (row) {
            return K.el(ctx, "a", {
              href: row.href || ("#/work/" + encodeURIComponent(row.mode) + "?run=" + encodeURIComponent(row.task_id)),
              cls: "pf-truncate",
              text: String(row.task_id || "").slice(0, 12)
            });
          } },
        { key: "mode", label: "Mode", format: function (row) { return row.mode || "—"; } },
        { key: "status", label: "Status", node: function (row) {
            return K.badge(ctx, row.status || "unknown", K.statusKind(row.status));
          } },
        { key: "phases", label: "Phases", align: "right", format: function (row) {
            return row.phases ? row.completed + "/" + row.phases : "—";
          } },
        { key: "duration", label: "Duration", align: "right", format: function (row) {
            return typeof row.duration_ms === "number" ? elapsed(row.duration_ms / 1000) : "—";
          } },
        { key: "cost", label: "Cost", align: "right", format: function (row) {
            return typeof row.cost_usd === "number" ? K.fmtMoney(row.cost_usd) : "—";
          } }
      ], rows, { caption: "Recent run jobs" }) : K.empty(ctx, "No runs recorded yet.");
      return K.region(ctx, {
        key: "obs-jobs",
        label: "RUN JOBS",
        count: rows.length + " of " + ((obs.totals && obs.totals.runs) || 0),
        purpose: "The last runs, their phase completion, duration, and ledger cost.",
        body: body,
        footer: "Source: /tasks. A run with no duration is still running or stopped before a final event."
      });
    }

    function eventRows(obs) {
      var events = (obs.events || []).slice();
      var severity = state.obsSeverity || "all";
      var needle = String(state.obsSearch || "").toLowerCase();
      if (severity !== "all") {
        events = events.filter(function (row) { return row.severity === severity; });
      }
      if (needle) {
        events = events.filter(function (row) {
          return (String(row.kind || "") + " " + String(row.message || "") +
            " " + String(row.ref || "")).toLowerCase().indexOf(needle) >= 0;
        });
      }
      return events.map(function (row) {
        return {
          relative: K.ago(row.at),
          absolute: row.at || "",
          severity: row.severity || "info",
          kind: row.kind || "—",
          message: row.message || "—",
          ref: row.ref || "",
          href: row.href || null
        };
      });
    }

    function ledgerFilter(obs) {
      var select = K.el(ctx, "select", { cls: "pf-select pf-select--narrow", "aria-label": "Filter events by severity" }, [
        K.el(ctx, "option", { value: "all", text: "All severities" }),
        K.el(ctx, "option", { value: "ok", text: "ok" }),
        K.el(ctx, "option", { value: "warn", text: "warn" }),
        K.el(ctx, "option", { value: "fail", text: "FAIL" }),
        K.el(ctx, "option", { value: "info", text: "info" })
      ]);
      select.value = state.obsSeverity || "all";
      ctx.dom.on(select, "change", function () {
        state.obsSeverity = select.value;
        render();
      });
      var search = K.el(ctx, "input", {
        cls: "pf-input",
        type: "search",
        placeholder: "Filter kind, message, or run",
        "aria-label": "Filter events",
        value: state.obsSearch || ""
      });
      ctx.dom.on(search, "input", function () {
        var value = search.value;
        state.obsSearch = value;
        render();
        var again = ctx.dom.qs(host, '[aria-label="Filter events"]');
        if (again && again.focus) {
          again.focus();
          if (typeof again.setSelectionRange === "function") {
            again.setSelectionRange(value.length, value.length);
          }
        }
      });
      return K.el(ctx, "div", { cls: "pf-toolbar pf-toolbar__fields" }, [select, search]);
    }

    function ledgerRegion(obs) {
      var rows = eventRows(obs);
      return K.region(ctx, {
        key: "obs-ledger",
        label: "EVENT LEDGER",
        count: rows.length + " of " + ((obs.events || []).length) + " shown",
        purpose: "The append-only event record, newest first. Time is relative; the title carries the absolute stamp.",
        body: K.el(ctx, "div", { cls: "pf-stack" }, [
          ledgerFilter(obs),
          K.ledger(ctx, rows, { empty: "No events match these filters." })
        ]),
        footer: "Source: events.jsonl per run. Severity is derived from the event type, not a colour guess."
      });
    }

    function checksRegion(obs) {
      return K.region(ctx, {
        key: "obs-checks",
        label: "HEALTH CHECKS",
        count: (obs.checks || []).length + " checks",
        body: K.checks(ctx, obs.checks || []),
        footer: "A failing row keeps its height; the mark is the word, not only the colour."
      });
    }

    function artefactsRegion(obs) {
      var rows = (obs.artefacts || []).slice(0, 40);
      var body = rows.length ? K.table(ctx, [
        { key: "path", label: "Path", node: function (row) {
            return K.el(ctx, "a", {
              href: row.href || "#/runs/all",
              cls: "pf-truncate",
              title: row.path || "",
              text: row.path || "—"
            });
          } },
        { key: "kind", label: "Kind", format: function (row) { return row.kind || "—"; } },
        { key: "bytes", label: "Bytes", align: "right", format: function (row) {
            return typeof row.bytes === "number" ? K.fmtNumber(row.bytes) : "—";
          } },
        { key: "age", label: "Written", format: function (row) {
            return row.added_at ? K.ago(row.added_at) : "—";
          } }
      ], rows, { caption: "Generated artefacts" }) : K.empty(ctx, "No generated files recorded.");
      return K.region(ctx, {
        key: "obs-artefacts",
        label: "ARTEFACTS",
        count: rows.length + " shown",
        purpose: "Files the runs wrote, newest first. Each row opens its run.",
        body: body,
        footer: "Source: final/ and work/ trees. Bytes are on disk, not a rendered-size estimate."
      });
    }

    function renderActivity() {
      var obs = state.observability;
      if (!obs && !state.obsError) {
        ctx.dom.mount(host, K.section(ctx, "Activity", [K.loading(ctx, "Reading the event ledger…")], {
          nav: subnav(), purpose: "The workflow's measured state."
        }));
        return;
      }
      if (state.obsError && !obs) {
        ctx.dom.mount(host, K.section(ctx, "Activity", [
          K.error(ctx, state.obsError, "/observability?window_minutes=1440", loadObservability)
        ], {
          nav: subnav(),
          status: K.badge(ctx, "Unavailable", "warn"),
          purpose: "The observability projection could not be read."
        }));
        return;
      }
      var totals = obs.totals || {};
      if (ctx.inspect) {
        ctx.inspect([
          { title: "Observability scope", rows: [
            ["window", (obs.window_minutes || 60) + "m · " + (obs.bucket_minutes || 1) + "m buckets"],
            ["runs scanned", totals.runs || 0],
            ["events", totals.events || 0],
            ["artefacts", totals.artefacts || 0],
            ["route", "#/overview/activity"]
          ] },
          { title: "Projection", prose:
            "One read over /tasks, each run's events.jsonl, the operator decision logs, and the final/ and work/ trees. No count is computed in the browser." }
        ], "overview · activity");
      }
      var board = K.el(ctx, "div", { cls: "pf-stack" }, [
        activityBand(obs, totals),
        flowRegion(obs)
      ]);
      var left = K.el(ctx, "div", { cls: "pf-stack" }, [
        timelineRegion(obs),
        jobsRegion(obs),
        ledgerRegion(obs)
      ]);
      var right = K.el(ctx, "div", { cls: "pf-stack" }, [
        checksRegion(obs),
        artefactsRegion(obs)
      ]);
      ctx.dom.mount(host, K.section(ctx, "Activity", [
        board,
        K.el(ctx, "div", { cls: "pf-console-grid" }, [left, right])
      ], {
        nav: subnav(),
        status: K.badge(ctx, "Measured", "ok"),
        updatedAt: (obs.measured_at || 0) * 1000 || Date.now(),
        purpose: "Data flow, event density, run jobs, health checks, and artefacts measured from the run tree."
      }));
    }

    function renderFleet() {
      var rows = state.agents;
      var body = rows.length ? K.table(ctx, [
        { key: "id", label: "Agent" },
        { key: "harness", label: "Harness" },
        { key: "status", label: "Status", node: function (r) {
            return K.badge(ctx, r.status || "unknown", K.statusKind(r.status));
          } },
        { key: "route", label: "Route", node: function (r) {
            return K.el(ctx, "span", { cls: "pf-mono pf-truncate", text: (r.provider_id || "—") + (r.model_id ? " · " + r.model_id : "") });
          } },
        { key: "key_state", label: "Key", format: function (r) { return r.key_state || "—"; } },
        { key: "latency_ms", label: "Latency", format: function (r) { return num(r.latency_ms) === null ? dash() : r.latency_ms + " ms"; } }
      ], rows, { caption: "Agent fleet" }) : K.empty(ctx, "No agent health data available.");
      ctx.dom.mount(host, K.section(ctx, "Fleet", [
        K.el(ctx, "p", { cls: "pf-muted", text: "Health is reported by /api/v3/agents. Missing data is shown as unavailable." }),
        body
      ], {
        nav: subnav(),
        status: K.badge(ctx, "Read-only", "info"),
        updatedAt: state.at.agents || Date.now()
      }));
    }

    function render() {
      if (!alive) return;
      var sub = route && route.sub ? route.sub : "home";
      if (sub === "activity") renderActivity();
      else if (sub === "fleet") renderFleet();
      else renderHome();
    }

    /* ---- data --------------------------------------------------------- */

    function settle(slot, result) {
      state.ok[slot] = !!(result && result.ok);
      state.at[slot] = result && result.at ? result.at : Date.now();
    }

    function loadObservability() {
      return K.get(ctx, "/observability?limit=200&window_minutes=1440&bucket_minutes=60")
        .then(function (res) {
          if (!alive) return;
          if (res.ok) {
            state.observability = res.data;
            state.obsError = null;
          } else {
            state.observability = null;
            state.obsError = res;
          }
          settle("observability", res);
        });
    }

    function apply(results) {
      var health = results[0], queue = results[1], tasks = results[2];
      var reviews = results[3], agents = results[4], providers = results[5];
      var spend = results[6], storage = results[7];

      settle("health", health);
      settle("queue", queue);
      settle("tasks", tasks);
      settle("reviews", reviews);
      settle("agents", agents);
      settle("providers", providers);
      settle("spend", spend);
      settle("storage", storage);

      state.health = health.ok ? {
        status: (health.data || {}).status || "unknown",
        version: (health.data || {}).version || "—",
        uptime: Number((health.data || {}).uptime),
        at: health.at
      } : null;
      state.queue = queue.ok ? (queue.data || null) : null;
      state.tasks = tasks.ok ? arr(tasks.data, ["tasks", "items", "runs"]) : [];
      state.reviews = reviews.ok ? (reviews.data || {}) : null;
      state.agents = agents.ok ? arr(agents.data, ["agents", "items"]) : [];
      state.providers = providers.ok ? (providers.data || null) : null;
      state.spend = spend.ok ? (spend.data || null) : null;
      state.storage = storage.ok ? (storage.data || null) : null;
    }

    function fetchAll() {
      return Promise.all([
        K.get(ctx, "/health"),
        K.get(ctx, "/queue/depth"),
        K.get(ctx, "/tasks"),
        K.get(ctx, "/review/queue?status=pending&page_size=200"),
        K.get(ctx, "/agents"),
        K.get(ctx, "/settings/harness-status"),
        K.get(ctx, "/cost/summary?window=today"),
        K.get(ctx, "/system/storage")
      ]);
    }

    function needsObservability() {
      return route && route.sub === "activity";
    }

    function load() {
      if (!alive) return;
      ctx.dom.mount(host, K.loading(ctx, "Loading overview…"));
      var work = [fetchAll()];
      if (needsObservability()) work.push(loadObservability());
      Promise.all(work).then(function (results) {
        if (!alive) return;
        apply(results[0]);
        render();
      });
    }

    function refresh() {
      if (!alive) return;
      var work = [fetchAll()];
      if (needsObservability()) work.push(loadObservability());
      Promise.all(work).then(function (results) {
        if (!alive) return;
        apply(results[0]);
        render();
      });
    }

    load();
    timer = global.setInterval(refresh, 10000);

    return {
      update: function (nextRoute) {
        route = nextRoute;
        if (needsObservability() && !state.observability && !state.obsError) {
          loadObservability().then(function () { if (alive) render(); });
          return;
        }
        render();
      },
      unmount: function () {
        alive = false;
        if (timer !== null) global.clearInterval(timer);
      }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["overview"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
