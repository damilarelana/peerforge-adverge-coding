/* PeerForge Adverge — Part 341 §341.9 — shared surface kit.
 *
 * The eight surfaces compose the same primitives: cards, tables, five-state
 * blocks, fields, badges, and a non-throwing API reader. Keeping those here
 * means a surface never hand-rolls a second error shape or a second table.
 *
 * No HTML-string injection, no dynamic code evaluation. Everything is
 * textContent + nodes.
 * No DOM access at load time; this file is safe to load before surfaces.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  function el(ctx, tag, attrs, children) {
    return ctx.dom.h(ctx.doc, tag, attrs || null, children);
  }

  function text(value) {
    return value === null || value === undefined ? "" : String(value);
  }

  function fmtNumber(value, digits) {
    if (value === null || value === undefined || value === "" || isNaN(Number(value))) return "—";
    return Number(value).toLocaleString(undefined, {
      maximumFractionDigits: typeof digits === "number" ? digits : 0
    });
  }

  function fmtMoney(value, digits) {
    if (value === null || value === undefined || value === "" || isNaN(Number(value))) return "—";
    var amount = Number(value);
    /* Ledger costs are frequently below one cent; two decimals would render
     * them as $0.00 and make the spend column look broken. Keep two decimals
     * at normal scale and four only when the value needs them. */
    var places = typeof digits === "number" ? digits
      : (amount !== 0 && Math.abs(amount) < 1 ? 4 : 2);
    return "$" + amount.toFixed(places);
  }

  function fmtTime(value) {
    if (!value) return "—";
    var date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
    if (isNaN(date.getTime())) return String(value).slice(0, 19);
    return date.toISOString().replace("T", " ").slice(0, 19) + "Z";
  }

  function statusKind(status) {
    var s = String(status || "").toLowerCase();
    if (s === "completed" || s === "winner_selected" || s === "passed" ||
        s === "ok" || s === "live" || s === "saved" || s === "routable" ||
        s === "present") return "ok";
    if (s === "running" || s === "active" || s === "in_progress") return "teal";
    if (s === "failed" || s === "error" || s === "offline" ||
        s === "rejected" || s === "blocked" || s === "timeout" ||
        s === "missing" || s === "fail") return "danger";
    if (s === "warn" || s === "stale" || s === "interrupted" || s === "queued" ||
        s === "mixed" || s === "degraded" || s === "pending" || s === "unset" ||
        s === "cancelled") return "warn";
    return "muted";
  }

  function card(ctx, title, body, options) {
    var opts = options || {};
    var children = [];
    if (title) children.push(el(ctx, "h3", { cls: "pf-card__title", text: title }));
    if (opts.meta) children.push(el(ctx, "p", { cls: "pf-card__meta", text: opts.meta }));
    children.push(body);
    return el(ctx, "section", { cls: "pf-card" + (opts.cls ? " " + opts.cls : "") }, children);
  }

  /* A surface page header. It is the same pattern on every surface: a
   * surface·sub eyebrow, the noun, one optional state chip, and the time of
   * the last measured read on the right. It never becomes a second navigation.
   * Part 362 §362.4.4. */
  function section(ctx, title, children, options) {
    var opts = options || {};
    var head = [];
    var route = ctx && ctx.route ? ctx.route : null;
    var pageTitle = title;
    if (route && ctx.registry && typeof ctx.registry.getSurface === "function") {
      var surface = ctx.registry.getSurface(route.surface);
      /* The rail already names the selected surface. The page heading states
       * what the surface is for instead of printing the rail label again. */
      if (surface && (surface.headline || surface.title)) pageTitle = surface.headline || surface.title;
    }
    if (pageTitle) head.push(el(ctx, "h1", { cls: "pf-page__title", text: pageTitle }));
    if (title && title !== pageTitle) {
      head.push(el(ctx, "h2", { cls: "pf-page__subtitle", text: title }));
    }
    if (opts.status) head.push(opts.status);
    if (opts.nav) head.push(el(ctx, "div", { cls: "pf-page__nav" }, [opts.nav]));
    if (opts.actions) {
      head.push(el(ctx, "div", { cls: "pf-page__actions" }, opts.actions));
    }
    if (opts.updatedAt) {
      head.push(el(ctx, "span", {
        cls: "pf-page__updated",
        "data-testid": "page-updated",
        text: "updated " + fmtClock(opts.updatedAt)
      }));
    }
    /* The header crumb already names the surface; the page eyebrow names only
     * the sub-view so the same title is not printed twice. */
    var eyebrow = opts.eyebrow || (route ? String(route.sub || "") : null);
    /* When the page carries its own sub-view tabs, the active tab already
     * names the sub-view; repeating it as an eyebrow is noise. */
    var showEyebrow = Boolean(eyebrow) && !opts.nav;
    var page = el(ctx, "section", { cls: "pf-stack pf-page" }, [
      showEyebrow ? el(ctx, "span", { cls: "pf-page__eyebrow", text: eyebrow }) : null,
      head.length ? el(ctx, "div", { cls: "pf-page__head" }, head) : null,
      opts.purpose ? el(ctx, "p", { cls: "pf-page__purpose", text: opts.purpose }) : null,
      children
    ]);
    if (opts.purpose) page.setAttribute("title", opts.purpose);
    return page;
  }

  function fmtClock(value) {
    if (!value) return "—";
    var date = new Date(value);
    if (isNaN(date.getTime())) return "—";
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return p2(date.getHours()) + ":" + p2(date.getMinutes()) + ":" + p2(date.getSeconds());
  }

  function badge(ctx, label, kind) {
    return el(ctx, "span", {
      cls: "pf-badge pf-badge--" + (kind || statusKind(label)),
      "data-status": kind || statusKind(label),
      text: text(label)
    });
  }

  function button(ctx, label, onClick, options) {
    var opts = options || {};
    var node = el(ctx, "button", {
      type: "button",
      cls: "pf-btn" + (opts.primary ? " pf-btn--primary" : "") +
        (opts.danger ? " pf-btn--danger" : "") +
        (opts.ghost ? " pf-btn--ghost" : ""),
      text: label,
      disabled: opts.disabled ? true : null,
      title: opts.title || null,
      "aria-label": opts.ariaLabel || null,
      "aria-busy": opts.busy ? "true" : null,
      "aria-disabled": opts.ariaDisabled ? "true" : null,
      "data-testid": opts.testId || null
    });
    if (typeof onClick === "function") ctx.dom.on(node, "click", onClick);
    return node;
  }

  function field(ctx, label, control, hint, error, options) {
    var opts = options || {};
    var id = "pf-field-" + Math.random().toString(36).slice(2, 9);
    control.setAttribute("id", id);
    if (hint) control.setAttribute("aria-describedby", id + "-hint");
    if (error) control.setAttribute("aria-invalid", "true");
    var health = opts.health || (error ? "fail" : null);
    if (health) {
      control.setAttribute("data-health", health);
      control.setAttribute("aria-invalid", health === "fail" ? "true" : "false");
    }
    var labelChildren = [el(ctx, "span", { text: label })];
    if (opts.state || health) {
      labelChildren.push(el(ctx, "span", {
        cls: "pf-field__state",
        "data-health": health || "unknown",
        text: opts.state || health
      }));
    }
    var children = [
      el(ctx, "label", { cls: "pf-field__label", for: id }, labelChildren),
      control
    ];
    var note = opts.reason || hint;
    if (note) children.push(el(ctx, "span", { cls: "pf-field__hint", id: id + "-hint", text: note }));
    if (error) children.push(el(ctx, "span", { cls: "pf-field__error", text: error }));
    return el(ctx, "div", {
      cls: "pf-field",
      "data-health": health || null
    }, children);
  }

  function loading(ctx, label) {
    return el(ctx, "div", { cls: "pf-card", "aria-busy": "true", "data-state": "loading" }, [
      el(ctx, "p", { cls: "pf-muted", text: label || "Loading…" })
    ]);
  }

  function empty(ctx, label, actionLabel, onAction) {
    var children = [
      el(ctx, "p", { cls: "pf-muted", text: label || "Nothing to show." })
    ];
    if (actionLabel && typeof onAction === "function") {
      children.push(button(ctx, actionLabel, onAction, { primary: true }));
    }
    return el(ctx, "div", { cls: "pf-card", "data-state": "empty" }, children);
  }

  /* `flat` drops the card chrome. Use it when the error already sits inside a
   * region: a bordered card inside a bordered region reads as box-in-box and
   * buries the one sentence that matters. */
  function error(ctx, result, path, onRetry, options) {
    var flat = !!(options && options.flat);
    var status = result && result.status ? " (" + result.status + ")" : "";
    var reason = result && result.error ? " — " + result.error : "";
    var children = [
      el(ctx, "h3", { cls: "pf-card__title", text: "This section is unavailable" }),
      el(ctx, "p", { cls: "pf-muted", text: path + status + reason }),
      el(ctx, "p", { cls: "pf-dim", text: "The interface did not fabricate data for this section." })
    ];
    if (typeof onRetry === "function") children.push(button(ctx, "Retry", onRetry));
    return el(ctx, "div", {
      cls: flat ? "pf-stack pf-error" : "pf-card",
      role: "alert",
      "data-state": "error"
    }, children);
  }

  function partial(ctx, loaded, failed, path, onRetry) {
    return el(ctx, "div", { cls: "pf-stack", "data-state": "partial" }, [
      loaded,
      error(ctx, failed, path, onRetry)
    ]);
  }

  function table(ctx, columns, rows, options) {
    var opts = options || {};
    var head = el(ctx, "tr", null, columns.map(function (col) {
      return el(ctx, "th", {
        scope: "col",
        cls: col.cls || null,
        style: col.width ? "width:" + col.width : null,
        text: col.label
      });
    }));
    var body = el(ctx, "tbody", null, (rows || []).map(function (row) {
      var tr = el(ctx, "tr", {
        "data-testid": opts.rowTestId || null,
        "data-id": row && row.id ? row.id : null,
        tabindex: opts.onRowClick ? "0" : null
      }, columns.map(function (col) {
        var cls = [col.cls || null, col.align === "right" ? "pf-num" : null].filter(Boolean).join(" ") || null;
        if (typeof col.node === "function") {
          return el(ctx, "td", { cls: cls }, col.node(row, col));
        }
        if (typeof col.sub === "function") {
          return el(ctx, "td", { cls: cls }, [
            el(ctx, "span", { cls: "pf-cell__name", text: text(col.format ? col.format(row, col) : row[col.key]) }),
            el(ctx, "span", { cls: "pf-cell__sub", text: text(col.sub(row, col)) })
          ]);
        }
        var value = col.format ? col.format(row, col) : row[col.key];
        return el(ctx, "td", { cls: cls, text: text(value) });
      }));
      if (typeof opts.onRowClick === "function") {
        ctx.dom.on(tr, "click", function () { opts.onRowClick(row, tr); });
        ctx.dom.on(tr, "keydown", function (event) {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            opts.onRowClick(row, tr);
          }
        });
      }
      return tr;
    }));
    return el(ctx, "div", { cls: "pf-table-scroll" }, [
      el(ctx, "table", {
        cls: "pf-table" + (opts.comfortable ? "" : " pf-table--dense")
      }, [
        el(ctx, "caption", { cls: "pf-visually-hidden", text: opts.caption || "Data table" }),
        el(ctx, "thead", null, head),
        body
      ])
    ]);
  }

  /* A compact label/value inspector. It is the right-pane grammar of the
   * reference operator screens: one row per fact, values right-aligned, no
   * table header, no card per row. A titled kv is one inspector section. */
  function kv(ctx, rows, options) {
    var opts = options || {};
    var list = el(ctx, "dl", { cls: "pf-kv pf-insp__kv" });
    (rows || []).forEach(function (row) {
      if (!row) return;
      var pair = Array.isArray(row) ? row : [row.label, row.value];
      var extra = Array.isArray(row) && row[2] && typeof row[2] === "object" ? row[2] : {};
      var group = el(ctx, "div", { cls: "pf-kv__row pf-insp__row" });
      group.appendChild(el(ctx, "dt", { cls: "pf-kv__key pf-insp__key", text: pair[0] }));
      group.appendChild(el(ctx, "dd", {
        cls: "pf-kv__value pf-insp__value",
        "data-tone": extra.tone || null,
        text: text(pair[1])
      }));
      list.appendChild(group);
    });
    if (opts.footer) list.appendChild(el(ctx, "p", { cls: "pf-kv__footer", text: opts.footer }));
    if (!opts.title) return list;
    var section = el(ctx, "div", { cls: "pf-insp__section" }, [
      el(ctx, "h4", { cls: "pf-insp__title" }, [
        el(ctx, "span", { text: opts.title }),
        opts.meta ? el(ctx, "span", { text: opts.meta }) : null
      ]),
      list
    ]);
    return section;
  }

  /* Part 362 §362.5.1 — one measured cell. Health is a top border and a tone
   * value, never a coloured background alone. */
  function stat(ctx, opts) {
    var o = opts || {};
    var children = [
      el(ctx, "span", { cls: "pf-kpi__label", text: o.label || "" }),
      el(ctx, "span", { cls: "pf-kpi__value", text: text(o.value) })
    ];
    if (o.sub) children.push(el(ctx, "span", { cls: "pf-kpi__sub", text: o.sub }));
    if (o.href) {
      return el(ctx, "a", {
        href: o.href,
        cls: "pf-kpi pf-kpi--link",
        "data-tone": o.health || null
      }, children);
    }
    return el(ctx, "div", { cls: "pf-kpi", "data-tone": o.health || null }, children);
  }

  /* Part 362 §362.5.2 — a section head is a label, a count, and a rule. */
  function sechead(ctx, label, meta, actions) {
    return el(ctx, "div", { cls: "pf-section-head" }, [
      el(ctx, "span", { cls: "pf-micro", text: label }),
      meta ? el(ctx, "span", { cls: "pf-section-head__meta", text: meta }) : null,
      actions && actions.length
        ? el(ctx, "span", { cls: "pf-section-head__actions" }, actions)
        : null
    ]);
  }

  /* Part 362 §362.5.9 — one bordered band of measured cells. The strip is
   * the unit; a cell is not a card and never floats. */
  function band(ctx, cells, options) {
    var opts = options || {};
    return el(ctx, "div", {
      cls: "pf-band" + (opts.compact ? " pf-band--compact" : ""),
      role: "group",
      "aria-label": opts.label || "Measured totals"
    }, cells);
  }

  /* Part 362 §362.5.10 — the data-flow strip. A stage is a measured count
   * with an edge to the next stage; a failed stage is red at the top border,
   * not a red pill. */
  function flow(ctx, stages, options) {
    var opts = options || {};
    var strip = el(ctx, "div", {
      cls: "pf-flow",
      role: "group",
      "aria-label": opts.label || "Workflow data flow"
    });
    (stages || []).forEach(function (stage, index) {
      if (!stage) return;
      var tone = stage.tone || "muted";
      var value = stage.value !== undefined && stage.value !== null
        ? stage.value
        : (stage.completed !== undefined ? stage.completed : "—");
      var sub = stage.sub || (stage.total !== undefined
        ? stage.completed + "/" + stage.total + " complete"
        : "");
      var kids = [
        el(ctx, "span", { cls: "pf-flow__label", text: stage.label || stage.key || "" }),
        el(ctx, "span", { cls: "pf-flow__value", text: text(value) }),
        el(ctx, "span", { cls: "pf-flow__sub", text: sub })
      ];
      var node;
      if (stage.href) {
        node = el(ctx, "a", {
          href: stage.href,
          cls: "pf-flow__stage",
          "data-tone": tone,
          title: stage.title || ""
        }, kids);
      } else {
        node = el(ctx, "div", {
          cls: "pf-flow__stage",
          "data-tone": tone,
          title: stage.title || ""
        }, kids);
      }
      if (index > 0) node.setAttribute("data-edge", "in");
      strip.appendChild(node);
    });
    if (!strip.childNodes.length) {
      strip.appendChild(el(ctx, "p", { cls: "pf-empty", text: opts.empty || "No flow measured." }));
    }
    return strip;
  }

  /* Part 362 §362.5.11 — event density per bucket. A bar's height is the
   * count; its tone is the worst severity in the bucket. The absolute count
   * is in the title and the aria-label, so colour is never the only cue. */
  function timeline(ctx, buckets, options) {
    var opts = options || {};
    var list = buckets || [];
    var max = 1;
    list.forEach(function (bucket) {
      max = Math.max(max, Number(bucket && bucket.total) || 0);
    });
    var bars = el(ctx, "div", {
      cls: "pf-timeline-bars",
      role: "img",
      "aria-label": opts.label || "Event volume by bucket"
    });
    list.forEach(function (bucket, index) {
      var total = Number(bucket && bucket.total) || 0;
      var tone = bucket && bucket.fail ? "fail"
        : bucket && bucket.warn ? "warn"
        : total ? "ok" : "muted";
      var label = (opts.bucketLabel ? opts.bucketLabel(index, bucket) : "bucket " + index);
      var bar = el(ctx, "span", {
        cls: "pf-bar",
        "data-tone": tone,
        title: label + " · " + total + " " +
          ctx.dom.plural(total, "event", "events"),
        "aria-label": label + " · " + total + " " +
          ctx.dom.plural(total, "event", "events"),
        style: "height:" + (total ? Math.max(8, Math.round(total / max * 100)) : 2) + "%"
      });
      bars.appendChild(bar);
    });
    var axis = el(ctx, "div", { cls: "pf-timeline-axis" }, [
      el(ctx, "span", { text: opts.startLabel || "older" }),
      el(ctx, "span", { text: max + " max" }),
      el(ctx, "span", { text: opts.endLabel || "now" })
    ]);
    return el(ctx, "div", { cls: "pf-timeline-chart" }, [bars, axis]);
  }

  /* Part 362 §362.5.5 — a health check list, as rows. */
  function checks(ctx, rows) {
    var list = el(ctx, "div", { cls: "pf-health", role: "list" });
    (rows || []).forEach(function (row) {
      if (!row) return;
      var node = healthRow(ctx, row);
      node.setAttribute("role", "listitem");
      list.appendChild(node);
    });
    if (!list.childNodes.length) {
      list.appendChild(el(ctx, "p", { cls: "pf-empty", text: "No checks measured." }));
    }
    return list;
  }

  /* Part 362 §362.5.5 — a health check row. The mark is a word, not a dot. */
  function healthRow(ctx, opts) {
    var o = opts || {};
    return el(ctx, "div", { cls: "pf-health__row", "data-tone": o.tone || "neutral" }, [
      el(ctx, "span", {
        cls: "pf-health__mark",
        "data-tone": o.tone || "neutral",
        text: o.mark || (o.tone === "fail" ? "[FAIL]" : o.tone === "warn" ? "[warn]" : o.tone === "ok" ? "[ok]" : "[—]")
      }),
      el(ctx, "span", { cls: "pf-health__label", text: o.label || "" }),
      el(ctx, "span", { cls: "pf-health__meta", text: o.meta || "", title: o.meta || "" }),
      el(ctx, "span", { cls: "pf-health__chev", "aria-hidden": "true", text: o.action ? "›" : "" })
    ]);
  }

  /* Part 362 §362.5.6 — the five-column ledger, newest first. */
  function ledger(ctx, rows, options) {
    var opts = options || {};
    var list = el(ctx, "div", { cls: "pf-ledger", role: "list" });
    (rows || []).forEach(function (row) {
      if (!row) return;
      list.appendChild(el(ctx, "div", {
        cls: "pf-ledger__row",
        role: "listitem",
        "data-severity": row.severity || "info"
      }, [
        el(ctx, "span", { cls: "pf-ledger__time", title: row.absolute || row.time || "", text: row.relative || row.time || "—" }),
        el(ctx, "span", { cls: "pf-ledger__sev" }, [badge(ctx, row.severity || "info", row.severity)]),
        el(ctx, "span", { cls: "pf-ledger__type", text: row.kind || "—" }),
        row.href
          ? el(ctx, "a", {
              cls: "pf-ledger__msg",
              href: row.href,
              title: row.detail || row.message || "",
              text: row.message || "—"
            })
          : el(ctx, "span", { cls: "pf-ledger__msg", title: row.detail || row.message || "", text: row.message || "—" }),
        el(ctx, "span", { cls: "pf-ledger__ref", text: row.ref || "" })
      ]));
    });
    if (!list.childNodes.length) {
      list.appendChild(el(ctx, "p", { cls: "pf-empty", text: opts.empty || "No events recorded." }));
    }
    return list;
  }

  /* Relative time for a ledger row: 1h ago, 3d ago. The absolute value stays
   * in the title so a relative label is never the only copy. */
  function ago(value) {
    var ms = null;
    if (typeof value === "number") ms = value > 1e11 ? value : value * 1000;
    else if (value) ms = Date.parse(value);
    if (ms === null || !isFinite(ms)) return "—";
    var delta = Math.max(0, Date.now() - ms) / 1000;
    if (delta < 60) return Math.floor(delta) + "s ago";
    if (delta < 3600) return Math.floor(delta / 60) + "m ago";
    if (delta < 86400) return Math.floor(delta / 3600) + "h ago";
    return Math.floor(delta / 86400) + "d ago";
  }

  /* Surface-local workbench: Scope (filter/select) | Focus (full object) |
   * Context (facts, events, in-place actions). It is not a global rail: the
   * header stays the only navigation and the whole workbench uses one scroll
   * container (the surface host). */
  function workbench(ctx, options) {
    var o = options || {};
    var children = [];
    if (o.scope) children.push(el(ctx, "aside", { cls: "pf-workbench__scope" }, [o.scope]));
    if (o.focus) children.push(el(ctx, "section", { cls: "pf-workbench__focus" }, [o.focus]));
    if (o.context) children.push(el(ctx, "aside", { cls: "pf-workbench__context" }, [o.context]));
    return el(ctx, "div", {
      cls: "pf-workbench" + (o.context ? "" : " pf-workbench--two")
    }, children);
  }

  function kpi(ctx, label, value, options) {
    var opts = options || {};
    return el(ctx, "div", { cls: "pf-kpi", "data-warn": opts.warn ? "true" : null }, [
      el(ctx, "span", { cls: "pf-kpi__value", text: text(value) }),
      el(ctx, "span", { cls: "pf-kpi__label", text: label })
    ]);
  }

  function get(ctx, path) {
    return ctx.api.get(path).then(function (res) {
      return res || { ok: false, status: 0, data: null, error: "empty-response" };
    });
  }

  function poll(ctx, path, onResult, intervalMs) {
    var stopped = false;
    var timer = null;
    function tick() {
      if (stopped) return;
      get(ctx, path).then(function (res) {
        if (stopped) return;
        onResult(res);
        timer = global.setTimeout(tick, intervalMs || 4000);
      });
    }
    tick();
    return {
      close: function () {
        stopped = true;
        if (timer !== null) global.clearTimeout(timer);
      }
    };
  }

  function setText(node, value) {
    if (node) node.textContent = text(value);
  }

  /* ---- Part 347 §347.3: the self-explaining region ---------------------
   * Header (noun phrase + count + at most two actions), one purpose
   * sentence, the body, and an optional provenance rule. A region that
   * cannot state a purpose is a control or decoration, not a region.
   */
  function region(ctx, opts) {
    var o = opts || {};
    var actions = (o.actions || []).filter(function (node) { return !!node; });
    var head = el(ctx, "div", { cls: "pf-region__head" }, [
      o.pulse ? el(ctx, "span", { cls: "pf-region__dot", "aria-hidden": "true" }) : null,
      o.label ? el(ctx, "span", { cls: "pf-micro", text: o.label }) : null,
      o.count === undefined || o.count === null || o.count === ""
        ? null
        : el(ctx, "span", { cls: "pf-region__count",
            text: (o.label ? "· " : "") + o.count }),
      el(ctx, "span", { cls: "pf-region__actions" }, actions.slice(0, 2))
    ]);
    var children = [head];
    if (o.purpose) children.push(el(ctx, "p", { cls: "pf-purpose", text: o.purpose }));
    if (o.body) children.push(o.body);
    if (o.footer) children.push(el(ctx, "p", { cls: "pf-region__footer", text: o.footer }));
    var regionNode = el(ctx, "section", {
      cls: "pf-region", "data-region": o.key || null,
      title: o.purpose || null
    }, children);
    return regionNode;
  }

  var PROVENANCE = ["measured", "derived", "config", "remote", "missing"];

  function provenance(ctx, kind) {
    var value = PROVENANCE.indexOf(kind) >= 0 ? kind : "missing";
    var node = el(ctx, "span", { cls: "pf-prov", "data-kind": value, text: value });
    if (value === "missing") node.setAttribute("title", "Not measured");
    return node;
  }

  /* A disclosure remembers its state per region key, never per page. */
  function disclosure(ctx, opts) {
    var o = opts || {};
    var key = "pf.disclosure." + (o.key || o.label || "more");
    var open = false;
    try { open = !!global.sessionStorage && global.sessionStorage.getItem(key) === "1"; }
    catch (ignored) { open = false; }

    var body = el(ctx, "div", { cls: "pf-disclosure__body" });
    body.hidden = !open;
    if (o.body) body.appendChild(o.body);

    var toggle = button(ctx, o.label || "More", function () {
      var next = body.hidden;
      body.hidden = !next;
      toggle.setAttribute("aria-expanded", next ? "true" : "false");
      try {
        if (global.sessionStorage) global.sessionStorage.setItem(key, next ? "1" : "0");
      } catch (ignored) { /* persistence is best-effort */ }
    }, { ghost: true });
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute("aria-controls", key);

    return el(ctx, "div", { cls: "pf-disclosure" }, [toggle, body]);
  }

  function hint(ctx, node, message) {
    if (ctx && ctx.dom && typeof ctx.dom.hint === "function") ctx.dom.hint(node, message);
    return node;
  }

  /* ---- run activity: the always-visible evidence strip ----------------
   *
   * One rendering for both places a run is started or opened: directly under
   * the Work composer and at the top of a run's detail. It reads only the
   * status route and the event stream the surfaces already hold; it creates no
   * route and invents no value. The strip is pure enough to render from a
   * fixture: pass `status`, `events`, and optionally `starting`/`startedAt`.
   */
  var RUN_TERMINAL = {
    completed: "ok", winner_selected: "ok", no_improvement: "ok", no_lift: "ok",
    failed: "fail", error: "fail", blocked: "fail", timeout: "fail",
    cancelled: "fail", interrupted: "fail"
  };

  function toMs(value) {
    if (value === null || value === undefined || value === "") return null;
    if (typeof value === "number") return value > 1e11 ? value : value * 1000;
    var parsed = Date.parse(value);
    return isFinite(parsed) ? parsed : null;
  }

  function elapsedText(seconds) {
    var total = Math.max(0, Math.floor(Number(seconds) || 0));
    var h = Math.floor(total / 3600);
    var m = Math.floor((total % 3600) / 60);
    var s = total % 60;
    function p2(n) { return (n < 10 ? "0" : "") + n; }
    return h > 0 ? h + ":" + p2(m) + ":" + p2(s) : p2(m) + ":" + p2(s);
  }

  function eventLine(event) {
    var e = event || {};
    var kind = String(e.kind || e.type || e.event || "event");
    var message = String(e.message || e.msg || e.detail || kind).slice(0, 180) || kind;
    var at = e.timestamp || e.at || e.ts || null;
    return { kind: kind, message: message, at: at };
  }

  function runActivityModel(options) {
    var o = options || {};
    var status = o.status || {};
    var starting = o.starting === true;
    var idle = o.idle === true;
    var word = starting ? "Starting" : idle ? "Idle"
      : String(status.status || (o.taskId ? "starting" : "unknown"));
    var lower = word.toLowerCase();
    var terminal = typeof status.terminal === "boolean" ? status.terminal
      : Object.prototype.hasOwnProperty.call(RUN_TERMINAL, lower);
    var tone = starting ? "live" : idle ? "idle"
      : terminal ? RUN_TERMINAL[lower]
      : "live";
    var progress = Array.isArray(status.progress) ? status.progress : [];
    var done = progress.filter(function (node) {
      return node && /^(completed|complete|ok|success|passed)$/i.test(String(node.status || ""));
    }).length;
    var current = null;
    progress.forEach(function (node) {
      if (current) return;
      var state = String((node && node.status) || "").toLowerCase();
      if (state === "running" || state === "active" || state === "in_progress") current = node;
    });
    if (!current) {
      progress.forEach(function (node) {
        if (current) return;
        var state = String((node && node.status) || "").toLowerCase();
        if (state !== "completed" && state !== "complete" && state !== "ok" &&
            state !== "success" && state !== "passed") current = node;
      });
    }
    var startedAt = o.startedAt !== null && o.startedAt !== undefined
      ? toMs(o.startedAt)
      : (toMs(status.started_at) || toMs(status.created_at) || toMs(status.started));
    if (starting && !startedAt) startedAt = Date.now();
    var elapsedMs = null;
    if (typeof status.elapsed_ms === "number") elapsedMs = status.elapsed_ms;
    else if (typeof status.duration_ms === "number") elapsedMs = status.duration_ms;
    else if (terminal) {
      var endedAt = toMs(status.updated_at) || toMs(status.finished_at) || Date.now();
      if (startedAt) elapsedMs = Math.max(0, endedAt - startedAt);
    }
    var note;
    if (starting) note = "Starting — waiting for the first event…";
    else if (idle) note = "No run is active. Submitting paints this strip before the first event.";
    else if (terminal) note = "Run ended: " + word.replace(/_/g, " ");
    else if (current) note = "Current stage: " + String(current.node || current.label || current.id || "stage");
    else note = "Waiting for the first stage…";
    var events = (o.events || []).slice(-3).reverse().map(eventLine);
    return {
      starting: starting,
      idle: idle,
      tone: tone,
      word: word,
      status: status,
      runId: o.taskId ? String(o.taskId) : (status.task_id ? String(status.task_id) : ""),
      href: o.href || "",
      startedAt: startedAt,
      elapsedMs: elapsedMs,
      progress: progress,
      done: done,
      total: progress.length,
      current: current ? String(current.node || current.label || current.id || "stage") : "",
      note: o.note || note,
      events: events,
      emptyEvents: o.emptyEvents || "No event has arrived yet.",
      connection: o.connection || "",
      final: o.final || null,
      testId: o.testId || "run-activity"
    };
  }

  function runActivity(ctx, options) {
    var model = runActivityModel(options);
    var clock = model.elapsedMs === null
      ? (model.startedAt ? elapsedText((Date.now() - model.startedAt) / 1000) : "—")
      : elapsedText(model.elapsedMs / 1000);
    var stateWord = el(ctx, "span", { cls: "pf-run-activity__state", "data-tone": model.tone }, [
      el(ctx, "span", { cls: "pf-run-activity__dot", "aria-hidden": "true" }),
      el(ctx, "b", { text: model.word })
    ]);
    var runId = model.runId
      ? (model.href
        ? el(ctx, "a", { cls: "pf-mono", href: model.href, text: model.runId, title: "Open this run" })
        : el(ctx, "span", { cls: "pf-mono", text: model.runId }))
      : null;
    var head = el(ctx, "div", { cls: "pf-run-activity__head" }, [
      stateWord,
      runId ? el(ctx, "span", { cls: "pf-muted", text: "run" }) : null,
      runId,
      el(ctx, "span", { cls: "pf-spacer" }),
      el(ctx, "span", {
        cls: "pf-run-activity__clock",
        "data-run-clock": "",
        "data-started-at": model.startedAt ? String(model.startedAt) : "",
        "data-elapsed-ms": model.elapsedMs === null ? "" : String(Math.round(model.elapsedMs)),
        text: clock
      })
    ]);
    var stageText = model.total
      ? model.done + "/" + model.total + " phases" + (model.current ? " · " + model.current : "")
      : "phases not reported";
    var meta = el(ctx, "div", { cls: "pf-run-activity__meta" }, [
      el(ctx, "span", { cls: "pf-muted", text: stageText }),
      model.connection ? el(ctx, "span", { cls: "pf-dim", text: model.connection }) : null
    ]);
    var eventNodes = model.events.length
      ? el(ctx, "ol", { cls: "pf-run-activity__events", "aria-label": "Newest run events" },
        model.events.map(function (event) {
          return el(ctx, "li", { cls: "pf-run-activity__event" }, [
            badge(ctx, event.kind, statusKind(event.kind)),
            el(ctx, "span", { cls: "pf-muted", text: event.at ? ago(event.at) : "—" }),
            el(ctx, "span", { cls: "pf-truncate", text: event.message, title: event.message })
          ]);
        }))
      : el(ctx, "p", { cls: "pf-muted pf-micro", text: model.emptyEvents });
    var finalRow = model.final ? el(ctx, "div", { cls: "pf-run-activity__final" }, [
      el(ctx, "b", { text: "Final output" }),
      el(ctx, "span", { cls: "pf-truncate", text: model.final.text,
        title: model.final.text }),
      model.final.badge ? badge(ctx, model.final.badge.label,
        model.final.badge.tone) : null,
      el(ctx, "span", { cls: "pf-spacer" }),
      button(ctx, "View final output", model.final.onView,
        { disabled: !model.final.ready, testId: "activity-final-view" })
    ]) : null;
    return el(ctx, "div", {
      cls: "pf-run-activity",
      "data-testid": model.testId,
      "data-tone": model.tone
    }, [
      head,
      meta,
      el(ctx, "p", { cls: "pf-run-activity__note", text: model.note }),
      finalRow,
      eventNodes
    ]);
  }

  /* One clock tick updates every rendered strip without re-rendering a surface.
   * The node carries its start (and a fixed elapsed for a finished run), so this
   * is a read of the same status fact the strip already shows. */
  function updateRunClocks(root, now) {
    var at = typeof now === "number" ? now : Date.now();
    var nodes = [];
    (function walk(node) {
      if (!node || node.nodeType !== 1) return;
      if (node.getAttribute && node.getAttribute("data-run-clock") !== null) nodes.push(node);
      var children = node.childNodes || [];
      for (var i = 0; i < children.length; i += 1) walk(children[i]);
    })(root);
    nodes.forEach(function (node) {
      var fixed = node.getAttribute("data-elapsed-ms");
      if (fixed !== null && fixed !== "") return;
      var start = Number(node.getAttribute("data-started-at"));
      if (!isFinite(start) || !start) return;
      node.textContent = elapsedText((at - start) / 1000);
    });
  }

  /* ---- surface-local sub-view control -------------------------------
   * A segmented control, not a second navigation: it writes the route and
   * the route writes it. Low-frequency views stay behind "Advanced" so the
   * first paint carries the work, not every variant. Work is exempt because
   * its AC modes are one select in the composer.
   *
   * The control is a WAI-ARIA tab set (C-01): the shared `.pf-tab` sub-nav was
   * a role=group of plain buttons, while the Settings section control already
   * implemented role=tablist/tab + aria-selected. This reuses that pattern so
   * every surface's sub-views announce which one is selected.
   */
  function subnav(ctx, surface, items, active, options) {
    var o = options || {};
    var count = typeof o.primary === "number" ? o.primary : 3;
    var visible = items.slice(0, count);
    var hidden = items.slice(count);
    var group = el(ctx, "div", { cls: "pf-subnav" });
    /* The tablist owns tabs only; the "Advanced" disclosure is its sibling so
     * the tab set does not contain a non-tab child (overflow tabs form their
     * own tablist inside the menu). */
    var tabs = el(ctx, "div", {
      cls: "pf-subnav__tabs",
      role: "tablist",
      "aria-label": o.label || (surface + " sub-views")
    });

    function itemNode(item) {
      var node = el(ctx, "button", {
        type: "button",
        role: "tab",
        cls: "pf-tab" + (item.id === active ? " pf-tab--active" : ""),
        "aria-selected": item.id === active ? "true" : "false",
        "tabindex": item.id === active ? "0" : "-1",
        text: item.label
      });
      ctx.dom.on(node, "click", function () { ctx.navigate(surface, item.id); });
      return node;
    }

    function bindTabKeys(container, list) {
      if (!list.length) return;
      ctx.dom.on(container, "keydown", function (event) {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        var ids = list.map(function (item) { return item.id; });
        var index = ids.indexOf(active);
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
        ctx.navigate(surface, ids[next]);
      });
    }

    visible.forEach(function (item) { tabs.appendChild(itemNode(item)); });
    bindTabKeys(tabs, visible);
    group.appendChild(tabs);
    if (hidden.length) {
      var details = el(ctx, "details", { cls: "pf-subnav-more" });
      details.appendChild(el(ctx, "summary", {
        cls: "pf-subnav__more",
        text: o.moreLabel || "Advanced"
      }));
      var menu = el(ctx, "div", {
        cls: "pf-subnav__menu",
        role: "tablist",
        "aria-label": o.moreLabel || "More sub-views"
      });
      hidden.forEach(function (item) { menu.appendChild(itemNode(item)); });
      bindTabKeys(menu, hidden);
      details.appendChild(menu);
      group.appendChild(details);
    }
    return group;
  }

  PF.kit = {
    el: el,
    text: text,
    fmtNumber: fmtNumber,
    fmtMoney: fmtMoney,
    fmtTime: fmtTime,
    fmtClock: fmtClock,
    ago: ago,
    statusKind: statusKind,
    card: card,
    section: section,
    badge: badge,
    button: button,
    field: field,
    loading: loading,
    empty: empty,
    error: error,
    partial: partial,
    table: table,
    kpi: kpi,
    kv: kv,
    stat: stat,
    sechead: sechead,
    band: band,
    flow: flow,
    timeline: timeline,
    checks: checks,
    healthRow: healthRow,
    ledger: ledger,
    workbench: workbench,
    get: get,
    poll: poll,
    setText: setText,
    region: region,
    provenance: provenance,
    disclosure: disclosure,
    runActivity: runActivity,
    runActivityModel: runActivityModel,
    updateRunClocks: updateRunClocks,
    subnav: subnav,
    hint: hint,
    PROVENANCE: PROVENANCE
  };
})(typeof window !== "undefined" ? window : globalThis);
