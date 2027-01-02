/* PeerForge Adverge — Part 341 surface: Cost (INV-5025).
 *
 * Tokens, spend, and a soft budget. A budget warns at 90% and never stops a
 * run automatically. Unknown spend renders as an em dash, not zero.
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
    var state = { loading: true, error: null, summary: null, budget: null, budgetError: null, saving: false, pareto: [], paretoError: null };

    function load() {
      state.loading = true;
      state.error = null;
      render();
      var window = (route && route.sub) === "today" ? "today" : "all";
      Promise.all([K.get(ctx, "/cost/summary?window=" + window), K.get(ctx, "/cost/budget")]).then(function (results) {
        if (!alive) return;
        state.loading = false;
        if (!results[0].ok && !results[1].ok) { state.error = results[0]; }
        else {
          state.summary = results[0].ok ? (results[0].data || {}) : null;
          state.budget = results[1].ok ? (results[1].data || {}) : null;
        }
        render();
      });
    }

    function loadPareto() {
      state.paretoError = null;
      K.get(ctx, "/cost/pareto").then(function (res) {
        if (!alive) return;
        if (!res.ok) state.paretoError = res;
        else state.pareto = arr(res.data, ["points", "items", "pareto", "results"]);
        render();
      });
    }

    function money(value) {
      return typeof value === "number" ? K.fmtMoney(value) : "—";
    }

    function summaryFacts() {
      var s = state.summary || {};
      var tokens = s.total_tokens;
      if (tokens === undefined && s.tokens && typeof s.tokens === "object") {
        tokens = Number(s.tokens.total || 0) || undefined;
      } else if (tokens === undefined) {
        tokens = s.tokens;
      }
      var spend = s.spend_usd !== undefined ? s.spend_usd
        : (s.total_usd !== undefined ? s.total_usd : s.usd);
      var budget = state.budget && (state.budget.usd !== undefined ? state.budget.usd : state.budget.budget);
      var remaining = typeof spend === "number" && typeof budget === "number" ? Math.max(0, budget - spend) : null;
      var ratio = typeof spend === "number" && typeof budget === "number" && budget > 0
        ? spend / budget : null;
      return { tokens: tokens, spend: spend, budget: budget, remaining: remaining, ratio: ratio,
        runs: s.runs };
    }

    function summaryView() {
      var f = summaryFacts();
      var warn = f.ratio !== null && f.ratio >= 0.9;
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      var critical = K.band(ctx, [
        cell("tokens", typeof f.tokens === "number" ? K.fmtNumber(f.tokens) : "—",
          "input + output", typeof f.tokens === "number" ? "ok" : "muted"),
        cell("spend", typeof f.spend === "number" ? money(f.spend) : "—",
          "ledger total", warn ? "warn" : "ok"),
        cell("budget", typeof f.budget === "number" ? K.fmtMoney(f.budget) : "—",
          "soft ceiling", typeof f.budget === "number" ? "ok" : "muted"),
        cell("remaining", f.remaining === null ? "—" : K.fmtMoney(f.remaining),
          f.ratio === null ? "no ceiling" : Math.round(f.ratio * 100) + "% used",
          warn ? "warn" : "ok")
      ], { label: "Cost totals" });
      var diagnostics = K.el(ctx, "details", {
        cls: "pf-diagnostics",
        "data-testid": "cost-diagnostics"
      }, [
        K.el(ctx, "summary", { cls: "pf-diagnostics__summary", text: "Diagnostics" }),
        K.el(ctx, "div", { cls: "pf-diagnostics__body" }, [
          K.band(ctx, [
            cell("runs", typeof f.runs === "number" ? K.fmtNumber(f.runs) : "—",
              "in window", typeof f.runs === "number" ? "ok" : "muted")
          ], { label: "Cost diagnostics" })
        ])
      ]);
      return K.el(ctx, "div", { cls: "pf-stack" }, [critical, diagnostics]);
    }

    function costInspector() {
      if (!ctx.inspect) return;
      var f = summaryFacts();
      var top = modeRows().slice().sort(function (a, b) {
        return Number(b.cost_usd || b.spend_usd || 0) - Number(a.cost_usd || a.spend_usd || 0);
      })[0];
      ctx.inspect([
        { title: "Cost scope", rows: [
          ["window", (route && route.sub) === "today" ? "today" : "all"],
          ["runs", typeof f.runs === "number" ? f.runs : "—"],
          ["tokens", typeof f.tokens === "number" ? K.fmtNumber(f.tokens) : "—"],
          ["top mode", top ? (top.mode || top.id || "—") : "—"]
        ] },
        { title: "Budget boundary", prose:
          "A budget warns at 90% and never stops a run. Spend is recorded past the ceiling; the ledger is not trimmed." },
        { title: "Next", prose:
          "Open Runs for the run-level cost, or Work for the run that produced a point. Cost keys off the same task id." }
      ], "cost · " + ((route && route.sub) || "today"));
    }

    function modeRows() {
      var s = state.summary || {};
      if (Array.isArray(s.modes)) return s.modes;
      if (s.by_mode && typeof s.by_mode === "object") {
        return Object.keys(s.by_mode).map(function (mode) {
          return { mode: mode, cost_usd: s.by_mode[mode], runs: null,
                   total_tokens: null };
        });
      }
      return arr(s, ["items", "results"]);
    }

    function modesView() {
      var modes = modeRows();
      if (!modes.length) return K.empty(ctx, "No per-mode cost data has been recorded.");
      var max = 0;
      modes.forEach(function (row) {
        if (typeof row.cost_usd === "number" && row.cost_usd > max) max = row.cost_usd;
      });
      var chart = K.el(ctx, "div", { cls: "pf-chart", role: "img",
        "aria-label": "Cost by mode; the table below is the same data" },
        modes.map(function (row) {
          var cost = Number(row.cost_usd || row.spend_usd || 0);
          var pct = max > 0 ? Math.max(2, Math.round(cost / max * 100)) : 0;
          var fill = K.el(ctx, "span", { cls: "pf-chart__fill" });
          fill.style.width = pct + "%";
          return K.el(ctx, "div", { cls: "pf-chart__row" }, [
            K.el(ctx, "span", { cls: "pf-chart__label", text: row.mode || row.id || "—" }),
            K.el(ctx, "span", { cls: "pf-chart__track" }, [fill]),
            K.el(ctx, "span", { cls: "pf-chart__value", text: money(cost) })
          ]);
        }));
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        chart,
        K.table(ctx, [
          { key: "mode", label: "Mode", format: function (r) { return r.mode || r.id || "—"; } },
          { key: "runs", label: "Runs", format: function (r) {
              return typeof r.runs === "number" ? K.fmtNumber(r.runs) : "—";
            } },
          { key: "tokens", label: "Tokens", format: function (r) {
              var value = r.total_tokens !== undefined ? r.total_tokens : r.tokens;
              return typeof value === "number" ? K.fmtNumber(value) : "—";
            } },
          { key: "spend", label: "Spend", node: function (r) {
              var value = r.cost_usd !== undefined ? r.cost_usd : r.spend_usd;
              return K.el(ctx, "span", { cls: "pf-num", text: money(value) });
            } }
        ], modes, { caption: "Cost by mode", dense: true })
      ]);
    }

    function budgetForm() {
      var current = state.budget && (state.budget.usd !== undefined ? state.budget.usd : state.budget.budget);
      var input = K.el(ctx, "input", {
        cls: "pf-input pf-input--narrow", type: "number", min: "0", step: "0.01",
        value: typeof current === "number" ? String(current) : "",
        placeholder: "e.g. 25.00"
      });
      var body = K.el(ctx, "div", { cls: "pf-stack" }, [
        K.field(ctx, "Budget (USD)", input,
          "Soft ceiling: warn at 90%, never auto-stop. Leave blank to clear.", null, {
            health: state.budgetError ? "fail" : typeof current === "number" ? "ok" : "unknown",
            state: state.budgetError ? "invalid" : typeof current === "number" ? "set" : "unset",
            reason: state.budgetError || (typeof current === "number"
              ? "A soft ceiling is set; spend is recorded even past it."
              : "No ceiling is set; spend is still recorded.")
          }),
        K.el(ctx, "div", { cls: "pf-row" }, [
          (function () {
            var save = K.button(ctx, state.saving ? "Saving…" : "Save budget", function () {
              var value = input.value.trim();
              var usd = value === "" ? null : Number(value);
              if (usd !== null && (isNaN(usd) || usd < 0)) { state.budgetError = "Budget must be a non-negative number."; render(); return; }
              state.saving = true;
              state.budgetError = null;
              render();
              ctx.api.post("/cost/budget", { usd: usd }).then(function (res) {
                if (!alive) return;
                state.saving = false;
                if (!res.ok) state.budgetError = "Budget save failed (" + (res.status || res.error) + ").";
                else state.budget = res.data || { usd: usd };
                render();
              });
            }, { primary: true, disabled: state.saving });
            ctx.dom.hint(save, "Sets a soft ceiling; a warning at 90%, never an automatic stop");
            return save;
          })(),
          (function () {
            var clear = K.button(ctx, "Clear budget", function () {
              if (state.saving) return;
              state.saving = true;
              ctx.api.post("/cost/budget", { usd: null }).then(function (res) {
                state.saving = false;
                if (!res.ok) state.budgetError = "Budget clear failed (" + (res.status || res.error) + ").";
                else { state.budget = { usd: null }; state.budgetError = null; }
                render();
              });
            }, { ghost: true, disabled: state.saving });
            ctx.dom.hint(clear, "Removes the ceiling; spend is still recorded");
            return clear;
          })()
        ])
      ]);
      if (state.budgetError) body.appendChild(K.el(ctx, "p", { cls: "pf-field__error", text: state.budgetError }));
      return K.card(ctx, "Budget", body);
    }

    function paretoView() {
      if (state.paretoError) return K.error(ctx, state.paretoError, "/api/v3/cost/pareto", loadPareto);
      if (!state.pareto.length) return K.empty(ctx, "No Pareto points returned.");
      var maxCost = 0;
      state.pareto.forEach(function (row) {
        var cost = Number(row.cost_usd !== undefined ? row.cost_usd : row.cost);
        if (isFinite(cost) && cost > maxCost) maxCost = cost;
      });
      var chart = K.el(ctx, "div", { cls: "pf-chart", role: "img",
        "aria-label": "Cost versus quality for each run; the table below is the same data" },
        state.pareto.map(function (row) {
          var cost = Number(row.cost_usd !== undefined ? row.cost_usd : row.cost);
          var quality = Number(row.quality);
          var pct = isFinite(cost) && maxCost > 0
            ? Math.max(2, Math.round(cost / maxCost * 100)) : 0;
          var fill = K.el(ctx, "span", { cls: "pf-chart__fill",
            "data-state": isFinite(quality) && quality >= 0.999 ? "ok"
              : (isFinite(quality) ? "warn" : "unknown") });
          fill.style.width = pct + "%";
          return K.el(ctx, "div", { cls: "pf-chart__row" }, [
            K.el(ctx, "span", { cls: "pf-chart__label pf-truncate", text: row.label || row.id || "—" }),
            K.el(ctx, "span", { cls: "pf-chart__track" }, [fill]),
            K.el(ctx, "span", { cls: "pf-chart__value", text:
              money(cost) + (row.quality === null || row.quality === undefined
                ? " · —" : " · " + row.quality) })
          ]);
        }));
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        chart,
        K.table(ctx, [
          { key: "label", label: "Point", node: function (r) {
              if (r.id) {
                return K.el(ctx, "a", {
                  href: "#/work/" + encodeURIComponent(r.mode || "swarm_convergence") +
                    "?run=" + encodeURIComponent(r.id),
                  cls: "pf-truncate",
                  text: r.label || r.id
                });
              }
              return K.el(ctx, "span", { text: r.label || r.mode || "—" });
            } },
          { key: "cost", label: "Cost", node: function (r) {
              return K.el(ctx, "span", { cls: "pf-num", text: money(r.cost_usd !== undefined ? r.cost_usd : r.cost) });
            } },
          { key: "quality", label: "Quality", format: function (r) { return r.quality === undefined || r.quality === null ? "—" : r.quality; } }
        ], state.pareto, { caption: "Pareto frontier", dense: true })
      ]);
    }

    function subnav() {
      var active = (route && route.sub) || "today";
      return K.subnav(ctx, "cost", [
        { id: "today", label: "Today" },
        { id: "modes", label: "Modes" },
        { id: "budget", label: "Budget" },
        { id: "pareto", label: "Pareto" }
      ], active, { label: "Cost sub-views", primary: 3 });
    }

    function render() {
      if (!alive) return;
      costInspector();
      var sub = (route && route.sub) || "today";
      var body;
      if (state.loading) body = K.loading(ctx, "Loading cost data…");
      else if (state.error) body = K.error(ctx, state.error, "/api/v3/cost/summary", load);
      else if (sub === "pareto") body = K.el(ctx, "div", { cls: "pf-stack" }, [summaryView(), paretoView()]);
      else if (sub === "modes") body = K.el(ctx, "div", { cls: "pf-stack" }, [summaryView(), K.card(ctx, "By mode", modesView())]);
      else if (sub === "budget") body = K.el(ctx, "div", { cls: "pf-stack" }, [summaryView(), budgetForm()]);
      else body = K.el(ctx, "div", { cls: "pf-stack" }, [
        summaryView(),
        K.el(ctx, "div", { cls: "pf-grid pf-grid--split pf-grid--top" }, [
          K.card(ctx, "By mode", modesView()),
          budgetForm()
        ])
      ]);
      ctx.dom.mount(host, K.section(ctx, "Cost", [body], {
        nav: subnav(),
        status: K.badge(ctx, state.summary ? "Measured" : "Unavailable",
                        state.summary ? "ok" : "warn"),
        updatedAt: Date.now(),
        purpose: "Tokens, spend, and the soft budget. Spend is the ledger total; a budget warns, it never auto-stops."
      }));
    }

    load();
    if ((route && route.sub) === "pareto") loadPareto();

    return {
      update: function (nextRoute) {
        var prev = route && route.sub;
        route = nextRoute;
        if (route && route.sub === "pareto" && prev !== "pareto") {
          loadPareto();
          render();
        } else if (prev !== ((route && route.sub) || "today")) {
          load();
        } else {
          render();
        }
      },
      unmount: function () { alive = false; }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["cost"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
