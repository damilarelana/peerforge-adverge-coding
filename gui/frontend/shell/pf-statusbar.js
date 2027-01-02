/* PeerForge Adverge — status bar.
 *
 * The status bar is the only always-visible element, so it is also the only
 * place the application can be honest about degradation without interrupting
 * work. Rules:
 *
 *   INV-5029  every indicator is either measured or explicitly marked unknown;
 *             a stale value is never rendered as a fresh one; the bar never
 *             grows beyond one line of content (overflow goes to a popover).
 *   INV-5030  a change in connection state or error count is announced through
 *             an aria-live region — a silent disconnect is a lie of omission.
 *   INV-5185  the providers chip is conditional: absent when every enabled
 *             harness is schedulable, present (with the count) when one is not.
 *   INV-5193  at most eight cells and never a ninth. While a run is active the
 *             mode cell BECOMES the run cell — same node, run text, link to the
 *             run — because the run is the mode in use. Every cell that names a
 *             destination is a link to it; persistence and connection are
 *             states, not destinations.
 *
 * No DOM access at load time: unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  var CONNECTION_LABEL = {
    live: "Live",
    polling: "Polling",
    offline: "Offline",
    unknown: "Unknown"
  };

  var FRESH_MS = 15000;

  function pad2(n) {
    return (n < 10 ? "0" : "") + n;
  }

  /* seconds -> "mm:ss", or "h:mm:ss" past an hour. Never negative. */
  function elapsedText(seconds) {
    var total = Math.max(0, Math.floor(seconds));
    var h = Math.floor(total / 3600);
    var m = Math.floor((total % 3600) / 60);
    var s = total % 60;
    return h > 0 ? h + ":" + pad2(m) + ":" + pad2(s) : pad2(m) + ":" + pad2(s);
  }

  /* derive(state, now) -> plain object of display cells.
   *
   * Pure function so the number formatting and the unknown/stale rules are
   * testable without a DOM. `now` is injected for the same reason.
   */
  function derive(state, now) {
    var s = state || {};
    var at = typeof now === "number" ? now : Date.now();

    var surface = s.surface || "overview";
    var sub = s.sub || "home";

    var connection = s.connection || "unknown";
    var health = s.health && s.health.at ? s.health : null;
    var healthAge = health ? at - health.at : null;
    var healthStale = healthAge === null ? true : healthAge > FRESH_MS;

    var queue = s.queue && typeof s.queue.depth === "number" ? s.queue : null;
    var queueText = queue ? String(queue.depth) + "/" + String(queue.max_depth) : "—";
    var queueWarn = !!queue && queue.depth >= queue.max_depth;

    var spend = s.spend && typeof s.spend.usd === "number" ? s.spend : null;
    var budget = spend && typeof spend.budget === "number" ? spend.budget : null;
    var spendPlaces = spend && spend.usd !== 0 && Math.abs(spend.usd) < 1 ? 4 : 2;
    var spendText = spend ? "$" + spend.usd.toFixed(spendPlaces) : "—";
    var budgetText = budget !== null ? " / $" + budget.toFixed(2) : "";
    var budgetWarn = budget !== null && spend !== null && budget > 0 && spend.usd / budget >= 0.9;

    var persistence = s.persistence || null;
    var persistenceText;
    if (!persistence) persistenceText = "—";
    else if (persistence.ok) persistenceText = "Saved";
    else if (persistence.error === "quota") persistenceText = "Not saved (storage full)";
    else if (persistence.error === "absent") persistenceText = "Not saved yet";
    else if (persistence.error === "no-storage") persistenceText = "Not saved (no storage)";
    else if (persistence.error === "stale-version") persistenceText = "Not saved (outdated)";
    else persistenceText = "Not saved";

    /* Part 348 §348.11.1 — the agent pool, one cell.
     *
     * present/configured is the value the operator acts on; the worst state is
     * named in text, never carried by colour alone; and an unmeasured pool is
     * "—", never the last known numbers dressed up as fresh.
     */
    var pool = s.agents && typeof s.agents.present === "number" &&
      typeof s.agents.configured === "number" && s.agents.configured > 0 ? s.agents : null;
    var poolAge = pool && typeof pool.at === "number" ? at - pool.at : null;
    var poolStale = pool === null || poolAge === null ? true : poolAge > FRESH_MS;
    var poolText;
    if (pool === null) poolText = "agents —";
    else if (poolStale) poolText = "agents — (stale)";
    else poolText = "agents " + pool.present + "/" + pool.configured +
        (pool.worst ? " · " + pool.worst : "");
    var poolTitle;
    if (pool === null) poolTitle = "Agent pool unavailable";
    else if (poolStale) poolTitle = "Not measured";
    else poolTitle = "Agent pool " + pool.present + " of " + pool.configured + " present" +
        (pool.worst ? "; worst state " + pool.worst : "");

    /* Part 351 §351.2 — the run cell.
     *
     * While a run is active the mode cell becomes this cell. The run is a fact
     * of the run, so it stales like every other measured value; an unmeasured
     * run is "— (stale)", never the last clock.
     */
    var run = s.run && s.run.id ? s.run : null;
    var runAge = run && typeof run.at === "number" ? at - run.at : null;
    var runStale = run === null ? false : (runAge === null || runAge > FRESH_MS);
    var runActive = !!run;
    var runText = null;
    var runTitle = null;
    var runHref = null;
    if (run) {
      var startedAt = Number(run.started_at || run.started) || null;
      var seconds = startedAt === null ? null : at / 1000 - startedAt;
      var runMode = run.mode && run.mode !== "—" ? run.mode
        : (s.mode && s.mode !== "—" ? s.mode : "swarm_convergence");
      runHref = "#/work/" + encodeURIComponent(runMode) +
        "?run=" + encodeURIComponent(run.id);
      if (runStale) {
        runText = "run — (stale)";
        runTitle = "Not measured";
      } else {
        runText = "run · " + run.id + (run.mode ? " · " + run.mode : "") +
          (seconds === null ? "" : " · " + elapsedText(seconds));
        runTitle = "The run that is active now; opens it in Work";
      }
    }

    var modeText = s.mode ? "mode · " + s.mode : "mode · —";
    var modeHref = s.mode ? "#/work/" + encodeURIComponent(s.mode) : "#/work";

    /* Part 349 §349.5.5 / INV-5185 — the providers chip is conditional.
     * Absent when every enabled harness is schedulable; present with the count
     * when one is not. It never renders a permanent warning. */
    var prov = s.providers && typeof s.providers.total === "number" &&
      s.providers.total > 0 ? s.providers : null;
    var providersShow = !!prov && typeof prov.ready === "number" && prov.ready < prov.total;
    var providersText = prov
      ? "providers " + (typeof prov.ready === "number" ? prov.ready : "—") + "/" + prov.total
      : "providers —";

    return {
      surface: surface,
      sub: sub,
      mode: s.mode || null,
      modeText: modeText,
      modeHref: modeHref,
      run: run,
      runActive: runActive,
      runText: runText,
      runHref: runHref,
      runTitle: runTitle,
      runStale: runStale,
      connection: connection,
      connectionLabel: CONNECTION_LABEL[connection] || CONNECTION_LABEL.unknown,
      degraded: connection === "offline" || healthStale,
      health: health
        ? { version: health.version || "—", stale: healthStale, ageMs: healthAge }
        : { version: "—", stale: true, ageMs: null },
      queue: queueText,
      queueWarn: queueWarn,
      queueTitle: queue
        ? "Queue depth " + queue.depth + " of " + queue.max_depth
        : "Queue depth unavailable",
      spend: spendText + budgetText,
      budgetWarn: budgetWarn,
      spendTitle: spend
        ? "Spend today" + (budget !== null ? " against a $" + budget.toFixed(2) + " soft budget" : "")
        : "Spend unavailable",
      persistence: persistenceText,
      persistenceOk: !!(persistence && persistence.ok),
      agents: poolText,
      agentsWarn: !!pool && !poolStale && pool.present < pool.configured,
      agentsTitle: poolTitle,
      agentsStale: pool === null || poolStale,
      providers: providersText,
      providersShow: providersShow,
      providersWarn: providersShow,
      errorCount: typeof s.errorCount === "number" ? s.errorCount : 0,
      lastError: s.lastError || null,
      /* Every cell that names a destination links to it (§351.2 rule 7). */
      hrefs: {
        route: "#/" + surface + "/" + sub,
        mode: modeHref,
        run: runHref,
        queue: "#/runs/all?filter=active",
        spend: "#/cost/today",
        agents: "#/runs/all",
        providers: "#/settings/providers?tab=checks"
      }
    };
  }

  /* createStatusBar({doc, dom, onNavigate}) -> {el, update(state)}
   *
   * update() is cheap: it mutates text nodes in place instead of rebuilding the
   * bar, because this runs on every store dispatch (including token ticks) and
   * a rebuild would destroy focus if the bar ever holds a focusable control.
   */
  function createStatusBar(options) {
    var opts = options || {};
    var doc = opts.doc;
    var dom = opts.dom;
    if (!doc || !dom) throw new TypeError("PF.statusbar: doc and dom are required");

    var bar = dom.h(doc, "footer", {
      cls: "pf-statusbar",
      id: "pf-statusbar",
      role: "contentinfo",
      "aria-label": "Application status"
    });

    function cell(id, href, hintText) {
      var node = dom.h(doc, "a", {
        cls: "pf-statusbar__cell",
        "data-cell": id,
        id: "pf-statusbar-" + id,
        href: href
      });
      if (hintText && typeof dom.hint === "function") dom.hint(node, hintText);
      return node;
    }

    function plainCell(id, cls) {
      return dom.h(doc, "span", {
        cls: "pf-statusbar__cell" + (cls ? " " + cls : ""),
        "data-cell": id,
        id: "pf-statusbar-" + id
      });
    }

    var routeCell = cell("route", "#/overview/home",
      "Opens this location's route; the address bar holds the same link");
    var modeCell = cell("mode", "#/work",
      "Opens the composer for this mode");
    var queueCell = cell("queue", "#/runs/all?filter=active",
      "Opens the runs that are active or waiting");
    var spendCell = cell("spend", "#/cost/today",
      "Opens today's cost and the budget");
    var persistCell = plainCell("persistence");
    var agentsCell = cell("agents", "#/runs/all",
      "Opens the runs surface and its member panel");
    var connCell = plainCell("connection");
    var providersCell = cell("providers", "#/settings/providers?tab=checks",
      "Opens preflight to show why a run cannot start");
    providersCell.hidden = true;

    var liveCell = dom.h(doc, "span", {
      cls: "pf-statusbar__cell pf-statusbar__cell--live",
      "data-cell": "announcer",
      role: "status",
      "aria-live": "polite",
      "aria-atomic": "true"
    });

    /* Eight cells, never nine; the announcer is a live region, not a cell. */
    dom.append(bar, [routeCell, modeCell, queueCell, spendCell, persistCell,
      agentsCell, connCell, providersCell, liveCell]);

    var previous = null;

    function announce(message) {
      dom.setText(liveCell, message);
    }

    function setHref(node, href) {
      if (!href) return;
      if (node.getAttribute("href") !== href) node.setAttribute("href", href);
    }

    function update(state) {
      var view = derive(state);

      dom.setText(routeCell, view.surface + " / " + view.sub);
      setHref(routeCell, view.hrefs.route);

      /* The mode cell becomes the run cell while a run is active. Same node:
       * a second cell would be the same fact twice (§351.2 rule 1). */
      if (view.runActive) {
        dom.setText(modeCell, view.runText);
        modeCell.setAttribute("data-cell", "run");
        modeCell.setAttribute("data-active-run", "true");
        modeCell.setAttribute("data-warn", view.runStale ? "true" : "false");
        modeCell.setAttribute("aria-label", "Active run " + view.run.id);
        setHref(modeCell, view.runHref);
      } else {
        dom.setText(modeCell, view.modeText);
        modeCell.setAttribute("data-cell", "mode");
        modeCell.removeAttribute("data-active-run");
        modeCell.setAttribute("data-warn", "false");
        modeCell.setAttribute("aria-label", "Mode " + (view.mode || "not selected"));
        setHref(modeCell, view.modeHref);
        if (view.mode) modeCell.setAttribute("data-mode", view.mode);
        else modeCell.removeAttribute("data-mode");
      }
      if (view.runTitle) modeCell.setAttribute("title", view.runTitle);

      dom.setText(queueCell, "queue " + view.queue);
      queueCell.setAttribute("title", view.queueTitle);
      queueCell.setAttribute("data-warn", view.queueWarn ? "true" : "false");
      setHref(queueCell, view.hrefs.queue);

      dom.setText(spendCell, "spend " + view.spend);
      spendCell.setAttribute("title", view.spendTitle);
      spendCell.setAttribute("data-warn", view.budgetWarn ? "true" : "false");
      setHref(spendCell, view.hrefs.spend);

      dom.setText(persistCell, view.persistence);
      persistCell.setAttribute("data-ok", view.persistenceOk ? "true" : "false");

      dom.setText(agentsCell, view.agents);
      agentsCell.setAttribute("title", view.agentsTitle);
      agentsCell.setAttribute("data-warn", view.agentsWarn ? "true" : "false");
      setHref(agentsCell, view.hrefs.agents);

      dom.setText(connCell, view.connectionLabel);
      connCell.setAttribute("data-connection", view.connection);
      connCell.setAttribute("title", view.health.stale
        ? "Health data is stale or unavailable"
        : "Service version " + view.health.version);

      /* Conditional chip: absent when healthy, present when a route is missing. */
      providersCell.hidden = !view.providersShow;
      if (view.providersShow) {
        dom.setText(providersCell, view.providers);
        providersCell.setAttribute("data-warn", "true");
        setHref(providersCell, view.hrefs.providers);
      }

      /* Announce only genuine transitions. Announcing every dispatch would
       * turn a polite live region into a firehose and get it ignored. */
      if (previous) {
        if (view.runActive && !previous.runActive) {
          announce("Run started: " + view.run.id);
        } else if (!view.runActive && previous.runActive) {
          announce("Run finished");
        } else if (previous.connection !== view.connection) {
          announce("Connection " + view.connectionLabel.toLowerCase());
        } else if (view.errorCount > previous.errorCount) {
          announce(view.errorCount === 1 ? "One error occurred" : view.errorCount + " errors occurred");
        } else if (previous.persistenceOk !== view.persistenceOk && !view.persistenceOk) {
          announce("Settings were not saved: " + view.persistence.toLowerCase());
        } else if (view.budgetWarn && !previous.budgetWarn) {
          announce("Budget is 90 percent used");
        } else if (view.queueWarn && !previous.queueWarn) {
          announce("Queue is full");
        } else if (view.providersShow && !previous.providersShow) {
          announce("A provider has no route; runs will not dispatch");
        } else if (view.agentsWarn && !previous.agentsWarn) {
          announce("Agent pool is degraded: " + view.agents.replace("agents ", ""));
        }
      }
      previous = view;
      return view;
    }

    return { el: bar, update: update, derive: derive };
  }

  /* ── the quiet runtime chip (PART 426 §426.5) ─────────────────────────
   * The bar summarises queue and spend; this chip says what the run is doing
   * now: "3 sub-agents · 1 background job", replayed from
   * /api/v3/runtime/status (the run's events.jsonl), with each unit's label,
   * state, elapsed and progress in the hover title. It appends beside the
   * cells, not as one: INV-5193 caps the cells at eight, and the chip is an
   * activity fact, not a destination. It lives here rather than in its own
   * file because the frontend inventory (INV-5198) is closed at 33. */
  var RUNTIME_PATH = "/api/v3/runtime/status";
  var runtimeLast = null;
  var runtimeListeners = [];

  function runtimeDetails(units) {
    if (!units || !units.length) { return "No live sub-agents or background jobs."; }
    return units.map(function (unit) {
      return unit.label + " — " + unit.state + " · " + unit.elapsed_s + "s" +
        (unit.progress ? " · " + unit.progress : "");
    }).join("\n");
  }

  function renderRuntimeChip(payload) {
    runtimeLast = payload && typeof payload === "object" ? payload : null;
    runtimeListeners.forEach(function (listener) {
      try { listener(runtimeLast); } catch (ignored) { /* a listener never breaks the chip */ }
    });
    if (typeof document === "undefined") { return; }
    var bar = document.querySelector(".pf-statusbar");
    if (!bar) { return; }
    var node = bar.querySelector("[data-runtime-chip]");
    if (!node) {
      node = document.createElement("span");
      node.className = "pf-statusbar__runtime";
      node.setAttribute("data-runtime-chip", "1");
      node.setAttribute("role", "status");
      node.setAttribute("aria-live", "polite");
      bar.appendChild(node);
    }
    var units = (payload && payload.runtime && payload.runtime.units) || [];
    node.hidden = !units.length;
    node.textContent = (payload && payload.status_line) || "";
    node.title = runtimeDetails(units);
  }

  function refreshRuntimeChip() {
    if (typeof fetch !== "function") { return Promise.resolve(); }
    return fetch(RUNTIME_PATH, { headers: { Accept: "application/json" } })
      .then(function (response) {
        if (!response.ok) { throw new Error("runtime status " + response.status); }
        return response.json();
      })
      .then(renderRuntimeChip)
      .catch(function () { /* the chip must never break the console */ });
  }

  function subscribeRuntimeChip(listener) {
    if (typeof listener !== "function") { return function () {}; }
    runtimeListeners.push(listener);
    return function () {
      runtimeListeners = runtimeListeners.filter(function (item) { return item !== listener; });
    };
  }

  PF.runtimeChip = { render: renderRuntimeChip, refresh: refreshRuntimeChip,
                     subscribe: subscribeRuntimeChip,
                     last: function () { return runtimeLast; },
                     details: runtimeDetails, PATH: RUNTIME_PATH };

  PF.statusbar = {
    createStatusBar: createStatusBar,
    derive: derive,
    elapsedText: elapsedText,
    FRESH_MS: FRESH_MS,
    runtimeChip: PF.runtimeChip
  };
})(typeof window !== "undefined" ? window : globalThis);
