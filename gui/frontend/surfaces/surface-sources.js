/* PeerForge Adverge — Part 347 §347.6 — the Sources surface (INV-5040).
 *
 * Three sub-views, one object: a reference collection that outlives a run.
 *
 *   #/sources/library   Mine (editable) | Discovered (read-only projection)
 *   #/sources/add       the ingest component at full width
 *   #/sources/patterns  what the extractor produced, with a Promote action
 *
 * The surface never submits a run. Attaching references happens in the Work
 * composer, which owns the picker; the library's "Add to Work" hands the
 * selection over through `pf.work.pendingSources` and navigates, so the two
 * surfaces do not need a shared parent object.
 *
 * Every region follows §347.3: noun-phrase header with a count, one purpose
 * sentence, a table with at most six columns at rest, and a provenance rule.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  var PAGE_SIZE = 50;
  var PENDING_KEY = "pf.work.pendingSources";

  function arr(data, keys) {
    if (Array.isArray(data)) return data;
    if (!data || typeof data !== "object") return [];
    var names = keys || ["items", "sources", "results", "data"];
    for (var i = 0; i < names.length; i += 1) {
      if (Array.isArray(data[names[i]])) return data[names[i]];
    }
    return [];
  }

  function usedInText(value) {
    if (Array.isArray(value)) {
      return value.length ? String(value.length) : "0";
    }
    if (typeof value === "number") return String(value);
    return "—";
  }

  /* A page that renders its text with JavaScript stores fine and reads as
   * nothing. The row says so instead of showing a green "ready" over an empty
   * digest (INV-5055: unknown is never rendered as a measured success). */
  function noText(row) {
    return !!(row && row.extract && row.extract.chars === 0);
  }

  function pct(value) {
    var n = Number(value);
    if (!isFinite(n)) return "—";
    return (n <= 1 ? Math.round(n * 100) : Math.round(n)) + "%";
  }

  function mount(host, ctx) {
    var alive = true;
    var route = ctx.route;
    var state = {
      sub: "library",
      tab: "mine",
      library: "loading",
      items: [],
      libraryError: null,
      discovered: "idle",
      discoveredItems: [],
      discoveredError: null,
      showColumns: false,
      originColumn: false,
      selectedId: null,
      filters: { kind: "", status: "", q: "" },
      quickError: "",
      notice: null,
      patterns: { status: "idle", sourceId: null, items: [], error: null },
      patternSources: []
    };

    function subOf(nextRoute) {
      var sub = nextRoute && nextRoute.sub ? nextRoute.sub : "library";
      return ["library", "add", "patterns"].indexOf(sub) >= 0 ? sub : "library";
    }

    function query(filters) {
      var parts = ["page_size=" + PAGE_SIZE];
      if (filters.kind) parts.push("kind=" + encodeURIComponent(filters.kind));
      if (filters.status) parts.push("status=" + encodeURIComponent(filters.status));
      if (filters.q) parts.push("q=" + encodeURIComponent(filters.q));
      return "/sources?" + parts.join("&");
    }

    /* ---- data ------------------------------------------------------- */

    function loadLibrary() {
      state.library = "loading";
      render();
      K.get(ctx, query(state.filters)).then(function (res) {
        if (!alive) return;
        if (!res.ok) {
          state.library = "error";
          state.libraryError = res;
        } else {
          state.items = arr(res.data, ["items", "sources", "results"]);
          state.library = state.items.length ? "ready" : "empty";
          state.libraryError = null;
        }
        render();
      });
    }

    function loadDiscovered() {
      state.discovered = "loading";
      render();
      K.get(ctx, "/sources/discovered?limit=50").then(function (res) {
        if (!alive) return;
        state.discovered = res.ok ? "ready" : "error";
        state.discoveredError = res.ok ? null : res;
        state.discoveredItems = res.ok ? arr(res.data, ["items", "discovered", "results"]) : [];
        if (res.ok && !state.discoveredItems.length) state.discovered = "empty";
        render();
      });
    }

    function loadPatterns(sourceId) {
      state.patterns.status = "loading";
      state.patterns.error = null;
      render();
      var target = sourceId || state.patterns.sourceId;
      if (!target) {
        K.get(ctx, "/sources?status=ready&page_size=50").then(function (res) {
          if (!alive) return;
          state.patternSources = res.ok ? arr(res.data, ["items", "sources", "results"]) : [];
          if (!state.patternSources.length) {
            state.patterns.status = res.ok ? "empty" : "error";
            state.patterns.error = res.ok ? null : res;
            render();
            return;
          }
          loadPatterns(state.patternSources[0].id);
        });
        return;
      }
      state.patterns.sourceId = target;
      K.get(ctx, "/sources/" + encodeURIComponent(target) + "/patterns?page_size=100").then(function (res) {
        if (!alive) return;
        state.patterns.status = res.ok ? "ready" : "error";
        state.patterns.error = res.ok ? null : res;
        state.patterns.items = res.ok ? arr(res.data, ["patterns", "items", "results"]) : [];
        if (res.ok && !state.patterns.items.length) state.patterns.status = "empty";
        render();
      });
    }

    async function removeItem(item) {
      if (!item) return;
      var label = item.title || item.name || item.id;
      if (!(await PF.dialog.confirm({
        title: "Delete source?",
        body: "Delete “" + label + "”? Runs that already used it keep their copy.",
        confirmLabel: "Delete source",
        danger: true
      }))) return;
      state.notice = "Deleting " + label + "…";
      render();
      ctx.api.request("DELETE", "/sources/" + encodeURIComponent(item.id), null)
        .then(function (res) {
          if (!alive) return;
          if (!res.ok) {
            state.notice = "Delete failed (" + (res.status || res.error) + ").";
            render();
            return;
          }
          state.selectedId = null;
          state.notice = "Deleted " + label + ".";
          loadLibrary();
        });
    }

    function addToWork(item) {
      if (!item || !item.id) return;
      try {
        global.sessionStorage.setItem(PENDING_KEY, JSON.stringify([item.id]));
      } catch (ignored) { /* the composer simply starts with nothing selected */ }
      var mode = "swarm_convergence";
      try {
        var raw = global.localStorage ? global.localStorage.getItem("pf.preferences") : null;
        var prefs = raw ? JSON.parse(raw) : {};
        if (prefs && typeof prefs.defaultMode === "string") mode = prefs.defaultMode;
      } catch (ignored) { /* the default is safe */ }
      ctx.navigate("work", mode);
    }

    /* ---- library ----------------------------------------------------- */

    function tabBar() {
      var buttons = [["mine", "Mine"], ["discovered", "Discovered"]].map(function (pair) {
        var node = K.button(ctx, pair[1], function () {
          state.tab = pair[0];
          if (pair[0] === "discovered" && state.discovered === "idle") loadDiscovered();
          render();
        }, { ghost: state.tab !== pair[0], primary: state.tab === pair[0] });
        node.setAttribute("aria-pressed", state.tab === pair[0] ? "true" : "false");
        return node;
      });
      return K.el(ctx, "div", { cls: "pf-lanes", role: "group", "aria-label": "Reference set" }, buttons);
    }

    function filtersRow() {
      var kind = K.el(ctx, "select", { cls: "pf-select", "aria-label": "Filter by kind" }, [
        K.el(ctx, "option", { value: "", text: "All kinds" }),
        K.el(ctx, "option", { value: "file", text: "Files" }),
        K.el(ctx, "option", { value: "image", text: "Images" }),
        K.el(ctx, "option", { value: "link", text: "Links" }),
        K.el(ctx, "option", { value: "text", text: "Text" })
      ]);
      kind.value = state.filters.kind;
      ctx.dom.on(kind, "change", function () { state.filters.kind = kind.value; loadLibrary(); });

      var status = K.el(ctx, "select", { cls: "pf-select", "aria-label": "Filter by status" }, [
        K.el(ctx, "option", { value: "", text: "All statuses" }),
        K.el(ctx, "option", { value: "ready", text: "Ready" }),
        K.el(ctx, "option", { value: "discovered", text: "Discovered" })
      ]);
      status.value = state.filters.status;
      ctx.dom.on(status, "change", function () { state.filters.status = status.value; loadLibrary(); });

      var search = K.el(ctx, "input", {
        type: "search",
        cls: "pf-input",
        placeholder: "Search names and titles",
        "aria-label": "Search references"
      });
      search.value = state.filters.q;
      ctx.dom.on(search, "change", function () { state.filters.q = search.value; loadLibrary(); });

      return K.el(ctx, "div", { cls: "pf-filters" }, [kind, status, search]);
    }

    function columnsFor(rows) {
      var base = [
        { key: "name", label: "Name", format: function (row) { return row.title || row.name || row.id; } },
        { key: "kind", label: "Kind" },
        { key: "status", label: "Status", node: function (row) {
            var zero = noText(row);
            return K.el(ctx, "span", { cls: "pf-row" }, [
              K.badge(ctx, row.status || "unknown", zero ? "warn" : K.statusKind(row.status)),
              zero ? K.el(ctx, "span", { cls: "pf-dim", text: "no text" }) : null
            ]);
          } },
        { key: "added", label: "Added", format: function (row) { return K.fmtTime(row.added_at || row.addedAt); } },
        { key: "used", label: "Used in", format: function (row) { return usedInText(row.used_in_runs || row.usedIn); } }
      ];
      if (!state.showColumns) return base;
      return base.concat([
        { key: "tags", label: "Tags", format: function (row) {
          return Array.isArray(row.tags) && row.tags.length ? row.tags.join(", ") : "—";
        } },
        { key: "bytes", label: "Size", format: function (row) {
          return row.bytes === undefined || row.bytes === null ? "—" : K.fmtNumber(row.bytes);
        } },
        { key: "chars", label: "Chars", format: function (row) {
          var extract = row.extract || {};
          return extract.chars === undefined ? "—" : K.fmtNumber(extract.chars);
        } },
        { key: "patterns", label: "Patterns", format: function (row) {
          var extract = row.extract || {};
          return extract.patterns === undefined ? "—" : K.fmtNumber(extract.patterns);
        } }
      ]);
    }

    /* The unified source-intake contract (cross-app, 2026-11-22): the add
     * affordance and its first field sit ABOVE the list, not below it and not
     * on a separate route. The full ingest component remains one click away
     * for files, images and pasted text; a link is the common case and gets a
     * one-line composer here. The server is authoritative: a private address
     * or a bad scheme is reported in place, never dropped. */
    function quickAddRegion() {
      var input = K.el(ctx, "input", {
        type: "url",
        cls: "pf-input",
        placeholder: "https://lab.example.edu/join",
        "aria-label": "URL of the reference to add",
        "data-testid": "sources-quick-url"
      });
      var status = K.el(ctx, "p", {
        cls: state.quickError ? "pf-field__error" : "pf-dim",
        role: state.quickError ? "alert" : "status",
        "data-testid": "sources-quick-status",
        text: state.quickError || "http(s) only. Nothing is fetched until a run reads it."
      });
      var add = K.button(ctx, "Add link", function () {
        var url = String(input.value || "").trim();
        if (!/^https?:\/\//i.test(url)) {
          state.quickError = "Enter a full http(s) URL.";
          status.textContent = state.quickError;
          status.className = "pf-field__error";
          status.setAttribute("role", "alert");
          input.setAttribute("aria-invalid", "true");
          input.focus();
          return;
        }
        state.quickError = "";
        input.removeAttribute("aria-invalid");
        add.disabled = true;
        status.className = "pf-dim";
        status.setAttribute("role", "status");
        status.textContent = "Adding…";
        ctx.api.post("/sources/links", { urls: [url], fetch: false, force: false })
          .then(function (res) {
            if (!alive) return;
            add.disabled = false;
            var data = res && res.ok ? res.data : null;
            var rejected = data && Array.isArray(data.rejected) ? data.rejected : [];
            var stored = data && Array.isArray(data.stored) ? data.stored : [];
            if (!res || !res.ok) {
              state.quickError = "Request failed (" + ((res && (res.status || res.error)) || "network") + ").";
            } else if (rejected.length) {
              state.quickError = rejected[0].reason || "The server refused that URL.";
            } else if (stored.length && stored[0].duplicate) {
              state.notice = "That link is already in the library.";
              input.value = "";
            } else {
              state.notice = "Added. It is available to the next run.";
              input.value = "";
            }
            if (state.quickError) {
              status.textContent = state.quickError;
              status.className = "pf-field__error";
              status.setAttribute("role", "alert");
              input.setAttribute("aria-invalid", "true");
              input.focus();
              return;
            }
            loadLibrary();
          });
      }, { primary: true });
      ctx.dom.on(input, "keydown", function (event) {
        if (event.key === "Enter") { event.preventDefault(); add.click(); }
      });
      var more = K.button(ctx, "Files, images or text…", function () {
        ctx.navigate("sources", "add");
      }, { ghost: true });
      return K.region(ctx, {
        key: "sources-quick-add",
        label: "ADD A SOURCE",
        count: "above the list",
        purpose: "Paste one link and add it here, or open the full composer for a file, an image or text.",
        body: K.el(ctx, "div", { cls: "pf-stack" }, [
          K.el(ctx, "div", { cls: "pf-row" }, [input, add, more]),
          status
        ])
      });
    }

    function libraryRegion() {
      if (state.library === "loading") return K.loading(ctx, "Reading the reference library…");
      if (state.library === "error") {
        return K.error(ctx, state.libraryError, query(state.filters), loadLibrary);
      }
      if (state.library === "empty") {
        return K.empty(ctx,
          "No references yet. Add a file, an image, a link, or paste text — runs read these before generating.",
          "Add references", function () { ctx.navigate("sources", "add"); });
      }

      var columnsToggle = K.button(ctx,
        state.showColumns ? "Columns (4 shown)" : "Columns (4 hidden)",
        function () { state.showColumns = !state.showColumns; render(); }, { ghost: true });

      var body = K.table(ctx, columnsFor(state.items), state.items, {
        caption: "My references",
        rowTestId: "source-row",
        dense: true,
        onRowClick: function (row) {
          state.selectedId = row.id;
          render();
        }
      });

      return K.region(ctx, {
        key: "library-mine",
        label: "MY REFERENCES",
        count: state.items.length + (state.items.length === 1 ? " item" : " items"),
        purpose: "The agents read these before they generate. Anything here is available to every run.",
        actions: [
          K.button(ctx, "Add references", function () { ctx.navigate("sources", "add"); }, { primary: true }),
          columnsToggle
        ],
        body: body,
        footer: "Deletion keeps a copy for any run that already used an item."
      });
    }

    function detailRegion() {
      if (!state.selectedId) return null;
      var item = null;
      state.items.forEach(function (row) { if (row.id === state.selectedId) item = row; });
      if (!item) return null;

      var title = K.el(ctx, "input", { type: "text", cls: "pf-input", maxlength: "200" });
      title.value = item.title || item.name || "";
      var tags = K.el(ctx, "input", { type: "text", cls: "pf-input", placeholder: "comma, separated, tags" });
      tags.value = Array.isArray(item.tags) ? item.tags.join(", ") : "";

      var zero = noText(item);
      var recovery = zero ? K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "p", { cls: "pf-field__error", text:
          "No text without JavaScript, so it never reaches a prompt. Paste the text, or link a server-rendered page." }),
        K.button(ctx, "Paste the text instead", function () {
          try {
            global.sessionStorage.setItem("pf.sources.prefill",
              JSON.stringify({ title: item.title || item.name || item.id }));
          } catch (ignored) { /* the title is only a convenience */ }
          ctx.navigate("sources", "add");
        }, { primary: true })
      ]) : null;

      var body = K.el(ctx, "div", { cls: "pf-stack" }, [
        recovery,
        K.kv(ctx, [
          ["ID", item.id],
          ["Kind", item.kind || "—"],
          ["Status", item.status || "—"],
          ["Added", K.fmtTime(item.added_at || item.addedAt)],
          ["Used in", usedInText(item.used_in_runs || item.usedIn)],
          ["Size", item.bytes === undefined || item.bytes === null ? "—" : K.fmtNumber(item.bytes) + " B"],
          ["Chars", item.extract && item.extract.chars !== undefined ? K.fmtNumber(item.extract.chars) : "—"]
        ]),
        K.field(ctx, "Title", title, "Shown beside every excerpt taken from this reference."),
        K.field(ctx, "Tags", tags, "Used only for filtering; they never reach a prompt."),
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.button(ctx, "Save", function () {
            var payload = {
              title: title.value,
              tags: tags.value.split(",").map(function (tag) { return tag.trim(); })
                .filter(function (tag) { return !!tag; })
            };
            ctx.api.post("/sources/" + encodeURIComponent(item.id), payload).then(function (res) {
              if (!alive) return;
              if (res.ok) {
                state.notice = "Saved.";
                loadLibrary();
                return;
              }
              state.notice = "Save failed (" + (res.status || res.error) + ").";
              render();
            });
          }, { primary: true }),
          K.button(ctx, "Add to Work", function () { addToWork(item); }),
          K.button(ctx, "Delete", function () { removeItem(item); }, { danger: true })
        ])
      ]);

      return K.region(ctx, {
        key: "library-detail",
        label: "SELECTED",
        count: item.title || item.name || item.id,
        purpose: "Edits apply to future runs; a run that already read this item keeps the text it read.",
        body: body
      });
    }

    function discoveredRegion() {
      if (state.discovered === "idle") loadDiscovered();
      if (state.discovered === "loading") return K.loading(ctx, "Reading the discovery cache…");
      if (state.discovered === "error") {
        return K.error(ctx, state.discoveredError, "/sources/discovered", loadDiscovered);
      }
      if (state.discovered === "empty") {
        return K.empty(ctx,
          "No discoveries cached yet. Discovery sources are configured in Settings → Advanced → Discovery.");
      }
      var rows = state.discoveredItems.map(function (item) {
        return {
          id: item.id || item.url,
          title: item.title || "—",
          source: item.source || item.source_name || "—",
          kind: item.kind || "—",
          fetched: K.fmtTime(item.fetched_at || item.at),
          takeaway: item.takeaway || item.summary || "—",
          url: item.url || null,
          raw: item
        };
      });
      var body = K.table(ctx, [
        { key: "title", label: "Title" },
        { key: "source", label: "Source" },
        { key: "kind", label: "Kind" },
        { key: "fetched", label: "Fetched" },
        { key: "takeaway", label: "Takeaway" },
        { key: "keep", label: "Keep", node: function (row) {
          return K.button(ctx, "Keep", function () {
            ctx.api.post("/sources/promote", { discovery_item_id: row.id }).then(function (res) {
              if (!alive) return;
              state.notice = res.ok ? "Kept: it is now in Mine." : "Keep failed (" + (res.status || res.error) + ").";
              render();
            });
          }, { ghost: true });
        } }
      ], rows, { caption: "Discovered references", dense: true });

      return K.region(ctx, {
        key: "library-discovered",
        label: "DISCOVERED",
        count: rows.length + " items",
        purpose: "Fetched for you from the configured sources. Read-only until you keep an item.",
        body: body,
        footer: "Keeping copies the item into Mine with its attribution; the discovery cache still refreshes."
      });
    }

    /* ---- add --------------------------------------------------------- */

    function addView() {
      var ingestHost = K.el(ctx, "div", { "data-testid": "ingest-host" });
      var recentHost = K.el(ctx, "div", { "data-testid": "recent-host" });

      var stack = K.el(ctx, "div", { cls: "pf-stack" }, [
        K.card(ctx, "Add references", ingestHost, {
          meta: "Nothing leaves this machine until you commit. Extraction runs in the background."
        }),
        recentHost
      ]);

      /* The component is mounted synchronously: a deferred mount would let a
       * second render replace the host before the component ever attached. */
      if (PF.components && PF.components.ingest) {
        PF.components.ingest.mount(ingestHost, ctx, {
          host: "page",
          onCommitted: function () { state.notice = "Added. It is available to the next run."; loadLibrary(); }
        });
      }

      K.get(ctx, "/sources?page_size=10").then(function (res) {
        if (!alive || !res.ok) return;
        var rows = arr(res.data, ["items", "sources", "results"]);
        if (!rows.length) { recentHost.textContent = ""; return; }
        ctx.dom.mount(recentHost, K.region(ctx, {
          key: "sources-recent",
          label: "RECENT",
          count: rows.length + " items",
          purpose: "The last ten references added, so a repeated add is visibly accounted for.",
          body: K.table(ctx, [
            { key: "name", label: "Name", format: function (row) { return row.title || row.name || row.id; } },
            { key: "kind", label: "Kind" },
            { key: "status", label: "Status", node: function (row) {
            var zero = noText(row);
            return K.el(ctx, "span", { cls: "pf-row" }, [
              K.badge(ctx, row.status || "unknown", zero ? "warn" : K.statusKind(row.status)),
              zero ? K.el(ctx, "span", { cls: "pf-dim", text: "no text" }) : null
            ]);
          } },
            { key: "added", label: "Added", format: function (row) { return K.fmtTime(row.added_at); } }
          ], rows, { caption: "Recently added references", dense: true })
        }));
      });

      return stack;
    }

    /* ---- patterns ---------------------------------------------------- */

    function patternsView() {
      if (state.patterns.status === "idle") {
        state.patterns.status = "loading";
        global.setTimeout(function () { if (alive) loadPatterns(null); }, 0);
        return K.loading(ctx, "Reading extracted patterns…");
      }
      if (state.patterns.status === "loading") return K.loading(ctx, "Reading extracted patterns…");
      if (state.patterns.status === "error") {
        return K.error(ctx, state.patterns.error,
          "/sources/" + (state.patterns.sourceId || "{id}") + "/patterns", function () { loadPatterns(null); });
      }
      if (state.patterns.status === "empty" || !state.patterns.items.length) {
        return K.empty(ctx, "Nothing extracted yet. Patterns appear after an added reference finishes extracting.");
      }

      var rows = state.patterns.items.map(function (item) {
        return {
          id: item.pattern_id || item.id,
          text: item.name || item.text || item.pattern || "—",
          method: item.kind || item.method || "—",
          evidence: item.evidence || "—",
          status: item.status || "candidate",
          raw: item
        };
      });

      var body = K.table(ctx, [
        { key: "text", label: "Pattern" },
        { key: "method", label: "Kind" },
        { key: "evidence", label: "Evidence", cls: "pf-wrap" },
        { key: "status", label: "Status" },
        { key: "promote", label: "Action", node: function (row) {
          return K.button(ctx, "Promote", function () {
            ctx.api.post("/sources/" + encodeURIComponent(state.patterns.sourceId) +
              "/patterns/" + encodeURIComponent(row.id) + "/promote", null).then(function (res) {
              if (!alive) return;
              state.notice = res.ok ? "Promoted to the candidate pool." : "Promote failed (" + (res.status || res.error) + ").";
              loadPatterns(state.patterns.sourceId);
            });
          }, { ghost: true });
        } }
      ], rows, { caption: "Extracted patterns", dense: true });

      return K.region(ctx, {
        key: "sources-patterns",
        label: "EXTRACTED PATTERNS",
        count: rows.length + " candidates",
        purpose: "Patterns the agents may reuse. Promoting one makes it a candidate, not a rule.",
        body: body,
        footer: "Each row is a deterministic extractor candidate; review before promoting."
      });
    }

    function clearSelection() {
      state.selectedId = null;
      render();
    }

    function libraryScope() {
      var tools = [K.el(ctx, "h3", { cls: "pf-pane__title", text: "Library" }), tabBar()];
      if (state.tab !== "discovered") tools.push(filtersRow());
      tools.push(K.kv(ctx, [
        ["Items", state.items.length],
        ["Selected", state.selectedId || "—"],
        ["View", state.tab]
      ]));
      if (state.selectedId) tools.push(K.button(ctx, "Show library", clearSelection, { ghost: true }));
      return K.el(ctx, "div", { cls: "pf-pane pf-scope pf-stack" }, tools);
    }

    function sourcesBand() {
      var zero = state.items.filter(noText).length;
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      return K.band(ctx, [
        cell("mine", String(state.items.length), "curated", "ok"),
        cell("discovered", state.discovered === "ready" || state.discovered === "empty"
          ? String(state.discoveredItems.length) : "—", "cache", "ok"),
        cell("no text", String(zero), zero ? "cannot reach a prompt" : "all readable",
          zero ? "warn" : "ok"),
        cell("kind filter", state.filters.kind || "all", "scope", "muted"),
        cell("status filter", state.filters.status || "all", "scope", "muted"),
        cell("selected", state.selectedId || "—", state.selectedId ? "inspector" : "none",
          state.selectedId ? "teal" : "muted")
      ], { label: "Source totals" });
    }

    function sourcesInspector() {
      if (!ctx.inspect) return;
      var item = null;
      state.items.forEach(function (row) { if (row.id === state.selectedId) item = row; });
      if (!item) {
        ctx.inspect([
          { title: "Library scope", rows: [
            ["view", state.tab],
            ["items", state.items.length],
            ["kind", state.filters.kind || "all"],
            ["status", state.filters.status || "all"],
            ["search", state.filters.q || "—"]
          ] },
          { title: "Next", prose:
            "Add references here or attach them in the Work composer. A run reads only the references attached to it." }
        ], "source library");
        return;
      }
      ctx.inspect([
        { title: "Source scope", rows: [
          ["id", item.id],
          ["kind", item.kind || "—"],
          ["status", item.status || "—"],
          ["used in", usedInText(item.used_in_runs || item.usedIn)],
          ["chars", item.extract && item.extract.chars !== undefined
            ? K.fmtNumber(item.extract.chars) : "—"]
        ] },
        { title: "Boundary", prose:
          "Editing title and tags changes future runs only. A run that already read this item keeps the text it read." }
      ], "source " + (item.title || item.id));
    }

    /* ---- render ------------------------------------------------------ */

    function render() {
      if (!alive) return;
      sourcesInspector();
      var children = [];
      var nav = K.subnav(ctx, "sources", [
        { id: "library", label: "Library" },
        { id: "add", label: "Add" },
        { id: "patterns", label: "Patterns" }
      ], state.sub, { label: "Sources sub-views", primary: 3 });

      if (state.notice) children.push(K.el(ctx, "p", { cls: "pf-muted", role: "status", text: state.notice }));

      if (state.sub === "add") {
        children.push(addView());
      } else if (state.sub === "patterns") {
        children.push(patternsView());
      } else {
        var focus = state.tab === "discovered" ? discoveredRegion() : libraryRegion();
        if (state.tab !== "discovered") children.push(quickAddRegion());
        children.push(sourcesBand());
        children.push(K.workbench(ctx, {
          scope: libraryScope(),
          focus: K.el(ctx, "div", { cls: "pf-stack" }, [
            focus,
            state.selectedId ? detailRegion() : null
          ])
        }));
      }

      ctx.dom.mount(host, K.section(ctx, "Sources", children, {
        nav: nav,
        status: K.badge(ctx, state.sub === "library"
          ? state.items.length + " items" : state.sub, "info"),
        purpose: "The references agents read before they generate. Every row is measured; an unreadable page says so.",
        updatedAt: Date.now()
      }));
    }

    state.sub = subOf(route);
    render();
    if (state.sub === "library") loadLibrary();

    return {
      update: function (nextRoute) {
        var next = subOf(nextRoute);
        var changed = next !== state.sub;
        state.sub = next;
        route = nextRoute;
        if (changed) render();
      },
      unmount: function () { alive = false; }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["sources"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
