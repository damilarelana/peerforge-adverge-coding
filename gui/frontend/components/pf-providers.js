/* PeerForge Adverge — Part 363: Providers and harness routing.
 *
 * One seam, three tabs:
 *
 *   PROVIDERS  every provider record the operator wrote: endpoint, protocol,
 *              curated model list, and whether a key is present. A key is
 *              write-only: the form accepts it, the API stores it, and nothing
 *              reads it back into the page.
 *   ROUTING    one row per harness. The row binds a provider record and model,
 *              can disable the harness, and can unbind it back to config.
 *   CHECKS     the preflight rows that explain why a run will not start.
 *
 * Adding a provider has two modes: a catalog entry (pre-filled endpoint and
 * protocol) and a custom model API (provider id, name, base URL, protocol, key,
 * then Fetch available models). The second mode is the one that makes a
 * provider the catalog has never heard of usable without editing a file.
 *
 * No secret is ever rendered as a value. A stored key shows as a state word and
 * a dot; the input starts empty on every open.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  var TABS = ["providers", "routing", "checks"];
  var TAB_LABEL = { providers: "Providers", routing: "Routing", checks: "Checks" };
  var LEGACY_TAB = { status: "providers" };
  var FALLBACK_PROTOCOLS = [
    { id: "openai-chat", label: "OpenAI Chat Completions" },
    { id: "openai-responses", label: "OpenAI Responses" },
    { id: "anthropic-messages", label: "Messages (wire protocol)" }
  ];

  function slug(value) { return /^[a-z0-9][a-z0-9-]{0,63}$/.test(String(value || "")); }
  function envName(value) { return /^[A-Z][A-Z0-9_]*$/.test(String(value || "")); }
  function copy(value) { return JSON.parse(JSON.stringify(value)); }
  function trim(value) { return String(value === null || value === undefined ? "" : value).trim(); }

  function baseUrlOk(value) {
    var text = trim(value);
    if (!/^https?:\/\//i.test(text)) return false;
    try {
      var url = new URL(text);
      if (url.username || url.password || url.search || url.hash) return false;
      if (url.protocol === "http:" &&
          !["localhost", "127.0.0.1", "::1", "[::1]"].includes(url.hostname)) return false;
      return !!url.hostname;
    } catch (error) {
      return false;
    }
  }

  function keyTone(state) {
    if (state === "present") return "ok";
    if (state === "missing") return "fail";
    return "muted";
  }

  function errorText(res) {
    if (!res) return "request failed";
    var data = res.data || {};
    var detail = data.detail || data.error || res.error || "error";
    if (typeof detail === "object") detail = detail.detail || detail.error || JSON.stringify(detail);
    return String(detail);
  }

  function create(options) {
    var ctx = options.ctx;
    var host = options.host;
    var route = options.route || {};

    var state = {
      tab: "providers",
      providers: [],
      catalog: [],
      protocols: FALLBACK_PROTOCOLS,
      status: null,
      mappings: {},
      checks: null,
      errors: {},
      notice: null,
      receipt: null,
      form: null,
      routeDraft: {},
      busy: false,
      fetching: false,
      fetchError: null,
      modelFilter: "",
      freeOnly: false,
      selFilter: "",
      selTicked: {},
      picked: null,
      loading: false
    };

    function tabOf() {
      var q = (route && route.query) || {};
      var id = q.tab || state.tab;
      id = LEGACY_TAB[id] || id;
      return TABS.indexOf(id) >= 0 ? id : "providers";
    }

    function statusOf(harness) {
      var statuses = (state.status && state.status.statuses) || {};
      return statuses[harness] || null;
    }

    function providerById(id) {
      for (var i = 0; i < state.providers.length; i += 1) {
        if (state.providers[i].id === id) return state.providers[i];
      }
      return null;
    }

    function protocolLabel(id) {
      for (var i = 0; i < state.protocols.length; i += 1) {
        if (state.protocols[i].id === id) return state.protocols[i].label;
      }
      return id || "—";
    }

    function modelsOf(id) {
      var provider = providerById(id);
      return (provider && provider.models) || [];
    }

    /* One saved list per record; `curated` and `free` are subsets of it. The
       console reads the subsets the service computed (already pruned to the
       list) and never derives a second membership rule of its own. */
    function savedIds(record) {
      return ((record && record.models) || []).map(function (row) { return row.id; });
    }

    function curatedOf(record) { return (record && record.curated) || []; }
    function freeOf(record) { return (record && record.free) || []; }
    function freeCandidatesOf(record) { return (record && record.free_candidates) || freeOf(record); }

    /* Curated is the operator's shortlist, so its dropdown offers exactly that
       shortlist — never the whole fetched list, which for openrouter is 400+. */
    function curatedCandidatesOf(record) {
      return (record && (record.curated_candidates || record.curated)) || [];
    }

    function union(a, b) {
      var out = a.slice();
      b.forEach(function (item) { if (out.indexOf(item) < 0) out.push(item); });
      return out;
    }

    function without(a, b) {
      return a.filter(function (item) { return b.indexOf(item) < 0; });
    }

    /* ---- reads -------------------------------------------------------- */

    function loadProviders() {
      return K.get(ctx, "/settings/providers").then(function (res) {
        if (res.ok) {
          state.providers = (res.data && res.data.providers) || [];
          state.catalog = (res.data && res.data.catalog) || [];
          state.protocols = (res.data && res.data.protocols) || FALLBACK_PROTOCOLS;
          delete state.errors.providers;
        } else {
          state.errors.providers = res;
        }
        return res;
      });
    }

    function loadStatus() {
      return K.get(ctx, "/settings/harness-status").then(function (res) {
        if (res.ok) {
          state.status = res.data || {};
          delete state.errors.status;
        } else {
          state.errors.status = res;
        }
        return res;
      });
    }

    function loadMappings() {
      return K.get(ctx, "/settings/mappings").then(function (res) {
        if (res.ok) {
          state.mappings = (res.data && res.data.mappings) || {};
          delete state.errors.mappings;
        } else {
          state.errors.mappings = res;
        }
        return res;
      });
    }

    function loadChecks() {
      return K.get(ctx, "/preflight").then(function (res) {
        if (res.ok) {
          state.checks = (res.data && res.data.checks) || [];
          delete state.errors.checks;
        } else {
          state.errors.checks = res;
        }
      });
    }

    function reload() {
      state.loading = true;
      state.routeDraft = {};
      return Promise.all([loadProviders(), loadStatus(), loadMappings()])
        .then(function () {
          state.loading = false;
          render();
          return loadChecks();
        }, function () {
          state.loading = false;
          render();
        });
    }

    /* ---- shared bits --------------------------------------------------- */

    function receiptLine() {
      if (!state.receipt) return null;
      return K.el(ctx, "p", { cls: "pf-muted", role: "status", text: state.receipt });
    }

    function noticeLine() {
      if (!state.notice) return null;
      return K.el(ctx, "p", { cls: "pf-field__error", role: "alert", text: state.notice });
    }

    function input(key, value, extra) {
      var attrs = { cls: "pf-input", type: (extra && extra.type) || "text" };
      Object.keys(extra || {}).forEach(function (name) {
        if (name !== "type") attrs[name] = extra[name];
      });
      if (key && !attrs["aria-label"]) {
        attrs["aria-label"] = String(key).replace(/_/g, " ");
      }
      var node = K.el(ctx, "input", attrs);
      node.value = value === null || value === undefined ? "" : String(value);
      node.addEventListener("input", function () {
        if (key) state.form[key] = node.value;
      });
      return node;
    }

    function select(options, value, onChange, label) {
      var attrs = { cls: "pf-select" };
      if (label) attrs["aria-label"] = label;
      var node = K.el(ctx, "select", attrs, options.map(function (opt) {
        return K.el(ctx, "option", {
          value: opt.value, text: opt.label,
          disabled: opt.disabled ? true : null
        });
      }));
      node.value = value === null || value === undefined ? "" : String(value);
      if (typeof onChange === "function") node.addEventListener("change", function () { onChange(node.value); });
      return node;
    }

    function checkbox(label, checked, onChange, hint) {
      var box = K.el(ctx, "input", { type: "checkbox", cls: "pf-checkbox", id: "pf-check-" + Math.random().toString(36).slice(2, 8) });
      box.checked = !!checked;
      box.addEventListener("change", function () { onChange(!!box.checked); });
      var wrapper = K.el(ctx, "label", { cls: "pf-checkfield", for: box.id }, [box, K.el(ctx, "span", { text: label })]);
      if (hint) wrapper.setAttribute("title", hint);
      return wrapper;
    }

    /* ---- default model and the two subsets ---------------------------- */

    /* One write path for "make this the default": the served record's saved
       list decides membership, so the page cannot set a default the endpoint
       does not publish. The choice is highlighted until the next read settles. */
    function setDefaultModel(recordId, model, anchor) {
      if (!model) return;
      state.busy = true;
      ctx.api.request("POST",
        "/settings/providers/" + encodeURIComponent(recordId) + "/default",
        { model: model },
        { headers: { "Idempotency-Key": "provider-default-" + recordId + "-" + Date.now() } }
      ).then(function (res) {
        state.busy = false;
        if (!res || !res.ok) {
          state.notice = "Default model not saved: " + errorText(res);
          render();
          return;
        }
        state.picked = { id: recordId, model: model };
        state.receipt = "Default model for " + recordId + " is now " + model + ".";
        state.notice = null;
        if (anchor && anchor.classList) anchor.classList.add("is-picked");
        reload();
        if (global.setTimeout) {
          global.setTimeout(function () {
            if (state.picked && state.picked.id === recordId && state.picked.model === model) {
              state.picked = null;
              render();
            }
          }, 1600);
        }
      });
    }

    /* The record area shows the curated set as chips and gives both subsets a
       select over that set's candidates: picking one sets the default and
       highlights it. A subset that is empty still says where to mark it. */
    function pickerCell(record, kind) {
      var wrap = K.el(ctx, "div", {
        cls: "pf-model-set", "data-testid": "model-set", "data-set": kind
      });
      var rows = kind === "free" ? freeOf(record) : curatedOf(record);
      var candidates = kind === "free" ? freeCandidatesOf(record) : curatedCandidatesOf(record);
      wrap.appendChild(K.el(ctx, "span", { cls: "pf-micro", text: kind }));
      if (!rows.length) {
        wrap.appendChild(K.el(ctx, "span", { cls: "pf-muted", text: "—" }));
      } else {
        rows.slice(0, 4).forEach(function (model) {
          var picked = state.picked && state.picked.id === record.id && state.picked.model === model;
          var chip = K.el(ctx, "button", {
            type: "button",
            cls: "pf-chip" + (model === record.model ? " pf-chip--active" : "") +
              (picked ? " is-picked" : ""),
            text: model,
            title: model === record.model
              ? model + " is the default for " + record.id
              : "Make " + model + " the default for " + record.id
          });
          chip.addEventListener("click", function (ev) {
            if (ev && ev.stopPropagation) ev.stopPropagation();
            setDefaultModel(record.id, model, chip);
          });
          wrap.appendChild(chip);
        });
        if (rows.length > 4) {
          var more = K.el(ctx, "span", { cls: "pf-muted", text: "+" + (rows.length - 4) + " more" });
          more.setAttribute("title", rows.slice(4).join(", "));
          wrap.appendChild(more);
        }
      }
      if (!candidates.length) {
        wrap.appendChild(K.el(ctx, "span", { cls: "pf-hint", text:
          kind === "free"
            ? (savedIds(record).length ? "no free label — mark free below" : "no saved list")
            : (savedIds(record).length ? "none curated — mark curated below" : "no saved list") }));
        return wrap;
      }
      var sel = K.el(ctx, "select", {
        cls: "pf-select", "data-testid": "model-set-select", "data-set": kind,
        "aria-label": kind + " models for " + record.id,
        title: kind === "free"
          ? "Free models from the saved list — choosing one makes it the default"
          : "Curated models — choosing one makes it the default"
      });
      sel.appendChild(K.el(ctx, "option", { value: "", text: "— set default —" }));
      candidates.forEach(function (model) {
        sel.appendChild(K.el(ctx, "option", {
          value: model, text: model + (model === record.model ? " · default" : "")
        }));
      });
      if (record.model && candidates.indexOf(record.model) >= 0) sel.value = record.model;
      sel.addEventListener("click", function (ev) {
        if (ev && ev.stopPropagation) ev.stopPropagation();
      });
      sel.addEventListener("change", function (ev) {
        if (ev && ev.stopPropagation) ev.stopPropagation();
        if (sel.value) setDefaultModel(record.id, sel.value, sel);
      });
      wrap.appendChild(sel);
      return wrap;
    }

    function tickedSaved(record) {
      var ticked = state.selTicked || {};
      return savedIds(record).filter(function (model) { return !!ticked[model]; });
    }

    /* Curated / Free / Unmark write one subset of the saved list. The service
       refuses an id outside the list, so the page never filters a refusal away. */
    function applySelection(kind, record) {
      var picked = tickedSaved(record);
      if (!picked.length) {
        state.notice = "Tick at least one saved model first.";
        render();
        return;
      }
      var body = {};
      if (kind === "curated" || kind === "unmark") {
        body.curated = kind === "curated"
          ? union(curatedOf(record), picked)
          : without(curatedOf(record), picked);
      }
      if (kind === "free" || kind === "unmark") {
        body.free = kind === "free"
          ? union(freeOf(record), picked)
          : without(freeOf(record), picked);
      }
      state.busy = true;
      ctx.api.request("POST",
        "/settings/providers/" + encodeURIComponent(record.id) + "/selection", body,
        { headers: { "Idempotency-Key": "provider-sets-" + record.id + "-" + Date.now() } }
      ).then(function (res) {
        state.busy = false;
        if (!res || !res.ok) {
          state.notice = "Selection not saved: " + errorText(res);
          render();
          return;
        }
        state.selTicked = {};
        state.receipt = (kind === "unmark"
          ? "Removed " + picked.length + " " +
            ctx.dom.plural(picked.length, "model", "models") +
            " from " + record.id + "'s sets."
          : "Marked " + picked.length + " " +
            ctx.dom.plural(picked.length, "model", "models") + " " + kind +
            " for " + record.id + ".") +
          " Applies to the next run.";
        state.notice = null;
        reload();
      });
    }

    /* The model-list editor: a filter that states shown/total, a tick box per
       row, and the Curated / Free / Unmark / All actions over the saved list. */
    function selectionEditor(record) {
      var wrap = K.el(ctx, "div", { cls: "pf-model-catalog", "data-testid": "model-selection" });
      var tools = K.el(ctx, "div", { cls: "pf-model-tools" });
      var list = K.el(ctx, "div", { cls: "pf-model-list" });
      var all = savedIds(record);
      var filter = K.el(ctx, "input", {
        cls: "pf-input", type: "search", placeholder: "Filter the saved list",
        "aria-label": "Filter the saved models"
      });
      filter.value = state.selFilter || "";
      var count = K.el(ctx, "span", { cls: "pf-micro", "data-testid": "selection-count" });
      var shown = function () {
        var needle = trim(state.selFilter).toLowerCase();
        return all.filter(function (model) {
          return !needle || String(model).toLowerCase().indexOf(needle) >= 0;
        });
      };
      filter.addEventListener("input", function () {
        state.selFilter = filter.value;
        paint();
      });
      function paint() {
        var rows = shown();
        count.textContent = rows.length + " of " + all.length + " shown";
        list.textContent = "";
        if (!rows.length) {
          list.appendChild(K.el(ctx, "p", { cls: "pf-muted", text:
            all.length ? "No saved model matches the filter." : "No saved model list yet." }));
          return;
        }
        rows.forEach(function (model) {
          var box = K.el(ctx, "input", { type: "checkbox", cls: "pf-checkbox",
            "aria-label": "Tick " + model });
          box.checked = !!state.selTicked[model];
          box.addEventListener("change", function () {
            state.selTicked[model] = box.checked;
          });
          var line = K.el(ctx, "div", { cls: "pf-sel-row", "data-model": model }, [box]);
          line.appendChild(K.el(ctx, "code", { cls: "pf-truncate", text: model }));
          var marks = K.el(ctx, "span", { cls: "pf-sel-row__marks" });
          if (curatedOf(record).indexOf(model) >= 0) {
            marks.appendChild(K.el(ctx, "span", { cls: "pf-chip pf-chip--active", text: "curated" }));
          }
          if (freeOf(record).indexOf(model) >= 0) {
            marks.appendChild(K.el(ctx, "span", { cls: "pf-chip", text: "free" }));
          }
          if (model === record.model) {
            marks.appendChild(K.el(ctx, "span", { cls: "pf-chip pf-chip--active", text: "default" }));
          }
          line.appendChild(marks);
          var pick = K.button(ctx, "Set default", function () {
            setDefaultModel(record.id, model, pick);
          }, { ghost: true, ariaLabel: "Set " + model + " as default for " + record.id });
          line.appendChild(pick);
          list.appendChild(line);
        });
      }
      var curated = K.button(ctx, "Curated", function () { applySelection("curated", record); },
        { ghost: true, disabled: state.busy });
      ctx.dom.hint(curated, "Adds the ticked saved models to this record's curated set");
      var free = K.button(ctx, "Free", function () { applySelection("free", record); },
        { ghost: true, disabled: state.busy });
      ctx.dom.hint(free, "Marks the ticked models free, including ones the provider does not label");
      var unmark = K.button(ctx, "Unmark", function () { applySelection("unmark", record); },
        { ghost: true, disabled: state.busy });
      ctx.dom.hint(unmark, "Removes the ticked models from both sets; the saved list is untouched");
      var every = K.button(ctx, "All", function () {
        shown().forEach(function (model) { state.selTicked[model] = true; });
        paint();
      }, { ghost: true });
      ctx.dom.hint(every, "Ticks every model the filter shows; it writes nothing");
      tools.appendChild(filter);
      [count, curated, free, unmark, every].forEach(function (node) { tools.appendChild(node); });
      paint();
      wrap.appendChild(tools);
      wrap.appendChild(list);
      return wrap;
    }

    /* ---- provider form ------------------------------------------------- */

    function blankDraft(mode) {
      return {
        mode: mode || "catalog",
        editing: false,
        id: "",
        provider: "",
        display_name: "",
        base_url: "",
        api_protocol: "openai-chat",
        api_key_env: "",
        api_key: "",
        clear_key: false,
        key_required: true,
        model: "",
        models: [],
        fetched: null,
        hasStoredKey: false,
        envFallback: true,
        advanced: false,
        error: ""
      };
    }

    function draftFromRecord(record) {
      return {
        mode: "custom",
        editing: true,
        id: record.id,
        provider: record.provider || record.id,
        display_name: record.display_name || record.id,
        base_url: record.base_url || "",
        api_protocol: record.api_protocol || "openai-chat",
        api_key_env: record.api_key_env || "",
        api_key: "",
        clear_key: false,
        key_required: record.key_required !== false,
        model: record.model || "",
        models: copy(record.models || []),
        fetched: null,
        hasStoredKey: record.key_source === "stored",
        envFallback: true,
        advanced: false,
        error: ""
      };
    }

    function openAdd() {
      state.form = blankDraft("catalog");
      state.notice = null;
      state.fetchError = null;
      state.modelFilter = "";
      state.freeOnly = false;
      state.selFilter = "";
      state.selTicked = {};
      render();
    }

    function openEdit(id) {
      var record = providerById(id);
      if (!record) return;
      state.form = draftFromRecord(record);
      state.notice = null;
      state.fetchError = null;
      state.modelFilter = "";
      state.freeOnly = false;
      state.selFilter = "";
      state.selTicked = {};
      render();
    }

    function closeForm() {
      state.form = null;
      state.fetchError = null;
      state.notice = null;
      render();
    }

    function keyHint(draft) {
      var env = draft.api_key_env || "";
      if (draft.hasStoredKey) {
        return "A key is stored for this record. Leave the field blank to keep it.";
      }
      if (env) {
        return "Blank uses " + env + " from the daemon's environment.";
      }
      return "Blank leaves the provider without a key; a local endpoint may not need one.";
    }

    function keyField(draft) {
      var wrap = K.el(ctx, "div", { cls: "pf-secret" });
      var field = K.el(ctx, "input", {
        cls: "pf-input", type: "password", autocomplete: "new-password",
        "aria-label": "Provider API key",
        placeholder: draft.hasStoredKey ? "Stored key is kept" : "Paste the provider API key"
      });
      field.value = draft.api_key || "";
      field.addEventListener("input", function () {
        draft.api_key = field.value;
        if (field.value) draft.clear_key = false;
      });
      var reveal = K.button(ctx, "Show", function () {
        var showing = field.type === "text";
        field.type = showing ? "password" : "text";
        reveal.textContent = showing ? "Show" : "Hide";
        reveal.setAttribute("aria-label", showing ? "Show provider API key" : "Hide provider API key");
      }, { ghost: true, ariaLabel: "Show provider API key" });
      ctx.dom.hint(reveal, "Shows or hides the key you are typing; a stored key is never read back");
      wrap.appendChild(field);
      wrap.appendChild(reveal);
      var clear = null;
      if (draft.hasStoredKey) {
        clear = K.button(ctx, "Clear stored key", function () {
          draft.clear_key = true;
          draft.hasStoredKey = false;
          draft.api_key = "";
          render();
        }, { ghost: true });
        ctx.dom.hint(clear, "Removes the stored key on save; the environment fallback still applies");
      }
      return K.el(ctx, "div", { cls: "pf-stack pf-stack--tight" }, [
        K.field(ctx, "API key", wrap, keyHint(draft), draft.error === "api_key" ? draft.errorText : null),
        clear
      ]);
    }

    function catalogChoices(draft) {
      var rows = [{ value: "", label: "— choose a provider —" }];
      state.catalog.forEach(function (entry) {
        if (entry.configured && entry.id !== draft.id) return;
        rows.push({ value: entry.id, label: entry.label });
      });
      return rows;
    }

    function applyCatalog(id) {
      var entry = null;
      for (var i = 0; i < state.catalog.length; i += 1) {
        if (state.catalog[i].id === id) { entry = state.catalog[i]; break; }
      }
      if (!entry) return;
      state.form.provider = entry.id;
      state.form.id = entry.id;
      state.form.display_name = entry.label;
      state.form.base_url = entry.base_url || "";
      state.form.api_protocol = entry.protocol || "openai-chat";
      state.form.api_key_env = entry.api_key_env || "";
      state.form.key_required = entry.key_required !== false;
      render();
    }

    function switchMode(mode) {
      if (!state.form || state.form.mode === mode) return;
      state.form.mode = mode;
      if (mode === "custom" && !state.form.id) {
        state.form.provider = state.form.provider || "";
      }
      render();
    }

    function saveForm() {
      var draft = state.form;
      if (!draft) return;
      var id = trim(draft.id);
      var display = trim(draft.display_name);
      var base = trim(draft.base_url);
      var models = (draft.models || []).map(function (row) {
        var out = { id: trim(row.id), name: trim(row.name || row.id) };
        if (row.context_window) out.context_window = row.context_window;
        return out;
      }).filter(function (row) { return !!row.id; });
      var seen = {};
      for (var i = 0; i < models.length; i += 1) {
        if (seen[models[i].id]) { draft.error = "model ids must be unique"; draft.errorText = "Model " + models[i].id + " appears twice."; render(); return; }
        seen[models[i].id] = true;
      }
      if (!slug(id)) { draft.error = "id"; draft.errorText = "Provider id must be a lowercase slug, for example openrouter-inkling."; render(); return; }
      if (!display) { draft.error = "display_name"; draft.errorText = "A display name is required."; render(); return; }
      if (!baseUrlOk(base)) { draft.error = "base_url"; draft.errorText = "Base URL must be https://, or http:// on a loopback address."; render(); return; }
      if (draft.api_key_env && !envName(trim(draft.api_key_env))) { draft.error = "api_key_env"; draft.errorText = "Key variable must be UPPER_SNAKE_CASE."; render(); return; }
      if (draft.mode === "custom" && !draft.editing && models.length === 0) {
        draft.error = "models"; draft.errorText = "Add or fetch at least one model before saving."; render(); return;
      }
      var body = {
        id: id,
        provider: trim(draft.provider) || id,
        display_name: display,
        base_url: base,
        api_protocol: draft.api_protocol,
        api_key_env: trim(draft.api_key_env).toUpperCase(),
        key_required: !!draft.key_required,
        model: trim(draft.model),
        models: models
      };
      if (draft.api_key) body.api_key = draft.api_key;
      if (draft.clear_key) body.clear_key = true;
      state.busy = true;
      draft.error = "";
      var path = draft.editing ? "/settings/providers/" + encodeURIComponent(draft.id) : "/settings/providers";
      var method = draft.editing ? "PUT" : "POST";
      ctx.api.request(method, path, body, {
        headers: { "Idempotency-Key": "provider-" + id + "-" + Date.now() }
      }).then(function (res) {
        state.busy = false;
        if (!res || !res.ok) {
          draft.error = "record";
          draft.errorText = "Not saved: " + errorText(res);
          render();
          return;
        }
        state.receipt = (draft.editing ? "Provider " + id + " updated." : "Provider " + id + " added.") +
          " It applies to the next run.";
        state.form = null;
        reload();
      });
    }

    function fetchModels() {
      var draft = state.form;
      if (!draft) return;
      if (!baseUrlOk(draft.base_url)) {
        state.fetchError = "Enter a valid base URL first.";
        render();
        return;
      }
      state.fetching = true;
      state.fetchError = null;
      render();
      var body = {
        provider_id: draft.editing ? draft.id : "",
        base_url: trim(draft.base_url),
        api_protocol: draft.api_protocol,
        api_key: draft.api_key || "",
        api_key_env: trim(draft.api_key_env)
      };
      ctx.api.post("/settings/providers/discover", body, { timeoutMs: 20000 }).then(function (res) {
        state.fetching = false;
        if (!res || !res.ok) {
          state.fetchError = "Fetch failed: " + errorText(res);
          render();
          return;
        }
        var rows = (res.data && res.data.models) || [];
        draft.models = copy(rows);
        draft.fetched = copy(rows);
        if (!draft.model && rows.length) draft.model = rows[0].id;
        state.modelFilter = "";
        state.receipt = rows.length
          ? "Fetched " + rows.length + " " +
            ctx.dom.plural(rows.length, "model", "models") + " from " +
            res.data.url + ". Nothing is saved until Update list."
          : "The endpoint answered with no models; type a model id or save without one.";
        render();
      });
    }

    function visibleModels() {
      var draft = state.form;
      var rows = (draft && draft.models) || [];
      var filter = trim(state.modelFilter).toLowerCase();
      return rows.filter(function (row) {
        if (state.freeOnly) {
          var text = (row.id + " " + row.name).toLowerCase();
          if (text.indexOf(":free") < 0 && text.indexOf("free") < 0) return false;
        }
        if (!filter) return true;
        return (row.id + " " + row.name).toLowerCase().indexOf(filter) >= 0;
      });
    }

    function paintModelRows(container) {
      container.textContent = "";
      var draft = state.form;
      var rows = visibleModels();
      if (!rows.length) {
        container.appendChild(K.el(ctx, "p", { cls: "pf-muted", text:
          (draft.models || []).length ? "No model matches the filter." :
          "No models yet. Fetch the endpoint's list or add one by hand." }));
        return;
      }
      rows.forEach(function (row) {
        var index = draft.models.indexOf(row);
        var idInput = K.el(ctx, "input", { cls: "pf-input pf-input--mono", type: "text", value: row.id, "aria-label": "Model id" });
        idInput.addEventListener("input", function () { row.id = idInput.value; });
        var nameInput = K.el(ctx, "input", { cls: "pf-input", type: "text", value: row.name || "", "aria-label": "Model display name" });
        nameInput.addEventListener("input", function () { row.name = nameInput.value; });
        var up = K.button(ctx, "↑", function () {
          if (index <= 0) return;
          var swap = draft.models[index - 1];
          draft.models[index - 1] = row;
          draft.models[index] = swap;
          render();
        }, { ghost: true });
        ctx.dom.hint(up, "Move this model up");
        up.setAttribute("aria-label", "Move " + (row.id || "this model") + " up");
        var down = K.button(ctx, "↓", function () {
          if (index < 0 || index >= draft.models.length - 1) return;
          var swap = draft.models[index + 1];
          draft.models[index + 1] = row;
          draft.models[index] = swap;
          render();
        }, { ghost: true });
        ctx.dom.hint(down, "Move this model down");
        down.setAttribute("aria-label", "Move " + (row.id || "this model") + " down");
        var remove = K.button(ctx, "Delete", function () {
          draft.models.splice(index, 1);
          if (draft.model === row.id) draft.model = draft.models.length ? draft.models[0].id : "";
          render();
        }, { danger: true, ghost: true,
          ariaLabel: "Delete " + (row.id || "this model") });
        ctx.dom.hint(remove, "Removes the model from this curated list; it is not deleted upstream");
        var star = K.el(ctx, "button", {
          type: "button", cls: "pf-btn pf-btn--ghost pf-btn--icon",
          title: draft.model === row.id ? "This is the default model" : "Make this the default model",
          "aria-label": draft.model === row.id
            ? (row.id || "This model") + " is the default model"
            : "Make " + (row.id || "this model") + " the default model",
          text: draft.model === row.id ? "●" : "○"
        });
        star.addEventListener("click", function () { draft.model = row.id; render(); });
        container.appendChild(K.el(ctx, "div", { cls: "pf-model-row" }, [
          K.el(ctx, "span", { cls: "pf-model-row__grip", text: "⋮⋮" }),
          idInput, nameInput, star, up, down, remove
        ]));
      });
    }

    function modelCatalog(draft) {
      var wrap = K.el(ctx, "div", { cls: "pf-model-catalog" });
      var controls = K.el(ctx, "div", { cls: "pf-model-tools" });
      var filter = K.el(ctx, "input", {
        cls: "pf-input", type: "search", placeholder: "Filter by id or name",
        "aria-label": "Filter the model catalog"
      });
      filter.value = state.modelFilter;
      filter.addEventListener("input", function () {
        state.modelFilter = filter.value;
        paintModelRows(list);
      });
      var free = checkbox("Free only", state.freeOnly, function (checked) {
        state.freeOnly = checked;
        paintModelRows(list);
      }, "Matches ids or names containing free or :free");
      var count = K.el(ctx, "span", { cls: "pf-micro", text:
        visibleModels().length + " of " + (draft.models || []).length + " shown" });
      var add = K.button(ctx, "Add model", function () {
        draft.models.push({ id: "", name: "" });
        render();
      }, { ghost: true });
      var restore = K.button(ctx, "Restore defaults", function () {
        if (!draft.fetched) return;
        draft.models = copy(draft.fetched);
        draft.model = draft.models.length ? draft.models[0].id : "";
        render();
      }, { ghost: true, disabled: !draft.fetched });
      controls.appendChild(filter);
      controls.appendChild(free);
      controls.appendChild(count);
      controls.appendChild(add);
      controls.appendChild(restore);
      var list = K.el(ctx, "div", { cls: "pf-model-list" });
      paintModelRows(list);
      wrap.appendChild(controls);
      wrap.appendChild(list);
      return wrap;
    }

    function formView() {
      var draft = state.form;
      var children = [];
      var title = draft.editing ? "Edit " + (draft.display_name || draft.id) : "Add a model provider";
      var modeButtons = draft.editing ? null : K.el(ctx, "div", { cls: "pf-seg" }, [
        K.el(ctx, "button", {
          type: "button", cls: "pf-tab" + (draft.mode === "catalog" ? " pf-tab--active" : ""),
          text: "Third-party provider"
        }),
        K.el(ctx, "button", {
          type: "button", cls: "pf-tab" + (draft.mode === "custom" ? " pf-tab--active" : ""),
          text: "Custom model API"
        })
      ]);
      if (modeButtons) {
        modeButtons.childNodes.forEach(function (button, index) {
          button.addEventListener("click", function () { switchMode(index === 0 ? "catalog" : "custom"); });
        });
      }
      var head = K.el(ctx, "div", { cls: "pf-form__head" }, [K.el(ctx, "h3", { text: title }), modeButtons]);
      children.push(head);

      if (!draft.editing && draft.mode === "catalog") {
        var choice = select(catalogChoices(draft), draft.provider, function (value) {
          if (value) applyCatalog(value);
        });
        children.push(K.el(ctx, "p", { cls: "pf-muted", text:
          "Pick a catalog provider, or another endpoint the daemon already knows." }));
        children.push(K.el(ctx, "div", { cls: "pf-form__grid" }, [
          K.field(ctx, "Provider", choice, "The catalog fills the endpoint and protocol; you can change them below."),
          keyField(draft)
        ]));
        var advancedBody = K.el(ctx, "div", { cls: "pf-form__grid" }, [
          K.field(ctx, "Base URL", input("base_url", draft.base_url, { placeholder: "https://api.example.com/v1" }),
            "Only when the provider is not at its default endpoint."),
          K.field(ctx, "Default model", input("model", draft.model, { placeholder: "optional; routing can choose one" }),
            "Optional. A catalog entry may serve a whole catalog you fetch after saving.")
        ]);
        children.push(K.disclosure(ctx, { key: "provider-advanced", label: "Customized settings", body: advancedBody }));
      } else {
        children.push(K.el(ctx, "p", { cls: "pf-muted", text:
          "Relay, self-hosted, or an OpenAI/Messages-compatible endpoint. Editable after saving." }));
        var idNode = input("id", draft.id, { placeholder: "openrouter-inkling" });
        if (draft.editing) {
          idNode.disabled = true;
          idNode.setAttribute("title", "The provider id is the settings key and the credential reference; it cannot be renamed.");
        }
        children.push(K.el(ctx, "div", { cls: "pf-form__grid" }, [
          K.field(ctx, "Provider ID", idNode, "Lowercase slug; unique. This is the record's identity."),
          K.field(ctx, "Display name", input("display_name", draft.display_name, { placeholder: "OpenRouter Inkling" }),
            "How the provider is shown in this workflow."),
          K.field(ctx, "Base URL", input("base_url", draft.base_url, { placeholder: "https://gateway.example/v1" }),
            "JSON base. The Messages protocol appends /v1/messages."),
          K.field(ctx, "API protocol", select((state.protocols || FALLBACK_PROTOCOLS).map(function (row) {
            return { value: row.id, label: row.label };
          }), draft.api_protocol, function (value) { draft.api_protocol = value; render(); }),
            "What the endpoint speaks; it decides the request shape."),
          K.field(ctx, "Key variable", input("api_key_env", draft.api_key_env, { placeholder: "OPENROUTER_API_KEY" }),
            "Optional. Blank derives " + (trim(draft.id) ? trim(draft.id).toUpperCase().replace(/[^A-Z0-9]+/g, "_") + "_API_KEY" : "PROVIDER_API_KEY") + "."),
          K.field(ctx, "Key required", checkbox("This provider needs a key", draft.key_required, function (checked) {
            draft.key_required = checked;
          }, "Off for a local endpoint that accepts unauthenticated calls"), "When off, an empty key is a fact, not a warning.")
        ]));
        children.push(keyField(draft));
        var fetchRow = K.el(ctx, "div", { cls: "pf-row" });
        var fetchButton = K.button(ctx, state.fetching ? "Fetching…" : "Fetch available models", fetchModels, {
          primary: true, disabled: state.fetching
        });
        ctx.dom.hint(fetchButton, "Asks the endpoint for its model list; nothing is saved until you save the record");
        fetchRow.appendChild(fetchButton);
        if (state.fetchError) fetchRow.appendChild(K.el(ctx, "span", { cls: "pf-field__error", role: "alert", text: state.fetchError }));
        children.push(fetchRow);
        children.push(K.el(ctx, "div", { cls: "pf-form__section" }, [
          K.el(ctx, "h4", { text: "Customized model catalog" }),
          K.el(ctx, "p", { cls: "pf-muted", text:
            "Only these rows are offered. A fetched list is a draft until saved." }),
          modelCatalog(draft)
        ]));
        if (draft.editing) {
          var savedRecord = providerById(draft.id);
          children.push(K.el(ctx, "div", { cls: "pf-form__section" }, [
            K.el(ctx, "h4", { text: "Saved list: curated and free" }),
            K.el(ctx, "p", { cls: "pf-muted", text:
              "Both sets are saved model-list members; a model the next fetch stops publishing is dropped from them." }),
            savedRecord ? selectionEditor(savedRecord)
              : K.el(ctx, "p", { cls: "pf-muted", text: "Reload to read this record's saved list." })
          ]));
        }
      }

      if (draft.errorText) {
        children.push(K.el(ctx, "p", { cls: "pf-field__error", role: "alert", text: draft.errorText }));
      }
      var apply = K.button(ctx, state.busy ? "Saving…" : (draft.editing ? "Apply" : "Add provider"), saveForm, {
        primary: true, disabled: state.busy
      });
      ctx.dom.hint(apply, "Writes this record and its key; the key is never returned");
      var cancel = K.button(ctx, "Cancel", closeForm, { ghost: true });
      children.push(K.el(ctx, "div", { cls: "pf-form__actions" }, [cancel, apply]));
      return K.el(ctx, "section", { cls: "pf-form", "data-testid": "provider-form" }, children);
    }

    /* ---- providers view ------------------------------------------------ */

    function providerCard(record) {
      var key = K.el(ctx, "span", { cls: "pf-provider-card__key", "data-health": keyTone(record.key_state) }, [
        K.el(ctx, "span", { cls: "pf-dot", "data-tone": keyTone(record.key_state) }),
        K.el(ctx, "span", { text: record.key_state })
      ]);
      var edit = K.button(ctx, "Edit", function () { openEdit(record.id); }, { ghost: true });
      ctx.dom.hint(edit, "Opens this record: key, endpoint, protocol, and model list");
      var remove = K.button(ctx, "Delete", async function () {
        if (!(await PF.dialog.confirm({
          title: "Delete provider?",
          body: "Delete " + record.id + "? Its stored key is deleted with the record. "
            + "A bound route will ask before it is unbound.",
          confirmLabel: "Delete provider",
          danger: true
        }))) return;
        state.busy = true;
        ctx.api.request("DELETE", "/settings/providers/" + encodeURIComponent(record.id), null, {
          headers: { "Idempotency-Key": "provider-delete-" + record.id + "-" + Date.now() }
        }).then(async function (res) {
          if (res && res.status === 409) {
            var data = res.data || {};
            var detail = typeof data.detail === "object" ? data.detail.detail : data.detail;
            if (await PF.dialog.confirm({
              title: "Unbind and delete?",
              body: (detail || "This provider is bound.") + " Unbind its harnesses and delete it?",
              confirmLabel: "Unbind and delete",
              danger: true
            })) {
              return ctx.api.request("DELETE", "/settings/providers/" + encodeURIComponent(record.id) + "?force=1", null).then(finishDelete);
            }
          }
          return finishDelete(res);
        });
        function finishDelete(res) {
          state.busy = false;
          if (!res || !res.ok) {
            state.notice = "Not deleted: " + errorText(res);
            render();
            return;
          }
          state.receipt = "Provider " + record.id + " deleted.";
          state.notice = null;
          reload();
        }
      }, { danger: true });
      ctx.dom.hint(remove, "Deletes the record and its stored key; a bound record asks first");
      var sets = K.el(ctx, "div", { cls: "pf-model-sets" }, [
        pickerCell(record, "free"),
        pickerCell(record, "curated")
      ]);
      var defaultLine = K.el(ctx, "div", { cls: "pf-provider-card__meta" }, [
        K.el(ctx, "span", { text: "default " }),
        K.el(ctx, "code", { text: record.model || "not set" })
      ]);
      if (record.default_status === "not-in-list") {
        var stale = K.el(ctx, "span", { cls: "pf-chip", text: "not in saved list" });
        stale.setAttribute("title",
          "The saved list no longer carries this model; pick a default from Free or Curated.");
        defaultLine.appendChild(document.createTextNode(" "));
        defaultLine.appendChild(stale);
      }
      return K.el(ctx, "div", { cls: "pf-provider-card", "data-id": record.id }, [
        K.el(ctx, "div", { cls: "pf-provider-card__main" }, [
          K.el(ctx, "div", { cls: "pf-provider-card__name" }, [
            K.el(ctx, "b", { text: record.display_name }),
            K.el(ctx, "span", { cls: "pf-micro", text:
              record.id + (record.provider && record.provider !== record.id
                ? " · " + record.provider : "") })
          ]),
          K.el(ctx, "div", { cls: "pf-provider-card__meta", text:
            protocolLabel(record.api_protocol) + " · " + (record.base_url || "no endpoint"),
            /* C-06: the meta line clips in the narrow card layout; the full
             * text stays discoverable instead of being silently truncated. */
            title: protocolLabel(record.api_protocol) + " · " +
              (record.base_url || "no endpoint") }),
          defaultLine,
          sets
        ]),
        K.el(ctx, "div", { cls: "pf-provider-card__models", text:
          record.model_count + " model" + (record.model_count === 1 ? "" : "s") }),
        key,
        K.el(ctx, "div", { cls: "pf-provider-card__actions" }, [edit, remove])
      ]);
    }

    /* Part 382 — local engines: which runnable server and model the workflow
     * should ask for. Discovery is read-only; Use writes the shared selection
     * file that the sibling apps read. It never starts or installs an engine. */
    var localState = { report: null, error: null, loaded: false, busy: false };

    function localEnginesRegion() {
      var host = K.el(ctx, "div", { cls: "pf-provider-local" });
      var notice = K.el(ctx, "p", { cls: "pf-muted", text: "" });
      localState.notice = notice;

      function paint() {
        host.textContent = "";
        if (localState.error) {
          host.appendChild(K.el(ctx, "p", { cls: "pf-muted", text: localState.error }));
          return;
        }
        var report = localState.report || {};
        var engines = report.engines || [];
        var active = (report.selection && report.selection.active) || {};
        host.appendChild(K.el(ctx, "p", { cls: "pf-provider-local__active", text:
          active.engine
            ? "Workflow uses: " + active.engine + " · " + active.model +
              (active.context_window
                ? " · " + Math.round(Number(active.context_window) / 1024) + "K context"
                : " · context not published")
            : "Workflow uses: not selected — choose a model below" }));
        if (!engines.length) {
          host.appendChild(K.el(ctx, "p", { cls: "pf-muted", text: "No local engine was reported." }));
          return;
        }
        engines.forEach(function (row) {
          var line = K.el(ctx, "div", { cls: "pf-provider-local__row" }, [
            K.el(ctx, "b", { text: row.engine }),
            K.el(ctx, "span", { cls: "pf-muted", text: " " + row.base_url }),
            K.el(ctx, "span", { cls: "pf-micro", text:
              row.available ? row.model_count + " models" : "unavailable" })
          ]);
          if (row.available && row.models && row.models.length) {
            var picker = K.el(ctx, "select", { cls: "pf-select",
              "aria-label": "model served by " + row.engine,
              title: "Model served by " + row.engine });
            row.models.forEach(function (model) {
              var context = (row.model_contexts || {})[model];
              var label = model + (context
                ? " · " + Math.round(Number(context) / 1024) + "K context"
                : " · context not published");
              picker.appendChild(K.el(ctx, "option", { value: model, text: label }));
            });
            picker.setAttribute("title",
              "Model served by " + row.engine +
              " — the context window is the model's own, not a global assumption");
            line.appendChild(picker);
            var use = K.button(ctx, "Use", function () {
              localState.busy = true;
              ctx.api.post("/settings/providers/local-engines/use",
                           { engine: row.engine, model: picker.value,
                             base_url: row.base_url,
                             context_window:
                               (row.model_contexts || {})[picker.value] || null },
                           { timeoutMs: 5000 })
                .then(function (res) {
                  localState.busy = false;
                  if (!res || !res.ok) {
                    notice.textContent = "Could not save selection: " + errorText(res);
                    return;
                  }
                  localState.loaded = false;
                  loadLocalEngines();
                });
            }, { ariaLabel: "Use " + row.engine + " for the workflow" });
            ctx.dom.hint(use, "Use this engine and model for the workflow in every PeerForge app");
            line.appendChild(use);
          } else if (!row.available) {
            var reason = row.reason || "not running";
            var chip = K.el(ctx, "span", { cls: "pf-muted", text: reason });
            chip.setAttribute("title", reason);
            line.appendChild(chip);
          }
          host.appendChild(line);
        });
        host.appendChild(notice);
      }

      function loadLocalEngines() {
        if (localState.loaded) { paint(); return; }
        localState.loaded = true;
        host.textContent = "";
        host.appendChild(K.el(ctx, "p", { cls: "pf-muted", text: "Probing local engines…" }));
        K.get(ctx, "/settings/providers/local-engines").then(function (res) {
          if (!res || !res.ok) {
            localState.error = "Discovery failed: " + errorText(res);
          } else {
            localState.report = res.data || {};
            localState.error = null;
          }
          paint();
        });
      }

      loadLocalEngines();
      return K.region(ctx, {
        key: "local-engines",
        label: "LOCAL ENGINES",
        count: "",
        purpose: "Engine and model this workflow asks for. Shared by all five apps; Use writes the selection file.",
        body: host,
        footer: "Discovery is read-only. No engine is installed or started from this page."
      });
    }

    function providersView() {
      if (state.errors.providers && !state.providers.length) {
        return K.error(ctx, state.errors.providers, "/settings/providers", reload);
      }
      var records = state.providers || [];
      var add = K.button(ctx, state.form ? "Close form" : "Add provider", function () {
        if (state.form) closeForm(); else openAdd();
      }, { primary: !state.form });
      ctx.dom.hint(add, "Adds a provider record and its key; the key is never shown again");
      var reloadButton = K.button(ctx, "Reload", function () { reload(); }, { ghost: true });
      ctx.dom.hint(reloadButton, "Reads the records again; it writes nothing");
      var body;
      if (state.form) {
        body = formView();
      } else if (!records.length) {
        body = K.empty(ctx, "No provider records yet. Add one to bind a harness to an endpoint and model.");
      } else {
        body = K.el(ctx, "div", { cls: "pf-provider-list" }, records.map(providerCard));
      }
      return K.el(ctx, "div", { cls: "pf-stack" }, [
        localEnginesRegion(),
        K.region(ctx, {
          key: "provider-records",
          label: "PROVIDERS",
          count: records.length + (records.length === 1 ? " record" : " records"),
          purpose: "Every endpoint this workflow can route to. A key is stored write-only; presence is shown, the value never is.",
          actions: [add, reloadButton],
          body: body,
          footer: "A stored key lives in the daemon's state directory with mode 0600. A key exported in another shell reads as missing here."
        })
      ]);
    }

    /* ---- routing view -------------------------------------------------- */

    function routeFor(harness) {
      if (state.routeDraft[harness]) return state.routeDraft[harness];
      var mapping = state.mappings[harness];
      var status = statusOf(harness) || {};
      state.routeDraft[harness] = {
        provider_id: mapping ? mapping.provider_id : "",
        model_id: mapping ? mapping.model_id : (status.route_model || status.declared_endpoint || ""),
        enabled: mapping ? mapping.enabled !== false : (status.enabled !== false),
        bound: !!mapping
      };
      return state.routeDraft[harness];
    }

    function saveRoute(harness, body, doneText) {
      state.busy = true;
      var payload = {
        provider_id: body.provider_id || "",
        model_id: body.model_id || "",
        enabled: body.enabled !== false
      };
      return ctx.api.request("PUT", "/settings/mappings/" + encodeURIComponent(harness), payload, {
        headers: { "Idempotency-Key": "route-" + harness + "-" + Date.now() }
      }).then(function (res) {
        state.busy = false;
        if (!res || !res.ok) {
          state.notice = "Route for " + harness + " was not saved: " + errorText(res);
          render();
          return false;
        }
        state.receipt = doneText;
        state.notice = null;
        delete state.routeDraft[harness];
        reload();
        return true;
      });
    }

    function unbindRoute(harness) {
      state.busy = true;
      ctx.api.request("DELETE", "/settings/mappings/" + encodeURIComponent(harness), null).then(function (res) {
        state.busy = false;
        if (!res || !res.ok) {
          state.notice = "Unbind failed: " + errorText(res);
          render();
          return;
        }
        state.receipt = harness + " is back on its configured default.";
        state.notice = null;
        delete state.routeDraft[harness];
        reload();
      });
    }

    var datalists = {};

    function modelsDatalist(providerId) {
      var id = "pf-models-" + providerId;
      var existing = datalists[id];
      if (existing && existing.parentNode) existing.parentNode.removeChild(existing);
      var list = K.el(ctx, "datalist", { id: id }, modelsOf(providerId).map(function (row) {
        return K.el(ctx, "option", { value: row.id, label: row.name || row.id });
      }));
      (ctx.doc.body || ctx.doc.documentElement).appendChild(list);
      datalists[id] = list;
      return id;
    }

    function routeRow(harness) {
      var draft = routeFor(harness);
      var status = statusOf(harness) || {};
      var providerOptions = [{ value: "", label: "— config default —" }].concat(state.providers.map(function (row) {
        return { value: row.id, label: row.display_name };
      }));
      /* The model must come from the provider's confirmed list, not be retyped:
         a record's saved models are what the endpoint actually publishes. The
         cell swaps to a picker as soon as a provider with a saved list is
         chosen, and stays a free-text field (with its datalist) otherwise, so an
         endpoint that publishes nothing can still be routed by hand. */
      function modelOptions(providerId, current) {
        var rows = modelsOf(providerId);
        var options = rows.map(function (row) {
          return { value: row.id, label: row.name && row.name !== row.id
                   ? row.id + " · " + row.name : row.id };
        });
        if (current && !rows.some(function (row) { return row.id === current; })) {
          options.push({ value: current, label: current + " (not in the saved list)" });
        }
        return options;
      }
      var modelCell = K.el(ctx, "td");
      function renderModelPicker() {
        Array.prototype.slice.call(modelCell.childNodes).forEach(function (node) {
          modelCell.removeChild(node);
        });
        var rows = modelsOf(draft.provider_id);
        var field;
        if (rows.length) {
          field = select([{ value: "", label: "— pick a model —" }]
            .concat(modelOptions(draft.provider_id, draft.model_id)),
            draft.model_id || "", function (value) { draft.model_id = value; },
            "Model for " + harness);
          ctx.dom.hint(field, "Only the models saved on this record are offered");
        } else {
          field = K.el(ctx, "input", {
            cls: "pf-input", type: "text", value: draft.model_id || "",
            placeholder: status.declared_endpoint || "model id",
            "aria-label": "Model for " + harness,
            list: draft.provider_id ? modelsDatalist(draft.provider_id) : null
          });
          field.addEventListener("input", function () { draft.model_id = field.value; });
        }
        modelCell.appendChild(field);
      }
      renderModelPicker();
      var provider = select(providerOptions, draft.provider_id, function (value) {
        draft.provider_id = value;
        var record = providerById(value);
        var rows = modelsOf(value);
        if (rows.length) {
          // Follow the record's default, then its first row: the picker must
          // never show a model the endpoint does not publish.
          draft.model_id = (record && record.model) || rows[0].id || "";
        } else if (!draft.model_id && record) {
          draft.model_id = record.model || "";
        }
        renderModelPicker();
      }, "Provider for " + harness);
      var enabled = K.el(ctx, "input", { type: "checkbox", cls: "pf-checkbox", "aria-label": "Enable " + harness });
      enabled.checked = draft.enabled !== false;
      enabled.addEventListener("change", function () {
        draft.enabled = enabled.checked;
        saveRoute(harness, draft, harness + (enabled.checked ? " enabled." : " disabled."));
      });
      var save = K.button(ctx, "Save", function () {
        saveRoute(harness, draft, "Route saved for " + harness + ". It applies to the next run.");
      }, { primary: true, ghost: false, disabled: state.busy,
        ariaLabel: "Save route for " + harness });
      ctx.dom.hint(save, "Routes this harness; changes cost and model, not verification");
      var unbind = K.button(ctx, "Unbind", async function () {
        if (!(await PF.dialog.confirm({
          title: "Unbind harness?",
          body: "Unbind " + harness + " and use its configured default?",
          confirmLabel: "Unbind",
          danger: true
        }))) return;
        unbindRoute(harness);
      }, { ghost: true, disabled: !draft.bound, ariaLabel: "Unbind " + harness });
      ctx.dom.hint(unbind, "Removes the mapping; the harness returns to its config entry");
      var key = K.el(ctx, "span", { cls: "pf-provider-card__key", "data-health": keyTone(status.key_state) }, [
        K.el(ctx, "span", { cls: "pf-dot", "data-tone": keyTone(status.key_state) }),
        K.el(ctx, "span", { text: status.key_state || "—" })
      ]);
      var stateBadge = K.badge(ctx, status.schedulable ? "ready" : "blocked",
        status.schedulable ? "ok" : "danger");
      if (status.last_error) stateBadge.setAttribute("title", status.last_error);
      var taskTreeRoles = (status.task_tree_roles
        || ((state.status && state.status.task_tree && state.status.task_tree.by_harness)
            ? state.status.task_tree.by_harness[harness] : []) || []);
      var roleCell = K.el(ctx, "td", null, [
        K.el(ctx, "span", { cls: "pf-role-route", "data-role": "tasktree-role",
          "data-harness": harness,
          text: taskTreeRoles.length ? taskTreeRoles.join(", ") : "—" }),
        taskTreeRoles.length ? K.el(ctx, "a", { cls: "pf-set-connections",
          href: "#/settings/agents", text: " roles",
          title: "Edit Task Tree lead/helper role slots in Settings Agents" }) : null
      ]);
      return K.el(ctx, "tr", { "data-testid": "routing-row", "data-id": harness }, [
        K.el(ctx, "td", null, [
          K.el(ctx, "span", { cls: "pf-cell__name", text: harness }),
          K.el(ctx, "span", { cls: "pf-cell__sub" }, [
            K.el(ctx, "span", { text: draft.bound ? "mapped · " : "config default · " }),
            stateBadge
          ])
        ]),
        K.el(ctx, "td", null, [enabled]),
        K.el(ctx, "td", null, [provider]),
        modelCell,
        roleCell,
        K.el(ctx, "td", null, [key]),
        K.el(ctx, "td", null, [save, unbind])
      ]);
    }

    function routingTable() {
      var rows = Object.keys((state.status && state.status.statuses) || {}).sort();
      if (!rows.length) {
        return K.empty(ctx, "No harnesses are configured. Add an agent record, then reload.");
      }
      var head = K.el(ctx, "tr", null, [
        K.el(ctx, "th", { scope: "col", text: "Harness" }),
        K.el(ctx, "th", { scope: "col", text: "On" }),
        K.el(ctx, "th", { scope: "col", text: "Provider" }),
        K.el(ctx, "th", { scope: "col", text: "Model" }),
        K.el(ctx, "th", { scope: "col", text: "Task Tree role" }),
        K.el(ctx, "th", { scope: "col", text: "Key" }),
        K.el(ctx, "th", { scope: "col", text: "" })
      ]);
      var body = K.el(ctx, "tbody");
      rows.forEach(function (harness) { body.appendChild(routeRow(harness)); });
      return K.el(ctx, "div", { cls: "pf-table-scroll" }, [
        K.el(ctx, "table", { cls: "pf-table pf-route-table" }, [
          K.el(ctx, "caption", { cls: "pf-visually-hidden", text: "Provider routing per harness" }),
          K.el(ctx, "thead", null, head),
          body
        ])
      ]);
    }

    function routingView() {
      if (state.errors.status && !state.status) {
        return K.error(ctx, state.errors.status, "/settings/harness-status", reload);
      }
      if (!state.status) return K.loading(ctx, "Reading routes…");
      var useAll = K.button(ctx, "Use same for all", async function () {
        var first = state.providers[0];
        if (!first) { state.notice = "Add a provider before applying one route to every harness."; render(); return; }
        if (!(await PF.dialog.confirm({
          title: "Route every harness?",
          body: "Route every harness to " + first.display_name + "?",
          confirmLabel: "Route all",
          danger: false
        }))) return;
        var mappings = {};
        Object.keys(state.status.statuses || {}).forEach(function (harness) {
          var model = first.model || ((first.models[0] || {}).id) || "";
          mappings[harness] = { provider_id: first.id, model_id: model, enabled: true };
        });
        state.busy = true;
        ctx.api.request("PUT", "/settings/mappings", { mappings: mappings }, {
          headers: { "Idempotency-Key": "routes-batch-" + Date.now() }
        }).then(function (res) {
          state.busy = false;
          if (!res || !res.ok) { state.notice = "Batch not saved: " + errorText(res); render(); return; }
          state.receipt = "Routes saved for " + Object.keys(mappings).length + " harnesses.";
          state.notice = null;
          reload();
        });
      }, { ghost: true });
      ctx.dom.hint(useAll, "Applies the first provider to every harness; each row still shows its source");
      var providersLink = K.button(ctx, "Add provider", function () {
        state.tab = "providers";
        ctx.navigate("settings", "providers", { tab: "providers" });
        openAdd();
      }, { ghost: true });
      return K.region(ctx, {
        key: "provider-routing",
        label: "ROUTING",
        count: (state.status.total || 0) + " harnesses",
        purpose: "Which provider and model each harness uses. Disable a harness here; unbind it to return to its config entry.",
        actions: [providersLink, useAll],
        body: K.el(ctx, "div", { cls: "pf-stack" }, [
          routingTable(),
          K.el(ctx, "p", { cls: "pf-region__footer", text:
        "A route applies when the run starts. Config keeps the canonical agent entry; the mapping supplies endpoint, model, protocol and key." })
        ])
      });
    }

    /* ---- checks view --------------------------------------------------- */

    function checksView() {
      if (state.errors.checks) {
        return K.error(ctx, state.errors.checks, "/preflight", function () {
          delete state.errors.checks; loadChecks().then(render);
        });
      }
      if (!state.checks) return K.loading(ctx, "Reading preflight checks…");
      var rows = state.checks.map(function (c) {
        return {
          check: c.check || "—",
          scope: c.scope || "—",
          result: c.result || "unknown",
          reason: c.reason || "—",
          action: c.action || ""
        };
      });
      var body = rows.length
        ? K.table(ctx, [
            { key: "check", label: "Check" },
            { key: "scope", label: "Scope" },
            { key: "result", label: "Result", node: function (r) {
                return K.el(ctx, "span", { cls: "pf-providers__state", "data-result": r.result, text: r.result });
              } },
            { key: "reason", label: "Reason" },
            { key: "action", label: "Action" }
          ], rows, { caption: "Preflight checks" })
        : K.empty(ctx, "No checks were returned. Run preflight to read readiness again.");
      var run = K.button(ctx, "Run preflight", function () { delete state.checks; delete state.errors.checks; loadChecks().then(render); });
      ctx.dom.hint(run, "Checks readiness again; nothing is changed by checking");
      return K.region(ctx, {
        key: "provider-checks",
        label: "CHECKS",
        count: rows.length + (rows.length === 1 ? " check" : " checks"),
        purpose: "Why a run will or will not start. A check writes nothing.",
        actions: [run],
        body: body,
        footer: "A result of unknown is never shown as pass."
      });
    }

    /* ---- render -------------------------------------------------------- */

    function render() {
      var tab = tabOf();
      if (state.form) tab = "providers";
      var view = tab === "routing" ? routingView() : tab === "checks" ? checksView() : providersView();
      var tabs = K.el(ctx, "div", { cls: "pf-providers__tabs", role: "tablist" }, TABS.map(function (id) {
        var button = K.el(ctx, "button", {
          type: "button", role: "tab",
          cls: "pf-tab" + (tab === id ? " pf-tab--active" : ""),
          "aria-selected": tab === id ? "true" : "false",
          "tabindex": tab === id ? "0" : "-1",
          text: TAB_LABEL[id]
        });
        button.addEventListener("click", function () {
          state.tab = id;
          if (id !== "providers") state.form = null;
          ctx.navigate("settings", "providers", { tab: id });
          render();
        });
        return button;
      }));
      ctx.dom.on(tabs, "keydown", function (event) {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        if (!event.target || event.target.getAttribute("role") !== "tab") return;
        var index = TABS.indexOf(tab);
        if (index < 0) index = 0;
        var next = -1;
        if (event.key === "ArrowRight" || event.key === "ArrowDown") {
          next = (index + 1) % TABS.length;
        } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
          next = (index - 1 + TABS.length) % TABS.length;
        } else if (event.key === "Home") {
          next = 0;
        } else if (event.key === "End") {
          next = TABS.length - 1;
        }
        if (next < 0) return;
        event.preventDefault();
        var id = TABS[next];
        state.tab = id;
        if (id !== "providers") state.form = null;
        ctx.navigate("settings", "providers", { tab: id });
        render();
      });
      var summary = K.el(ctx, "p", { cls: "pf-muted", text:
        state.providers.length + " " +
        ctx.dom.plural(state.providers.length, "provider record", "provider records") +
        " · " +
        ((state.status && state.status.routable) || 0) + "/" +
        ((state.status && state.status.total) || 0) + " harnesses routable" });
      var children = [tabs, summary, view];
      var notice = noticeLine();
      var receipt = receiptLine();
      if (notice) children.push(notice);
      if (receipt) children.push(receipt);
      ctx.dom.mount(host, K.el(ctx, "div", { cls: "pf-stack" }, children));
    }

    function load() {
      state.loading = true;
      Promise.all([loadProviders(), loadStatus(), loadMappings()]).then(function () {
        state.loading = false;
        render();
        loadChecks().then(render);
      });
    }

    render();
    load();

    return {
      update: function (nextRoute) { route = nextRoute; render(); },
      unmount: function () { /* no timers; the shell owns polling */ }
    };
  }

  PF.components = PF.components || {};
  PF.components.providers = { create: create };
})(typeof window !== "undefined" ? window : globalThis);
