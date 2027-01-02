/* PeerForge Adverge — Part 341 surface: Settings (INV-5026).
 *
 * Appearance, behaviour, advanced, data, and about. Preference changes apply
 * immediately and persist under pf.preferences v1. Advanced configuration is a
 * different object: it lives in adverge/config.json, it is read through
 * /config/effective and written through PATCH /config (Part 347 §347.3.5), and
 * nothing here changes whether verification runs (INV-5044). Secrets and run
 * content are never stored or displayed.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;
  var KEY = "pf.preferences";
  var SECTIONS = [["appearance", "Appearance"], ["behaviour", "Behaviour"], ["providers", "Providers"], ["data", "Data"], ["data-clean", "Data clean"], ["advanced", "Advanced"], ["about", "About"]];
  var VERSION = 1;

  var DEFAULTS = {
    v: VERSION,
    theme: "dark",
    density: "comfortable",
    motion: "system",
    contrast: "normal",
    defaultMode: "swarm_convergence",
    pollMs: 2000
  };

  /* Part 347 §347.3.5 — the Advanced ladder rung. Each group is one region:
   * what it is, what changes if you edit it, and the values with their
   * provenance. Editing is a JSON disclosure, because advanced configuration
   * is a nested object and a forty-field form would be worse than the file.
   */
  var ADVANCED_GROUPS = [
    { key: "reference_corpus", title: "Reference corpus",
      effect: "Limits and retention for the references runs read. Raising a limit does not revalidate items already added." },
    { key: "discovery_sources", title: "Discovery sources",
      effect: "Where automatic research digests come from. An empty list disables fetching and leaves the plumbing inert." },
    { key: "link_fetch", title: "Link fetching",
      effect: "Timeout, redirects, and the private-address guard for links a run fetches. A change applies to the next fetch." },
    { key: "free_pool", title: "Free-model pool",
      effect: "Which free endpoints may be used when a paid route is unavailable or over budget." },
    { key: "gui", title: "Interface",
      effect: "Dense metrics strip, overlay defaults, and polling. Disabling a strip restores the previous layout exactly." },
    { key: "mcp", title: "MCP servers",
      effect: "Local tool servers the agents may query. A change takes effect on the next run, not the current one." },
    { key: "security", title: "Security policy", readOnly: true,
      effect: "Read-only view of the enforced policy: upload allowlist, link-fetch guards, secret handling." }
  ];

  var ADVANCED_TABS = [
    { id: "engine", label: "Engine", groups: ["reference_corpus", "free_pool"] },
    { id: "sources", label: "Sources", groups: ["discovery_sources", "link_fetch"] },
    { id: "platform", label: "Platform", groups: ["gui", "mcp", "security"] }
  ];

  function read() {
    var prefs = {};
    try {
      var raw = global.localStorage ? global.localStorage.getItem(KEY) : null;
      var payload = raw ? JSON.parse(raw) : {};
      /* Canonical is {v,state}; a flat object is the pre-9.10 writer. Read
       * both so an upgrade never silently resets a preference. */
      prefs = payload && payload.state && typeof payload.state === "object"
        ? payload.state : payload;
    } catch (ignored) {
      prefs = {};
    }
    var out = {};
    Object.keys(DEFAULTS).forEach(function (k) { out[k] = prefs[k] !== undefined ? prefs[k] : DEFAULTS[k]; });
    if (out.theme !== "dark" && out.theme !== "light" && out.theme !== "auto") out.theme = "dark";
    if (out.density !== "compact") out.density = "comfortable";
    if (out.motion !== "reduced" && out.motion !== "full") out.motion = "system";
    if (out.contrast !== "more") out.contrast = "normal";
    if (!ctxIsMode(out.defaultMode)) out.defaultMode = "swarm_convergence";
    if (typeof out.pollMs !== "number") out.pollMs = 2000;
    return out;
  }

  function ctxIsMode(id) {
    /* The ten registered ids, in canonical order. A preference is validated
     * before the registry may be loaded, so the list is literal rather than
     * derived; it mirrors gui/frontend/shell/pf-registry.js MODES. */
    var modes = ["swarm_solo", "swarm_relay", "swarm_sequential", "swarm_convergence", "swarm_sidekick", "swarm_verifier", "swarm_reviewer", "swarm_phased", "swarm_tasktree"];
    return modes.indexOf(id) >= 0;
  }

  /* Bytes as one short word. Storage totals and the sanitation report read the
   * same unit, so a reclaimable figure never needs a second scale. */
  function fmtBytes(value) {
    var n = Number(value);
    if (value === null || value === undefined || value === "" ||
        !isFinite(n) || n < 0) return "—";
    var units = ["B", "KB", "MB", "GB", "TB"];
    var index = 0;
    while (n >= 1024 && index < units.length - 1) { n /= 1024; index += 1; }
    return (index === 0 ? Math.round(n) : n.toFixed(1)) + " " + units[index];
  }

  function mount(host, ctx) {
    var alive = true;
    var route = ctx.route;
    var prefs = read();
    var state = {
      advanced: {},
      advancedLoaded: false,
      advancedLoading: false,
      advancedTab: "engine",
      advancedGroup: null,
      advancedMessage: null, saveError: null, saved: false, info: null, infoError: null,
      storage: null, storageError: null, storageLoading: false,
      workspace: null, workspaceError: null, workspaceLoading: false,
      workspacePath: "", workspaceMessage: null, workspaceSaving: false,
      sanitize: null, sanitizeError: null, sanitizeLoading: false,
      providersHost: null, providersComponent: null,
      agentPlan: null, agentPlanError: null, agentPlanLoading: false,
      agentDraft: null, agentDraftMode: null, agentMessage: null,
      agentSaving: false };

    /* Part 349 §349.5 / Part 352 — Providers is a tier-1 section with three
     * views. The section owns the route; the component owns the table, the
     * editor, and the setup panel. The host node is created once so a tab
     * change re-renders inside it instead of orphaning the previous mount. */
    function providersSection() {
      if (!state.providersHost) {
        state.providersHost = K.el(ctx, "div", { cls: "pf-stack" });
        state.providersComponent = PF.components.providers.create({
          ctx: ctx,
          host: state.providersHost,
          route: route
        });
      } else if (state.providersComponent) {
        state.providersComponent.update(route);
      }
      return state.providersHost;
    }

    /* Program discovery: the AutoSim broker seam.
     *
     * The broker is installed once on the host (the research package owns it)
     * and both consoles run as `peerforge`, so this page asks *it* rather than
     * starting anything. The form stays hidden until the broker is reachable
     * and ready: a host without the runtime gets the reason and the operator
     * path, never a dead button. A read never starts a search; only the button
     * does, and it is a paid model run. No token reaches this page.
     */
    function programDiscovery() {
      var box = K.el(ctx, "div", { cls: "pf-stack" });
      var poll = null;
      function line(text, cls) {
        return K.el(ctx, "p", { cls: cls || "pf-muted", text: text });
      }
      function load() {
        K.get(ctx, "/autosim/status").then(function (res) {
          if (!res.ok) {
            box.textContent = "";
            box.appendChild(line("Cannot read the AutoSim broker (" + res.status +
              "). Nothing here is a default invented to fill the gap.", "pf-field__error"));
            return;
          }
          render(res.data || {});
        });
      }
      function render(view) {
        box.textContent = "";
        box.appendChild(K.el(ctx, "h3", { cls: "pf-pane__title", text: "Program discovery" }));
        box.appendChild(line("AutoSim searches for a program that reproduces a dataset and " +
          "keeps the admitted versions in a local knowledge base. This console does not " +
          "install it: a loopback broker owns the runtime, the token and the viewer. A " +
          "run uses the agent below — the workflow model unless you pin another — and " +
          "starts only when you press the button."));
        if (!view.available || !view.ready) {
          box.appendChild(line((view.reason || "The AutoSim broker is not available.") +
            (view.operator_path ? " Operator path: " + view.operator_path + "." : ""),
            "pf-field__error"));
          listRuns(box, view, load);
          return;
        }
        box.appendChild(line("Broker ready · AutoSim " + (view.autosim || "unknown") +
          " · " + ((view.resolved && view.resolved.agent) || view.agent || "agent") +
          " · token read from " + (view.token_source || "environment")));
        box.appendChild(agentPicker(view));
        var apps = Array.isArray(view.apps) ? view.apps : [];
        if (!apps.length) {
          var roots = Array.isArray(view.apps_root) ? view.apps_root.join(", ") : "";
          box.appendChild(line("No AutoSim application directory is configured. Place one under " +
            (roots || "the apps root") + " or set PEERFORGE_AUTOSIM_APPS, then reload.",
            "pf-field__error"));
        } else {
          var select = K.el(ctx, "select", { cls: "pf-select" },
            apps.map(function (row) { return K.el(ctx, "option", { value: row.name, text: row.name }); }));
          var dataset = K.el(ctx, "input", { cls: "pf-input", type: "text",
            placeholder: "dataset id (for example damped_wave)", autocomplete: "off" });
          var iterations = K.el(ctx, "input", { cls: "pf-input", type: "number",
            min: "1", max: "20", step: "1", value: "2" });
          var message = line("");
          var start = K.button(ctx, "Start discovery", function () {
            var name = String(dataset.value || "").trim();
            if (!name) { message.textContent = "Dataset id is required."; return; }
            start.disabled = true;
            message.textContent = "";
            ctx.api.post("/autosim/discover", {
              app: select.value, dataset: name,
              iterations: Number(iterations.value || 2)
            }).then(function (res) {
              start.disabled = false;
              if (!res.ok) {
                var d = (res.data && (res.data.detail || res.data)) || {};
                message.textContent = "Cannot start: " + (d.reason || d.error || res.status);
                return;
              }
              dataset.value = "";
              load();
            });
          }, { primary: true });
          box.appendChild(K.el(ctx, "label", { cls: "pf-field" }, [
            K.el(ctx, "span", { text: "Application" }), select ]));
          box.appendChild(K.el(ctx, "label", { cls: "pf-field" }, [
            K.el(ctx, "span", { text: "Dataset id" }), dataset ]));
          box.appendChild(K.el(ctx, "label", { cls: "pf-field" }, [
            K.el(ctx, "span", { text: "Iterations" }), iterations ]));
          box.appendChild(K.el(ctx, "div", { cls: "pf-row" }, [start]));
          box.appendChild(message);
        }
        listRuns(box, view, load);
      }
      function agentPicker(view) {
        var resolved = view.resolved || {};
        var pin = view.pin || { mode: "inherit" };
        var options = (view.options || []).map(function (row) {
          var flags = [row.tier === "free" ? "free" : "unknown cost"];
          if (row.context_window) { flags.push("ctx " + row.context_window); }
          flags.push(row.verified ? "verified" : "unverified");
          return K.el(ctx, "option", {
            value: "model:" + row.provider + "/" + row.model,
            text: row.provider + " · " + row.model + "  (" + flags.join(" · ") + ")"
          });
        });
        var inherit = K.el(ctx, "option", { value: "inherit",
          text: "Inherit the workflow (" + (resolved.ok ? resolved.agent : "unresolved") + ")" });
        var disabled = K.el(ctx, "option", { value: "disabled", text: "Disabled — no AutoSim runs" });
        var select = K.el(ctx, "select", { cls: "pf-select" }, [inherit].concat(options, [disabled]));
        if (pin.mode === "disabled") { select.value = "disabled"; }
        else if (pin.mode === "model") {
          select.value = "model:" + pin.provider + "/" + pin.model;
          if (!select.value) { select.value = "inherit"; }
        }
        var allow = K.el(ctx, "input", { type: "checkbox" });
        allow.checked = !!pin.allow_unverified;
        var note = line(resolved.ok
          ? "Runs will use " + resolved.agent + " (" + resolved.source + ")."
          : "Runs are blocked: " + (resolved.reason || "no agent resolves") + ".");
        var save = K.button(ctx, "Save model", function () {
          var raw = select.value;
          var body = { mode: "inherit", allow_unverified: !!allow.checked };
          if (raw === "disabled") { body.mode = "disabled"; }
          else if (raw.indexOf("model:") === 0) {
            var parts = raw.slice(6).split("/");
            body.mode = "model"; body.provider = parts[0] || "";
            body.model = parts.slice(1).join("/") || "";
          }
          ctx.api.post("/autosim/agent", body).then(function (res) {
            if (!res.ok) {
              var d = (res.data && (res.data.detail || res.data)) || {};
              note.textContent = "Cannot save: " + (d.reason || d.error || res.status);
              return;
            }
            load();
          });
        });
        var wrap = K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "label", { cls: "pf-field" }, [
            K.el(ctx, "span", { text: "Model" }), select ]),
          K.el(ctx, "label", { cls: "pf-row" }, [allow,
            K.el(ctx, "span", { text: "Allow unverified models" })]),
          K.el(ctx, "div", { cls: "pf-row" }, [save]),
          note
        ]);
        return wrap;
      }

      function listRuns(box, view, reload) {
        var rows = Array.isArray(view.runs) ? view.runs : [];
        if (!rows.length) {
          box.appendChild(line("No discovery run has been started from this console."));
          return;
        }
        rows.forEach(function (run) {
          var row = K.el(ctx, "div", { cls: "pf-row" });
          row.appendChild(K.badge(ctx, run.status || "unknown", K.statusKind(run.status)));
          row.appendChild(K.el(ctx, "span", { cls: "pf-dim",
            text: (run.dataset || "dataset") + " · " + run.id + " · " +
              String(run.iterations || 0) + " iteration" +
              (String(run.iterations) === "1" ? "" : "s") }));
          row.appendChild(K.button(ctx, "Open viewer", function () {
            ctx.api.post("/autosim/viewer", { run_id: run.id }).then(function (res) {
              var url = res.ok && res.data && res.data.url;
              if (url) { global.open(url, "_blank", "noopener"); }
              else { box.appendChild(line("The broker did not return a viewer URL.", "pf-field__error")); }
            });
          }, { small: true, ariaLabel: "Open viewer for run " + run.id }));
          if (run.status === "completed") {
            row.appendChild(K.button(ctx, "Write to Library", function () {
              ctx.api.post("/autosim/handoff", { run_id: run.id }).then(function (res) {
                if (!res.ok) {
                  box.appendChild(line("Cannot write the task: " +
                    ((res.data && (res.data.detail || res.data)) || res.status), "pf-field__error"));
                  return;
                }
                box.appendChild(K.el(ctx, "p", { cls: "pf-muted",
                  text: "Task " + res.data.task_id + " written; open it in Runs." }));
                reload();
              });
            }, { small: true, ariaLabel: "Write run " + run.id + " to the Library" }));
          }
          box.appendChild(row);
        });
        var running = rows.some(function (run) { return run.status === "running"; });
        if (running && !poll) {
          poll = global.setTimeout(function () { poll = null; reload(); }, 5000);
        }
      }
      load();
      return box;
    }

    /* P3: one screen for pointing another agent at this console. The facts come
     * from /api/v3/connections; the command is the one agents.yaml declares, not
     * a guessed flag. No key value is rendered. */
    function connectionsSection() {
      var host = K.el(ctx, "div", { cls: "pf-stack" });
      function fail(message) {
        host.textContent = "";
        host.appendChild(K.el(ctx, "p", { cls: "pf-field__error", text: message }));
      }
      function copy(text, button) {
        function done() {
          var old = button.textContent;
          button.textContent = "Copied";
          setTimeout(function () { button.textContent = old; }, 1400);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, fallback);
          return;
        }
        fallback();
        function fallback() {
          var area = global.document.createElement("textarea");
          area.value = text;
          area.style.position = "fixed";
          area.style.opacity = "0";
          global.document.body.appendChild(area);
          area.select();
          try { global.document.execCommand("copy"); done(); } catch (ignored) {
            fail("Copy failed; select the command and copy it manually.");
          }
          global.document.body.removeChild(area);
        }
      }
      var skeleton = K.table(ctx, [
        { label: "Tier", node: function () { return K.el(ctx, "span", { cls: "pf-skeleton-line" }); } },
        { label: "Strongest model", node: function () { return K.el(ctx, "span", { cls: "pf-skeleton-line" }); } },
        { label: "$/h", node: function () { return K.el(ctx, "span", { cls: "pf-skeleton-line" }); } },
        { label: "Tok/s", node: function () { return K.el(ctx, "span", { cls: "pf-skeleton-line" }); } },
        { label: "$/M", node: function () { return K.el(ctx, "span", { cls: "pf-skeleton-line" }); } },
        { label: "Provenance", node: function () { return K.el(ctx, "span", { cls: "pf-skeleton-line" }); } }
      ], [{}, {}, {}, {}, {}, {}], { caption: "Loading the hardware envelope" });
      skeleton.setAttribute("aria-busy", "true");
      host.appendChild(skeleton);
      ctx.api.get("/connections")
        .then(function (result) {
          if (!result.ok) { throw new Error("HTTP " + result.status); }
          return result.data || {};
        })
        .then(function (data) {
          host.textContent = "";
          var origin = (global.location && global.location.origin) || "";
          var base = origin + ((data.shim && data.shim.base_path) || "/api/v3");
          host.appendChild(K.el(ctx, "p", { cls: "pf-muted",
            text: "Shim: " + base + " · a direct model call, not an AC run. The key is resolved server-side and never shown here." }));
          var models = data.models || [];
          var options = models.length ? models.map(function (row) {
            return K.el(ctx, "option", { value: row.id, text: row.id + (row.provider_id ? " · " + row.provider_id : "") });
          }) : [K.el(ctx, "option", { value: "", text: "No model is configured" })];
          var select = K.el(ctx, "select", { cls: "pf-select" }, options);
          select.disabled = !models.length;
          var pre = K.el(ctx, "pre", { text: "" });
          function paint() {
            var chosen = select.value || "<model>";
            pre.textContent = "curl -s " + base + "/chat/completions \\\n" +
              "  -H 'Content-Type: application/json' \\\n" +
              "  -d '" + JSON.stringify({ model: chosen,
                messages: [{ role: "user", content: "Hello" }] }) + "'";
          }
          select.addEventListener("change", paint);
          paint();
          host.appendChild(K.el(ctx, "p", { cls: "pf-muted", text: models.length
            ? "The dropdown is the model the curl and the harness recipes point at."
            : "No provider record names a model. Add one in Providers; this page does not invent a model." }));
          host.appendChild(K.el(ctx, "label", { cls: "pf-field" }, [
            K.el(ctx, "span", { text: "Model" }), select
          ]));
          var copyCurl = K.el(ctx, "button", { cls: "pf-btn pf-btn--ghost", type: "button", text: "Copy curl" });
          copyCurl.addEventListener("click", function () { copy(pre.textContent, copyCurl); });
          host.appendChild(pre);
          host.appendChild(copyCurl);
          host.appendChild(K.el(ctx, "h3", { cls: "pf-pane__title", text: "Harnesses" }));
          (data.harnesses || []).forEach(function (row) {
            var recipe = "export OPENAI_BASE_URL=" + base + "\n" +
              "export OPENAI_API_KEY=local\n" +
              (row.command ? "# declared command from agents.yaml:\n" + row.command
                           : "# no command is declared for this harness in agents.yaml");
            var recipeNode = K.el(ctx, "pre", { text: recipe });
            var copyButton = K.el(ctx, "button", { cls: "pf-btn pf-btn--ghost", type: "button", text: "Copy recipe",
              "aria-label": "Copy recipe for " + (row.harness || row.id) });
            copyButton.addEventListener("click", function () { copy(recipe, copyButton); });
            var facts = (row.harness || row.id) + " · " +
              (row.schedulable ? "routable" : "blocked") +
              " · model: " + (row.model || "none") +
              " · provider: " + (row.provider_id || "unbound") +
              (row.last_error ? " · " + row.last_error : "");
            host.appendChild(K.el(ctx, "details", { cls: "pf-details" }, [
              K.el(ctx, "summary", { text: facts }), recipeNode, copyButton
            ]));
          });
          var hardware = data.hardware || {};
          var hw = K.el(ctx, "details", { cls: "pf-details" }, [
            K.el(ctx, "summary", { text: "Hardware envelope (reference)" }),
            K.el(ctx, "p", { cls: "pf-muted", text:
              "Measured reference for renting a GPU or sizing a local model. It does not change this run." })
          ]);
          host.appendChild(hw);
          if (!hardware.available) {
            hw.appendChild(K.el(ctx, "p", { cls: "pf-field__error",
              text: hardware.refusal || "No hardware recipe table is available." }));
          }
          if (Array.isArray(hardware.rows) && hardware.rows.length) {
            hw.appendChild(K.table(ctx, [
              { label: "Tier", key: "name", sub: function (row) {
                return row.vram_gb ? row.vram_gb + " GB" : ""; } },
              { label: "Strongest model", key: "strongest_model", sub: function (row) {
                return row.status === "ok" ? row.quantization : (row.reason || "unavailable"); } },
              { label: "$/h", align: "right", format: function (row) {
                return row.status === "ok" ? "$" + Number(row.usd_per_hour).toFixed(3) +
                  " · " + row.usd_per_hour_basis : "—"; } },
              { label: "Tok/s", align: "right", format: function (row) {
                return row.status === "ok" ? Number(row.tokens_per_second).toFixed(1) : "—"; } },
              { label: "$/M", align: "right", format: function (row) {
                return row.status === "ok" ? "$" + Number(row.usd_per_million_tokens).toFixed(4) : "—"; } },
              { label: "Provenance", node: function (row) {
                if (row.status !== "ok") return K.el(ctx, "span", { cls: "pf-muted", text: "unavailable" });
                return K.el(ctx, "details", { cls: "pf-details" }, [
                  K.el(ctx, "summary", { text: row.observed_at || "source" }),
                  K.el(ctx, "p", { cls: "pf-muted", text: row.source || "" })
                ]);
              } }
            ], hardware.rows, { caption: "Hardware envelope in USD per million output tokens" }));
          }
          var paths = data.config || {};
          var items = Object.keys(paths).sort().map(function (key) {
            return K.el(ctx, "li", { text: key + ": " + paths[key] });
          });
          host.appendChild(K.el(ctx, "details", { cls: "pf-details" }, [
            K.el(ctx, "summary", { text: "Config files" }),
            K.el(ctx, "ul", {}, items)
          ]));
          host.appendChild(programDiscovery());
        })
        .catch(function (error) {
          fail("Cannot read the connection facts: " + error +
            ". Nothing on this page is a default invented to fill the gap.");
        });
      return host;
    }

    function save(next) {
      prefs = next;
      try {
        if (!global.localStorage) throw new Error("no-storage");
        global.localStorage.setItem(KEY, JSON.stringify({
          v: VERSION, at: Date.now(), state: prefs
        }));
        state.saveError = null;
        state.saved = true;
      } catch (error) {
        state.saveError = error && error.message === "no-storage"
          ? "Settings are not saved: storage is unavailable."
          : "Settings are not saved: storage is full or blocked.";
      }
      applyTheme();
      render();
    }

    function applyTheme() {
      var resolved = prefs.theme;
      if (resolved === "auto") {
        var light = global.matchMedia && global.matchMedia("(prefers-color-scheme: light)").matches;
        resolved = light ? "light" : "dark";
      }
      ctx.doc.documentElement.setAttribute("data-theme", resolved);
      ctx.doc.documentElement.style.colorScheme = resolved;
      ctx.doc.documentElement.setAttribute("data-density", prefs.density === "compact" ? "compact" : "comfortable");
      if (prefs.motion === "reduced") ctx.doc.documentElement.setAttribute("data-reduced-motion", "true");
      else ctx.doc.documentElement.removeAttribute("data-reduced-motion");
      if (prefs.contrast === "more") ctx.doc.documentElement.setAttribute("data-contrast", "more");
      else ctx.doc.documentElement.removeAttribute("data-contrast");
    }

    function select(label, key, options) {
      var node = K.el(ctx, "select", { cls: "pf-select pf-select--narrow", "data-testid": "pref-" + key }, options.map(function (opt) {
        return K.el(ctx, "option", { value: opt.value, text: opt.label });
      }));
      node.value = String(prefs[key]);
      node.addEventListener("change", function () {
        var next = {};
        Object.keys(prefs).forEach(function (k) { next[k] = prefs[k]; });
        next[key] = key === "pollMs" ? Number(node.value) : node.value;
        save(next);
      });
      return K.field(ctx, label, node);
    }

    function tokenValue(name) {
      try {
        var view = ctx.doc.defaultView;
        var style = view && view.getComputedStyle
          ? view.getComputedStyle(ctx.doc.documentElement) : null;
        var value = style ? style.getPropertyValue(name) : "";
        return String(value || "").trim() || "—";
      } catch (ignored) {
        return "—";
      }
    }

    /* The footprint card reports the tokens the document actually resolved;
     * it is not a second copy of the design doc. If a value cannot be read it
     * says — rather than inventing the number (Part 362 §362.5). */
    function footprint() {
      return K.card(ctx, "Interface footprint", K.table(ctx, [
        { key: "token", label: "Token" },
        { key: "value", label: "Value", cls: "pf-wrap" }
      ], [
        { token: "type", value: tokenValue("--pf-font") },
        { token: "body / data / micro", value: tokenValue("--pf-fs-body") + " · " + tokenValue("--pf-fs-data") + " · " + tokenValue("--pf-fs-micro") },
        { token: "row / dense", value: tokenValue("--pf-row") + " · " + tokenValue("--pf-row-compact") },
        { token: "rail", value: tokenValue("--pf-rail-w") },
        { token: "inspector", value: tokenValue("--pf-inspector-w") },
        { token: "radius", value: tokenValue("--pf-radius") }
      ], { caption: "Resolved interface tokens" }), {
        meta: "Measured from the document; a missing token reads —.",
        cls: "pf-card--wide"
      });
    }

    function shortcutsCard() {
      return K.card(ctx, "Keyboard", K.table(ctx, [
        { key: "key", label: "Key" },
        { key: "action", label: "Action", cls: "pf-wrap" }
      ], [
        { key: "Alt + 1…8", action: "Open a surface, in rail order" },
        { key: "Alt + H", action: "Open or close Help" },
        { key: "Ctrl / Cmd + Enter", action: "Submit the Work composer" },
        { key: "Escape", action: "Close Help or the active hint" },
        { key: "Tab", action: "Move focus; every control has a visible ring" }
      ], { caption: "Keyboard shortcuts" }), {
        meta: "The same map on the web and native clients.",
        cls: "pf-card--wide"
      });
    }

    function appearance() {
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.card(ctx, "Appearance", K.el(ctx, "div", { cls: "pf-grid pf-grid--2" }, [
          select("Theme", "theme", [
            { value: "dark", label: "Dark (default)" },
            { value: "light", label: "Light" },
            { value: "auto", label: "Auto — follow the operating system" }
          ]),
          select("Density", "density", [
            { value: "comfortable", label: "Comfortable" },
            { value: "compact", label: "Compact" }
          ]),
          select("Motion", "motion", [
            { value: "system", label: "Follow the operating system" },
            { value: "reduced", label: "Reduced" },
            { value: "full", label: "Full" }
          ]),
          select("Contrast", "contrast", [
            { value: "normal", label: "Normal" },
            { value: "more", label: "More" }
          ])
        ]), { meta: "Applied synchronously; no flash of the wrong theme.",
                cls: "pf-card--wide" }),
        K.el(ctx, "div", { cls: "pf-grid pf-grid--2" }, [footprint(), shortcutsCard()])
      ]);
    }

    function behaviour() {
      var registry = ctx.registry || PF.registry || {};
      var modes = (registry.MODES || []).map(function (m) { return { value: m.id, label: m.label }; });
      return K.card(ctx, "Behaviour", K.el(ctx, "div", { cls: "pf-grid pf-grid--2" }, [
        select("Default mode", "defaultMode", modes),
        select("Polling interval", "pollMs", [
          { value: "1000", label: "1 second" },
          { value: "2000", label: "2 seconds" },
          { value: "5000", label: "5 seconds" }
        ])
      ]), { meta: "Defaults do not override a route's explicit mode.",
              cls: "pf-card--wide" });
    }

    function loadStorage() {
      if (state.storage || state.storageError || state.storageLoading) return;
      state.storageLoading = true;
      K.get(ctx, "/system/storage").then(function (res) {
        if (!alive) return;
        state.storageLoading = false;
        if (res.ok) { state.storage = res.data || {}; state.storageError = null; }
        else state.storageError = res;
        render();
      });
    }

    function storageTable() {
      if (state.storageError) {
        return K.error(ctx, state.storageError, "/api/v3/system/storage",
                       function () { state.storageError = null; loadStorage(); }, { flat: true });
      }
      if (!state.storage) return K.loading(ctx, "Measuring corpus totals…");
      var s = state.storage;
      var rows = [
        { area: "Tasks", bytes: s.tasks && s.tasks.bytes, files: s.tasks && s.tasks.files },
        { area: "Sources", bytes: s.sources && s.sources.bytes, files: s.sources && s.sources.files },
        { area: "Ledger", bytes: s.ledger && s.ledger.bytes, files: s.ledger && s.ledger.files },
        { area: "Total", bytes: s.total_bytes, files: (s.tasks && s.tasks.files || 0) + (s.sources && s.sources.files || 0) + (s.ledger && s.ledger.files || 0) }
      ];
      return K.table(ctx, [
        { key: "area", label: "Area" },
        { key: "bytes", label: "Bytes", node: function (row) {
            return K.el(ctx, "span", { cls: "pf-num", text:
              typeof row.bytes === "number" ? K.fmtNumber(row.bytes) : "—" });
          } },
        { key: "human", label: "Size", format: function (row) {
            return fmtBytes(row.bytes);
          } },
        { key: "files", label: "Files", node: function (row) {
            return K.el(ctx, "span", { cls: "pf-num", text:
              typeof row.files === "number" ? K.fmtNumber(row.files) : "—" });
          } }
      ], rows, { caption: "Measured storage" });
    }

    /* Part 350's report is the whole-corpus duplicate scan. It is a read: the
     * route groups saved task inputs by exact bytes and by normalised text,
     * names what the retention policy would drop, and never deletes. The scan
     * runs on demand because it walks every saved input. */
    function loadSanitation() {
      if (state.sanitizeLoading) return;
      state.sanitizeLoading = true;
      state.sanitizeError = null;
      K.get(ctx, "/system/sanitize?policy=keep_newest").then(function (res) {
        if (!alive) return;
        state.sanitizeLoading = false;
        if (res.ok) { state.sanitize = res.data || {}; state.sanitizeError = null; }
        else state.sanitizeError = res;
        render();
      });
    }

    function idsOf(rows, key) {
      return (rows || []).map(function (row) {
        if (typeof row === "string") return row;
        return key && row && row[key] ? String(row[key]) : "";
      }).filter(Boolean);
    }

    function sanitizeSummary(report) {
      var counts = report.counts || {};
      return K.kv(ctx, [
        ["policy", report.policy || "—"],
        ["items", K.fmtNumber(counts.items)],
        ["groups", K.fmtNumber(counts.groups)],
        ["relations", K.fmtNumber(counts.relations)],
        ["dropped", K.fmtNumber(counts.dropped)],
        ["reclaimable", fmtBytes(report.reclaimable)]
      ]);
    }

    function sanitizeGroups(report) {
      var groups = report.groups || [];
      if (!groups.length) {
        var counts = report.counts || {};
        return K.empty(ctx, counts.items
          ? "No duplicate groups: every saved input is distinct."
          : "The corpus is empty: no task inputs have been saved yet.");
      }
      return K.table(ctx, [
        { key: "task", label: "Task" },
        { key: "group", label: "Kind" },
        { key: "keep", label: "Keep", format: function (row) {
            return idsOf(row.keep).join(", ") || "—";
          } },
        { key: "drop", label: "Would drop", format: function (row) {
            var drop = idsOf(row.drop, "id");
            if (drop.length) return drop.join(", ");
            var notify = idsOf(row.notify);
            return notify.length ? "flag: " + notify.join(", ") : "—";
          } },
        { key: "reclaimable", label: "Reclaimable", align: "right",
          format: function (row) { return fmtBytes(row.reclaimable); } }
      ], groups, { caption: "Duplicate groups and what the policy would drop",
                    rowTestId: "sanitation-group" });
    }

    function sanitationCard() {
      var body = K.el(ctx, "div", { cls: "pf-stack" });
      body.appendChild(K.el(ctx, "p", { cls: "pf-muted", text:
        "Read-only: exact bytes, normalised text, superset/subset. Names what retention would drop." }));
      body.appendChild(K.el(ctx, "p", { cls: "pf-muted", "data-testid": "sanitation-no-delete", text:
        "Scan only: no trash, nothing deleted. Deleting a task is its retention." }));
      var scan = K.button(
        ctx, state.sanitizeLoading ? "Scanning saved inputs…" : "Run sanitation check",
        loadSanitation,
        { testId: "sanitation-check", primary: !state.sanitize,
          disabled: state.sanitizeLoading });
      ctx.dom.hint(scan, "Reads /api/v3/system/sanitize; writes nothing");
      body.appendChild(K.el(ctx, "div", { cls: "pf-row" }, [scan]));
      if (state.sanitizeError) {
        body.appendChild(K.error(
          ctx, state.sanitizeError, "/api/v3/system/sanitize",
          function () { state.sanitizeError = null; state.sanitize = null; loadSanitation(); },
          { flat: true }));
      } else if (state.sanitizeLoading) {
        body.appendChild(K.loading(ctx, "Scanning every saved task input…"));
      } else if (!state.sanitize) {
        body.appendChild(K.el(ctx, "p", { cls: "pf-dim", text:
          "No scan has run yet. The check reads saved inputs; it never writes." }));
      } else {
        body.appendChild(sanitizeSummary(state.sanitize));
        body.appendChild(sanitizeGroups(state.sanitize));
      }
      var card = K.card(ctx, "Sanitation check", body, {
        meta: "Whole-corpus duplicate scan over saved task inputs; read-only." });
      card.setAttribute("data-testid", "sanitation-card");
      return card;
    }

    function loadWorkspace() {
      if (state.workspace || state.workspaceError || state.workspaceLoading) return;
      state.workspaceLoading = true;
      K.get(ctx, "/workspace").then(function (res) {
        if (!alive) return;
        state.workspaceLoading = false;
        if (res.ok) { state.workspace = res.data || {}; state.workspaceError = null; }
        else state.workspaceError = res;
        render();
      });
    }

    function workspaceCard() {
      var ws = state.workspace || {};
      var active = ws.mode === "design";
      var statusBadge = K.badge(ctx, active ? "Local workspace" : "User data",
                                active ? "ok" : "info");
      statusBadge.setAttribute("title", active
        ? "Active local workspace: curated corpus writes go here"
        : "Using the private user data layer");
      var activePath = ws.active_path || (active ? ws.design_workspace : "") || "—";
      var pathInput = K.el(ctx, "input", {
        cls: "pf-input", type: "text",
        value: state.workspacePath || "",
        placeholder: "/absolute/path/to/workspace",
        autocomplete: "off", spellcheck: "false",
        "aria-label": "Workspace path",
        "data-testid": "workspace-path",
        title: "Absolute path to a writable folder containing .peerforge-workspace.json"
      });
      ctx.dom.on(pathInput, "input", function () {
        state.workspacePath = String(pathInput.value || "");
      });
      ctx.dom.on(pathInput, "change", function () {
        state.workspacePath = String(pathInput.value || "");
      });
      var openButton = K.button(ctx, "Open workspace…", function () {
        var value = String(pathInput.value || state.workspacePath || "").trim();
        state.workspaceMessage = null;
        state.workspaceError = null;
        if (!value) {
          state.workspaceMessage = "Enter an absolute path containing .peerforge-workspace.json.";
          render();
          return;
        }
        state.workspaceSaving = true;
        state.workspaceError = null;
        ctx.api.post("/workspace/open", { path: value }).then(function (res) {
          if (!alive) return;
          state.workspaceSaving = false;
          if (res.ok) {
            state.workspace = res.data || {};
            state.workspacePath = "";
            state.workspaceMessage = "Local workspace active. workspace.json written with mode 0600.";
          } else {
            state.workspaceError = res;
          }
          render();
        });
      }, { primary: true, testId: "workspace-open", disabled: state.workspaceSaving,
           title: "Validate the path and atomically write workspace.json (mode 0600)" });
      ctx.dom.hint(openButton, "Absolute writable folder containing .peerforge-workspace.json");
      var userButton = K.button(ctx, "Switch to user data", function () {
        state.workspaceSaving = true;
        state.workspaceError = null;
        state.workspaceMessage = null;
        ctx.api.post("/workspace/user", {}).then(function (res) {
          if (!alive) return;
          state.workspaceSaving = false;
          if (res.ok) {
            state.workspace = res.data || {};
            state.workspaceMessage = "Switched to user data. The workspace data was left untouched.";
          } else {
            state.workspaceError = res;
          }
          render();
        });
      }, { testId: "workspace-user",
           disabled: state.workspaceSaving || !active,
           title: "Clear the active workspace mode without touching the workspace data" });
      ctx.dom.hint(userButton, "Clear the active workspace mode; workspace data stays untouched");
      var statusRow = K.el(ctx, "div", {
        cls: "pf-row", "data-testid": "workspace-status"
      }, [
        statusBadge,
        K.el(ctx, "span", {
          cls: "pf-mono", "data-testid": "workspace-active-path",
          text: activePath, title: activePath
        })
      ]);
      var body = K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "p", { cls: "pf-muted", text:
          "Curated sources write to the active local workspace; runtime logs, tasks, ledgers and provider state stay in the state root." }),
        statusRow,
        K.kv(ctx, [
          ["mode", active ? "design" : "user"],
          ["exact path", activePath],
          ["config", ws.config_path || "—"]
        ]),
        K.field(ctx, "Workspace path", pathInput,
          "Absolute, exists, writable, contains .peerforge-workspace.json",
          state.workspaceError ? "The path was refused; see the error below." : null),
        K.el(ctx, "div", { cls: "pf-row" }, [openButton, userButton])
      ]);
      if (state.workspaceLoading) {
        body.appendChild(K.loading(ctx, "Reading workspace binding…"));
      }
      if (state.workspaceError) {
        body.appendChild(K.error(ctx, state.workspaceError, "/api/v3/workspace",
          function () { state.workspaceError = null; loadWorkspace(); }, { flat: true }));
      }
      if (state.workspaceMessage) {
        body.appendChild(K.el(ctx, "p", {
          cls: "pf-muted", role: "status", "data-testid": "workspace-message",
          text: state.workspaceMessage
        }));
      }
      var card = K.card(ctx, "Data workspace", body, {
        meta: "Workspace settings: workspace.json is local, mode 0600, and never packaged." });
      card.setAttribute("data-testid", "workspace-card");
      return card;
    }

    function dataSection() {
      loadStorage();
      loadWorkspace();
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        workspaceCard(),
        K.card(ctx, "Data", K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "p", { cls: "pf-muted", text: "Preferences are local. Provider keys are write-only; run content is never stored." }),
          K.el(ctx, "h3", { text: "Corpus and state" }),
          storageTable(),
          K.el(ctx, "div", { cls: "pf-row" }, [
            K.button(ctx, "Export preferences", function () {
              try {
                if (!global.Blob || !global.URL) return;
                var blob = new global.Blob([JSON.stringify(prefs, null, 2)], { type: "application/json" });
                var url = global.URL.createObjectURL(blob);
                var link = ctx.doc.createElement("a");
                link.href = url;
                link.download = "peerforge-preferences.json";
                ctx.doc.body.appendChild(link);
                link.click();
                ctx.doc.body.removeChild(link);
                global.setTimeout(function () { global.URL.revokeObjectURL(url); }, 1000);
              } catch (ignored) { /* download is best-effort */ }
            }),
            (function () {
              var clearData = K.button(ctx, "Clear local data", async function () {
              if (!(await PF.dialog.confirm({
                title: "Clear local data?",
                body: "Clear local preferences and the saved Work draft? Runs and sources are kept.",
                confirmLabel: "Clear local data",
                danger: true
              }))) return;
              try {
                if (global.localStorage) global.localStorage.removeItem(KEY);
                if (global.sessionStorage) global.sessionStorage.removeItem("pf.work.draft");
              } catch (ignored) { /* nothing */ }
              prefs = {};
              Object.keys(DEFAULTS).forEach(function (k) { prefs[k] = DEFAULTS[k]; });
              applyTheme();
              render();
            }, { danger: true })
              ctx.dom.hint(clearData, "Deletes preferences and cached data here; runs and sources are kept");
              return clearData;
            })()
          ])
        ])),
        sanitationCard()
      ]);
    }

    function advancedValueRows(group, data) {
      var values = data && typeof data === "object" && data.values ? data.values : data;
      var sources = (data && typeof data === "object" && data.sources) || {};
      var rows = [];
      Object.keys(values || {}).forEach(function (key) {
        rows.push({
          id: group.key + "." + key,
          key: key,
          value: typeof values[key] === "object" ? JSON.stringify(values[key]) : String(values[key]),
          source: sources[key] || "config"
        });
      });
      return rows;
    }

    function advancedEditor(group, data) {
      var rows = advancedValueRows(group, data);
      if (!rows.length) {
        return K.empty(ctx, "Nothing is set for this group; the built-in defaults are in effect.");
      }
      var table = K.table(ctx, [
        { key: "key", label: "Key" },
        { key: "value", label: "Value" },
        { key: "source", label: "Source", format: function (row) { return row.source; } }
      ], rows, { caption: group.title });
      if (group.readOnly) return table;

      var area = K.el(ctx, "textarea", {
        cls: "pf-textarea",
        rows: "7",
        "aria-label": "Edit " + group.title + " as JSON"
      });
      area.value = JSON.stringify(data && data.values ? data.values : data, null, 2);

      function write(next) {
        var patch = {};
        patch[group.key] = next;
        return ctx.api.request("PATCH", "/config", { patch: patch }).then(function (res) {
          if (!alive) return;
          if (!res.ok) {
            state.advancedMessage = "Save failed (" + (res.status || res.error) + "); the file is unchanged.";
            render();
            return;
          }
          state.advanced[group.key] = { status: "ready", data: { values: next } };
          state.advancedMessage = "Saved. It applies to the next run.";
          render();
        });
      }

      var values = data && data.values ? data.values : data;
      var controls = {};
      var form = K.el(ctx, "div", { cls: "pf-stack" });
      Object.keys(values || {}).forEach(function (key) {
        var value = values[key];
        if (value !== null && typeof value === "object") return;
        var control;
        if (typeof value === "boolean") {
          control = K.el(ctx, "input", { type: "checkbox" });
          control.checked = value;
        } else if (typeof value === "number") {
          control = K.el(ctx, "input", { type: "number", cls: "pf-input", value: String(value) });
        } else {
          control = K.el(ctx, "input", { type: "text", cls: "pf-input", value: value === null ? "" : String(value) });
        }
        controls[key] = control;
        form.appendChild(K.field(ctx, key, control, null, null, {
          health: "ok", state: "config"
        }));
      });
      var scalarSave = K.button(ctx, "Save values", function () {
        var next = Object.assign({}, values || {});
        Object.keys(controls).forEach(function (key) {
          var control = controls[key];
          var original = values[key];
          if (typeof original === "boolean") next[key] = !!control.checked;
          else if (typeof original === "number") {
            var number = Number(control.value);
            next[key] = isFinite(number) ? number : original;
          } else next[key] = control.value;
        });
        write(next);
      }, { primary: true });
      ctx.dom.hint(scalarSave, "Writes the selected group; a running job keeps its settings");

      var save = K.button(ctx, "Save " + group.title, function () {
        var parsed;
        try {
          parsed = JSON.parse(area.value);
        } catch (error) {
          state.advancedMessage = "That is not valid JSON; nothing was written.";
          render();
          return;
        }
        write(parsed);
      }, { primary: true });
      ctx.dom.hint(save, "Writes config.json; a running job keeps its settings");

      var children = [table];
      if (Object.keys(controls).length) {
        children.push(K.disclosure(ctx, {
          key: "settings-values-" + group.key,
          label: "Edit values",
          body: K.el(ctx, "div", { cls: "pf-stack" }, [form, scalarSave])
        }));
      }
      children.push(K.disclosure(ctx, {
        key: "settings-json-" + group.key,
        label: "Edit as JSON",
        body: K.el(ctx, "div", { cls: "pf-stack" }, [area, save])
      }));
      return K.el(ctx, "div", { cls: "pf-stack" }, children);
    }

    function advanced() {
      if (!state.advancedLoaded && !state.advancedLoading) {
        state.advancedLoading = true;
        Promise.all(ADVANCED_GROUPS.map(function (group) {
          return K.get(ctx, "/config/effective?prefix=" + encodeURIComponent(group.key)).then(function (res) {
            return { group: group, res: res };
          });
        })).then(function (results) {
          if (!alive) return;
          state.advancedLoading = false;
          state.advancedLoaded = true;
          results.forEach(function (entry) {
            state.advanced[entry.group.key] = entry.res.ok
              ? { status: "ready", data: entry.res.data || {} }
              : { status: "error", error: entry.res };
          });
          render();
        });
        return K.card(ctx, "Advanced", K.loading(ctx, "Reading effective configuration…"));
      }

      var query = (route && route.query) || {};
      var tab = ADVANCED_TABS.filter(function (row) {
        return row.id === query.tab;
      })[0] || ADVANCED_TABS[0];
      state.advancedTab = tab.id;
      var groups = ADVANCED_GROUPS.filter(function (group) {
        return tab.groups.indexOf(group.key) >= 0;
      });
      if (!state.advancedGroup || !groups.some(function (g) {
        return g.key === state.advancedGroup;
      })) {
        state.advancedGroup = groups.length ? groups[0].key : null;
      }
      var selected = groups.filter(function (g) {
        return g.key === state.advancedGroup;
      })[0] || null;
      var tabBar = K.el(ctx, "div", { cls: "pf-subnav", role: "tablist" },
        ADVANCED_TABS.map(function (row) {
          var button = K.el(ctx, "button", {
            type: "button",
            role: "tab",
            cls: "pf-tab" + (row.id === tab.id ? " pf-tab--active" : ""),
            "aria-selected": row.id === tab.id ? "true" : "false",
            "tabindex": row.id === tab.id ? "0" : "-1",
            text: row.label
          });
          ctx.dom.on(button, "click", function () {
            ctx.navigate("settings", "advanced", { tab: row.id });
          });
          return button;
        }));
      ctx.dom.on(tabBar, "keydown", function (event) {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        if (!event.target || event.target.getAttribute("role") !== "tab") return;
        var ids = ADVANCED_TABS.map(function (row) { return row.id; });
        var index = ids.indexOf(tab.id);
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
        ctx.navigate("settings", "advanced", { tab: ids[next] });
      });
      var groupList = K.el(ctx, "div", { cls: "pf-chips", role: "group",
        "aria-label": "Advanced groups" }, groups.map(function (group) {
        var button = K.el(ctx, "button", {
          type: "button",
          cls: "pf-chip" + (group.key === state.advancedGroup ? " pf-chip--active" : ""),
          "aria-pressed": group.key === state.advancedGroup ? "true" : "false",
          text: group.title
        });
        ctx.dom.on(button, "click", function () {
          state.advancedGroup = group.key;
          render();
        });
        return button;
      }));
      var body;
      if (!selected) {
        body = K.empty(ctx, "No group is registered for this tab.");
      } else {
        var entry = state.advanced[selected.key] || { status: "loading" };
        if (entry.status === "error") {
          body = K.error(ctx, entry.error,
            "/config/effective?prefix=" + selected.key,
            function () { state.advancedLoaded = false; render(); }, { flat: true });
        } else if (entry.status === "ready") {
          body = K.region(ctx, {
            key: "settings-" + selected.key,
            label: selected.title.toUpperCase(),
            count: "config",
            purpose: selected.effect,
            body: advancedEditor(selected, entry.data)
          });
        } else {
          body = K.loading(ctx, "Reading " + selected.title + "…");
        }
      }
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "p", { cls: "pf-muted", text:
          "Engine behaviour. Defaults need none of them; none disables verification." }),
        tabBar,
        groupList,
        body
      ]);
    }

    /* Part 349 §349.5 / AG1–AG5 — the Agents section reads one plan object
     * per mode and writes only through Save as mode default. Editing a draft
     * never posts: a per-run override cannot leak into modes.<mode>. */
    function agentModes() {
      var registry = ctx.registry || PF.registry || {};
      var modes = (registry.MODES || []).map(function (mode) { return mode.id; });
      var rows = (state.agentPlan && state.agentPlan.modes) || [];
      var ordered = [];
      modes.forEach(function (id) {
        var plan = null;
        rows.forEach(function (row) { if (row.mode === id) plan = row; });
        if (plan) ordered.push(plan);
      });
      return ordered;
    }

    function agentPlanFor(mode) {
      var found = null;
      agentModes().forEach(function (plan) { if (plan.mode === mode) found = plan; });
      return found;
    }

    function agentModeFromRoute() {
      var registry = ctx.registry || PF.registry || {};
      var query = (route && route.query) || {};
      var wanted = query.mode;
      var canonical = registry.modeRoute ? registry.modeRoute(wanted) : wanted;
      if (canonical && agentPlanFor(canonical)) return canonical;
      var modes = agentModes();
      return modes.length ? modes[0].mode : "swarm_convergence";
    }

    function draftFromPlan(plan) {
      if (!plan) return null;
      return {
        mode: plan.mode,
        pool: (plan.pool || []).slice(),
        min_agents: plan.min_agents,
        max_agents: plan.max_agents,
        preferred_agent: plan.preferred || "",
        fallback: (plan.fallback || []).join(", "),
        sequence: (plan.sequence || []).join(", "),
        roles: Object.assign({}, plan.roles || {})
      };
    }

    function loadAgentPlan() {
      if (state.agentPlanLoading) return;
      state.agentPlanLoading = true;
      state.agentPlanError = null;
      K.get(ctx, "/agent-plan").then(function (res) {
        if (!alive) return;
        state.agentPlanLoading = false;
        if (!res.ok) { state.agentPlanError = res; render(); return; }
        state.agentPlan = res.data || { roster: [], modes: [] };
        var mode = agentModeFromRoute();
        state.agentDraftMode = mode;
        state.agentDraft = draftFromPlan(agentPlanFor(mode));
        render();
      });
    }

    function splitList(text) {
      return String(text || "").split(",").map(function (item) {
        return item.trim();
      }).filter(Boolean);
    }

    /* Task Tree roles mirror the backend resolver: one lead plus helper-N
     * for every other selected harness, each selected harness in exactly one
     * slot. Choosing a harness already used elsewhere swaps the two slots. */
    function tasktreeRoleNames(selected) {
      var names = [];
      if (!selected || !selected.length) return names;
      names.push("lead");
      for (var i = 1; i < selected.length; i += 1) names.push("helper-" + i);
      return names;
    }

    function tasktreeRoles(selected, explicit, warnings) {
      var names = tasktreeRoleNames(selected);
      var roles = {};
      if (!names.length) return roles;
      var allowed = {};
      names.forEach(function (role) { allowed[role] = true; });
      Object.keys(explicit || {}).forEach(function (role) {
        var agent = explicit[role];
        if (!allowed[role]) {
          warnings.push("role " + role + " has no slot for the selected harnesses");
          return;
        }
        if (selected.indexOf(agent) < 0) {
          warnings.push("role " + role + " names " + agent + " outside the selection");
          return;
        }
        var used = Object.keys(roles).some(function (key) { return roles[key] === agent; });
        if (used) {
          warnings.push(agent + " is assigned to more than one role");
          return;
        }
        roles[role] = agent;
      });
      names.forEach(function (role) {
        if (roles[role]) return;
        var used = Object.keys(roles).map(function (key) { return roles[key]; });
        var remaining = selected.filter(function (name) { return used.indexOf(name) < 0; });
        if (remaining.length) roles[role] = remaining[0];
      });
      return roles;
    }

    function tasktreeRoleAssignment(current, role, next) {
      var out = Object.assign({}, current || {});
      var oldValue = out[role] || "";
      var swapped = null;
      Object.keys(out).forEach(function (key) {
        if (key !== role && out[key] === next) swapped = key;
      });
      out[role] = next;
      if (swapped) out[swapped] = oldValue;
      return out;
    }

    function routeSummary(harness) {
      var routes = (state.agentPlan && state.agentPlan.routes) || {};
      var row = routes[harness];
      if (!row || typeof row !== "object") return "route unknown";
      if (!row.bound) return "route: config default / unbound";
      var provider = row.provider_id || row.provider || "provider";
      var model = row.route_model || "no model";
      var out = provider + " · " + model;
      if (row.schedulable === true) return out + " · ready";
      if (row.last_error) return out + " · " + row.last_error;
      return out + " · blocked";
    }

    function draftPreview(draft) {
      if (!draft) return { selected: [], warnings: ["No plan draft."] };
      var roster = (state.agentPlan && state.agentPlan.roster) || [];
      var enabled = roster.filter(function (row) { return row.status !== "disabled"; })
        .map(function (row) { return row.id; });
      var pool = enabled.filter(function (id) { return draft.pool.indexOf(id) >= 0; });
      var floor = Number(draft.min_agents);
      var ceiling = Number(draft.max_agents);
      if (!isFinite(floor) || floor < 1) floor = 1;
      if (!isFinite(ceiling) || ceiling < floor) ceiling = floor;
      var selected = [];
      var sequence = splitList(draft.sequence);
      var warnings = [];
      if (draft.mode === "swarm_sequential") selected = sequence.slice();
      else if (draft.mode === "swarm_solo") selected = [draft.preferred_agent || pool[0]].filter(Boolean);
      else if (draft.mode === "swarm_tasktree") {
        var team = Math.max(2, Math.min(ceiling, floor));
        selected = pool.slice(0, team);
        if (selected.length < 2) {
          warnings.push("Task Tree needs a lead and at least one helper (2 selected harnesses).");
        }
      } else {
        var roleValues = Object.keys(draft.roles || {}).map(function (key) { return draft.roles[key]; })
          .filter(function (name) { return name && pool.indexOf(name) >= 0; });
        selected = roleValues.length ? roleValues.filter(function (name, index) {
          return roleValues.indexOf(name) === index;
        }) : pool.slice();
      }
      if (!selected.length && pool.length) selected = pool.slice();
      if (selected.length < floor) selected = pool.slice(0, ceiling);
      selected = selected.slice(0, Math.max(ceiling, draft.mode === "swarm_tasktree" ? 2 : ceiling));
      var roles = {};
      if (draft.mode === "swarm_tasktree") {
        roles = tasktreeRoles(selected, draft.roles || {}, warnings);
      } else {
        Object.keys(draft.roles || {}).forEach(function (role) {
          var agent = draft.roles[role];
          if (selected.indexOf(agent) >= 0) roles[role] = agent;
          else warnings.push("role " + role + " names " + agent + " outside the selection");
        });
      }
      if (!pool.length) warnings.push("No eligible agent is selected in the pool.");
      if (selected.length < floor) warnings.push("Selected count is below min_agents.");
      if (draft.mode === "swarm_sequential" && sequence.length < 2) {
        warnings.push("E_SEQ_EMPTY: a chain needs at least two agents.");
      }
      if (draft.preferred_agent && pool.indexOf(draft.preferred_agent) < 0) {
        warnings.push("Preferred agent is outside the pool.");
      }
      return { selected: selected, roles: roles, warnings: warnings };
    }

    function agentModeList() {
      var planRows = agentModes();
      var rosterCount = ((state.agentPlan && state.agentPlan.roster) || []).length;
      return K.el(ctx, "div", { cls: "pf-stack", "data-testid": "agent-plan-mode-list" }, [
        K.el(ctx, "p", { cls: "pf-muted", text: "Modes · " + planRows.length +
          " · roster " + rosterCount }),
        K.el(ctx, "div", { cls: "pf-stack" }, planRows.map(function (plan) {
          var whole = (plan.pool || []).length >= rosterCount && rosterCount > 0;
          var active = plan.mode === state.agentDraftMode;
          var button = K.el(ctx, "button", {
            type: "button",
            cls: "pf-chip" + (active ? " pf-chip--active" : ""),
            "aria-pressed": active ? "true" : "false",
            "data-mode": plan.mode
          }, [
            K.el(ctx, "span", { text: (plan.mode || "").replace("swarm_", "") }),
            K.el(ctx, "span", { cls: "pf-dim", text: " · " +
              ((plan.selected || []).length) + " agents" +
              (whole ? " · whole roster" : "") })
          ]);
          ctx.dom.on(button, "click", function () {
            state.agentDraftMode = plan.mode;
            state.agentDraft = draftFromPlan(plan);
            state.agentMessage = null;
            render();
          });
          return button;
        }))
      ]);
    }

    function agentRosterTable() {
      var roster = (state.agentPlan && state.agentPlan.roster) || [];
      if (!roster.length) return K.empty(ctx, "The roster is empty.");
      return K.table(ctx, [
        { key: "id", label: "Agent" },
        { key: "harness", label: "Harness" },
        { key: "status", label: "Status", format: function (row) {
            return row.status + (row.schedulable === true ? "" : row.schedulable === false ? " · blocked" : "");
          } },
        { key: "pool", label: "In pool", format: function (row) {
            return state.agentDraft && state.agentDraft.pool.indexOf(row.id) >= 0 ? "yes" : "—";
          } },
        { key: "task_tree_roles", label: "Task Tree role", format: function (row) {
            var routes = (state.agentPlan && state.agentPlan.routes) || {};
            var routeRow = routes[row.id] || {};
            var roles = routeRow.task_tree_roles || [];
            return roles.length ? roles.join(", ") : "—";
          } }
      ], roster, { caption: "Agent roster and eligibility", rowTestId: "agent-roster-row" });
    }

    function agentLastRunCard() {
      var run = state.agentPlan && state.agentPlan.last_run;
      if (!run) {
        return K.card(ctx, "Last run", K.el(ctx, "p", { cls: "pf-muted",
          "data-testid": "agent-last-run-empty", text: "No run recorded." }), {
            meta: "The newest run record on disk; opening this page never starts a run." });
      }
      var actual = run.actual || {};
      var attempts = actual.attempts || [];
      var planned = run.planned;
      var match = run.match || {};
      var lines = [
        K.el(ctx, "p", { cls: "pf-muted", "data-testid": "agent-last-run-identity",
          text: "Task " + run.task_id + " · " + run.mode + " · " + run.status })
      ];
      if (!planned) {
        lines.push(K.el(ctx, "p", { cls: "pf-muted",
          "data-testid": "agent-last-run-no-plan",
          text: "This run has no frozen plan: plan was not recorded, so planned vs actual cannot be compared." }));
      } else {
        lines.push(K.el(ctx, "p", { cls: "pf-muted",
          "data-testid": "agent-last-run-planned", text: "Planned: " +
            ((planned.selected || []).length ? planned.selected.join(" → ") : "none") }));
      }
      if (attempts.length) {
        lines.push(K.el(ctx, "p", { cls: "pf-muted",
          "data-testid": "agent-last-run-attempts", text: "Actual attempts: " +
            attempts.map(function (row) { return row.agent + " → " + row.outcome; })
              .join(" · ") }));
      } else {
        lines.push(K.el(ctx, "p", { cls: "pf-muted",
          "data-testid": "agent-last-run-no-attempts", text: "no agent attempts recorded" }));
        if ((actual.agents || []).length) {
          lines.push(K.el(ctx, "p", { cls: "pf-muted",
            "data-testid": "agent-last-run-agents",
            text: "Actual agents: " + actual.agents.join(" → ") }));
        }
      }
      if (run.plan_available && planned) {
        var matchText;
        if (match.identical) {
          matchText = "The actual run matches the frozen plan.";
        } else {
          var bits = [];
          if ((match.missing || []).length) {
            bits.push("not attempted " + match.missing.join(", "));
          }
          if ((match.extra || []).length) {
            bits.push("unplanned " + match.extra.join(", "));
          }
          if (!bits.length) bits.push("the same agents ran in a different order");
          matchText = "The actual run differs: " + bits.join("; ") + ".";
        }
        lines.push(K.el(ctx, "p", { cls: "pf-muted",
          "data-testid": "agent-last-run-match", text: matchText }));
      }
      return K.card(ctx, "Last run", K.el(ctx, "div", { cls: "pf-stack",
        "data-testid": "agent-last-run" }, lines), {
          meta: "Read from the newest run record; this is the run that happened, not a preview." });
    }

    function agentEditor() {
      var draft = state.agentDraft;
      if (!draft) return K.empty(ctx, "No mode plan is available.");
      var roster = (state.agentPlan && state.agentPlan.roster) || [];
      var preview = draftPreview(draft);

      var poolChips = K.el(ctx, "div", { cls: "pf-chips", role: "group",
        "aria-label": "Pool agents", "data-testid": "agent-plan-pool" },
        roster.map(function (row) {
          var checked = draft.pool.indexOf(row.id) >= 0;
          var chip = K.el(ctx, "button", {
            type: "button",
            cls: "pf-chip" + (checked ? " pf-chip--active" : ""),
            "aria-pressed": checked ? "true" : "false",
            disabled: row.status === "disabled" ? true : null,
            "data-agent": row.id
          }, [K.el(ctx, "span", { text: row.id }),
              K.el(ctx, "span", { cls: "pf-dim", text: " · " + row.status })]);
          ctx.dom.on(chip, "click", function () {
            var index = draft.pool.indexOf(row.id);
            if (index >= 0) draft.pool.splice(index, 1);
            else draft.pool.push(row.id);
            render();
          });
          return chip;
        }));

      function numberField(label, key, testId, minimum) {
        var floorValue = minimum || 1;
        var input = K.el(ctx, "input", { type: "number", min: String(floorValue),
          cls: "pf-input", "data-testid": testId, value: String(draft[key]) });
        input.addEventListener("input", function () {
          var value = Number(input.value);
          if (isFinite(value)) {
            draft[key] = Math.max(floorValue, value);
            if (key === "min_agents" && draft.max_agents < draft.min_agents) {
              draft.max_agents = draft.min_agents;
            }
            render();
          }
        });
        return K.field(ctx, label, input, null, null, { state: "config" });
      }
      var isTree = draft.mode === "swarm_tasktree";

      var preferred = K.el(ctx, "select", { cls: "pf-select", "data-testid": "agent-plan-preferred" },
        [K.el(ctx, "option", { value: "", text: "No preferred agent" })].concat(
          draft.pool.map(function (id) { return K.el(ctx, "option", { value: id, text: id }); })));
      preferred.value = draft.preferred_agent || "";
      preferred.addEventListener("change", function () {
        draft.preferred_agent = preferred.value || "";
        render();
      });

      function listField(label, key, testId, hint) {
        var input = K.el(ctx, "input", { type: "text", cls: "pf-input",
          "data-testid": testId, value: draft[key] });
        input.addEventListener("input", function () { draft[key] = input.value; });
        return K.field(ctx, label, input, hint, null, { state: "config" });
      }

      var roleSource = isTree ? (preview.roles || {}) : (draft.roles || {});
      var roleKeys = Object.keys(roleSource);
      var roleRows = roleKeys.map(function (key) {
        var select = K.el(ctx, "select", { cls: "pf-select",
          "data-role": "role-select", "aria-label": "Harness for role " + key },
          [K.el(ctx, "option", { value: "", text: "—" })].concat(
            preview.selected.map(function (id) { return K.el(ctx, "option", { value: id, text: id }); })));
        select.value = roleSource[key] || "";
        select.addEventListener("change", function () {
          if (isTree) {
            draft.roles = tasktreeRoleAssignment(roleSource, key, select.value);
          } else if (select.value) {
            draft.roles[key] = select.value;
          } else {
            delete draft.roles[key];
          }
          render();
        });
        var rowNodes = [select];
        if (isTree) {
          var route = K.el(ctx, "span", { cls: "pf-role-route",
            "data-role": "role-route", "data-harness": roleSource[key] || "",
            title: "Provider/model route for " + (roleSource[key] || "this harness") +
              " (Settings › Providers & routing)" },
            routeSummary(roleSource[key] || "").trim());
          rowNodes.push(route);
        }
        return K.field(ctx, key, K.el(ctx, "div", { cls: "pf-row" }, rowNodes),
          null, null, { state: "config" });
      });

      var save = K.button(ctx, state.agentSaving ? "Saving…" : "Save as mode default",
        function () {
          state.agentSaving = true;
          state.agentMessage = null;
          var savePreview = draftPreview(draft);
          var body = {
            mode: draft.mode,
            pool: draft.pool.slice(),
            min_agents: Number(draft.min_agents),
            max_agents: Number(draft.max_agents),
            preferred_agent: draft.preferred_agent || null,
            fallback: splitList(draft.fallback),
            sequence: splitList(draft.sequence),
            roles: draft.mode === "swarm_tasktree"
              ? (savePreview.roles || {}) : (draft.roles || {})
          };
          ctx.api.post("/agent-plan", body).then(function (res) {
            if (!alive) return;
            state.agentSaving = false;
            if (!res.ok) {
              var detail = res.data && (res.data.detail || res.data.error);
              if (detail && typeof detail === "object") {
                detail = (detail.error ? detail.error + ": " : "") +
                  (detail.detail || detail.error || "");
              }
              state.agentMessage = "Not saved: " + (detail || res.status || res.error);
              render();
              return;
            }
            var saved = (res.data && res.data.plan) || null;
            if (saved && state.agentPlan) {
              state.agentPlan.modes = (state.agentPlan.modes || []).map(function (plan) {
                return plan.mode === saved.mode ? saved : plan;
              });
            }
            state.agentDraft = draftFromPlan(saved);
            state.agentMessage = "Saved as mode default. A per-run override never writes this config.";
            render();
          });
        }, { primary: true, testId: "agent-plan-save", disabled: state.agentSaving });
      ctx.dom.hint(save, "Writes modes.<mode> atomically through POST /api/v3/agent-plan");

      var reset = K.button(ctx, "Reset draft", function () {
        state.agentDraft = draftFromPlan(agentPlanFor(state.agentDraftMode));
        state.agentMessage = "Draft reset to the saved plan; nothing was written.";
        render();
      }, { testId: "agent-plan-reset" });

      var previewChildren = [
        K.el(ctx, "p", { cls: "pf-muted", text: "Exact selection: " +
          (preview.selected.length ? preview.selected.join(" → ") : "none") }),
        K.el(ctx, "p", { cls: "pf-muted", text: "Fallback order: " +
          (splitList(draft.fallback).join(" → ") || "—") })
      ];
      if (isTree) {
        previewChildren.push(K.el(ctx, "p", { cls: "pf-muted",
          "data-role": "tasktree-routes", text: "Routes: " +
            Object.keys(preview.roles || {}).map(function (role) {
              return role + "=" + preview.roles[role] + " (" +
                routeSummary(preview.roles[role]) + ")";
            }).join(" · ") }));
      }
      previewChildren.push(preview.warnings.length ? K.el(ctx, "p", { cls: "pf-notice",
        "data-kind": "blocking", role: "status", text: preview.warnings.join(" · ") }) : null);
      var previewNode = K.el(ctx, "div", { cls: "pf-stack", "data-testid": "agent-plan-preview" }, previewChildren);

      return K.el(ctx, "div", { cls: "pf-stack", "data-testid": "agents-page" }, [
        K.card(ctx, "Roster and eligibility", agentRosterTable(), {
          meta: "Read from /api/v3/agent-plan; status is measured, never inferred." }),
        agentLastRunCard(),
        K.card(ctx, "Plan editor — " + draft.mode, K.el(ctx, "div", { cls: "pf-stack" }, [
          isTree ? K.el(ctx, "p", { cls: "pf-muted", text:
            "Swarm · Task Tree runs one lead and one or more helpers drawn from the selected harness roster. Edit role assignments below; provider/model for each harness is configured in Settings › Providers & routing." }) : null,
          K.el(ctx, "p", { cls: "pf-muted", text:
            "Pool chips are the eligible set. Selected is exact; the roster is never expanded." }),
          poolChips,
          K.el(ctx, "div", { cls: "pf-grid pf-grid--2" }, [
            numberField(isTree ? "Team size (lead + helpers)" : "Min agents", "min_agents",
                        "agent-plan-min", isTree ? 2 : 1),
            numberField(isTree ? "Max agents" : "Max agents", "max_agents",
                        "agent-plan-max", isTree ? 2 : 1)
          ]),
          isTree ? null : K.field(ctx, "Preferred agent", preferred,
            "Solo tries this agent first; on a hard failure it advances to the fallback order.",
            null, { state: "config" }),
          isTree ? null : listField("Fallback order", "fallback", "agent-plan-fallback",
            "Comma-separated agent ids, in order."),
          isTree ? null : listField("Sequence", "sequence", "agent-plan-sequence",
            "Ordered chain for Sequential; at least two in-pool agents."),
          isTree && roleRows.length ? K.el(ctx, "div", { cls: "pf-stack" }, [
            K.el(ctx, "p", { cls: "pf-muted", text: "Lead and helper roles" }),
            K.el(ctx, "p", { cls: "pf-muted", text:
              "Each selected harness fills exactly one role; choosing a harness already used in another slot swaps the two slots. Provider and model for each harness come from Settings › Providers & routing." }),
            K.el(ctx, "a", { cls: "pf-set-connections", href: "#/settings/providers",
              title: "Open Settings › Providers & routing: harness routes supply provider record and model to Task Tree calls",
              text: "Configure provider/model routes →" })
          ]) : null,
          roleRows.length ? K.el(ctx, "div", { cls: "pf-grid pf-grid--2" }, roleRows) : null,
          K.region(ctx, { key: "agent-plan-preview", label: "PREVIEW", count: "exact",
            purpose: "This is what the engine will ask for if you save; editing does not write.",
            body: previewNode }),
          K.el(ctx, "div", { cls: "pf-row" }, [save, reset])
        ]), { meta: "Only Save as mode default writes modes.<mode>; a draft never persists." })
      ]);
    }

    function agents() {
      if (state.agentPlanError) {
        return K.error(ctx, state.agentPlanError, "/api/v3/agent-plan", function () {
          state.agentPlanError = null;
          loadAgentPlan();
        });
      }
      if (!state.agentPlan) {
        loadAgentPlan();
        return K.card(ctx, "Agents", K.loading(ctx, "Reading roster and saved plans…"));
      }
      if (!state.agentDraft || !agentPlanFor(state.agentDraftMode)) {
        state.agentDraftMode = agentModeFromRoute();
        state.agentDraft = draftFromPlan(agentPlanFor(state.agentDraftMode));
      }
      var body = agentEditor();
      if (state.agentMessage) {
        body = K.el(ctx, "div", { cls: "pf-stack" }, [body,
          K.el(ctx, "p", { cls: "pf-muted", role: "status", text: state.agentMessage })]);
      }
      return body;
    }

    function about() {
      if (state.infoError) return K.card(ctx, "About", K.error(ctx, state.infoError, "/api/v3/info", loadInfo));
      if (!state.info) return K.card(ctx, "About", K.loading(ctx, "Loading version…"));
      var info = state.info || {};
      return K.card(ctx, "About", K.table(ctx, [
        { key: "label", label: "Field" },
        { key: "value", label: "Value" }
      ], [
        { label: "Product", value: info.name || info.service_name || "Ṣètò" },
        { label: "Version", value: info.version || "—" },
        { label: "Build", value: info.build || "—" },
        { label: "Commit", value: info.commit || "not published" },
        { label: "Backend", value: info.status || "—" },
        { label: "Agent mode", value: info.agent_mode || "—" },
        { label: "API", value: info.api_version || "v3" },
        { label: "Preferences key", value: KEY + " v" + VERSION }
      ], { caption: "About this build" }));
    }

    function loadInfo() {
      state.infoError = null;
      K.get(ctx, "/info").then(function (res) {
        if (!alive) return;
        if (!res.ok) state.infoError = res;
        else state.info = res.data || {};
        render();
      });
    }

    /* Part 349 §349.5.1 / Part 355 §355.4 / Part 362 §362.4.2 — the section
     * control. Surface-local, not a second navigation; it writes the route and
     * the route writes it. Part 362 renders it as a numbered scope list, the
     * same grammar as the global rail. */
    var SECTION_HINT = {
      appearance: "theme · density · motion",
      behaviour: "mode · polling · budget",
      providers: "harness · routes · keys",
      agents: "pool · preferred · fallback · sequence",
      data: "storage · sanitation · reset",
      "data-clean": "runs · exports · cache · 30-day trash",
      advanced: "config.json · groups",
      about: "version · build · api"
    };

    function sectionControl(sub) {
      var control = K.el(ctx, "div", {
        cls: "pf-set-scope",
        role: "tablist",
        "aria-label": "Settings sections"
      }, SECTIONS.map(function (pair, index) {
        var button = K.el(ctx, "button", {
          type: "button", role: "tab", "data-section": pair[0],
          cls: "pf-set-scope__item" + (sub === pair[0] ? " is-active" : ""),
          "aria-selected": sub === pair[0] ? "true" : "false",
          "tabindex": sub === pair[0] ? "0" : "-1"
        }, [
          K.el(ctx, "span", {
            cls: "pf-set-scope__num",
            text: (index + 1 < 10 ? "0" : "") + (index + 1)
          }),
          K.el(ctx, "span", { cls: "pf-set-scope__label", text: pair[1] }),
          K.el(ctx, "span", {
            cls: "pf-set-scope__hint",
            text: SECTION_HINT[pair[0]] || "",
            title: SECTION_HINT[pair[0]] || ""
          })
        ]);
        ctx.dom.on(button, "click", function () { ctx.navigate("settings", pair[0]); });
        return button;
      }));
      control.setAttribute("tabindex", "0");
      ctx.dom.on(control, "keydown", function (event) {
        var index = SECTIONS.map(function (p) { return p[0]; }).indexOf(sub);
        var digit = Number(event.key);
        if (digit >= 1 && digit <= SECTIONS.length) {
          var target = SECTIONS[digit - 1];
          if (target) { event.preventDefault(); ctx.navigate("settings", target[0]); }
        } else if (event.key === "Escape") {
          event.preventDefault(); control.focus && control.focus();
        } else if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          var next = SECTIONS[(index + 1) % SECTIONS.length];
          event.preventDefault(); ctx.navigate("settings", next[0]);
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          var prev = SECTIONS[(index - 1 + SECTIONS.length) % SECTIONS.length];
          event.preventDefault(); ctx.navigate("settings", prev[0]);
        } else if (event.key === "Home") {
          event.preventDefault(); ctx.navigate("settings", SECTIONS[0][0]);
        } else if (event.key === "End") {
          event.preventDefault();
          ctx.navigate("settings", SECTIONS[SECTIONS.length - 1][0]);
        }
      });
      return control;
    }

    /* The inspector is typed, not a pile of cards: PROVENANCE / BOUNDARY /
     * SCOPE / HEALTH / LATEST. It lives in the shell pane so the same grammar
     * holds on every surface (Part 362 §362.5.8). */
    function settingsInspector(sub) {
      if (!ctx.inspect) return;
      var versionLabel = state.info && state.info.version ? "v" + state.info.version : "—";
      var infoOk = !state.infoError;
      var sections = [
        { title: "Provenance", rows: [
          ["screen", "settings"],
          ["section", sub],
          ["route", "#/settings/" + sub],
          ["read", sub === "providers"
            ? "/api/v3/settings/harness-status, /api/v3/providers, /api/v3/connections, /api/v3/agent-plan"
            : sub === "connections" ? "/api/v3/connections"
            : sub === "data-clean" ? "/api/v3/data-clean"
            : sub === "data" ? "/api/v3/info, /api/v3/system/storage, /api/v3/workspace"
            : "/api/v3/info, /api/v3/config"],
          ["write", sub === "providers"
            ? "provider routes, POST /api/v3/agent-plan (Save only)"
             : sub === "data-clean" ? "POST /api/v3/data-clean/delete|restore|purge"
             : sub === "data" ? "POST /api/v3/workspace/open, POST /api/v3/workspace/user"
            : sub === "connections" ? "none (read-only)" : "pf.preferences v1"]
        ] },
        { title: "Boundary", prose:
          "Preferences are local and apply immediately. Provider keys are write-only: the page can report presence, never the value." },
        { title: "Scope", meta: "local", rows: [
          ["theme", prefs.theme],
          ["density", prefs.density],
          ["motion", prefs.motion],
          ["contrast", prefs.contrast],
          ["default mode", prefs.defaultMode],
          ["polling", prefs.pollMs + " ms"]
        ] },
        { title: "Health", rows: [
          ["api", infoOk ? "reachable" : "unavailable", { tone: infoOk ? "ok" : "fail" }],
          ["version", versionLabel],
          ["secrets", "write-only", { tone: "ok" }],
          ["storage", "local only"]
        ] }
      ];
      ctx.inspect(sections, "settings · " + sub);
    }

    function settingsBand(sub) {
      function cell(label, value, subText, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: subText })
        ]);
      }
      return K.band(ctx, [
        cell("section", String(SECTIONS.map(function (p) { return p[0]; }).indexOf(sub) + 1) +
          "/" + SECTIONS.length, sub, "ok"),
        cell("theme", prefs.theme, "local", "ok"),
        cell("density", prefs.density, "local", "ok"),
        cell("motion", prefs.motion, "local", "ok"),
        cell("contrast", prefs.contrast, "local", "ok"),
        cell("api", state.infoError ? "down" : "reachable",
          state.infoError ? "info unavailable" : "info", state.infoError ? "fail" : "ok")
      ], { label: "Settings totals" });
    }

    function dataCleanSection() {
      var host = K.el(ctx, "div", { cls: "pf-stack", "data-testid": "data-clean-panel" });
      if (!global.PFDataClean || typeof global.PFDataClean.mount !== "function") {
        host.appendChild(K.empty(ctx, "Data clean panel did not load."));
        return host;
      }
      function cleanPath(url) {
        return String(url || "").replace(/^\/api\/v3/, "");
      }
      global.PFDataClean.mount(host, {
        apiBase: "/api/v3/data-clean",
        get: function (url) {
          return K.get(ctx, cleanPath(url)).then(function (res) {
            if (!res.ok) throw new Error((res.data && res.data.error) || ("HTTP " + res.status));
            return res.data || {};
          });
        },
        post: function (url, payload) {
          return ctx.api.post(cleanPath(url), payload).then(function (res) {
            if (!res.ok) throw new Error((res.data && res.data.error) || ("HTTP " + res.status));
            return res.data || {};
          });
        }
      });
      return host;
    }

    function render() {
      if (!alive) return;
      var sub = (route && route.sub) || "appearance";
      /* The Agents editor is part of Providers: the specification fixes six
         sections and a seventh requires a Part edit. The old route still lands
         here so a bookmarked #/settings/agents does not dead-end. */
      var legacyAgents = sub === "agents";
      if (legacyAgents) sub = "providers";
      var body;
      if (sub === "behaviour") body = behaviour();
      else if (sub === "providers") body = legacyAgents
        ? K.el(ctx, "div", { cls: "pf-stack" }, [agentModeList(), agents()])
        : K.el(ctx, "div", { cls: "pf-stack" }, [
          providersSection(),
          K.el(ctx, "details", { cls: "pf-details" }, [
            K.el(ctx, "summary", { text: "Agent plan (mode, selected agents, fallback)" }),
            agentModeList(),
            agents()
          ])
        ]);
      else if (sub === "advanced") body = advanced();
      else if (sub === "data") body = dataSection();
      else if (sub === "data-clean") body = dataCleanSection();
      else if (sub === "about") body = about();
      else body = appearance();
      if (sub === "providers") {
        body = K.el(ctx, "div", { cls: "pf-stack" }, [connectionsSection(), body]);
      }
      if (state.advancedMessage) {
        body = K.el(ctx, "div", { cls: "pf-stack" }, [body,
          K.el(ctx, "p", { cls: "pf-muted", role: "status", text: state.advancedMessage })]);
      }
      var status = [];
      if (state.saveError) status.push(K.el(ctx, "p", { cls: "pf-field__error", text: state.saveError }));
      if (state.saved && !state.saveError) status.push(K.el(ctx, "p", { cls: "pf-muted", text: "Preference saved." }));
      var sectionLabel = "Settings";
      SECTIONS.forEach(function (pair) { if (pair[0] === sub) sectionLabel = pair[1]; });
      settingsInspector(sub);
      var workspace = state.workspace || {};
      var workspaceActive = workspace.mode === "design";
      var pageStatus = workspaceActive
        ? K.el(ctx, "span", {
            "data-testid": "workspace-page-badge",
            title: "Local workspace: " + (workspace.active_path || workspace.design_workspace || "")
          }, [
            K.badge(ctx, "Local workspace", "ok"),
            K.el(ctx, "span", {
              cls: "pf-mono",
              text: " " + (workspace.active_path || workspace.design_workspace || ""),
              title: workspace.active_path || workspace.design_workspace || ""
            })
          ])
        : K.badge(ctx, state.saveError ? "Not saved" : "Preferences",
                  state.saveError ? "warn" : "info");
      ctx.dom.mount(host, K.section(ctx, sectionLabel, [
        settingsBand(sub),
        K.workbench(ctx, {
          scope: K.el(ctx, "div", { cls: "pf-pane pf-scope pf-stack" }, [
            K.el(ctx, "h3", { cls: "pf-pane__title", text: "Sections" }),
            sectionControl(sub),
            K.el(ctx, "p", { cls: "pf-pane__note", text:
              "Each section is a route. Changes apply now; config applies to the next run." }),
            null
          ]),
          focus: body
        })
      ].concat(status), {
        status: pageStatus,
        updatedAt: Date.now(),
        purpose: "Preferences apply immediately; configuration applies to the next run and never changes verification."
      }));
    }

    applyTheme();
    render();
    loadInfo();
    loadWorkspace();

    return {
      update: function (nextRoute) {
        var previousSub = route && route.sub;
        route = nextRoute;
        if (previousSub !== route.sub) {
          state.saved = false;
          state.saveError = null;
          state.advancedMessage = null;
        }
        render();
      },
      unmount: function () { alive = false; }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["settings"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
