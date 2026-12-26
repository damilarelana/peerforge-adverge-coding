/* PeerForge — pf-final-canvas.js
 * The shared final-output canvas. One design, copied into each product:
 * no product imports another tree's file and no server serves a sibling's
 * asset. Research keeps its own reference modal.
 *
 * A run's answer is not always one paragraph of text. It can be a structured
 * document with headings, tables, code, figures, images, video and animation in
 * the same reading flow, and the reader must be able to save or print the
 * document, open any single image/video/animation in a coupled viewer, and save
 * that one item without saving the document. This module owns that surface.
 *
 * It is deliberately framework-agnostic: one IIFE, no imports, no build step.
 * A product passes data; the canvas never invents a fact. Every section is
 * rendered only when the caller supplied it, an absent section is absent rather
 * than an empty promise, and a media item that cannot be fetched says so.
 *
 *   PFFinalCanvas.open({
 *     title, subtitle, meta,
 *     blocks: [{type:"heading"|"paragraph"|"markdown"|"image"|"video"|
 *               "animation"|"figure"|"table"|"code"|"callout"|"list"|"quote",
 *               ...}],
 *     markdown,            // export override
 *     html,                // standalone HTML export override
 *     artifacts,           // output_manifest rows (media gallery)
 *     stages: [{id,label,status,detail}],
 *     events: [{at,stage,level,message,detail}],
 *     metrics: {key: value},
 *     live: bool,
 *     panes: {findings|activity|gaps: {label,list,render}},
 *     save: {handler(format), formats, stem},
 *     onCitation: function(id) {},   // claim chips inside paragraphs
 *     locale: function(key, fallback) {}
 *   })
 *
 * Status vocabulary is normalised to exactly five words — complete, running,
 * failed, stopped, inactive — and the word is always printed. Colour is never
 * the only channel: a running stage also blinks (disabled under
 * prefers-reduced-motion) and carries aria-current="step".
 */
(function (global) {
  "use strict";

  var DOC = global.document || null;
  var nextId = 0;

  /* ── small helpers ────────────────────────────────────────────────────── */

  function uid(prefix) {
    nextId += 1;
    return String(prefix || "pf") + "-" + nextId.toString(36);
  }

  function el(tag, cls, text) {
    var node = DOC.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined && text !== null) { node.textContent = String(text); }
    return node;
  }

  function clear(node) {
    while (node && node.firstChild) { node.removeChild(node.firstChild); }
  }

  function t(key, fallback, vars) {
    var api = global.PeerForgeI18n;
    var text = null;
    try {
      text = api && typeof api.t === "function" ? api.t(key) : null;
    } catch (ignored) { text = null; }
    if (!text || text === key) { text = fallback || key; }
    return String(text).replace(/\{(\w+)\}/g, function (_m, name) {
      return vars && vars[name] !== undefined ? vars[name] : "";
    });
  }

  function asText(value) {
    if (value === null || value === undefined) { return ""; }
    if (typeof value === "string") { return value; }
    if (typeof value === "number" || typeof value === "boolean") { return String(value); }
    try { return JSON.stringify(value); } catch (ignored) { return String(value); }
  }

  function list(value) {
    return Object.prototype.toString.call(value) === "[object Array]" ? value : [];
  }

  /* A URL is safe to load when it is a relative path or an absolute http(s),
   * data: or blob: URL. `javascript:` and friends never reach a `src`/`href`. */
  function safeUrl(value) {
    var url = String(value || "").trim();
    if (!url) { return ""; }
    if (/^(https?:|data:|blob:|\/|\.\/|\.\.\/|#)/i.test(url)) { return url; }
    if (/^[a-z0-9._~\-/%]+(\?[^\s]*)?$/i.test(url)) { return url; }
    return "";
  }

  function filenameStem(value) {
    return String(value || "final-output").replace(/[^A-Za-z0-9._-]+/g, "-")
      .replace(/^-+|-+$/g, "").slice(0, 80) || "final-output";
  }

  function download(blob, name) {
    var url = global.URL.createObjectURL(blob);
    var link = DOC.createElement("a");
    link.href = url;
    link.download = name;
    DOC.body.appendChild(link);
    link.click();
    link.remove();
    global.setTimeout(function () { global.URL.revokeObjectURL(url); }, 1500);
  }

  function downloadText(name, text, mime) {
    download(new global.Blob([text], { type: (mime || "text/plain") + ";charset=utf-8" }), name);
  }

  function dataUrlBytes(url) {
    var match = /^data:([^;,]+)?(;base64)?,(.*)$/i.exec(String(url || ""));
    if (!match) { return null; }
    try {
      if (match[2]) {
        var binary = global.atob(match[3]);
        var bytes = new Uint8Array(binary.length);
        for (var i = 0; i < binary.length; i += 1) { bytes[i] = binary.charCodeAt(i); }
        return { mime: match[1] || "application/octet-stream", bytes: bytes };
      }
      var text = decodeURIComponent(match[3]);
      return { mime: match[1] || "text/plain", bytes: new global.TextEncoder().encode(text) };
    } catch (ignored) {
      return null;
    }
  }

  function extensionFor(mime, fallback) {
    var value = String(mime || "").toLowerCase();
    if (value.indexOf("svg") >= 0) { return "svg"; }
    if (value.indexOf("png") >= 0) { return "png"; }
    if (value.indexOf("jpeg") >= 0 || value.indexOf("jpg") >= 0) { return "jpg"; }
    if (value.indexOf("webp") >= 0) { return "webp"; }
    if (value.indexOf("gif") >= 0) { return "gif"; }
    if (value.indexOf("webm") >= 0) { return "webm"; }
    if (value.indexOf("mp4") >= 0 || value.indexOf("video") >= 0) { return "mp4"; }
    if (value.indexOf("html") >= 0) { return "html"; }
    if (value.indexOf("json") >= 0) { return "json"; }
    return fallback || "bin";
  }

  /* Save one media URL. A same-origin/`data:` URL is read and offered as a
   * file; a URL the page may not read is opened in a new tab and the caller is
   * told that the download could not be prepared. We never claim a save that
   * did not happen. */
  function saveMedia(item, onStatus) {
    var url = safeUrl(item && (item.downloadUrl || item.src));
    var name = String((item && (item.filename || item.title)) || "media");
    if (!url) {
      if (onStatus) { onStatus(t("canvas.media.no_source", "This item has no downloadable source."), true); }
      return Promise.resolve(false);
    }
    var direct = dataUrlBytes(url);
    if (direct) {
      download(new global.Blob([direct.bytes], { type: direct.mime }),
        name + "." + extensionFor(direct.mime));
      if (onStatus) { onStatus(t("canvas.media.saved", "Saved the file."), false); }
      return Promise.resolve(true);
    }
    if (!global.fetch) {
      if (onStatus) { onStatus(t("canvas.media.no_fetch", "This host cannot package the file."), true); }
      return Promise.resolve(false);
    }
    return global.fetch(url, { credentials: "same-origin" }).then(function (response) {
      if (!response.ok) { throw new Error("HTTP " + response.status); }
      var mime = response.headers && response.headers.get
        ? (response.headers.get("content-type") || "") : "";
      return response.blob().then(function (blob) {
        download(blob, name + "." + extensionFor(mime || blob.type, "bin"));
        if (onStatus) { onStatus(t("canvas.media.saved", "Saved the file."), false); }
        return true;
      });
    }).catch(function () {
      if (onStatus) {
        onStatus(t("canvas.media.save_blocked",
          "This host will not let the page read the file. Opened it instead."), true);
      }
      try { global.open(url, "_blank", "noopener"); } catch (ignored) { /* popup blocked */ }
      return false;
    });
  }

  /* ── markdown (a safe, bounded subset) ───────────────────────────────────
   * Raw HTML is never passed through: a claim or a model paragraph is untrusted
   * data, and `innerHTML` would turn it into the page. Images, videos and
   * animations are recognised so structured content can infuse media into the
   * reading flow.
   */

  var BLOCK_START = /^(```|#{1,6}\s|>\s?|[-*+]\s|\d+[.)]\s|\||-{3,}\s*$|!\[|\[(video|animation|image)\])/i;
  var INLINE = /(!\[[^\]]*\]\([^)\s]+\)|\[(?:video|animation|image)\]\([^)\s]+\)|`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|~~[^~]+~~|\[[^\]]+\]\([^)\s]+\)|\[\bc\d+\])/g;

  function renderInline(host, text, ctx) {
    var value = String(text || "");
    var cursor = 0;
    var match;
    INLINE.lastIndex = 0;
    while ((match = INLINE.exec(value))) {
      if (match.index > cursor) {
        host.appendChild(DOC.createTextNode(value.slice(cursor, match.index)));
      }
      cursor = INLINE.lastIndex;
      var token = match[0];
      var media = /^!\[([^\]]*)\]\(([^)]+)\)$/.exec(token) ||
        /^\[(video|animation|image)\]\(([^)]+)\)$/.exec(token);
      if (media) {
        var kind = token.charAt(0) === "!" ? "image" : media[1];
        var alt = token.charAt(0) === "!" ? media[1] : "";
        var src = token.charAt(0) === "!" ? media[2] : media[2];
        host.appendChild(inlineMedia(kind, src, alt, ctx));
        continue;
      }
      var code = /^`([^`]+)`$/.exec(token);
      if (code) { host.appendChild(el("code", "pf-canvas-code-inline", code[1])); continue; }
      var strong = /^\*\*([^*]+)\*\*$/.exec(token);
      if (strong) { host.appendChild(el("strong", "", strong[1])); continue; }
      var strike = /^~~([^~]+)~~$/.exec(token);
      if (strike) { host.appendChild(el("s", "", strike[1])); continue; }
      var emph = /^\*([^*]+)\*$/.exec(token);
      if (emph) { host.appendChild(el("em", "", emph[1])); continue; }
      var link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(token);
      if (link) {
        var href = safeUrl(link[2]);
        if (!href) { host.appendChild(DOC.createTextNode(link[1])); continue; }
        var anchor = el("a", "pf-canvas-link", link[1]);
        anchor.href = href;
        anchor.rel = "noopener noreferrer";
        if (/^https?:/i.test(href)) { anchor.target = "_blank"; }
        host.appendChild(anchor);
        continue;
      }
      var cite = /^\[(c\d+)\]$/.exec(token);
      if (cite && typeof ctx.onCitation === "function") {
        var chip = el("button", "pf-canvas-cite", "[" + cite[1] + "]");
        chip.type = "button";
        chip.setAttribute("data-claim", cite[1]);
        chip.addEventListener("click", function () { ctx.onCitation(cite[1]); });
        host.appendChild(chip);
        continue;
      }
      host.appendChild(DOC.createTextNode(token));
    }
    if (cursor < value.length) {
      host.appendChild(DOC.createTextNode(value.slice(cursor)));
    }
  }

  function inlineMedia(kind, src, alt, ctx) {
    var url = safeUrl(src);
    var item = { kind: kind, src: url, alt: alt, title: alt || kind };
    if (!url) { return DOC.createTextNode(alt || ""); }
    var node;
    if (kind === "video") {
      node = el("video", "pf-canvas-inline is-video");
      node.controls = true;
      node.muted = true;
      node.playsInline = true;
      node.preload = "metadata";
      node.src = url;
      node.setAttribute("aria-label", alt || t("canvas.media.video", "Video"));
    } else if (kind === "animation" && /\.(webm|mp4)(\?|$)/i.test(url)) {
      node = el("video", "pf-canvas-inline is-video");
      node.controls = true;
      node.muted = true;
      node.loop = true;
      node.autoplay = !ctx.reduceMotion;
      node.playsInline = true;
      node.src = url;
      node.setAttribute("aria-label", alt || t("canvas.media.animation", "Animation"));
    } else {
      node = el("img", "pf-canvas-inline");
      node.loading = "lazy";
      node.alt = alt || "";
      node.src = url;
    }
    var button = el("button", "pf-canvas-inline-wrap");
    button.type = "button";
    button.title = t("canvas.media.open", "Open in the media viewer");
    button.addEventListener("click", function (event) {
      if (node.tagName === "VIDEO") { event.preventDefault(); }
      openMedia({ items: [item], start: 0, trigger: button });
    });
    button.appendChild(node);
    return button;
  }

  var FORMAL_LANG_LABELS = {
    lean: "Lean 4",
    lean4: "Lean 4",
    coq: "Coq",
    v: "Coq",
    isabelle: "Isabelle",
    thy: "Isabelle",
    agda: "Agda",
    smt2: "SMT-LIB",
    smt: "SMT-LIB",
    tla: "TLA+",
    tlaplus: "TLA+"
  };

  function languageLabel(lang) {
    return FORMAL_LANG_LABELS[String(lang || "").toLowerCase()] || "";
  }

  function markdownBlocks(text) {
    var lines = String(text || "").replace(/\r\n?/g, "\n").split("\n");
    var out = [];
    var i = 0;
    function flushParagraph(buffer) {
      if (buffer.length) { out.push({ type: "paragraph", text: buffer.join(" ") }); }
      buffer.length = 0;
    }
    var paragraph = [];
    while (i < lines.length) {
      var line = lines[i];
      if (!line.trim()) { flushParagraph(paragraph); i += 1; continue; }
      var fence = /^```([A-Za-z0-9+#._-]*)\s*$/.exec(line);
      if (fence) {
        flushParagraph(paragraph);
        var code = [];
        i += 1;
        while (i < lines.length && !/^```/.test(lines[i])) { code.push(lines[i]); i += 1; }
        i += 1;
        var fenceLang = String(fence[1] || "").toLowerCase();
        out.push(fenceLang === "math" || fenceLang === "latex"
          ? { type: "math", latex: code.join("\n") }
          : { type: "code", lang: fence[1] || "", text: code.join("\n") });
        continue;
      }
      var heading = /^(#{1,6})\s+(.*)$/.exec(line);
      if (heading) {
        flushParagraph(paragraph);
        out.push({ type: "heading", level: heading[1].length, text: heading[2] });
        i += 1;
        continue;
      }
      if (/^-{3,}\s*$/.test(line)) {
        flushParagraph(paragraph);
        out.push({ type: "divider" });
        i += 1;
        continue;
      }
      if (/^\|/.test(line) && i + 1 < lines.length && /^\|[\s:|-]+\|?\s*$/.test(lines[i + 1])) {
        flushParagraph(paragraph);
        var head = splitRow(line);
        i += 2;
        var rows = [];
        while (i < lines.length && /^\|/.test(lines[i])) { rows.push(splitRow(lines[i])); i += 1; }
        out.push({ type: "table", head: head, rows: rows });
        continue;
      }
      if (/^>\s?/.test(line)) {
        flushParagraph(paragraph);
        var quote = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) {
          quote.push(lines[i].replace(/^>\s?/, ""));
          i += 1;
        }
        out.push({ type: "quote", text: quote.join(" ") });
        continue;
      }
      if (/^([-*+]|\d+[.)])\s+/.test(line)) {
        flushParagraph(paragraph);
        var ordered = /^\d/.test(line);
        var items = [];
        while (i < lines.length && /^([-*+]|\d+[.)])\s+/.test(lines[i])) {
          items.push(lines[i].replace(/^([-*+]|\d+[.)])\s+/, ""));
          i += 1;
        }
        out.push({ type: "list", ordered: ordered, items: items });
        continue;
      }
      var mediaLine = /^(!\[([^\]]*)\]\(([^)]+)\)|\[(video|animation|image)\]\(([^)]+)\))\s*$/.exec(line);
      if (mediaLine) {
        flushParagraph(paragraph);
        if (mediaLine[1].charAt(0) === "!") {
          out.push({ type: "image", src: mediaLine[3], alt: mediaLine[2] });
        } else {
          out.push({ type: mediaLine[4], src: mediaLine[5], alt: mediaLine[4] });
        }
        i += 1;
        continue;
      }
      paragraph.push(line.trim());
      i += 1;
    }
    flushParagraph(paragraph);
    return out;
  }

  function splitRow(line) {
    return String(line).replace(/^\|/, "").replace(/\|$/, "").split("|")
      .map(function (cell) { return cell.trim(); });
  }

  /* ── block renderer ───────────────────────────────────────────────────── */

  function renderBlocks(host, blocks, ctx, gallery) {
    var rows = list(blocks);
    rows.forEach(function (raw) {
      var block = raw && typeof raw === "object" ? raw : { type: "paragraph", text: asText(raw) };
      var type = String(block.type || "paragraph").toLowerCase();
      if (type === "card") {
        var card = el("section", "pf-canvas-card");
        if (block.title) { card.appendChild(el("h3", "pf-canvas-card-title", block.title)); }
        renderBlocks(card, list(block.blocks), ctx, gallery);
        host.appendChild(card);
      } else if (type === "math") {
        var latex = String(block.latex || block.text || "");
        var math = el("div", "pf-canvas-math");
        var rendered = false;
        if (global.temml && typeof global.temml.renderToString === "function") {
          try {
            math.innerHTML = global.temml.renderToString(latex,
              { displayMode: true, throwOnError: false, trust: false });
            rendered = true;
          } catch (ignored) { rendered = false; }
        }
        if (!rendered) {
          math.setAttribute("data-math", "source-only");
          math.appendChild(el("pre", "pf-canvas-code", latex));
        }
        host.appendChild(math);
        if (rendered) {
          var mathSource = el("details", "pf-canvas-source");
          mathSource.appendChild(el("summary", "pf-canvas-source-summary", "LaTeX source"));
          var mathPre = el("pre", "pf-canvas-code");
          mathPre.setAttribute("data-lang", "latex");
          mathPre.setAttribute("data-lang-label", "LaTeX");
          mathPre.appendChild(el("code", "", latex));
          mathSource.appendChild(mathPre);
          host.appendChild(mathSource);
        }
      } else if (type === "heading") {
        var level = Math.min(6, Math.max(2, Number(block.level) || 3));
        host.appendChild(el("h" + level, "pf-canvas-heading", block.text));
      } else if (type === "markdown" || type === "text") {
        var inner = el("div", "pf-canvas-prose");
        renderBlocks(inner, markdownBlocks(block.text), ctx, gallery);
        host.appendChild(inner);
      } else if (type === "paragraph") {
        var para = el("p", "pf-canvas-paragraph");
        renderInline(para, block.text, ctx);
        host.appendChild(para);
      } else if (type === "list") {
        var node = el(block.ordered ? "ol" : "ul", "pf-canvas-list");
        list(block.items).forEach(function (item) {
          var li = el("li");
          renderInline(li, item, ctx);
          node.appendChild(li);
        });
        host.appendChild(node);
      } else if (type === "quote") {
        var quote = el("blockquote", "pf-canvas-quote");
        renderInline(quote, block.text, ctx);
        if (block.cite) { quote.appendChild(el("cite", "", block.cite)); }
        host.appendChild(quote);
      } else if (type === "code") {
        var label = languageLabel(block.lang);
        var pre = el("pre", "pf-canvas-code");
        pre.appendChild(el("code", "", block.text || ""));
        if (block.lang) {
          pre.setAttribute("data-lang", String(block.lang));
          if (label) { pre.setAttribute("data-lang-label", label); }
        }
        if (block.gloss) {
          var gloss = el("p", "pf-canvas-gloss");
          gloss.appendChild(el("b", "", "English reading"));
          var glossText = el("span", "", String(block.gloss));
          gloss.appendChild(glossText);
          host.appendChild(gloss);
          var source = el("details", "pf-canvas-source");
          source.appendChild(el("summary", "pf-canvas-source-summary",
            (label || "Source") + " source"));
          source.appendChild(pre);
          host.appendChild(source);
        } else {
          host.appendChild(pre);
        }
      } else if (type === "callout" || type === "note") {
        var callout = el("div", "pf-canvas-callout is-" + String(block.tone || "info"));
        callout.setAttribute("role", "note");
        renderInline(callout, block.text, ctx);
        host.appendChild(callout);
      } else if (type === "chart") {
        renderChartBlock(host, block, ctx);
      } else if (type === "mermaid") {
        renderMermaidBlock(host, block);
      } else if (type === "stats") {
        renderStatsBlock(host, block, ctx);
      } else if (type === "timeline") {
        renderTimelineBlock(host, block, ctx);
      } else if (type === "table") {
        host.appendChild(renderTable(block, ctx));
      } else if (type === "image" || type === "video" || type === "animation") {
        renderMediaBlock(host, block, type, ctx, gallery);
      } else if (type === "figure" || type === "svg" || type === "html") {
        renderFigure(host, block, ctx, gallery);
      } else if (type === "divider") {
        host.appendChild(el("hr", "pf-canvas-rule"));
      } else if (type === "artifacts") {
        renderArtifacts(host, list(block.items), ctx, gallery);
      } else {
        var fallback = el("p", "pf-canvas-paragraph");
        renderInline(fallback, block.text || "", ctx);
        host.appendChild(fallback);
      }
    });
  }

  /* ── rich blocks ────────────────────────────────────────────────────────
   * The specification's formatting, diagram and chart patterns. A block that
   * cannot be parsed stays its source; nothing is invented from bad data. */
  function docStyle() {
    return global.PFDocStyle && typeof global.PFDocStyle.normalizeChart === "function"
      ? global.PFDocStyle : null;
  }

  function chartOf(block) {
    var style = docStyle();
    if (!style) { return null; }
    var spec = block && (block.spec || block.chart);
    if (!spec && block && block.text) {
      try { spec = JSON.parse(String(block.text)); } catch (ignored) { spec = null; }
    }
    return spec ? style.normalizeChart(spec) : null;
  }

  function chartTable(block, chart, ctx) {
    if (chart && chart.type === "heatmap") {
      var head = [""].concat(chart.cols || []);
      var rows = (chart.matrix || []).map(function (row, index) {
        return [(chart.rowLabels || [])[index] || ""].concat(row);
      });
      return renderTable({ head: head, rows: rows }, ctx);
    }
    if (chart && chart.type === "scatter") {
      var pairs = [];
      (chart.series || []).forEach(function (series) {
        (series.points || []).forEach(function (point) {
          pairs.push([series.name || "", point[0], point[1]]);
        });
      });
      return renderTable({ head: ["Series", "x", "y"], rows: pairs }, ctx);
    }
    if (chart) {
      return renderTable({
        head: [""].concat((chart.series || []).map(function (series, index) {
          return series.name || "series " + (index + 1);
        })),
        rows: (chart.labels || []).map(function (label, index) {
          return [label].concat((chart.series || []).map(function (series) {
            return series.values[index];
          }));
        })
      }, ctx);
    }
    return null;
  }

  function renderChartBlock(host, block, ctx) {
    var style = docStyle();
    var chart = chartOf(block);
    if (!style || !chart) {
      host.appendChild(el("pre", "pf-canvas-code", String(block.text || "")));
      return;
    }
    var figure = el("figure", "pf-canvas-chart");
    if (style.CHART_TYPES.indexOf(chart.type) === -1) {
      var table = chartTable(block, chart, ctx);
      if (table) { figure.appendChild(table); }
      figure.appendChild(el("figcaption", "pf-canvas-chart-note",
        "Chart type “" + chart.type + "” is not rendered inline; its data is shown as a table."));
      host.appendChild(figure);
      return;
    }
    var art = el("div", "pf-canvas-chart-art");
    art.innerHTML = style.chartSvg(chart);
    figure.appendChild(art);
    if (chart.title) {
      figure.appendChild(el("figcaption", "pf-canvas-chart-caption", chart.title));
    }
    host.appendChild(figure);
  }

  var mermaidState = { loading: false, ready: false, queue: [] };

  function mermaidFlush() {
    if (!mermaidState.ready || !global.mermaid || !mermaidState.queue.length) { return; }
    var nodes = mermaidState.queue.splice(0, mermaidState.queue.length);
    try {
      global.mermaid.run({ nodes: nodes }).catch(function (err) {
        nodes.forEach(function (node) {
          if (node.getAttribute("data-mermaid-state") === "done") { return; }
          node.setAttribute("data-mermaid-state", "error");
          node.textContent = node.getAttribute("data-mermaid-source") || "";
          node.title = "Diagram could not be rendered: " + String(err && err.message || err);
        });
      });
    } catch (err) {
      nodes.forEach(function (node) { node.setAttribute("data-mermaid-state", "error"); });
    }
  }

  function ensureMermaid(node) {
    mermaidState.queue.push(node);
    if (mermaidState.ready) { mermaidFlush(); return; }
    if (mermaidState.loading) { return; }
    mermaidState.loading = true;
    var script = global.document.createElement("script");
    script.src = "gui/shared/mermaid.min.js";
    script.async = true;
    script.onload = function () {
      mermaidState.loading = false;
      mermaidState.ready = true;
      try {
        global.mermaid.initialize({
          startOnLoad: false,
          securityLevel: "strict",
          theme: (global.document.documentElement.dataset.theme === "light" ? "default" : "dark")
        });
      } catch (ignored) { /* the defaults still render */ }
      mermaidFlush();
    };
    script.onerror = function () {
      mermaidState.loading = false;
      mermaidState.queue.splice(0, mermaidState.queue.length).forEach(function (target) {
        target.setAttribute("data-mermaid-state", "error");
      });
    };
    global.document.head.appendChild(script);
  }

  function renderMermaidBlock(host, block) {
    var text = String(block.text || block.source || "").trim();
    if (!text) { return; }
    var figure = el("figure", "pf-canvas-mermaid");
    var pre = el("pre", "mermaid");
    pre.textContent = text;
    pre.setAttribute("data-mermaid-source", text);
    figure.appendChild(pre);
    host.appendChild(figure);
    ensureMermaid(pre);
  }

  function renderStatsBlock(host, block, ctx) {
    var style = docStyle();
    var items = style && style.normalizeStats
      ? style.normalizeStats(block.items || block.text || []) : [];
    if (!items.length) {
      host.appendChild(el("pre", "pf-canvas-code", String(block.text || "")));
      return;
    }
    var grid = el("div", "pf-canvas-stats");
    items.forEach(function (item) {
      var card = el("div", "pf-canvas-stat");
      card.appendChild(el("span", "pf-canvas-stat-value", item.value));
      card.appendChild(el("span", "pf-canvas-stat-label", item.label));
      if (item.note) { card.appendChild(el("span", "pf-canvas-stat-note", item.note)); }
      grid.appendChild(card);
    });
    host.appendChild(grid);
  }

  function renderTimelineBlock(host, block, ctx) {
    var style = docStyle();
    var steps = style && style.normalizeTimeline
      ? style.normalizeTimeline(block.items || block.text || []) : [];
    if (!steps.length) {
      host.appendChild(el("pre", "pf-canvas-code", String(block.text || "")));
      return;
    }
    var listNode = el("ol", "pf-canvas-timeline");
    steps.forEach(function (step) {
      var item = el("li");
      if (step.when) { item.appendChild(el("span", "pf-canvas-timeline-when", step.when)); }
      var title = el("strong");
      renderInline(title, step.title, ctx);
      item.appendChild(title);
      if (step.text) {
        var para = el("p");
        renderInline(para, step.text, ctx);
        item.appendChild(para);
      }
      listNode.appendChild(item);
    });
    host.appendChild(listNode);
  }

  function renderTable(block, ctx) {
    var wrap = el("div", "pf-canvas-tablewrap");
    var table = el("table", "pf-canvas-table");
    var head = list(block.head);
    if (head.length) {
      var thead = el("thead");
      var tr = el("tr");
      head.forEach(function (cell) {
        var th = el("th");
        renderInline(th, cell, ctx);
        tr.appendChild(th);
      });
      thead.appendChild(tr);
      table.appendChild(thead);
    }
    var body = el("tbody");
    list(block.rows).forEach(function (row) {
      var tr = el("tr");
      list(row).forEach(function (cell) {
        var td = el("td");
        renderInline(td, cell, ctx);
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    table.appendChild(body);
    wrap.appendChild(table);
    return wrap;
  }

  function mediaItem(block, kind) {
    return {
      kind: kind,
      src: safeUrl(block.src || block.url),
      title: block.title || block.alt || t("canvas.media." + kind, kind),
      caption: block.caption || "",
      alt: block.alt || block.caption || "",
      mime: block.mime || "",
      poster: safeUrl(block.poster),
      downloadUrl: safeUrl(block.downloadUrl || block.src || block.url),
      filename: block.filename || ""
    };
  }

  function renderMediaBlock(host, block, kind, ctx, gallery) {
    var item = mediaItem(block, kind);
    if (!item.src) {
      host.appendChild(el("p", "pf-canvas-media-missing",
        t("canvas.media.no_source", "This item has no downloadable source.")));
      return;
    }
    var figure = el("figure", "pf-canvas-figure");
    var stage = el("div", "pf-canvas-figure-art");
    var media;
    if (kind === "video" || /\.(webm|mp4)(\?|$)/i.test(item.src)) {
      media = el("video", "pf-canvas-media");
      media.controls = true;
      media.preload = "metadata";
      media.muted = kind === "animation";
      media.loop = kind === "animation";
      media.playsInline = true;
      if (item.poster) { media.poster = item.poster; }
      if (kind === "animation" && !ctx.reduceMotion) { media.autoplay = true; }
      media.setAttribute("aria-label", item.alt || item.title);
      media.src = item.src;
      media.addEventListener("loadeddata", function () { stage.classList.remove("is-loading"); });
      media.addEventListener("error", function () {
        stage.classList.remove("is-loading");
        stage.appendChild(el("p", "pf-canvas-media-error",
          t("canvas.media.preview_failed", "Preview unavailable. Use Save to download this item.")));
      });
    } else {
      media = el("img", "pf-canvas-media");
      media.loading = "lazy";
      media.alt = item.alt || item.title;
      media.src = item.src;
      media.addEventListener("load", function () { stage.classList.remove("is-loading"); });
      media.addEventListener("error", function () {
        stage.classList.remove("is-loading");
        stage.appendChild(el("p", "pf-canvas-media-error",
          t("canvas.media.preview_failed", "Preview unavailable. Use Save to download this item.")));
      });
    }
    stage.appendChild(media);
    var open = el("button", "pf-canvas-figure-open",
      t("canvas.media.open", "Open in the media viewer"));
    open.type = "button";
    open.addEventListener("click", function () {
      openMedia({ items: gallery, start: gallery.indexOf(item), trigger: open });
    });
    stage.appendChild(open);
    if (gallery.indexOf(item) < 0) { gallery.push(item); }
    figure.appendChild(stage);
    var caption = el("figcaption", "pf-canvas-caption");
    caption.appendChild(el("b", "", item.title));
    if (item.caption) { caption.appendChild(el("span", "pf-canvas-caption-sub", item.caption)); }
    figure.appendChild(caption);
    var actions = el("div", "pf-canvas-figure-actions");
    var save = el("button", "pf-canvas-action", t("canvas.media.save", "Save this item"));
    save.type = "button";
    var status = el("span", "pf-canvas-status", "");
    status.setAttribute("role", "status");
    function say(message, failed) {
      status.textContent = message || "";
      status.classList.toggle("is-error", Boolean(failed));
    }
    save.addEventListener("click", function () {
      save.disabled = true;
      saveMedia(item, say).then(function () { save.disabled = false; });
    });
    actions.appendChild(save);
    actions.appendChild(status);
    figure.appendChild(actions);
    host.appendChild(figure);
  }

  function renderFigure(host, block, ctx, gallery) {
    var figure = el("figure", "pf-canvas-figure");
    var art = el("div", "pf-canvas-figure-art is-drawing");
    if (block.svg) {
      art.innerHTML = String(block.svg);
    } else if (block.src) {
      var frame = el("iframe", "pf-canvas-frame");
      frame.setAttribute("sandbox", "allow-scripts");
      frame.setAttribute("referrerpolicy", "no-referrer");
      frame.title = String(block.title || t("canvas.figure", "Figure"));
      frame.src = safeUrl(block.src);
      art.appendChild(frame);
    } else if (block.html) {
      /* A figure bundle is data, not a document: it is sandboxed with no
       * same-origin and no top navigation. */
      var bundle = el("iframe", "pf-canvas-frame");
      bundle.setAttribute("sandbox", "allow-scripts");
      bundle.title = String(block.title || t("canvas.figure", "Figure"));
      bundle.srcdoc = String(block.html);
      art.appendChild(bundle);
    } else {
      return;
    }
    figure.appendChild(art);
    var caption = el("figcaption", "pf-canvas-caption");
    caption.appendChild(el("b", "", block.title || t("canvas.figure", "Figure")));
    if (block.caption) { caption.appendChild(el("span", "pf-canvas-caption-sub", block.caption)); }
    figure.appendChild(caption);
    var actions = el("div", "pf-canvas-figure-actions");
    if (block.svg) {
      var svg = String(block.svg);
      var item = {
        kind: "image", src: "data:image/svg+xml;base64," +
          global.btoa(unescape(encodeURIComponent(svg))),
        title: block.title || "figure", caption: block.caption || "",
        alt: block.alt || block.title || "figure", mime: "image/svg+xml",
        filename: String(block.id || "figure"), svg: svg
      };
      if (gallery.indexOf(item) < 0) { gallery.push(item); }
      var open = el("button", "pf-canvas-action", t("canvas.media.open", "Open in the media viewer"));
      open.type = "button";
      open.addEventListener("click", function () {
        openMedia({ items: gallery, start: gallery.indexOf(item), trigger: open });
      });
      actions.appendChild(open);
      var saveSvg = el("button", "pf-canvas-action", t("canvas.save_svg", "Save SVG"));
      saveSvg.type = "button";
      saveSvg.addEventListener("click", function () {
        downloadText(String(block.id || "figure") + ".svg", svg, "image/svg+xml");
      });
      actions.appendChild(saveSvg);
    }
    if (actions.childNodes.length) { figure.appendChild(actions); }
    host.appendChild(figure);
  }

  function renderArtifacts(host, rows, ctx, gallery) {
    if (!rows.length) { return; }
    var section = el("section", "pf-canvas-artifacts");
    section.appendChild(el("h3", "pf-canvas-heading",
      t("canvas.artifacts", "Suitable artifacts")));
    rows.forEach(function (row) {
      var kind = String(row.kind || "").toLowerCase();
      var url = safeUrl(row.url || row.open || row.src);
      var figure = el("div", "pf-canvas-artifact");
      var copy = el("div", "pf-canvas-artifact-copy");
      copy.appendChild(el("b", "", row.title || row.id || "artifact"));
      if (row.caption) { copy.appendChild(el("span", "pf-canvas-caption-sub", row.caption)); }
      if (row.status) {
        copy.appendChild(el("span", "pf-canvas-artifact-status", String(row.status)));
      }
      figure.appendChild(copy);
      var actions = el("div", "pf-canvas-figure-actions");
      if (row.svg) {
        var item = {
          kind: "image",
          src: "data:image/svg+xml;base64," +
            global.btoa(unescape(encodeURIComponent(String(row.svg)))),
          title: row.title || row.id || "artifact", caption: row.caption || "",
          alt: row.alt || row.title || "artifact", mime: "image/svg+xml",
          filename: String(row.id || "artifact"), svg: String(row.svg)
        };
        if (gallery.indexOf(item) < 0) { gallery.push(item); }
        var openSvg = el("button", "pf-canvas-action", t("canvas.media.open", "Open in the media viewer"));
        openSvg.type = "button";
        openSvg.addEventListener("click", function () {
          openMedia({ items: gallery, start: gallery.indexOf(item), trigger: openSvg });
        });
        actions.appendChild(openSvg);
        var save = el("button", "pf-canvas-action", t("canvas.save_svg", "Save SVG"));
        save.type = "button";
        save.addEventListener("click", function () {
          downloadText(String(row.id || "artifact") + ".svg", String(row.svg), "image/svg+xml");
        });
        actions.appendChild(save);
      } else if (url && (kind === "image" || kind === "video" || kind === "animation" ||
                         /^image\//.test(String(row.mime || "")) ||
                         /^video\//.test(String(row.mime || "")))) {
        var media = {
          kind: kind || "image", src: url, title: row.title || row.id || "artifact",
          caption: row.caption || "", alt: row.alt || row.title || "artifact",
          mime: row.mime || "", downloadUrl: url, filename: String(row.id || "artifact")
        };
        if (gallery.indexOf(media) < 0) { gallery.push(media); }
        var open = el("button", "pf-canvas-action", t("canvas.media.open", "Open in the media viewer"));
        open.type = "button";
        open.addEventListener("click", function () {
          openMedia({ items: gallery, start: gallery.indexOf(media), trigger: open });
        });
        actions.appendChild(open);
        var save2 = el("button", "pf-canvas-action", t("canvas.media.save", "Save this item"));
        save2.type = "button";
        save2.addEventListener("click", function () { saveMedia(media); });
        actions.appendChild(save2);
      } else if (url) {
        var link = el("a", "pf-canvas-action", t("canvas.open_file", "Open file"));
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        actions.appendChild(link);
      }
      figure.appendChild(actions);
      section.appendChild(figure);
    });
    host.appendChild(section);
  }

  /* ── media viewer (the coupled second modal) ──────────────────────────── */

  var viewer = null;

  function closeMedia() {
    if (!viewer) { return; }
    var node = viewer.node;
    var back = viewer.returnTo;
    viewer = null;
    if (node && node.parentNode) { node.parentNode.removeChild(node); }
    if (back && back.focus) { try { back.focus(); } catch (ignored) { /* gone */ } }
  }

  function openMedia(options) {
    if (!DOC) { return null; }
    closeMedia();
    var items = list(options && options.items).filter(function (row) {
      return row && safeUrl(row.src);
    });
    if (!items.length) { return null; }
    var start = Math.min(Math.max(Number(options.start) || 0, 0), items.length - 1);
    var overlay = el("div", "pf-canvas-media-overlay");
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-label", t("canvas.viewer.title", "Artifact viewer"));
    var panel = el("div", "pf-canvas-media-panel");
    var head = el("div", "pf-canvas-media-head");
    var title = el("h3", "pf-canvas-heading", t("canvas.viewer.title", "Artifact viewer"));
    head.appendChild(title);
    var spacer = el("span", "pf-canvas-spacer");
    head.appendChild(spacer);
    var counter = el("span", "pf-canvas-counter", "");
    head.appendChild(counter);
    var closeButton = el("button", "pf-canvas-action", t("canvas.close", "Close"));
    closeButton.type = "button";
    closeButton.addEventListener("click", closeMedia);
    head.appendChild(closeButton);
    panel.appendChild(head);
    var body = el("div", "pf-canvas-media-body");
    panel.appendChild(body);
    var foot = el("div", "pf-canvas-media-foot");
    var prev = el("button", "pf-canvas-action", t("canvas.previous", "Previous"));
    prev.type = "button";
    var next = el("button", "pf-canvas-action", t("canvas.next", "Next"));
    next.type = "button";
    var save = el("button", "pf-canvas-action", t("canvas.media.save", "Save this item"));
    save.type = "button";
    var status = el("span", "pf-canvas-status", "");
    status.setAttribute("role", "status");
    foot.appendChild(prev);
    foot.appendChild(next);
    foot.appendChild(save);
    foot.appendChild(status);
    panel.appendChild(foot);
    overlay.appendChild(panel);

    function current() { return items[start]; }

    function say(message, failed) {
      status.textContent = message || "";
      status.classList.toggle("is-error", Boolean(failed));
    }

    function paint() {
      clear(body);
      var item = current();
      counter.textContent = (start + 1) + " / " + items.length;
      prev.disabled = start <= 0;
      next.disabled = start >= items.length - 1;
      var art = el("div", "pf-canvas-media-stage");
      if (item.kind === "video" || /^video\//.test(String(item.mime || ""))) {
        var video = el("video", "pf-canvas-media-full");
        video.controls = true;
        video.autoplay = true;
        video.muted = true;
        video.playsInline = true;
        video.preload = "metadata";
        video.setAttribute("aria-label", item.alt || item.title || "Video");
        if (item.poster) { video.poster = item.poster; }
        video.src = item.src;
        art.appendChild(video);
      } else if (/^image\/svg\+xml/.test(String(item.mime || "")) || item.svg) {
        var svg = String(item.svg || "");
        if (svg) {
          var holder = el("div", "pf-canvas-svg");
          holder.innerHTML = svg;
          art.appendChild(holder);
        } else {
          var img = el("img", "pf-canvas-media-full");
          img.alt = item.alt || item.title || "Figure";
          img.src = item.src;
          art.appendChild(img);
        }
      } else if (/^text\/html/.test(String(item.mime || ""))) {
        var frame = el("iframe", "pf-canvas-frame is-full");
        frame.setAttribute("sandbox", "allow-scripts");
        frame.title = item.title || "Figure";
        frame.src = item.src;
        art.appendChild(frame);
      } else {
        var image = el("img", "pf-canvas-media-full");
        image.alt = item.alt || item.title || "Image";
        image.src = item.src;
        art.appendChild(image);
      }
      body.appendChild(art);
      var caption = el("div", "pf-canvas-media-meta");
      caption.appendChild(el("b", "", item.title || item.kind || "Artifact"));
      if (item.caption) { caption.appendChild(el("p", "", item.caption)); }
      if (item.source) { caption.appendChild(el("p", "pf-canvas-caption-sub", item.source)); }
      body.appendChild(caption);
      title.textContent = item.title || t("canvas.viewer.title", "Artifact viewer");
    }

    prev.addEventListener("click", function () { start = Math.max(0, start - 1); paint(); });
    next.addEventListener("click", function () { start = Math.min(items.length - 1, start + 1); paint(); });
    save.addEventListener("click", function () {
      save.disabled = true;
      saveMedia(current(), say).then(function () { save.disabled = false; });
    });
    overlay.addEventListener("click", function (event) {
      if (event.target === overlay) { closeMedia(); }
    });
    overlay.addEventListener("keydown", function (event) {
      if (event.key === "Escape") { event.preventDefault(); closeMedia(); return; }
      if (event.key === "ArrowLeft" && start > 0) { start -= 1; paint(); return; }
      if (event.key === "ArrowRight" && start < items.length - 1) { start += 1; paint(); return; }
      if (event.key !== "Tab") { return; }
      var nodes = panel.querySelectorAll("button, [href], video, iframe");
      if (!nodes.length) { return; }
      var first = nodes[0];
      var last = nodes[nodes.length - 1];
      if (event.shiftKey && DOC.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && DOC.activeElement === last) { event.preventDefault(); first.focus(); }
    });
    DOC.body.appendChild(overlay);
    viewer = { node: overlay, returnTo: options.trigger || null };
    paint();
    closeButton.focus();
    return { close: closeMedia, /**
     * Replace the viewer's items without closing it. A caller that streams new
     * artifacts into an open document can keep the reader in place.
     */
      update: function (rows, at) {
        items = list(rows).filter(function (row) { return row && safeUrl(row.src); });
        start = Math.min(Math.max(Number(at) || 0, 0), Math.max(items.length - 1, 0));
        if (!items.length) { closeMedia(); return; }
        paint();
      } };
  }

  /* ── pipeline + terminal log ──────────────────────────────────────────── */

  var STATUS = {
    complete: "complete", completed: "complete", done: "complete", success: "complete",
    ok: "complete", passed: "complete", finished: "complete",
    running: "running", in_progress: "running", active: "running", live: "running",
    started: "running", working: "running",
    failed: "failed", error: "failed", errored: "failed", blocked: "failed",
    stopped: "stopped", halted: "stopped", cancelled: "stopped",
    canceled: "stopped", aborted: "stopped", skipped: "stopped",
    inactive: "inactive", pending: "inactive", queued: "inactive",
    not_started: "inactive", unstarted: "inactive", idle: "inactive",
    planned: "inactive", unknown: "inactive"
  };

  function statusWord(value) {
    var key = String(value || "").toLowerCase().replace(/[\s-]+/g, "_");
    return STATUS[key] || "inactive";
  }

  function statusLabel(value) {
    var word = statusWord(value);
    return t("canvas.status." + word, word);
  }

  function clock(value) {
    var number = Number(value);
    if (!isFinite(number) || number <= 0) { return "—"; }
    if (number > 1e12) { number = number / 1000; }
    try {
      return new Date(number * 1000).toLocaleTimeString([], {
        hour: "2-digit", minute: "2-digit", second: "2-digit"
      });
    } catch (ignored) { return "—"; }
  }

  function renderPipeline(host, stages, live) {
    var rows = list(stages).filter(function (row) { return row && (row.id || row.label); });
    if (!rows.length) { return; }
    var section = el("section", "pf-canvas-pipeline");
    section.setAttribute("aria-label", t("canvas.pipeline", "Pipeline"));
    var head = el("div", "pf-canvas-pipeline-head");
    head.appendChild(el("h3", "pf-canvas-title", t("canvas.pipeline", "Pipeline")));
    var done = rows.filter(function (row) { return statusWord(row.status) === "complete"; }).length;
    head.appendChild(el("span", "pf-canvas-count",
      t("canvas.pipeline.count", "{done}/{total} complete · {total} stages",
        { done: done, total: rows.length })));
    var running = rows.filter(function (row) { return statusWord(row.status) === "running"; })[0];
    if (running) {
      head.appendChild(el("span", "pf-canvas-live is-live",
        t("canvas.stage.running_stage", "Running: {stage}",
          { stage: running.label || running.id })));
    } else if (live) {
      head.appendChild(el("span", "pf-canvas-live is-live", t("canvas.live", "LIVE")));
    }
    section.appendChild(head);
    var strip = el("ol", "pf-canvas-stages");
    rows.forEach(function (row, index) {
      var word = statusWord(row.status);
      var item = el("li", "pf-canvas-stage is-" + word);
      item.setAttribute("data-stage", String(row.id || index));
      if (word === "running") { item.setAttribute("aria-current", "step"); }
      var dot = el("span", "pf-canvas-dot");
      dot.setAttribute("aria-hidden", "true");
      item.appendChild(dot);
      var text = el("span", "pf-canvas-stage-text");
      text.appendChild(el("span", "pf-canvas-stage-index",
        String(index + 1) + ". " + String(row.label || row.id || "stage")));
      text.appendChild(el("span", "pf-canvas-stage-status", statusLabel(word)));
      item.appendChild(text);
      item.title = [row.label || row.id, statusLabel(word), row.detail || ""]
        .filter(Boolean).join(" · ");
      strip.appendChild(item);
    });
    section.appendChild(strip);
    var detail = rows.filter(function (row) { return row.detail; });
    if (detail.length) {
      var facts = el("dl", "pf-canvas-stage-facts");
      detail.forEach(function (row) {
        facts.appendChild(el("dt", "", String(row.label || row.id)));
        facts.appendChild(el("dd", "", String(row.detail)));
      });
      section.appendChild(facts);
    }
    host.appendChild(section);
  }

  function renderTerminal(host, options) {
    var events = list(options.events);
    var metrics = options.metrics && typeof options.metrics === "object" ? options.metrics : {};
    if (!events.length && !Object.keys(metrics).length) { return; }
    var stages = list(options.stages);
    var section = el("section", "pf-canvas-terminal");
    section.setAttribute("aria-label", t("canvas.terminal", "Terminal event log"));
    var head = el("div", "pf-canvas-terminal-head");
    var titles = el("div", "pf-canvas-terminal-titles");
    titles.appendChild(el("h3", "pf-canvas-title", t("canvas.terminal", "Terminal event log")));
    var sub = el("p", "pf-canvas-terminal-sub", "");
    titles.appendChild(sub);
    head.appendChild(titles);
    var actions = el("div", "pf-canvas-terminal-actions");
    var filter = el("select", "pf-canvas-select");
    filter.setAttribute("aria-label", t("canvas.terminal.filter", "Filter events by stage"));
    var all = el("option", "", t("canvas.terminal.all", "All stages"));
    all.value = "";
    filter.appendChild(all);
    stages.forEach(function (row) {
      var option = el("option", "", String(row.label || row.id || ""));
      option.value = String(row.id || row.label || "");
      filter.appendChild(option);
    });
    filter.disabled = !stages.length;
    actions.appendChild(filter);
    var running = options.live === true || list(options.stages).some(function (row) {
      return statusWord(row.status) === "running";
    });
    actions.appendChild(el("span", "pf-canvas-live" + (running ? " is-live" : ""),
      running ? t("canvas.live", "LIVE") : t("canvas.idle", "IDLE")));
    head.appendChild(actions);
    section.appendChild(head);

    var log = el("div", "pf-canvas-log");
    log.setAttribute("role", "log");
    log.setAttribute("aria-live", "off");
    section.appendChild(log);

    var chips = el("div", "pf-canvas-metrics");
    Object.keys(metrics).forEach(function (key) {
      var value = metrics[key];
      if (value === null || value === undefined || value === "") { return; }
      var chip = el("span", "pf-canvas-metric");
      chip.appendChild(el("span", "pf-canvas-metric-label", String(key).replace(/_/g, " ")));
      chip.appendChild(el("span", "pf-canvas-metric-value", asText(value)));
      chips.appendChild(chip);
    });
    if (chips.childNodes.length) { section.appendChild(chips); }
    host.appendChild(section);

    function paint() {
      var selected = filter.value;
      var rows = selected ? events.filter(function (row) {
        return String(row.stage || row.type || "") === selected;
      }) : events;
      sub.textContent = (selected
        ? t("canvas.terminal.filtered", "{stage} only", { stage: selected })
        : t("canvas.terminal.all_events", "All stages")) + " · " +
        rows.length + " " + (rows.length === 1
          ? t("canvas.event.one", "event") : t("canvas.event.many", "events"));
      clear(log);
      if (!rows.length) {
        log.appendChild(el("p", "pf-canvas-empty",
          t("canvas.terminal.no_events", "No run event has been recorded for this selection.")));
        return;
      }
      rows.slice(-200).forEach(function (row) {
        var level = String(row.level || "info").toLowerCase();
        var line = el("div", "pf-canvas-log-row is-" + level);
        line.appendChild(el("span", "pf-canvas-log-time", clock(row.at || row.timestamp || row.ts)));
        line.appendChild(el("span", "pf-canvas-log-stage",
          String(row.stage || row.type || "run")));
        var message = el("span", "pf-canvas-log-message", String(row.message || row.msg || ""));
        if (row.detail) {
          message.appendChild(el("span", "pf-canvas-log-detail", " · " + String(row.detail)));
        }
        line.appendChild(message);
        log.appendChild(line);
      });
      log.scrollTop = log.scrollHeight;
    }
    filter.addEventListener("change", paint);
    paint();
  }

  /* ── tabs + 3-pane lower section ──────────────────────────────────────── */

  function planPane(plan) {
    var steps = list(plan && plan.steps);
    var coverage = (plan && plan.coverage) || {};
    var statusTone = function (status) {
      var value = String(status || "");
      return value === "complete" ? "ok" : value === "failed" ? "bad"
        : value === "running" ? "live" : value === "not_observed" ? "idle" : undefined;
    };
    return {
      label: "Plan",
      empty: "This run recorded no task plan.",
      list: steps.map(function (step) {
        return { id: String(step.id), title: String(step.label || step.id),
                 meta: String(step.status || "pending"), tone: statusTone(step.status) };
      }),
      render: function (id) {
        var step = steps.filter(function (row) { return String(row.id) === String(id); })[0] || {};
        var blocks = [
          { type: "paragraph", text: "Status: " + String(step.status || "pending") +
              (step.detail ? " — " + String(step.detail) : "") },
          { type: "table", head: ["Needs", "Ids"], rows: [
            ["skills", (step.skills || []).join(", ") || "—"],
            ["tools", (step.tools || []).join(", ") || "—"],
            ["services", (step.services || []).join(", ") || "—"]
          ] },
          { type: "table", head: ["Registry", "Required", "Available", "Missing"],
            rows: ["skills", "tools", "services"].map(function (kind) {
              var row = coverage[kind] || {};
              return [kind, String((row.required || []).length),
                      String((row.available || []).length),
                      (row.missing || []).join(", ") || "—"];
            }) },
          { type: "callout", tone: coverage.complete ? "info" : "warn",
            text: coverage.complete
              ? "Every required skill/tool/service has a measured provider."
              : "One or more required providers are missing; the Plan tab names them." }
        ];
        if (plan && plan.task) {
          blocks.unshift({ type: "paragraph", text:
            "Task: " + String(plan.task.text || "") + " · domain " +
            String(plan.task.domain || "unknown") + " · intent " +
            String(plan.task.intent || "unknown") + " · mode " +
            String(plan.task.mode || "unknown") });
        }
        return {
          blocks: blocks,
          evidence: [
            "coverage ratio: " + String(coverage.ratio == null ? "—" : coverage.ratio),
            "not observed: " + (((plan && plan.tracking) || {}).not_observed || []).join(", ")
          ]
        };
      }
    };
  }

  function renderPanes(host, options, ctx, gallery) {
    var panes = options.panes && typeof options.panes === "object" ? options.panes : null;
    if (options.taskPlan && list(options.taskPlan.steps).length) {
      panes = panes ? Object.assign({}, panes) : {};
      if (!panes.plan) { panes.plan = planPane(options.taskPlan); }
    }
    if (!panes) { return; }
    var order = list(options.tabOrder).length ? list(options.tabOrder)
      : (panes.plan ? ["plan", "findings", "activity", "gaps"]
        : ["findings", "activity", "gaps"]);
    var keys = order.filter(function (key) {
      return panes[key] && typeof panes[key] === "object";
    });
    if (!keys.length) { return; }
    var section = el("section", "pf-canvas-workbench");
    var tabs = el("div", "pf-canvas-tabs");
    tabs.setAttribute("role", "tablist");
    var body = el("div", "pf-canvas-panes");
    var active = keys.indexOf(options.tab) >= 0 ? options.tab : keys[0];
    var columns = {
      list: el("div", "pf-canvas-pane pf-canvas-pane-list"),
      detail: el("div", "pf-canvas-pane pf-canvas-pane-detail"),
      side: el("div", "pf-canvas-pane pf-canvas-pane-side")
    };

    function paint() {
      clear(body);
      body.appendChild(columns.list);
      body.appendChild(columns.detail);
      body.appendChild(columns.side);
      var pane = panes[active] || {};
      var rows = list(pane.list);
      clear(columns.list);
      clear(columns.detail);
      clear(columns.side);
      columns.list.setAttribute("aria-label", String(pane.label || active));
      columns.detail.setAttribute("aria-label", t("canvas.pane.detail", "Detail"));
      columns.side.setAttribute("aria-label", t("canvas.pane.evidence", "Evidence"));
      columns.list.appendChild(el("h4", "pf-canvas-pane-title", String(pane.label || active)));
      if (!rows.length) {
        columns.list.appendChild(el("p", "pf-canvas-empty",
          String(pane.empty || t("canvas.pane.empty", "Nothing was recorded for this tab."))));
        return;
      }
      var selected = pane.selected && rows.some(function (row) {
        return String(row.id) === String(pane.selected);
      }) ? pane.selected : rows[0].id;
      rows.forEach(function (row) {
        var button = el("button", "pf-canvas-row" + (String(row.id) === String(selected) ? " is-active" : ""));
        button.type = "button";
        button.setAttribute("data-id", String(row.id));
        if (row.tone) { button.setAttribute("data-tone", String(row.tone)); }
        button.appendChild(el("span", "pf-canvas-row-title", String(row.title || row.id)));
        if (row.meta) { button.appendChild(el("span", "pf-canvas-row-meta", String(row.meta))); }
        button.addEventListener("click", function () {
          pane.selected = row.id;
          paint();
        });
        columns.list.appendChild(button);
      });
      var rendered = null;
      try {
        rendered = typeof pane.render === "function" ? pane.render(selected) : null;
      } catch (err) {
        rendered = { error: (err && err.message) || "render failed" };
      }
      if (rendered && rendered.error) {
        columns.detail.appendChild(el("p", "pf-canvas-empty", String(rendered.error)));
      } else {
        renderBlocks(columns.detail, list(rendered && rendered.blocks), ctx, gallery);
        if (rendered && list(rendered.evidence).length) {
          columns.side.appendChild(el("h4", "pf-canvas-pane-title",
            t("canvas.pane.evidence", "Evidence")));
          list(rendered.evidence).forEach(function (line) {
            columns.side.appendChild(el("p", "pf-canvas-evidence-row", asText(line)));
          });
        }
      }
    }

    keys.forEach(function (key) {
      var pane = panes[key];
      var button = el("button", "pf-canvas-tab" + (key === active ? " is-active" : ""));
      button.type = "button";
      button.setAttribute("role", "tab");
      button.setAttribute("aria-selected", key === active ? "true" : "false");
      button.setAttribute("tabindex", key === active ? "0" : "-1");
      var count = list(pane.list).length;
      button.textContent = String(pane.label || key) + (count ? " (" + count + ")" : "");
      button.addEventListener("click", function () {
        active = key;
        tabs.querySelectorAll(".pf-canvas-tab").forEach(function (node) {
          var on = node === button;
          node.classList.toggle("is-active", on);
          node.setAttribute("aria-selected", on ? "true" : "false");
          node.setAttribute("tabindex", on ? "0" : "-1");
        });
        paint();
      });
      tabs.appendChild(button);
    });
    tabs.addEventListener("keydown", function (event) {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (!event.target || event.target.getAttribute("role") !== "tab") return;
      var index = keys.indexOf(active);
      if (index < 0) index = 0;
      var next = -1;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") {
        next = (index + 1) % keys.length;
      } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
        next = (index - 1 + keys.length) % keys.length;
      } else if (event.key === "Home") {
        next = 0;
      } else if (event.key === "End") {
        next = keys.length - 1;
      }
      if (next < 0) return;
      event.preventDefault();
      active = keys[next];
      var buttons = Array.prototype.slice.call(tabs.querySelectorAll(".pf-canvas-tab"));
      buttons.forEach(function (node, i) {
        var on = i === next;
        node.classList.toggle("is-active", on);
        node.setAttribute("aria-selected", on ? "true" : "false");
        node.setAttribute("tabindex", on ? "0" : "-1");
      });
      if (buttons[next] && buttons[next].focus) buttons[next].focus();
      paint();
    });
    section.appendChild(tabs);
    section.appendChild(body);
    host.appendChild(section);
    paint();
  }

  /* ── exports ──────────────────────────────────────────────────────────── */

  function blocksToMarkdown(blocks) {
    var out = [];
    function media(block, kind) {
      if (kind === "image") { out.push("![" + (block.alt || block.title || "") + "](" + block.src + ")"); }
      else { out.push("[" + kind + "](" + block.src + ")"); }
      if (block.caption) { out.push("", "*" + block.caption + "*"); }
      out.push("");
    }
    list(blocks).forEach(function (block) {
      var type = String((block && block.type) || "paragraph").toLowerCase();
      if (type === "heading") {
        out.push(new Array(Math.min(6, Math.max(2, Number(block.level) || 3)) + 1).join("#") +
          " " + (block.text || ""));
        out.push("");
      } else if (type === "paragraph" || type === "quote" || type === "callout") {
        var prefix = type === "quote" ? "> " : "";
        out.push(prefix + String(block.text || "").replace(/\n/g, "\n" + prefix));
        out.push("");
      } else if (type === "markdown" || type === "text") {
        out.push(String(block.text || ""));
        out.push("");
      } else if (type === "list") {
        list(block.items).forEach(function (item, index) {
          out.push((block.ordered ? (index + 1) + ". " : "- ") + item);
        });
        out.push("");
      } else if (type === "code") {
        out.push("```" + (block.lang || ""));
        out.push(String(block.text || ""));
        out.push("```");
        out.push("");
      } else if (type === "table") {
        out.push("| " + list(block.head).join(" | ") + " |");
        out.push("| " + list(block.head).map(function () { return "---"; }).join(" | ") + " |");
        list(block.rows).forEach(function (row) {
          out.push("| " + list(row).join(" | ") + " |");
        });
        out.push("");
      } else if (type === "chart") {
        var chartText = block.text ? String(block.text) : JSON.stringify(block.spec || {});
        out.push("```chart");
        out.push(chartText);
        out.push("```");
        out.push("");
      } else if (type === "mermaid") {
        out.push("```mermaid");
        out.push(String(block.text || ""));
        out.push("```");
        out.push("");
      } else if (type === "stats") {
        var stats = (docStyle() && docStyle().normalizeStats
          ? docStyle().normalizeStats(block.items || []) : []);
        if (stats.length) {
          out.push("| Figure | What it measures |");
          out.push("| --- | --- |");
          stats.forEach(function (item) {
            out.push("| " + item.value + " | " + item.label +
              (item.note ? " (" + item.note + ")" : "") + " |");
          });
          out.push("");
        }
      } else if (type === "timeline") {
        var steps = (docStyle() && docStyle().normalizeTimeline
          ? docStyle().normalizeTimeline(block.items || []) : []);
        steps.forEach(function (step) {
          out.push("- " + (step.when ? step.when + " — " : "") + step.title +
            (step.text ? ": " + step.text : ""));
        });
        if (steps.length) { out.push(""); }
      } else if (type === "image" || type === "video" || type === "animation") {
        media(block, type);
      } else if (type === "figure" || type === "svg") {
        if (block.svg) {
          out.push("### " + (block.title || "Figure"));
          out.push("");
          out.push(String(block.svg));
          out.push("");
        }
      } else if (type === "divider") {
        out.push("---");
        out.push("");
      }
    });
    return out.join("\n").replace(/\n{3,}/g, "\n\n").trim() + "\n";
  }

  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function blocksToHtml(title, blocks) {
    var body = [];
    list(blocks).forEach(function (block) {
      var type = String((block && block.type) || "paragraph").toLowerCase();
      if (type === "heading" || type === "figure") {
        var level = Math.min(6, Math.max(2, Number(block.level) || 3));
        body.push("<h" + level + ">" + escapeHtml(block.text || block.title || "") + "</h" + level + ">");
      } else if (type === "paragraph") {
        body.push("<p>" + escapeHtml(block.text || "") + "</p>");
      } else if (type === "markdown" || type === "text") {
        body.push("<pre>" + escapeHtml(block.text || "") + "</pre>");
      } else if (type === "list") {
        var tag = block.ordered ? "ol" : "ul";
        body.push("<" + tag + ">" + list(block.items).map(function (item) {
          return "<li>" + escapeHtml(item) + "</li>";
        }).join("") + "</" + tag + ">");
      } else if (type === "code") {
        body.push("<pre><code>" + escapeHtml(block.text || "") + "</code></pre>");
      } else if (type === "quote") {
        body.push("<blockquote>" + escapeHtml(block.text || "") + "</blockquote>");
      } else if (type === "callout") {
        body.push("<p class=\"note\">" + escapeHtml(block.text || "") + "</p>");
      } else if (type === "chart") {
        var htmlChart = chartOf(block);
        if (htmlChart && docStyle().CHART_TYPES.indexOf(htmlChart.type) !== -1) {
          body.push("<figure>" + docStyle().chartSvg(htmlChart) +
            (htmlChart.title ? "<figcaption>" + escapeHtml(htmlChart.title) +
              "</figcaption>" : "") + "</figure>");
        } else if (htmlChart) {
          body.push("<p class=\"note\">Chart type “" + escapeHtml(htmlChart.type) +
            "” is not rendered inline; its data follows.</p>");
          var chartFallback = chartTable(block, htmlChart, null);
          if (chartFallback) { body.push(chartFallback.outerHTML); }
        } else {
          body.push("<pre><code>" + escapeHtml(block.text || "") + "</code></pre>");
        }
      } else if (type === "mermaid") {
        body.push("<figure><pre><code>" + escapeHtml(block.text || "") +
          "</code></pre><figcaption>Diagram source — rendered in the console reader." +
          "</figcaption></figure>");
      } else if (type === "stats") {
        var htmlStats = (docStyle() && docStyle().normalizeStats
          ? docStyle().normalizeStats(block.items || []) : []);
        body.push("<div class=\"stats\">" + htmlStats.map(function (item) {
          return "<div><strong>" + escapeHtml(item.value) + "</strong> " +
            escapeHtml(item.label) +
            (item.note ? " <small>" + escapeHtml(item.note) + "</small>" : "") + "</div>";
        }).join("") + "</div>");
      } else if (type === "timeline") {
        var htmlSteps = (docStyle() && docStyle().normalizeTimeline
          ? docStyle().normalizeTimeline(block.items || []) : []);
        body.push("<ol>" + htmlSteps.map(function (step) {
          return "<li>" + (step.when ? "<strong>" + escapeHtml(step.when) + "</strong> — " : "") +
            escapeHtml(step.title) + (step.text ? ": " + escapeHtml(step.text) : "") + "</li>";
        }).join("") + "</ol>");
      } else if (type === "table") {
        body.push("<table><thead><tr>" + list(block.head).map(function (cell) {
          return "<th>" + escapeHtml(cell) + "</th>";
        }).join("") + "</tr></thead><tbody>" + list(block.rows).map(function (row) {
          return "<tr>" + list(row).map(function (cell) {
            return "<td>" + escapeHtml(cell) + "</td>";
          }).join("") + "</tr>";
        }).join("") + "</tbody></table>");
      } else if (type === "image") {
        body.push("<figure><img src=\"" + escapeHtml(safeUrl(block.src)) + "\" alt=\"" +
          escapeHtml(block.alt || block.title || "") + "\"><figcaption>" +
          escapeHtml(block.caption || "") + "</figcaption></figure>");
      } else if (type === "video" || type === "animation") {
        body.push("<figure><video controls muted src=\"" + escapeHtml(safeUrl(block.src)) +
          "\"></video><figcaption>" + escapeHtml(block.caption || "") + "</figcaption></figure>");
      } else if (type === "figure" || type === "svg") {
        if (block.svg) { body.push(String(block.svg)); }
      }
    });
    return "<!doctype html><html><head><meta charset=\"utf-8\"><title>" +
      escapeHtml(title || "Final output") + "</title><style>body{font:15px/1.55 " +
      "system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:820px;margin:32px auto;" +
      "padding:0 20px;color:#111;background:#fff}img,video,svg{max-width:100%;height:auto}" +
      "pre{background:#f5f5f5;padding:12px;overflow:auto;border-radius:6px}" +
      "table{border-collapse:collapse;width:100%}th,td{border:1px solid #ddd;padding:6px 8px;" +
      "text-align:left}blockquote{border-left:3px solid #bbb;margin:0;padding:0 12px;" +
      "color:#444}.note{background:#f6f6f6;padding:10px 12px;border-radius:6px}" +
      "figure{margin:16px 0}figcaption{font-size:12px;color:#555}</style></head><body><h1>" +
      escapeHtml(title || "Final output") + "</h1>" + body.join("\n") + "</body></html>";
  }

  /* ── the Save / Print / PDF menus and the docked style pane ─────────────
   * The menus are built only when PFDocStyle loaded; a product that did not
   * ship the style engine keeps the original flat Save buttons and Print / PDF
   * button below, byte-for-byte in behaviour. The pane is a sibling of the
   * answer inside the same dialog, never a second overlay: the product's own
   * UI canon allows one overlay at a time. */

  function buildDocMenu(label, items) {
    var wrap = el("div", "pf-doc-menu");
    var trigger = el("button", "pf-canvas-action pf-doc-menu-trigger", label + " ▾");
    trigger.type = "button";
    trigger.setAttribute("aria-haspopup", "menu");
    trigger.setAttribute("aria-expanded", "false");
    var menu = el("div", "pf-doc-menu-list");
    menu.setAttribute("role", "menu");
    menu.hidden = true;
    var focusables = [];
    function closeMenu(returnFocus) {
      menu.hidden = true;
      wrap.classList.remove("is-open");
      trigger.setAttribute("aria-expanded", "false");
      if (returnFocus) { trigger.focus(); }
    }
    function openMenu(index) {
      var others = DOC.querySelectorAll(".pf-doc-menu.is-open");
      Array.prototype.forEach.call(others, function (other) {
        if (other === wrap) { return; }
        other.classList.remove("is-open");
        var list = other.querySelector(".pf-doc-menu-list");
        if (list) { list.hidden = true; }
        var otherTrigger = other.querySelector(".pf-doc-menu-trigger");
        if (otherTrigger) { otherTrigger.setAttribute("aria-expanded", "false"); }
      });
      menu.hidden = false;
      wrap.classList.add("is-open");
      trigger.setAttribute("aria-expanded", "true");
      if (focusables.length) {
        focusables[Math.max(0, Math.min(index || 0, focusables.length - 1))].focus();
      }
    }
    list(items).forEach(function (item) {
      if (item.group) { menu.appendChild(el("p", "pf-doc-menu-group", item.group)); return; }
      if (item.note) { menu.appendChild(el("p", "pf-doc-menu-note", item.note)); return; }
      if (item.separator) { menu.appendChild(el("div", "pf-doc-menu-sep")); return; }
      var button = el("button", "pf-doc-menu-item", item.label);
      button.type = "button";
      button.setAttribute("role", "menuitem");
      if (item.hint) { button.title = item.hint; }
      if (item.disabled) { button.disabled = true; }
      button.addEventListener("click", function () {
        closeMenu(false);
        if (!item.disabled && typeof item.action === "function") { item.action(); }
      });
      focusables.push(button);
      menu.appendChild(button);
    });
    trigger.addEventListener("click", function (event) {
      event.stopPropagation();
      if (menu.hidden) { openMenu(0); } else { closeMenu(true); }
    });
    trigger.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        openMenu(0);
      }
    });
    menu.addEventListener("keydown", function (event) {
      var index = focusables.indexOf(DOC.activeElement);
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        closeMenu(true);
        return;
      }
      if (event.key === "ArrowDown") {
        event.preventDefault();
        focusables[(index + 1) % focusables.length].focus();
        return;
      }
      if (event.key === "ArrowUp") {
        event.preventDefault();
        focusables[(index - 1 + focusables.length) % focusables.length].focus();
        return;
      }
      if (event.key === "Home") { event.preventDefault(); focusables[0].focus(); return; }
      if (event.key === "End") {
        event.preventDefault();
        focusables[focusables.length - 1].focus();
        return;
      }
      if (event.key === "Tab") { closeMenu(false); }
    });
    wrap.appendChild(trigger);
    wrap.appendChild(menu);
    return wrap;
  }

  /* ── the canvas ───────────────────────────────────────────────────────── */

  var active = null;

  function open(options) {
    if (!DOC) { return null; }
    var opts = options && typeof options === "object" ? options : {};
    closeCanvas();
    var trigger = DOC.activeElement;
    var reduceMotion = Boolean(global.matchMedia &&
      global.matchMedia("(prefers-reduced-motion: reduce)").matches);
    var gallery = [];
    var ctx = {
      onCitation: typeof opts.onCitation === "function" ? opts.onCitation : null,
      reduceMotion: reduceMotion
    };
    var title = String(opts.title || t("canvas.title", "Final output"));
    var stem = filenameStem(opts.stem || title);
    var overlay = el("div", "pf-canvas-overlay");
    overlay.setAttribute("data-role", "final-canvas");
    var dialog = el("div", "pf-canvas-dialog");
    var readingStyle = "serif";
    try {
      readingStyle = global.localStorage.getItem("pf-reading-style") || "serif";
    } catch (ignored) { /* storage unavailable */ }
    dialog.setAttribute("data-reading-style", readingStyle);
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-labelledby", "pf-canvas-title");
    dialog.tabIndex = -1;

    var head = el("div", "pf-canvas-head");
    var titleBox = el("div", "pf-canvas-title-box");
    var heading = el("h2", "pf-canvas-title", title);
    heading.id = "pf-canvas-title";
    titleBox.appendChild(heading);
    if (opts.subtitle) { titleBox.appendChild(el("p", "pf-canvas-subtitle", opts.subtitle)); }
    if (opts.meta) { titleBox.appendChild(el("p", "pf-canvas-meta", opts.meta)); }
    head.appendChild(titleBox);

    var actions = el("div", "pf-canvas-actions");
    var saveRow = el("div", "pf-canvas-save");
    var formats = list(opts.save && opts.save.formats).length
      ? list(opts.save.formats) : ["md", "html", "json"];
    var status = el("p", "pf-canvas-save-status", "");
    status.setAttribute("role", "status");
    function say(message, failed) {
      status.textContent = message || "";
      status.classList.toggle("is-error", Boolean(failed));
    }
    function exportPayload(format) {
      if (format === "md") {
        return {
          name: stem + ".md",
          text: opts.markdown || blocksToMarkdown(opts.blocks),
          mime: "text/markdown"
        };
      }
      if (format === "html") {
        return {
          name: stem + ".html",
          text: opts.html || blocksToHtml(title, opts.blocks),
          mime: "text/html"
        };
      }
      return {
        name: stem + ".json",
        text: JSON.stringify({
          title: title, meta: opts.meta || "", subtitle: opts.subtitle || "",
          blocks: list(opts.blocks), stages: list(opts.stages),
          events: list(opts.events), metrics: opts.metrics || {},
          artifacts: list(opts.artifacts)
        }, null, 2),
        mime: "application/json"
      };
    }
    function runSave(format, button) {
      if (button) { button.disabled = true; }
      say("", false);
      var payload = exportPayload(format);
      var handled = opts.save && typeof opts.save.handler === "function"
        ? opts.save.handler(format, payload) : null;
      var finish = function () { if (button) { button.disabled = false; } };
      if (handled && typeof handled.then === "function") {
        handled.then(function (message) {
          say(String(message || t("canvas.saved", "Saved.")), false);
        }).catch(function (err) {
          downloadText(payload.name, payload.text, payload.mime);
          say(String((err && err.message) || t("canvas.saved_local",
            "Saved a local copy.")), true);
        }).then(finish);
        return;
      }
      if (payload.text) {
        downloadText(payload.name, payload.text, payload.mime);
        say(t("canvas.saved", "Saved."), false);
      }
      finish();
    }
    /* PFDocStyle is additive: if it did not load, the original flat controls
     * below are exactly what this product shipped before. */
    var docStyle = global.PFDocStyle || null;
    var pane = null;
    var previewButton = null;
    var menuHandler = null;
    if (docStyle) {
      var saveItems = [];
      formats.forEach(function (format) {
        var label = format === "md" ? t("canvas.save_md", "Markdown (.md)")
          : format === "html" ? t("canvas.save_html", "HTML (.html)")
            : format === "json" ? t("canvas.save_json", "JSON (.json)")
              : t("canvas.save", "Save") + " ." + format;
        saveItems.push({ label: label, action: function () { runSave(format); } });
      });
      saveItems.push({ separator: true });
      saveItems.push({ group: "Styled document" });
      saveItems.push({ label: "Styled HTML (current style)", action: function () {
        if (pane) { pane.saveHtml(); }
      } });
      saveItems.push({ label: "PowerPoint (.pptx, slides only)", action: function () {
        if (pane) { pane.savePptx(); }
      } });
      actions.appendChild(buildDocMenu("Save", saveItems));

      if (opts.print !== false) {
        var printItems = [
          { group: "Current reader" },
          { label: "Print current reader",
            hint: "The reader as it stands, without a style preset",
            action: function () { printCanvas(dialog); } }
        ];
        var pdfItems = [
          { note: "Choose a style; the preview opens before anything is saved." }
        ];
        [["pdf", "Document (A4)"], ["poster", "Poster (A2)"],
         ["slide", "Slides (16:9)"]].forEach(function (pair) {
          printItems.push({ group: pair[1] });
          pdfItems.push({ group: pair[1] });
          docStyle.styleOrder.forEach(function (styleId) {
            var styleLabel = docStyle.STYLES[styleId].label;
            var formatLabel = docStyle.FORMATS[pair[0]].label;
            printItems.push({ label: styleLabel + " · " + formatLabel,
              action: function () {
                if (pane) { pane.open(styleId, pair[0], true); }
              } });
            pdfItems.push({ label: styleLabel + " · " + formatLabel,
              action: function () {
                if (pane) { pane.open(styleId, pair[0], false); }
              } });
          });
        });
        actions.appendChild(buildDocMenu("Print", printItems));
        actions.appendChild(buildDocMenu("PDF", pdfItems));
      }
      previewButton = el("button", "pf-canvas-action pf-doc-preview", "Preview");
      previewButton.type = "button";
      previewButton.title = "Open the styled preview pane before saving or printing";
      previewButton.addEventListener("click", function () {
        if (pane) { pane.toggle(); }
      });
      actions.appendChild(previewButton);
    } else {
      formats.forEach(function (format) {
        var label = format === "md" ? t("canvas.save_md", "Save .md")
          : format === "html" ? t("canvas.save_html", "Save .html")
            : format === "json" ? t("canvas.save_json", "Save .json")
              : t("canvas.save", "Save") + " ." + format;
        var button = el("button", "pf-canvas-action", label);
        button.type = "button";
        button.addEventListener("click", function () { runSave(format, button); });
        saveRow.appendChild(button);
      });
      actions.appendChild(saveRow);
      if (opts.print !== false) {
        var print = el("button", "pf-canvas-action", t("canvas.print", "Print / PDF"));
        print.type = "button";
        print.title = t("canvas.print_hint",
          "Print this output, or save it as PDF from the print dialog");
        print.addEventListener("click", function () { printCanvas(dialog); });
        actions.appendChild(print);
      }
    }
    var closeButton = el("button", "pf-canvas-close", "×");
    closeButton.type = "button";
    closeButton.setAttribute("aria-label", t("canvas.close", "Close"));
    closeButton.addEventListener("click", function () { closeCanvas(); });
    actions.appendChild(closeButton);
    head.appendChild(actions);
    dialog.appendChild(head);

    var body = el("div", "pf-canvas-body");
    if (!list(opts.blocks).length && opts.markdown) {
      opts.blocks = markdownBlocks(opts.markdown);
    }
    renderBlocks(body, opts.blocks, ctx, gallery);
    renderPipeline(body, opts.stages, opts.live === true);
    renderTerminal(body, opts);
    renderArtifacts(body, list(opts.artifacts), ctx, gallery);
    renderPanes(body, opts, ctx, gallery);
    if (!body.childNodes.length) {
      body.appendChild(el("p", "pf-canvas-empty",
        opts.empty || t("canvas.empty", "This output has no content to read.")));
    }
    dialog.appendChild(body);
    if (docStyle) {
      pane = docStyle.createPane({
        host: dialog,
        body: body,
        options: {
          title: title,
          subtitle: opts.subtitle,
          meta: opts.meta,
          blocks: opts.blocks,
          markdown: opts.markdown,
          stem: stem
        },
        initialStyle: "generic",
        initialFormat: "pdf",
        returnTo: previewButton,
        print: opts.print !== false
      });
      menuHandler = function () {
        var openMenus = DOC.querySelectorAll(".pf-doc-menu.is-open");
        Array.prototype.forEach.call(openMenus, function (wrap) {
          wrap.classList.remove("is-open");
          var menu = wrap.querySelector(".pf-doc-menu-list");
          if (menu) { menu.hidden = true; }
          var trigger = wrap.querySelector(".pf-doc-menu-trigger");
          if (trigger) { trigger.setAttribute("aria-expanded", "false"); }
        });
      };
      DOC.addEventListener("click", menuHandler);
    }
    if (status.textContent || formats.length) {
      dialog.appendChild(status);
    }
    dialog.appendChild(el("p", "pf-canvas-hint", t("canvas.hint",
      "Esc closes · the answer is what this run recorded, nothing more")));
    overlay.appendChild(dialog);
    DOC.body.appendChild(overlay);
    DOC.body.classList.add("pf-canvas-locked");

    var keyHandler = function (event) {
      if (viewer) { return; }
      if (event.key === "Escape") { event.preventDefault(); closeCanvas(); return; }
      if (event.key !== "Tab") { return; }
      var nodes = Array.prototype.slice.call(dialog.querySelectorAll(
        "button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])"));
      nodes = nodes.filter(function (node) { return node.offsetParent !== null; });
      if (!nodes.length) { return; }
      var first = nodes[0];
      var last = nodes[nodes.length - 1];
      if (event.shiftKey && DOC.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && DOC.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    overlay.addEventListener("click", function (event) {
      if (event.target === overlay) { closeCanvas(); }
    });
    DOC.addEventListener("keydown", keyHandler);
    active = {
      node: overlay, dialog: dialog, returnTo: trigger || null, keyHandler: keyHandler,
      pane: pane, menuHandler: menuHandler, close: closeCanvas
    };
    closeButton.focus();
    return { close: closeCanvas, update: function (next) {
      if (next && typeof next === "object") {
        var scroll = dialog.scrollTop;
        open(next);
        if (active) { active.dialog.scrollTop = scroll; }
      }
    } };
  }

  function closeCanvas() {
    if (!active) { return; }
    var node = active.node;
    var back = active.returnTo;
    var handler = active.keyHandler;
    var pane = active.pane;
    var menuHandler = active.menuHandler;
    active = null;
    closeMedia();
    if (handler) { DOC.removeEventListener("keydown", handler); }
    if (menuHandler) { DOC.removeEventListener("click", menuHandler); }
    if (pane) { pane.destroy(); }
    if (node && node.parentNode) { node.parentNode.removeChild(node); }
    if (DOC.body) { DOC.body.classList.remove("pf-canvas-locked"); }
    if (back && back.focus) { try { back.focus(); } catch (ignored) { /* gone */ } }
  }

  function printCanvas(dialog) {
    DOC.body.classList.add("pf-canvas-printing");
    var cleanup = function () {
      DOC.body.classList.remove("pf-canvas-printing");
      global.removeEventListener("afterprint", cleanup);
    };
    global.addEventListener("afterprint", cleanup);
    global.setTimeout(function () {
      try { global.print(); } catch (ignored) { cleanup(); }
    }, 0);
  }

  /* A product whose shell contract allows exactly one <link rel=stylesheet>
   * lets the canvas register its own file. The script tag opts in with
   * `data-style-href`; a product that links the CSS in its head simply omits
   * the attribute. The link is marked so a second script evaluation cannot add
   * a duplicate. */
  function injectStyle() {
    if (!DOC || !DOC.currentScript) { return; }
    var script = DOC.currentScript;
    var href = script.getAttribute && script.getAttribute("data-style-href");
    if (!href || DOC.querySelector("link[data-pf-canvas-style='1']")) { return; }
    var link = DOC.createElement("link");
    link.rel = "stylesheet";
    link.href = href;
    link.setAttribute("data-pf-canvas-style", "1");
    (DOC.head || DOC.documentElement).appendChild(link);
  }

  injectStyle();

  var API = {
    open: open,
    close: closeCanvas,
    openMedia: openMedia,
    closeMedia: closeMedia,
    /* The pure helpers are exported so a test can exercise them without a
     * browser and a product can reuse the exact export the canvas produces. */
    _languageLabel: languageLabel,
    _markdownBlocks: markdownBlocks,
    _blocksToMarkdown: blocksToMarkdown,
    _blocksToHtml: blocksToHtml,
    _statusWord: statusWord,
    _safeUrl: safeUrl
  };
  global.PFFinalCanvas = API;
  if (typeof module === "object" && module && module.exports) { module.exports = API; }
}(typeof window !== "undefined" ? window : globalThis));
