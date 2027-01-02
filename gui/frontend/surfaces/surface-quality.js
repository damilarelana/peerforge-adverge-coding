/* PeerForge Adverge — Part 341 surface: Quality (INV-5024).
 *
 * Invariants, checks, trend, blind spots, ablation, calibration. Unknown is a
 * first-class value: a missing check is never rendered as a pass.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  function arr(data, keys) {
    if (Array.isArray(data)) return data;
    if (!data || typeof data !== "object") return [];
    for (var i = 0; i < keys.length; i += 1) if (Array.isArray(data[keys[i]])) return data[keys[i]];
    return [];
  }

  function mount(host, ctx) {
    var alive = true;
    var route = ctx.route;
    var state = { loading: true, error: null, invariants: [], checks: [], trend: [], trendSummary: null, extra: null, extraError: null, research: null };

    function endpointFor(sub) {
      if (sub === "checks") return "/quality/checks?range=30d";
      if (sub === "trend") return "/quality/trend?days=30";
      if (sub === "blind-spots") return "/quality/blind-spots";
      if (sub === "ablation") return "/quality/ablation";
      if (sub === "calibration") return "/quality/calibration";
      if (sub === "research") return "/research/status";
      return "/quality/invariants";
    }

    function load() {
      state.loading = true;
      state.error = null;
      state.extra = null;
      state.extraError = null;
      render();
      var sub = (route && route.sub) || "invariants";
      var primary = K.get(ctx, endpointFor(sub));
      var needsTrend = sub === "invariants" || sub === "checks";
      var secondary = needsTrend ? K.get(ctx, "/quality/trend?days=30") : Promise.resolve({ ok: false, status: 0, error: "skipped" });
      Promise.all([primary, secondary]).then(function (results) {
        if (!alive) return;
        state.loading = false;
        var first = results[0];
        if (!first.ok) {
          state.error = first;
          state.invariants = [];
          state.checks = [];
          state.trend = [];
          state.research = null;
        } else if (sub === "research") {
          state.research = first.data || {};
          state.error = null;
        } else {
          var rows = arr(first.data, ["invariants", "checks", "results", "items", "series", "points"]);
          if (sub === "invariants") state.invariants = rows;
          else if (sub === "checks") state.checks = rows;
          else if (sub === "trend") {
            state.trend = rows;
            state.trendSummary = first.data && first.data.summary
              ? first.data.summary : null;
          } else state.extra = { sub: sub, rows: rows, raw: first.data };
          if (needsTrend && results[1].ok) {
            state.trend = arr(results[1].data, ["series", "points", "trend", "items"]);
            state.trendSummary = (results[1].data && results[1].data.summary) || null;
          }
        }
        render();
      });
    }

    function qualityFacts() {
      var rows = state.invariants.concat(state.checks);
      var pass = 0, fail = 0, unknown = 0;
      rows.forEach(function (row) {
        var s = String(row.status || row.result || "unknown").toLowerCase();
        if (s === "pass" || s === "passed") pass += 1;
        else if (s === "fail" || s === "failed") fail += 1;
        else unknown += 1;
      });
      return { pass: pass, fail: fail, unknown: unknown, total: rows.length };
    }

    function summary() {
      var f = qualityFacts();
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      return K.band(ctx, [
        cell("pass", String(f.pass), "measured checks", "ok"),
        cell("fail", String(f.fail), f.fail ? "needs a look" : "none", f.fail ? "fail" : "ok"),
        cell("unknown", String(f.unknown), "never a pass", f.unknown ? "warn" : "ok"),
        cell("total", String(f.total), "rows read", "ok")
      ], { label: "Quality totals" });
    }

    function qualityInspector() {
      if (!ctx.inspect) return;
      var f = qualityFacts();
      var sub = (route && route.sub) || "invariants";
      ctx.inspect([
        { title: "Quality scope", rows: [
          ["sub-view", sub],
          ["endpoint", endpointFor(sub)],
          ["pass", f.pass],
          ["fail", f.fail, { tone: f.fail ? "fail" : "ok" }],
          ["unknown", f.unknown, { tone: f.unknown ? "warn" : "ok" }]
        ] },
        { title: "Boundary", prose:
          "Quality reads recorded checks and reports; it does not re-run a verification or promote a claim. A missing check stays unknown." },
        { title: "Next", prose:
          sub === "research"
            ? "A research run is started from Work with the swarm_rsi mode; its status is projected here."
            : "Open Runs to read the run that produced a failing check, or Work to start a new one." }
      ], "quality · " + sub);
    }

    function table(rows, caption, label) {
      if (!rows.length) return K.empty(ctx, "No " + label + " data has been recorded.");
      var columns = [
        { key: "id", label: "ID", format: function (r) { return r.id || r.invariant_id || r.check_id || "—"; } }
      ];
      if (label === "invariant") {
        columns.push({ key: "severity", label: "Severity", format: function (r) { return r.severity || "—"; } });
      }
      columns.push({ key: "status", label: "Status", node: function (r) {
        var value = r.status || r.result || "unknown";
        return K.badge(ctx, value, K.statusKind(value));
      } });
      columns.push({
        key: label === "check" ? "reason" : "evidence",
        label: label === "check" ? "Reason" : "Evidence",
        /* Prose, so it wraps: the statement column was the one that pushed
           this four-column table 7 px past its pane and put a scrollbar under
           nine rows that fit (Part 375). */
        cls: "pf-wrap",
        format: function (r) {
          return label === "check"
            ? (r.reason || r.detail || "—")
            : (r.statement || r.evidence || r.detail || r.reason || "—");
        }
      });
      return K.table(ctx, columns, rows, { caption: caption, dense: true });
    }

    function trendValue(row) {
      var value = row.pass_rate !== undefined ? row.pass_rate
        : (row.rate !== undefined ? row.rate : row.value);
      if (typeof value !== "number" || !isFinite(value)) return null;
      return Math.max(0, Math.min(100, value <= 1 ? value * 100 : value));
    }

    function trendView() {
      if (!state.trend.length) return K.empty(ctx, "No trend data has been recorded.");
      var summary = state.trendSummary || {};
      var bars = K.el(ctx, "div", { cls: "pf-chart", role: "img",
        "aria-label": "Verification pass rate for the last " + Math.min(10, state.trend.length) + " runs" },
        state.trend.slice(-10).map(function (row) {
          var pct = trendValue(row);
          var fill = K.el(ctx, "span", { cls: "pf-chart__fill", "data-state": pct === null ? "unknown" : (pct >= 100 ? "ok" : pct >= 50 ? "warn" : "fail") });
          if (pct !== null) fill.style.width = Math.round(pct) + "%";
          var bar = K.el(ctx, "span", { cls: "pf-chart__track",
            "aria-label": "Trend value",
            title: (row.date || row.task_id || "run") + ": " +
              (pct === null ? "—" : pct.toFixed(1) + "%") }, [fill]);
          return K.el(ctx, "div", { cls: "pf-chart__row" }, [
            K.el(ctx, "span", { cls: "pf-chart__label pf-nowrap", text: row.date || row.task_id || "—" }),
            bar,
            K.el(ctx, "span", { cls: "pf-chart__value", text: pct === null ? "—" : Math.round(pct) + "%" })
          ]);
        }));
      var trendTable = K.table(ctx, [
        { key: "date", label: "Date", format: function (r) { return r.date || r.day || "—"; } },
        { key: "task_id", label: "Run", node: function (row) {
            if (!row.task_id) return K.el(ctx, "span", { text: "—" });
            return K.el(ctx, "a", {
              href: "#/work/" + encodeURIComponent(row.mode || "swarm_convergence") +
                "?run=" + encodeURIComponent(row.task_id),
              cls: "pf-truncate",
              text: String(row.task_id).slice(0, 12)
            });
          } },
        { key: "passed", label: "Passed" },
        { key: "total", label: "Checks" },
        { key: "rate", label: "Rate", format: function (r) {
            var pct = trendValue(r);
            return pct === null ? "—" : pct.toFixed(1) + "%";
          } }
      ], state.trend, { caption: "Verification trend", dense: true });
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "div", { cls: "pf-grid pf-grid--4" }, [
          K.kpi(ctx, "Runs", summary.runs === undefined ? "—" : K.fmtNumber(summary.runs)),
          K.kpi(ctx, "Checks", summary.checks === undefined ? "—" : K.fmtNumber(summary.checks)),
          K.kpi(ctx, "Passed", summary.passed === undefined ? "—" : K.fmtNumber(summary.passed)),
          K.kpi(ctx, "Pass rate", typeof summary.rate === "number" ? Math.round(summary.rate * 100) + "%" : "—", { warn: summary.rate !== undefined && summary.rate < 0.9 })
        ]),
        K.el(ctx, "p", { cls: "pf-muted", text: "One bar per run; the table is the accessible fallback." }),
        bars,
        K.disclosure(ctx, { key: "quality-trend-table", label: "Table · " + state.trend.length + " runs", body: trendTable })
      ]);
    }

    function subnav() {
      var active = (route && route.sub) || "invariants";
      return K.subnav(ctx, "quality", [
        { id: "invariants", label: "Invariants" },
        { id: "checks", label: "Checks" },
        { id: "research", label: "Research" },
        { id: "blind-spots", label: "Blind spots" },
        { id: "ablation", label: "Ablation" },
        { id: "calibration", label: "Calibration" }
      ], active, { label: "Quality sub-views", primary: 3 });
    }

    function researchTab() {
      var query = (route && route.query) || {};
      var tab = String(query.tab || "run");
      return ["run", "observatory", "blind-spots", "magero", "eval"].indexOf(tab) >= 0
        ? tab : "run";
    }

    var RESEARCH_TABS = [["run", "Run"], ["observatory", "Observatory"],
                         ["blind-spots", "Blind-spot atlas"], ["magero", "Magero"],
                         ["eval", "Eval"]];

    function researchTabs(active) {
      /* Same WAI-ARIA tab grammar as the Settings section control
       * (Part 355 §355.4): role=tablist/tab, aria-selected, arrow keys and
       * digit shortcuts. A view switcher is a tab control, not a row of
       * primary buttons. */
      var control = K.el(ctx, "div", { cls: "pf-providers__tabs",
        role: "tablist", "aria-label": "Research views" },
        RESEARCH_TABS.map(function (pair) {
          var button = K.el(ctx, "button", {
            type: "button", role: "tab",
            id: "pf-research-tab-" + pair[0],
            "data-tab": pair[0],
            "aria-controls": "pf-research-panel",
            "aria-selected": active === pair[0] ? "true" : "false",
            "tabindex": active === pair[0] ? "0" : "-1",
            cls: "pf-tab" + (active === pair[0] ? " pf-tab--active" : ""),
            text: pair[1]
          });
          ctx.dom.on(button, "click", function () {
            ctx.navigate("quality", "research", { tab: pair[0] });
          });
          return button;
        }));
      control.setAttribute("tabindex", "0");
      ctx.dom.on(control, "keydown", function (event) {
        var ids = RESEARCH_TABS.map(function (pair) { return pair[0]; });
        var index = ids.indexOf(active);
        if (event.key >= "1" && event.key <= String(RESEARCH_TABS.length)) {
          var numbered = RESEARCH_TABS[Number(event.key) - 1];
          if (numbered) {
            event.preventDefault();
            ctx.navigate("quality", "research", { tab: numbered[0] });
          }
        } else if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          event.preventDefault();
          ctx.navigate("quality", "research",
            { tab: ids[(index + 1) % ids.length] });
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          event.preventDefault();
          ctx.navigate("quality", "research",
            { tab: ids[(index - 1 + ids.length) % ids.length] });
        } else if (event.key === "Home") {
          event.preventDefault();
          ctx.navigate("quality", "research", { tab: ids[0] });
        } else if (event.key === "End") {
          event.preventDefault();
          ctx.navigate("quality", "research", { tab: ids[ids.length - 1] });
        } else if (event.key === "Escape") {
          event.preventDefault();
          if (control.focus) control.focus();
        }
      });
      return control;
    }

    function fmtMetric(value) {
      /* Targets are usually fractional (recall, loss, correlation). The
       * integer formatter would turn 0.71 into "1" and make "not met" look
       * self-contradictory, so keep up to three decimals. */
      if (value === null || value === undefined || value === "") return "—";
      var number = Number(value);
      if (!isFinite(number)) return "—";
      return Math.abs(number) >= 1000 ? K.fmtNumber(number, 0)
        : String(Math.round(number * 1000) / 1000);
    }

    function humanStatus(value) {
      return String(value || "—").replace(/_/g, " ");
    }

    function researchView() {
      var data = state.research;
      if (!data) return K.loading(ctx, "Reading research status (tier: unresolved)…");
      var active = researchTab();
      var budget = data.budget || {};
      var body;
      if (active === "observatory") {
        var adapters = (data.observatory && data.observatory.adapters) || [];
        body = adapters.length ? K.table(ctx, [
          { key: "adapter", label: "Adapter" },
          { key: "count", label: "Samples", format: function (row) {
              return K.fmtNumber(row.count);
            } },
          { key: "hq", label: "High quality", format: function (row) {
              return K.fmtNumber(row.hq);
            } }
        ], adapters, { caption: "Observatory adapters", dense: true })
          : K.empty(ctx, "No adapter has reached the Observatory threshold.");
      } else if (active === "blind-spots") {
        var regions = (data.blind_spots && data.blind_spots.regions) || [];
        body = regions.length ? K.table(ctx, [
          { key: "region_id", label: "Region" },
          { key: "failure_type", label: "Failure" },
          { key: "count", label: "Count", format: function (row) {
              return K.fmtNumber(row.count);
            } },
          { key: "last_seen", label: "Last seen", format: function (row) {
              return K.fmtTime(row.last_seen);
            } }
        ], regions, { caption: "Blind-spot regions", dense: true })
          : K.empty(ctx, "No blind-spot region has been recorded.");
      } else if (active === "magero") {
        var magero = data.magero || {};
        body = K.card(ctx, "Magero cycle", K.kv(ctx, [
          ["Phase", magero.phase || "—"],
          ["Sessions since rotate", magero.sessions_since_rotate === null ||
            magero.sessions_since_rotate === undefined ? "—" :
            K.fmtNumber(magero.sessions_since_rotate)],
          ["Degraded", magero.degraded ? "yes" : "no"],
          ["Applies to", "next run only"]
        ]), { meta: "The current run is never gated by Magero." });
      } else if (active === "eval") {
        var evaluation = data.eval || {};
        var evalReport = evaluation.report || null;
        var slices = evalReport && evalReport.per_slice
          ? Object.keys(evalReport.per_slice).map(function (key) {
              var row = evalReport.per_slice[key] || {};
              return { slice: key, n: row.n, hits: row.hits,
                recall: row.recall, recall_with_ci: row.recall_with_ci,
                point_only: row.point_only };
            })
          : [];
        body = K.el(ctx, "div", { cls: "pf-stack" }, [
          K.card(ctx, "Eval configuration", K.kv(ctx, [
            ["Enabled", evaluation.enabled ? "yes" : "no"],
            ["Status", humanStatus(evaluation.status)],
            ["Rows", evaluation.rows === undefined ? "—" : K.fmtNumber(evaluation.rows)],
            ["Usable rows", evalReport && evalReport.usable_rows !== undefined
              ? K.fmtNumber(evalReport.usable_rows) : "—"],
            ["CI method", evaluation.ci_method || "binomial standard error"]
          ])),
          evalReport && evalReport.incomplete
            ? K.el(ctx, "p", { cls: "pf-muted",
                text: "Incomplete: no eval row has a usable answer key, so no recall is reported." })
            : null,
          slices.length
            ? K.table(ctx, [
                { key: "slice", label: "Slice" },
                { key: "n", label: "N", format: function (row) {
                    return K.fmtNumber(row.n);
                  } },
                { key: "hits", label: "Hits", format: function (row) {
                    return K.fmtNumber(row.hits);
                  } },
                { key: "recall", label: "Recall", format: function (row) {
                    return row.recall === null || row.recall === undefined
                      ? "—" : Number(row.recall).toFixed(3);
                  } },
                { key: "recall_with_ci", label: "95% CI", format: function (row) {
                    return row.recall_with_ci || (row.point_only ? "point only" : "—");
                  } }
              ], slices, { caption: "Per-slice recall", dense: true })
            : K.empty(ctx, "No eval report has been recorded. Supply an eval set to enable measurement.")
        ]);
      } else {
        var targets = data.targets || [];
        body = data.observed
          ? K.el(ctx, "div", { cls: "pf-stack" }, [
              K.card(ctx, "Research run", K.kv(ctx, [
                ["Task", data.task_id || "—"],
                ["Phase", data.phase || "—"],
                ["Source tier", data.stage || "none"],
                ["Records", K.fmtNumber(data.records)],
                ["Spend", K.fmtMoney(budget.spent_usd)],
                ["Envelope", K.fmtMoney(budget.envelope_usd)],
                ["Calls", budget.calls === undefined ? "—" : K.fmtNumber(budget.calls)],
                ["Atlas regions", K.fmtNumber((data.blind_spots || {}).count || 0)],
                ["Eval", humanStatus((data.eval || {}).status)]
              ])),
              targets && targets.length ? K.card(ctx, "Target metrics",
                targets.every(function (row) { return !row.enabled; })
                  ? K.kv(ctx, [["Status", "disabled"],
                               ["Note", "No target metric is configured; no numeric target is reported."]])
                  : K.table(ctx, [
                      { key: "name", label: "Metric" },
                      { key: "current", label: "Current", format: function (row) {
                          return fmtMetric(row.current);
                        } },
                      { key: "value", label: "Target", format: function (row) {
                          return fmtMetric(row.value);
                        } },
                      { key: "met", label: "Met", format: function (row) {
                          if (!row.enabled) return "disabled";
                          if (row.met === null || row.met === undefined) return "—";
                          return row.met ? "met" : "not met";
                        } }
                    ], targets, { caption: "Target metrics", dense: true })) : null
            ])
          : K.empty(ctx, data.note || "No research session has been recorded.",
              "Open Work", function () { ctx.navigate("work", "swarm_convergence"); });
      }
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        researchTabs(active),
        K.el(ctx, "div", {
          id: "pf-research-panel",
          role: "tabpanel",
          "aria-labelledby": "pf-research-tab-" + active,
          cls: "pf-stack"
        }, [body])
      ]);
    }

    function render() {
      if (!alive) return;
      var sub = (route && route.sub) || "invariants";
      qualityInspector();
      var body;
      if (state.loading) body = K.loading(ctx, sub === "research"
        ? "Reading research status (tier: unresolved)…"
        : "Loading quality data…");
      else if (state.error) body = K.error(ctx, state.error, endpointFor(sub), load);
      else if (sub === "invariants") body = K.el(ctx, "div", { cls: "pf-grid pf-grid--split pf-grid--top" }, [
        K.card(ctx, "Invariants", K.el(ctx, "div", { cls: "pf-stack" }, [
          summary(), table(state.invariants, "Invariants", "invariant")
        ]), { meta: "The invariants this build asserts about itself." }),
        K.card(ctx, "Verification trend", trendView())
      ]);
      else if (sub === "checks") body = K.el(ctx, "div", { cls: "pf-grid pf-grid--split pf-grid--top" }, [
        K.card(ctx, "Preflight checks", K.el(ctx, "div", { cls: "pf-stack" }, [
          summary(), table(state.checks, "Checks", "check")
        ]), { meta: "Readiness: what will stop a run before it starts." }),
        K.card(ctx, "Verification trend", trendView())
      ]);
      else if (sub === "trend") body = K.el(ctx, "div", { cls: "pf-stack" }, [
        K.card(ctx, "Verification trend", trendView())
      ]);
      else if (sub === "research") body = researchView();
      else {
        var note = state.extra && state.extra.raw && state.extra.raw.note;
        body = K.el(ctx, "div", { cls: "pf-stack" }, [
          note ? K.el(ctx, "p", { cls: "pf-muted", text: note }) : null,
          state.extra && state.extra.rows.length
            ? table(state.extra.rows, sub, sub)
            : K.empty(ctx, "No " + sub.replace("-", " ") + " data has been recorded in this build.")
        ]);
      }
      var researchAbsent = sub === "research" &&
        !(state.research && state.research.observed);
      var stateLabel = state.error ? "Unavailable"
        : (state.loading ? "Reading"
          : (researchAbsent ? "No session" : "Measured"));
      ctx.dom.mount(host, K.section(ctx, "Quality", [body], {
        nav: subnav(),
        status: K.badge(ctx, stateLabel, state.error ? "warn"
          : (researchAbsent || state.loading ? "info" : "ok")),
        updatedAt: Date.now(),
        purpose: sub === "research"
          ? "Research status: cascade, provenance, budget, compounding, and per-slice eval. Unknown is never shown as a measurement."
          : "Invariants, conformance checks, and the verification trend. Unknown is never shown as a pass."
      }));
    }

    load();

    return {
      update: function (nextRoute) {
        var prev = route && route.sub;
        route = nextRoute;
        if (prev !== ((route && route.sub) || "invariants")) load();
        else render();
      },
      unmount: function () { alive = false; }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["quality"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
