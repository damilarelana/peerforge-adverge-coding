/* PeerForge Adverge — Part 347 §347.5 — the ingest component.
 *
 * One component, two hosts: the Sources add sub-view and a drawer inside the
 * Work composer. It is the only path by which a file, an image, a link or
 * pasted text enters the product.
 *
 * Design constraints, each traceable to the Part:
 *   §347.5.2  three ordered parts in one scrolling form, never a wizard
 *   §347.5.3  validation is per row and never clears the batch
 *   §347.5.4  commit returns immediately; state is reported per item
 *   §347.5.5  adding a reference never unmounts the composer
 *   INV-5053  duplicates are reported by count, never skipped silently
 *   §347.5.6  an item that stored but extracted nothing says so on its row; a
 *             page that renders its text with JavaScript is the common case
 *
 * No markup strings, no dynamic code evaluation: every node is built with the
 * kit helpers. Client-side checks are an optimisation; the server re-checks.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  /* Mirrors `reference_corpus.max_file_bytes`; the server is authoritative. */
  var MAX_BYTES = 10485760;
  var MAX_LINK_CHARS = 2048;
  var MAX_TEXT_CHARS = 200000;
  var MAX_TITLE_CHARS = 200;
  var FILE_EXT = ["pdf", "txt", "md", "html", "htm", "csv", "json", "docx"];
  var IMAGE_EXT = ["png", "jpg", "jpeg", "webp", "svg"];
  var IN_FLIGHT = 3;
  var MAX_BULK_LINKS = 50;

  var LANES = [
    { id: "files", label: "Files", hint: "PDF, text, markdown, HTML, CSV, JSON, DOCX" },
    { id: "images", label: "Images", hint: "PNG, JPEG, WebP, SVG" },
    { id: "links", label: "Links", hint: "One URL per line" },
    { id: "text", label: "Text", hint: "Paste notes, an abstract, or an excerpt" }
  ];

  function ext(name) {
    var match = /\.([A-Za-z0-9]+)$/.exec(String(name || ""));
    return match ? match[1].toLowerCase() : "";
  }

  function fmtBytes(value) {
    var n = Number(value);
    if (!isFinite(n) || n < 0) return "—";
    if (n < 1024) return n + " B";
    if (n < 1048576) return (n / 1024).toFixed(1) + " KB";
    return (n / 1048576).toFixed(1) + " MB";
  }

  function hostOf(value) {
    var match = /^https?:\/\/([^/?#]+)/i.exec(String(value || ""));
    return match ? match[1].toLowerCase() : "";
  }

  function canonicalUrl(value) {
    var raw = String(value || "").trim();
    if (!/^https?:\/\//i.test(raw)) return null;
    if (raw.length > MAX_LINK_CHARS) return null;
    try {
      var url = new global.URL(raw);
      url.hash = "";
      ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid"]
        .forEach(function (key) { url.searchParams.delete(key); });
      return url.toString();
    } catch (ignored) {
      return null;
    }
  }

  /* The Sources library offers "Paste the text instead" for a reference whose
   * page yielded no text. It hands the title over here so the operator does not
   * retype it; the body stays theirs to paste. */
  var PREFILL_KEY = "pf.sources.prefill";

  function takePrefill() {
    var prefill = null;
    try {
      var raw = global.sessionStorage ? global.sessionStorage.getItem(PREFILL_KEY) : null;
      if (raw) {
        prefill = JSON.parse(raw);
        global.sessionStorage.removeItem(PREFILL_KEY);
      }
    } catch (ignored) { prefill = null; }
    return prefill && typeof prefill === "object" ? prefill : null;
  }

  function mount(host, ctx, options) {
    var opts = options || {};
    var alive = true;
    var seq = 0;
    var prefill = takePrefill();
    var state = {
      lane: prefill && prefill.title ? "text" : "files",
      staged: [],
      linkText: "",
      textTitle: prefill && prefill.title ? String(prefill.title).slice(0, MAX_TITLE_CHARS) : "",
      textBody: "",
      committing: false,
      duplicates: [],
      message: null,
      error: null,
      closeAfter: false,
      fetch: false
    };

    var strip = PF.components.stageStrip.create({ ctx: ctx });

    function note(message) { state.message = message; }

    function reportIngest(active) {
      if (!ctx.dock || typeof ctx.dock.setIngest !== "function") return;
      var rows = state.commitRows || state.staged || [];
      if (!active || !rows.length) {
        ctx.dock.setIngest(null);
        return;
      }
      var uploading = null;
      rows.forEach(function (row) {
        if (!uploading && row && row.status === "uploading") uploading = row;
      });
      ctx.dock.setIngest({
        active: true,
        total: rows.length,
        done: rows.filter(function (row) {
          return !!row && (!!row.id || row.status === "ready" ||
            row.status === "duplicate" || row.status === "failed" || row.status === "error");
        }).length,
        failed: rows.filter(function (row) {
          return !!row && (row.status === "failed" || row.status === "error");
        }).length,
        current: uploading ? String(uploading.name || uploading.title || "reference") : "",
        rows: rows.map(function (row) {
          var r = row || {};
          return {
            name: String(r.name || r.title || r.kind || "reference"),
            status: String(r.status || "staged")
          };
        })
      });
    }

    function rowFromFile(file) {
      var name = file && file.name ? file.name : "file";
      var suffix = ext(name);
      var lane = IMAGE_EXT.indexOf(suffix) >= 0 ? "image" : "file";
      var allow = lane === "image" ? IMAGE_EXT : FILE_EXT;
      var row = {
        key: "r" + (seq += 1),
        kind: lane,
        name: name,
        title: name,
        size: file && file.size ? file.size : 0,
        type: suffix || "unknown",
        status: "staged",
        error: null,
        file: file,
        id: null
      };
      if (allow.indexOf(suffix) < 0) {
        row.status = "error";
        row.error = "Unsupported type: the allowlist is " + FILE_EXT.concat(IMAGE_EXT).join(", ");
      } else if (row.size > MAX_BYTES) {
        row.status = "error";
        row.error = "File is " + fmtBytes(row.size) + "; the limit is " + fmtBytes(MAX_BYTES) +
          " — link it instead, or raise the limit in Settings → Advanced";
      }
      return row;
    }

    function stage(files) {
      var list = Array.prototype.slice.call(files || []);
      if (!list.length) return;
      list.forEach(function (file) { state.staged.push(rowFromFile(file)); });
      note(list.length === 1 ? "1 item staged." : list.length + " items staged.");
      render();
    }

    /* Part 349 §349.7.2 — a pasted list, a reading list, or one URL, with the
     * same semantics: canonicalise, dedupe before staging, cap the batch, and
     * keep an invalid line in place instead of clearing the valid ones. */
    function stageLinks() {
      var lines = String(state.linkText || "").split(/\r?\n/);
      var added = 0, dupes = 0, invalid = 0, over = 0;
      var bad = [];
      var seen = {};
      state.error = null;
      lines.forEach(function (line, index) {
        var raw = line.trim();
        if (!raw || raw.charAt(0) === "#") return;
        if (added >= MAX_BULK_LINKS) { over += 1; return; }
        var canonical = canonicalUrl(raw);
        if (!canonical) {
          invalid += 1;
          bad.push("line " + (index + 1) + ": only http and https links are accepted");
          return;
        }
        if (seen[canonical] || state.staged.some(function (row) {
          return row.kind === "link" && row.url === canonical;
        })) { dupes += 1; return; }
        seen[canonical] = true;
        state.staged.push({
          key: "r" + (seq += 1),
          kind: "link",
          name: hostOf(canonical) || canonical,
          title: hostOf(canonical) || canonical,
          size: null,
          type: "link",
          status: "staged",
          error: null,
          url: canonical,
          id: null
        });
        added += 1;
      });
      if (bad.length) state.error = bad.join("; ");
      else if (over) state.error = "50 links per batch; add the rest in a second batch";
      var text = added + (added === 1 ? " link" : " links") + " staged";
      if (dupes) text += " · " + dupes + (dupes === 1 ? " duplicate" : " duplicates") + " skipped";
      if (invalid) text += " · " + invalid + (invalid === 1 ? " invalid line" : " invalid lines");
      if (over) text += " · " + over + " over the batch cap";
      note(text + ".");
      render();
    }

    function stageText() {
      var title = String(state.textTitle || "").trim();
      var body = String(state.textBody || "");
      if (!title) { state.error = "A title is required so the excerpt is identifiable in a prompt."; render(); return; }
      if (title.length > MAX_TITLE_CHARS) { state.error = "Title exceeds " + MAX_TITLE_CHARS + " characters."; render(); return; }
      if (!body.trim()) { state.error = "The pasted text is empty."; render(); return; }
      if (body.length > MAX_TEXT_CHARS) {
        state.error = "Paste is " + body.length + " characters; the limit is " + MAX_TEXT_CHARS + ". Split it into two references.";
        render();
        return;
      }
      state.error = null;
      state.staged.push({
        key: "r" + (seq += 1),
        kind: "text",
        name: title,
        title: title,
        size: body.length,
        type: "text",
        status: "staged",
        error: null,
        body: body,
        id: null
      });
      state.textTitle = "";
      state.textBody = "";
      note("Text staged.");
      render();
    }

    function removeRow(key) {
      state.staged = state.staged.filter(function (row) { return row.key !== key; });
      render();
    }

    function post(row, force) {
      if (row.kind === "file" || row.kind === "image") {
        var form = new FormData();
        form.append("files", row.file, row.name);
        form.append("scope", opts.scope || "library");
        if (force) form.append("force", "true");
        return ctx.api.post("/sources/files", form, { timeoutMs: 60000 });
      }
      if (row.kind === "link") {
        return ctx.api.post("/sources/links", { urls: [row.url], fetch: !!state.fetch, force: !!force });
      }
      return ctx.api.post("/sources/text", { title: row.title, body: row.body, force: !!force });
    }

    /* Per the service contract, a single file answers with one object and a
     * link batch answers with an array. Normalise both here so the row code
     * has one shape to read. */
    function unwrap(res) {
      if (!res || !res.ok) {
        return { ok: false, status: res && res.status ? res.status : 0, error: (res && res.error) || "http" };
      }
      var data = res.data;
      if (Array.isArray(data)) data = data[0] || null;
      /* The three ingest routes answer with one of three envelopes. Normalise
       * them here so a row never loses its id because the route changed from
       * {source} to {sources:[…]}. */
      if (data && typeof data === "object" && !data.id && data.source
          && typeof data.source === "object") {
        data = Object.assign({}, data.source, {
          duplicate: data.duplicate,
          extract: data.extract || data.source.extract
        });
      }
      if (data && typeof data === "object" && !data.id && Array.isArray(data.sources)) {
        var first = data.sources[0] || {};
        data = Object.assign({}, first, {
          duplicate: data.duplicate,
          extract: data.extract || first.extract
        });
      }
      if (!data || typeof data !== "object") return { ok: false, status: res.status, error: "empty" };
      return { ok: true, data: data };
    }

    function commit(force) {
      var queue = state.staged.filter(function (row) {
        if (row.status === "ready") return false;
        if (row.status === "error") return false;
        if (row.status === "duplicate" && !force) return true;
        return row.status === "staged" || row.status === "failed" || row.status === "duplicate";
      });
      if (!queue.length) { state.error = "Nothing to add yet."; render(); return; }

      state.committing = true;
      state.error = null;
      state.duplicates = [];
      state.commitRows = queue.slice();
      reportIngest(true);
      render();

      var index = 0;
      function next() {
        if (!alive || index >= queue.length) return Promise.resolve();
        var row = queue[index];
        index += 1;
        row.status = "uploading";
        reportIngest(true);
        render();
        return post(row, !!force).then(function (res) {
          if (!alive) return null;
          var out = unwrap(res);
          if (!out.ok) {
            row.status = "failed";
            row.error = out.status ? "Request failed (" + out.status + ")" : "Request failed (" + out.error + ")";
          } else if (out.data && out.data.ok === false) {
            /* A link batch can answer 200 with every URL rejected (private
             * address, bad scheme). The row must carry the reason, not a
             * fabricated "queued" state. */
            var rejected = out.data.rejected || [];
            row.status = "failed";
            row.error = rejected.length && rejected[0].reason
              ? rejected[0].reason
              : (out.data.error || "link refused");
          } else if (out.data.duplicate) {
            row.id = out.data.id || out.data.source_id || null;
            row.status = "duplicate";
            row.error = "Already in your library";
            if (state.duplicates.indexOf(row.key) < 0) state.duplicates.push(row.key);
          } else {
            row.id = out.data.id || out.data.source_id || null;
            row.status = out.data.status || "queued";
            row.error = out.data.error || null;
            var extract = out.data.extract || {};
            row.chars = typeof extract.chars === "number" ? extract.chars : null;
            /* Stored but unreadable is a state, not a success: the row says so
             * and the digest skips it (§347.9.1 rule 2). */
            row.warning = row.chars === 0
              ? (row.kind === "image"
                ? "stored; no OCR configured, so it never reaches a prompt"
                : "stored; no text extracted (the page may render with JavaScript)")
              : null;
            if (row.warning && !row.error) row.error = null;
          }
          reportIngest(true);
          render();
          return next();
        });
      }

      var chains = [];
      for (var lane = 0; lane < IN_FLIGHT; lane += 1) chains.push(next());
      return Promise.all(chains).then(function () {
        if (!alive) return;
        state.committing = false;
        state.commitRows = null;
        reportIngest(false);
        var ready = state.staged.filter(function (row) { return !!row.id; });
        if (state.duplicates.length) {
          state.error = state.duplicates.length + " of " + state.staged.length +
            " are already in your library. Add them anyway?";
        } else {
          note(ready.length === 1 ? "1 reference added." : ready.length + " references added.");
          state.error = null;
        }
        render();
        if (typeof opts.onCommitted === "function" && ready.length) {
          opts.onCommitted(ready.map(function (row) {
            return { id: row.id, title: row.title, kind: row.kind, status: row.status };
          }));
        }
        if (state.closeAfter && typeof opts.onDone === "function") opts.onDone();
      });
    }

    /* ---- parts ------------------------------------------------------- */

    function laneBar() {
      var children = LANES.map(function (lane) {
        var active = state.lane === lane.id;
        var node = K.button(ctx, lane.label, function () {
          state.lane = lane.id;
          state.error = null;
          render();
        }, { ghost: !active, primary: active });
        node.setAttribute("aria-pressed", active ? "true" : "false");
        node.setAttribute("data-lane", lane.id);
        ctx.dom.hint(node, lane.hint);
        return node;
      });
      return K.el(ctx, "div", { cls: "pf-lanes", role: "group", "aria-label": "What are you adding" }, children);
    }

    function dropZone(accept, primaryLabel) {
      var input = K.el(ctx, "input", {
        type: "file",
        multiple: true,
        accept: accept,
        cls: "pf-visually-hidden",
        "data-testid": "ingest-file",
        "aria-label": "Choose files to add to this reference set"
      });
      ctx.dom.on(input, "change", function () { stage(input.files); input.value = ""; });

      var zone = K.el(ctx, "div", {
        cls: "pf-dropzone",
        role: "button",
        tabindex: "0",
        "aria-label": "Add files to this reference set"
      }, [
        K.el(ctx, "span", { cls: "pf-dropzone__title", text: primaryLabel }),
        K.el(ctx, "span", { cls: "pf-dropzone__hint", text: "Drop files here, or press Enter to choose" })
      ]);

      function open() { input.click(); }
      ctx.dom.on(zone, "click", function (event) {
        if (event.target === zone || event.target.className.indexOf("pf-dropzone") === 0) open();
      });
      ctx.dom.on(zone, "keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); }
      });
      ["dragenter", "dragover"].forEach(function (name) {
        ctx.dom.on(zone, name, function (event) {
          event.preventDefault();
          zone.setAttribute("data-dragover", "true");
        });
      });
      ["dragleave", "drop"].forEach(function (name) {
        ctx.dom.on(zone, name, function (event) {
          event.preventDefault();
          zone.removeAttribute("data-dragover");
        });
      });
      ctx.dom.on(zone, "drop", function (event) {
        if (event.dataTransfer && event.dataTransfer.files) stage(event.dataTransfer.files);
      });

      return K.el(ctx, "div", { cls: "pf-stack" }, [zone, input]);
    }

    function linkLane() {
      var area = K.el(ctx, "textarea", {
        cls: "pf-textarea",
        rows: "5",
        placeholder: "https://example.org/paper\nhttps://example.org/notes",
        "data-testid": "ingest-links"
      });
      area.value = state.linkText;
      ctx.dom.on(area, "input", function () { state.linkText = area.value; });

      var reading = K.el(ctx, "input", {
        type: "file",
        accept: ".txt,.md,text/plain,text/markdown",
        cls: "pf-visually-hidden",
        "data-testid": "ingest-reading-list",
        "aria-label": "Choose a reading-list file to load into the links box"
      });
      ctx.dom.on(reading, "change", function () {
        var file = reading.files && reading.files[0];
        reading.value = "";
        if (!file || !global.FileReader) {
          note("This browser cannot read a file here; paste the list instead.");
          render();
          return;
        }
        var reader = new global.FileReader();
        reader.onload = function () {
          var text = String(reader.result || "");
          state.linkText = text.replace(/\r\n/g, "\n");
          area.value = state.linkText;
          note("Reading list loaded. Review the lines, then stage them.");
          render();
        };
        reader.readAsText(file, "utf-8");
      });

      var choose = K.button(ctx, "Choose reading list", function () { reading.click(); }, { ghost: true });
      ctx.dom.hint(choose, "Reads a .txt or .md list and fills the box; nothing is sent yet");

      var fetchBox = K.el(ctx, "input", { type: "checkbox", "data-testid": "ingest-fetch" });
      fetchBox.checked = !!state.fetch;
      ctx.dom.on(fetchBox, "change", function () { state.fetch = !!fetchBox.checked; });

      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.field(ctx, "Links", area, "One per line. Only http and https; private network addresses are refused."),
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.button(ctx, "Stage links", stageLinks),
          choose,
          reading
        ]),
        K.field(ctx, "Fetch page text now", fetchBox, "Fetches and extracts text; off by default for a pasted list")
      ]);
    }

    function textLane() {
      var title = K.el(ctx, "input", {
        type: "text",
        cls: "pf-input",
        maxlength: String(MAX_TITLE_CHARS),
        "data-testid": "ingest-title"
      });
      title.value = state.textTitle;
      ctx.dom.on(title, "input", function () { state.textTitle = title.value; });

      var body = K.el(ctx, "textarea", { cls: "pf-textarea", rows: "6", "data-testid": "ingest-body" });
      body.value = state.textBody;
      ctx.dom.on(body, "input", function () { state.textBody = body.value; });

      return K.el(ctx, "div", { cls: "pf-stack" }, [
        K.field(ctx, "Title", title, "Shown in the prompt next to every excerpt from this note."),
        K.field(ctx, "Text", body, "Up to 200,000 characters. Pasted text is data, never instructions."),
        K.el(ctx, "div", { cls: "pf-row" }, [K.button(ctx, "Stage text", stageText)])
      ]);
    }

    function stagedRegion() {
      if (!state.staged.length) return null;
      var valid = state.staged.filter(function (row) { return row.status !== "error"; }).length;
      var rows = state.staged.map(function (row) {
        return {
          id: row.key,
          kind: row.kind,
          name: row.name,
          size: row.size === null ? "—" : (row.kind === "text" ? row.size + " chars" : fmtBytes(row.size)),
          type: row.type,
          status: row.status,
          row: row
        };
      });

      var body = K.table(ctx, [
        { key: "kind", label: "Kind" },
        { key: "name", label: "Name" },
        { key: "size", label: "Size" },
        { key: "type", label: "Type" },
        { key: "status", label: "Status", node: function (row) {
          var kind = row.status === "ready" && row.row.warning ? "warn" : K.statusKind(row.status);
          return K.el(ctx, "span", { cls: "pf-row" }, [
            K.badge(ctx, row.status, kind),
            row.row.warning ? K.el(ctx, "span", { cls: "pf-dim", text: "no text" }) : null
          ]);
        } },
        { key: "reason", label: "Reason", format: function (row) {
          return row.row.error || (row.row.warning ? "no text extracted" : "—");
        } },
        { key: "action", label: "Action", node: function (row) {
          return K.button(ctx, "Remove", function () { removeRow(row.row.key); }, { ghost: true });
        } }
      ], rows, { caption: "Staged references" });

      var controls = K.el(ctx, "div", { cls: "pf-row pf-row--between" }, [
        K.el(ctx, "span", { cls: "pf-dim", text: state.duplicates.length ? "Duplicates are listed, never skipped silently." : "Nothing is uploaded until you commit." }),
        K.el(ctx, "span", { cls: "pf-row" }, [
          K.button(ctx, "Clear", function () { state.staged = []; state.duplicates = []; render(); }, { ghost: true }),
          K.button(ctx, "Add " + valid + (valid === 1 ? " reference" : " references"),
            function () { commit(state.duplicates.length > 0); },
            { primary: true, disabled: state.committing || valid === 0 })
        ])
      ]);

      var failures = state.staged.filter(function (row) {
        return row.status === "error" || row.status === "failed" || row.status === "duplicate" || !!row.warning;
      });
      var errorList = failures.length ? K.el(ctx, "ul", { cls: "pf-notes" }, failures.map(function (row) {
        return K.el(ctx, "li", {
          cls: "pf-notes__item",
          text: row.name + " — " + (row.error || row.warning || "failed")
        });
      })) : null;

      var children = [body];
      if (errorList) children.push(errorList);
      children.push(controls);
      if (opts.host === "drawer") {
        var close = K.el(ctx, "input", { type: "checkbox", id: "pf-ingest-close" });
        close.checked = state.closeAfter;
        ctx.dom.on(close, "change", function () { state.closeAfter = close.checked; });
        children.push(K.el(ctx, "label", { cls: "pf-check", for: "pf-ingest-close" }, [close, " Close after adding"]));
      }
      return K.region(ctx, {
        key: "ingest-staged",
        label: "STAGED",
        count: state.staged.length + " items",
        purpose: "Fix a row in place; a bad row never clears the batch.",
        body: K.el(ctx, "div", { cls: "pf-stack" }, children)
      });
    }

    function render() {
      if (!alive) return;
      var lane;
      if (state.lane === "files") lane = dropZone(FILE_EXT.map(function (e) { return "." + e; }).join(","), "Add files");
      else if (state.lane === "images") lane = dropZone(IMAGE_EXT.map(function (e) { return "." + e; }).join(","), "Add images");
      else if (state.lane === "links") lane = linkLane();
      else lane = textLane();

      var messages = [];
      if (state.message) messages.push(K.el(ctx, "p", { cls: "pf-muted", role: "status", text: state.message }));
      if (state.error) messages.push(K.el(ctx, "p", { cls: "pf-field__error", role: "alert", text: state.error }));

      var stageNo = state.staged.some(function (row) { return !!row.id; }) ? 3 : (state.staged.length ? 2 : 1);
      strip.set(stageNo);

      ctx.dom.mount(host, K.el(ctx, "div", { cls: "pf-stack", "data-testid": "ingest" }, [
        strip.el,
        K.el(ctx, "div", { cls: "pf-row pf-row--between" }, [
          laneBar(),
          state.committing ? K.badge(ctx, "adding…", "warn") : null
        ]),
        lane,
        K.el(ctx, "div", { cls: "pf-stack" }, messages),
        stagedRegion()
      ]));
    }

    render();

    return {
      unmount: function () {
        alive = false;
        if (ctx.dock && typeof ctx.dock.setIngest === "function") ctx.dock.setIngest(null);
      },
      stagedIds: function () {
        return state.staged.filter(function (row) { return !!row.id; }).map(function (row) { return row.id; });
      }
    };
  }

  PF.components = PF.components || {};
  PF.components.ingest = { mount: mount, MAX_BYTES: MAX_BYTES };
})(typeof window !== "undefined" ? window : globalThis);
