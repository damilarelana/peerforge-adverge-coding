/* PeerForge Adverge — Part 351 §351.3 surface: Review (INV-5022, INV-5194).
 *
 * One queue, one row grammar: Ref · Agent · Invariants · Age · Risk · Requested,
 * with a 24 px selection gutter that is NOT a data column. Bulk actions are
 * intents recorded in the ledger; the confirmation names the count before it
 * happens. Selection is page-scoped, so the button's count never describes rows
 * the operator cannot see.
 *
 * The detail pane keeps the diff, the evidence, and the single-item decision
 * form. It is a pane, not a destination: ?tab=diff&item=<id>.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  var PAGE_SIZE = 100;
  var COLUMNS = ["ref", "agent", "invariants", "age", "risk", "requested"];

  function itemsOf(data) {
    if (Array.isArray(data)) return data;
    if (!data || typeof data !== "object") return [];
    var keys = ["items", "reviews", "queue", "results"];
    for (var i = 0; i < keys.length; i += 1) if (Array.isArray(data[keys[i]])) return data[keys[i]];
    return [];
  }

  function idOf(item) { return String(item.id || item.ref || ""); }

  function invariantCell(item) {
    var list = item.invariants || item.invariant_results || [];
    if (typeof list === "string") {
      return { word: list || item.invariant_status || "—", warn: /fail/i.test(list) };
    }
    if (!Array.isArray(list)) list = [];
    if (!list.length) return { word: item.invariant_status || "—", warn: false };
    var fails = list.filter(function (r) { return r && r.passed === false; });
    if (fails.length) return { word: (fails.length === 1 ? "fail " : fails.length + " fail ") + (fails[0].invariant_id || fails[0].id || ""), warn: true };
    var warns = list.filter(function (r) { return r && r.status === "warn"; });
    if (warns.length) return { word: (warns.length === 1 ? "warn " : warns.length + " warn ") + (warns[0].invariant_id || warns[0].id || ""), warn: true };
    return { word: "all pass", warn: false };
  }

  function ageText(item) {
    var seconds = null;
    if (typeof item.age_seconds === "number" && isFinite(item.age_seconds)) {
      seconds = Math.max(0, item.age_seconds);
    } else {
      var raw = item.created_at || item.created;
      var numeric = Number(raw);
      if (isFinite(numeric) && numeric) {
        seconds = Math.max(0, Date.now() / 1000 - numeric);
      } else if (raw) {
        var parsed = Date.parse(raw);
        if (isFinite(parsed)) seconds = Math.max(0, (Date.now() - parsed) / 1000);
      }
    }
    if (seconds === null) return "—";
    if (seconds < 60) return Math.round(seconds) + "s";
    if (seconds < 3600) return Math.round(seconds / 60) + "m";
    return Math.round(seconds / 3600) + "h";
  }

  function mount(host, ctx) {
    var alive = true;
    var route = ctx.route;
    var state = {
      items: [],
      pageSize: PAGE_SIZE,
      selected: {},
      loading: true,
      error: null,
      detail: null,
      detailError: null,
      detailId: null,
      query: "",
      searchFocused: false,
      decisionError: null,
      reason: "",
      busy: false,
      armed: null,       /* {action, ids, label} — the two-step confirm */
      receipt: null,
      focusIndex: 0,
      conversations: [],
      conversationsLoading: false,
      conversationsObserved: null,
      conversationsReason: null,
      conversationsError: null,
      conversationId: null
    };

    /* ---- selection (page-scoped) -------------------------------------- */

    function selectedIds() {
      return Object.keys(state.selected).filter(function (id) { return state.selected[id]; });
    }
    function clearSelection() { state.selected = {}; state.armed = null; }

    function toggle(id) {
      state.selected[id] = !state.selected[id];
      state.armed = null;
      render();
    }

    function toggleAll(on) {
      state.items.forEach(function (item) { state.selected[idOf(item)] = !!on; });
      state.armed = null;
      render();
    }

    /* ---- data --------------------------------------------------------- */

    function query() {
      return (route && route.query) || {};
    }

    function load() {
      if (route && route.sub === "conversations") {
        loadConversations();
        return;
      }
      state.loading = true;
      state.error = null;
      clearSelection();
      render();
      var status = route && route.sub === "history" ? "history" : "pending";
      K.get(ctx, "/review/queue?status=" + encodeURIComponent(status) + "&page_size=" + state.pageSize)
        .then(function (res) {
          if (!alive) return;
          state.loading = false;
          if (!res.ok) { state.error = res; state.items = []; }
          else { state.items = itemsOf(res.data); state.error = null; }
          render();
        });
    }

    function loadConversations() {
      state.conversationsLoading = true;
      state.conversationsError = null;
      render();
      K.get(ctx, "/conversations?limit=100").then(function (res) {
        if (!alive) return;
        state.conversationsLoading = false;
        if (!res.ok) {
          state.conversationsError = res;
          state.conversations = [];
          state.conversationsObserved = false;
          state.conversationsReason = null;
        } else {
          var data = res.data || {};
          state.conversations = Array.isArray(data.items) ? data.items : [];
          state.conversationsObserved = data.observed === true;
          state.conversationsReason = data.reason || null;
          state.conversationsError = null;
        }
        render();
      });
    }

    function conversationDetail() {
      var id = state.conversationId;
      if (!id) return null;
      var item = null;
      state.conversations.forEach(function (row) {
        if (String(row.id) === String(id)) item = row;
      });
      if (!item) return null;
      return K.region(ctx, {
        key: "conversation-detail",
        label: "CONVERSATION",
        count: item.id,
        purpose: "Read-only conversation metadata from the AgentsView database.",
        body: K.kv(ctx, [
          ["title", item.title || "—"],
          ["agent", item.agent || "—"],
          ["updated", item.updated_at || "—"],
          ["messages", item.messages === undefined ? "—" : item.messages]
        ]),
        footer: "AgentsView owns this record; the shell never edits or syncs it."
      });
    }

    function conversationBand() {
      var agents = {};
      var messages = 0;
      state.conversations.forEach(function (row) {
        if (row.agent) agents[row.agent] = true;
        messages += Number(row.messages || 0);
      });
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      return K.band(ctx, [
        cell("conversations", String(state.conversations.length),
          state.conversationsObserved ? "read from AgentsView" : "not installed",
          state.conversationsObserved ? "ok" : "muted"),
        cell("messages", String(messages), "metadata total", "ok"),
        cell("agents", String(Object.keys(agents).length), "distinct", "ok"),
        cell("selected", state.conversationId || "—", "inspector",
          state.conversationId ? "teal" : "muted")
      ], { label: "Conversation totals" });
    }

    function conversationInspector() {
      if (!ctx.inspect) return;
      var item = null;
      state.conversations.forEach(function (row) {
        if (String(row.id) === String(state.conversationId)) item = row;
      });
      ctx.inspect([
        { title: "Conversation scope", rows: [
          ["conversations", state.conversations.length],
          ["selected", state.conversationId || "—"],
          ["source", state.conversationsObserved ? "AgentsView" : "unavailable"]
        ] },
        { title: "Boundary", prose:
          state.conversationsReason || "Read-only metadata from the AgentsView database. The shell never writes a message." }
      ], item ? "conversation " + item.id : "review conversations");
    }

    function renderConversations() {
      conversationInspector();
      var body;
      if (state.conversationsLoading) {
        body = K.loading(ctx, "Reading the AgentsView database…");
      } else if (state.conversationsError) {
        body = K.error(ctx, state.conversationsError, "/api/v3/conversations", loadConversations);
      } else if (!state.conversationsObserved) {
        body = K.empty(ctx, state.conversationsReason ||
          "AgentsView is not installed; no conversation store was found.");
      } else if (!state.conversations.length) {
        body = K.empty(ctx, "AgentsView has no conversations recorded.");
      } else {
        body = K.el(ctx, "div", { cls: "pf-stack" }, [
          K.table(ctx, [
            { key: "title", label: "Conversation", node: function (row) {
                var a = K.el(ctx, "a", {
                  href: "#/review/conversations?item=" + encodeURIComponent(row.id),
                  cls: "pf-truncate",
                  text: row.title || row.id
                });
                ctx.dom.on(a, "click", function (event) {
                  event.preventDefault();
                  state.conversationId = row.id;
                  render();
                });
                return a;
              } },
            { key: "agent", label: "Agent" },
            { key: "updated_at", label: "Updated", format: function (row) {
                return K.fmtTime(row.updated_at);
              } },
            { key: "messages", label: "Messages", align: "right", format: function (row) {
                return row.messages === undefined ? "—" : K.fmtNumber(row.messages);
              } }
          ], state.conversations, { caption: "Agent conversations" }),
          state.conversationId ? conversationDetail() : null
        ]);
      }
      ctx.dom.mount(host, K.section(ctx, "Review", [
        conversationBand(),
        body
      ], {
        nav: K.subnav(ctx, "review", [
          { id: "queue", label: "Queue" },
          { id: "history", label: "History" },
          { id: "conversations", label: "Conversations" }
        ], "conversations", { label: "Review sub-views", primary: 3 }),
        status: K.badge(ctx, state.conversationsObserved ? "Read-only" : "Not installed",
                        state.conversationsObserved ? "info" : "warn"),
        updatedAt: Date.now(),
        purpose: "Conversation metadata from AgentsView. The shell reads it; it never edits or syncs it."
      }));
    }

    function pageSizeFromConfig() {
      K.get(ctx, "/config/effective?prefix=ui.review_queue").then(function (res) {
        if (!alive || !res.ok || !res.data) return;
        var values = res.data.values || res.data;
        var size = Number(values.page_size);
        if (isFinite(size) && size > 0) {
          state.pageSize = Math.min(100, Math.floor(size));
          load();
        }
      });
    }

    function loadDetail(id) {
      state.detailId = id;
      state.detail = null;
      state.detailError = null;
      render();
      K.get(ctx, "/review/" + encodeURIComponent(id)).then(function (res) {
        if (!alive) return;
        if (!res.ok) state.detailError = res;
        else state.detail = res.data || {};
        render();
      });
    }

    function openDetail(id) {
      ctx.navigate("review", "queue", { tab: "diff", item: id });
      loadDetail(id);
    }

    /* ---- decisions ---------------------------------------------------- */

    function decide(decision, reason, ids, viaBulk) {
      if (state.busy) return;
      if (decision === "reject" && !String(reason || "").trim()) {
        state.decisionError = "A reason is required to reject.";
        render();
        return;
      }
      state.busy = true;
      state.decisionError = null;
      render();
      /* A selection is a bulk intent even when it holds one id; the detail
       * pane's decision is the single-item route. */
      var single = !viaBulk && ids.length === 1;
      var path = single ? "/review/" + encodeURIComponent(ids[0]) + "/decision" : "/review/bulk";
      var versions = {};
      var versionOf = function (id) {
        if (state.detail && idOf(state.detail) === id && state.detail.version) return state.detail.version;
        var hit = (state.items || []).filter(function (row) { return idOf(row) === id; })[0];
        return hit && hit.version ? hit.version : undefined;
      };
      ids.forEach(function (id) { versions[id] = versionOf(id); });
      var singleVersion = versions[ids[0]];
      var body = single
        ? { action: decision, reason: reason || "", version: singleVersion }
        : { action: decision, ids: ids, reason: reason || "", versions: versions };
      ctx.api.request("POST", path, body, {
        headers: { "Idempotency-Key": "review-" + decision + "-" + ids.length + "-" + Date.now() }
      }).then(function (res) {
        if (!alive) return;
        state.busy = false;
        if (!res.ok) {
          state.decisionError = res.status === 409
            ? "This item changed while you were reviewing it. Reloading."
            : "Decision failed (" + (res.status || res.error) + ").";
          if (res.status === 409) load();
          render();
          return;
        }
        state.receipt = decision + " recorded for " + ids.length + (ids.length === 1 ? " item." : " items.");
        state.items = state.items.filter(function (item) { return ids.indexOf(idOf(item)) < 0; });
        clearSelection();
        state.detail = null;
        state.detailId = null;
        render();
      });
    }

    function arm(action) {
      var ids = selectedIds();
      if (!ids.length) return;
      state.armed = { action: action, ids: ids };
      render();
    }

    function confirmArmed() {
      var armed = state.armed;
      if (!armed) return;
      state.armed = null;
      decide(armed.action, state.reason, armed.ids, true);
    }

    /* ---- views -------------------------------------------------------- */

    function bulkBar() {
      var ids = selectedIds();
      var count = ids.length;
      function actionButton(label, action, primary) {
        var button = K.button(ctx, label, function () { arm(action); }, {
          primary: !!primary,
          danger: action === "reject",
          disabled: count === 0 || state.busy
        });
        return button;
      }

      var approve = actionButton("Approve" + (count ? " " + count : ""), "approve", true);
      ctx.dom.hint(approve, "Accepts the selected items; you are asked to confirm the count");
      var reject = actionButton("Reject" + (count ? " " + count : ""), "reject");
      ctx.dom.hint(reject, "Rejects the selected items with the reason you give next");
      var note = actionButton("Approve with note", "approve-with-note");
      ctx.dom.hint(note, "Accepts the selected items and records your note with each");

      var children = [
        K.el(ctx, "span", { cls: "pf-muted", "data-testid": "review-selected", text: count + " selected" }),
        approve, reject, note
      ];

      /* The confirmation names the count. Two clicks, no modal. */
      if (state.armed) {
        var armed = state.armed;
        children.push(K.el(ctx, "div", { cls: "pf-confirm", role: "alertdialog", "aria-label": "Confirm decision" }, [
          K.el(ctx, "span", { text: armed.action + " " + armed.ids.length + (armed.ids.length === 1 ? " item?" : " items?") }),
          K.button(ctx, "Confirm", confirmArmed, { primary: true, danger: armed.action === "reject" }),
          K.button(ctx, "Cancel", function () { state.armed = null; render(); }, { ghost: true })
        ]));
      }

      return K.el(ctx, "div", { cls: "pf-bulkbar" }, children);
    }

    function visibleItems() {
      var needle = String(state.query || "").trim().toLowerCase();
      if (!needle) return state.items;
      return state.items.filter(function (item) {
        return [item.ref, item.id, item.agent, item.producing_agent,
          item.requested, item.requested_action, item.risk]
          .some(function (value) {
            return String(value || "").toLowerCase().indexOf(needle) >= 0;
          });
      });
    }

    function rows() {
      return visibleItems().map(function (item, index) {
        var inv = invariantCell(item);
        var id = idOf(item);
        var checked = !!state.selected[id];
        var box = K.el(ctx, "input", { type: "checkbox", "aria-label": "Select " + id });
        box.checked = checked;
        ctx.dom.on(box, "change", function () { toggle(id); });
        var ref = K.el(ctx, "a", { href: "#/review/queue?tab=diff&item=" + encodeURIComponent(id), text: item.ref || item.id || "—" });
        ctx.dom.on(ref, "click", function (event) { event.preventDefault(); openDetail(id); });

        var tr = K.el(ctx, "tr", {
          "data-testid": "review-row",
          "data-id": id,
          "data-selected": checked ? "true" : "false",
          "data-focused": state.focusIndex === index ? "true" : "false",
          "data-index": String(index)
        }, [
          K.el(ctx, "td", { cls: "pf-gutter" }, [box]),
          K.el(ctx, "td", null, [ref]),
          K.el(ctx, "td", { text: item.agent || item.producing_agent || "—" }),
          K.el(ctx, "td", null, [
            K.el(ctx, "span", { cls: "pf-providers__state", "data-warn": inv.warn ? "true" : "false", text: inv.word })
          ]),
          K.el(ctx, "td", { text: ageText(item) }),
          K.el(ctx, "td", { text: item.risk || "—" }),
          K.el(ctx, "td", { text: item.requested || item.requested_action || "—" })
        ]);
        return tr;
      });
    }

    function queueTable() {
      var items = visibleItems();
      var allSelected = items.length > 0 && items.every(function (item) { return state.selected[idOf(item)]; });
      var head = K.el(ctx, "tr", null, [
        (function () {
          var box = K.el(ctx, "th", { scope: "col", cls: "pf-gutter" });
          var input = K.el(ctx, "input", { type: "checkbox", "aria-label": "Select every item on this page" });
          input.checked = allSelected;
          ctx.dom.on(input, "change", function () { toggleAll(input.checked); });
          box.appendChild(input);
          return box;
        })(),
        K.el(ctx, "th", { scope: "col", text: "Ref" }),
        K.el(ctx, "th", { scope: "col", text: "Agent" }),
        K.el(ctx, "th", { scope: "col", text: "Invariants" }),
        K.el(ctx, "th", { scope: "col", text: "Age" }),
        K.el(ctx, "th", { scope: "col", text: "Risk" }),
        K.el(ctx, "th", { scope: "col", text: "Requested" })
      ]);
      var body = K.el(ctx, "tbody");
      rows().forEach(function (tr) { body.appendChild(tr); });

      return K.el(ctx, "div", { cls: "pf-table-scroll" }, [
        K.el(ctx, "table", { cls: "pf-table pf-table--dense", "data-columns": COLUMNS.length }, [
          K.el(ctx, "caption", { cls: "pf-visually-hidden", text: "Pending review items" }),
          K.el(ctx, "thead", null, head),
          body
        ])
      ]);
    }

    function listRegion() {
      var items = visibleItems();
      var body;
      if (state.loading) body = K.loading(ctx, "Loading review queue…");
      else if (state.error) body = K.error(ctx, state.error, "/api/v3/review/queue", load);
      else if (!state.items.length) body = K.empty(ctx,
        (route && route.sub) === "history"
          ? "No decisions recorded yet."
          : "No items pending review.");
      else if (!items.length) body = K.empty(ctx, "No items match this search.");
      else body = K.el(ctx, "div", { cls: "pf-stack" }, [queueTable(), bulkBar()]);

      if (state.receipt) body = K.el(ctx, "div", { cls: "pf-stack" }, [body, K.el(ctx, "p", { cls: "pf-muted", role: "status", text: state.receipt })]);

      return K.region(ctx, {
        key: "review-queue",
        label: "QUEUE",
        count: items.length + (items.length === 1 ? " item" : " items") +
          (state.query ? " of " + state.items.length : ""),
        purpose: "Decisions that need a human. A decision is applied at the next run boundary.",
        body: body,
        footer: "Page size is ui.review_queue.page_size; decisions apply at the next boundary."
      });
    }

    function detailRegion() {
      if (!state.detailId) return null;
      if (state.detailError) {
        return K.region(ctx, {
          key: "review-detail", label: "DETAIL", count: state.detailId,
          body: K.error(ctx, state.detailError, "/api/v3/review/" + state.detailId, function () { loadDetail(state.detailId); }, { flat: true })
        });
      }
      if (!state.detail) return K.region(ctx, { key: "review-detail", label: "DETAIL", count: state.detailId, body: K.loading(ctx, "Loading item…") });

      var d = state.detail;
      var reason = K.el(ctx, "input", { cls: "pf-input", type: "text", maxlength: "500",
        placeholder: "Required for rejection", "aria-label": "Rejection reason" });
      reason.value = state.reason;
      ctx.dom.on(reason, "input", function () { state.reason = reason.value; });

      var approve = K.button(ctx, state.busy ? "Working…" : "Approve", function () {
        decide("approve", reason.value, [state.detailId]);
      }, { primary: true, disabled: state.busy });
      ctx.dom.hint(approve, "Accepts this item; the run continues with it as accepted");
      var reject = K.button(ctx, state.busy ? "Working…" : "Reject", function () {
        decide("reject", reason.value, [state.detailId]);
      }, { danger: true, disabled: state.busy });
      ctx.dom.hint(reject, "Rejects this item; the reason is recorded with it");

      var body = K.el(ctx, "div", { cls: "pf-stack" }, [
        K.el(ctx, "div", { cls: "pf-row" }, [
          K.badge(ctx, d.kind || d.type || "item", "info"),
          K.el(ctx, "span", { cls: "pf-muted", text: d.title || d.summary || d.id || "" })
        ]),
        K.kv(ctx, [
          ["Agent", d.agent || d.producing_agent || "—"],
          ["Risk", d.risk || "—"],
          ["Requested", d.requested || d.requested_action || "—"],
          ["Age", ageText(d)]
        ]),
        (d.run_id || d.task_id)
          ? K.el(ctx, "p", { cls: "pf-row" }, [
              K.el(ctx, "span", { cls: "pf-dim", text: "Produced by run " }),
              K.el(ctx, "a", {
                href: "#/work/" + encodeURIComponent(d.mode || "swarm_convergence") +
                  "?run=" + encodeURIComponent(d.run_id || d.task_id),
                text: String(d.run_id || d.task_id).slice(0, 12)
              })
            ])
          : null,
        K.el(ctx, "pre", { cls: "pf-mono", text: String(d.diff || d.content || d.summary || "No diff returned.").slice(0, 8000) }),
        d.evidence && Object.keys(d.evidence).length
          ? K.el(ctx, "pre", { cls: "pf-mono", text: JSON.stringify(d.evidence).slice(0, 4000) })
          : null,
        K.field(ctx, "Reason", reason, "Required when rejecting; optional when approving."),
        K.el(ctx, "div", { cls: "pf-row" }, [approve, reject])
      ]);
      if (state.decisionError) body.appendChild(K.el(ctx, "p", { cls: "pf-field__error", role: "alert", text: state.decisionError }));

      return K.region(ctx, {
        key: "review-detail",
        label: "DETAIL",
        count: state.detailId,
        purpose: "The diff, the evidence, and the decision for this item.",
        body: body,
        footer: "A decision is idempotent per item; a conflict reloads."
      });
    }

    function clearDetail() {
      state.detailId = null;
      state.detail = null;
      state.detailError = null;
      render();
    }

    function scopePanel() {
      var items = visibleItems();
      var search = K.el(ctx, "input", {
        cls: "pf-input", type: "search", placeholder: "Filter ref, agent, risk",
        value: state.query, "data-testid": "review-search",
        "aria-label": "Filter review queue by ref, agent, or risk"
      });
      ctx.dom.on(search, "input", function () {
        state.query = search.value;
        state.searchFocused = true;
        render();
      });
      return K.el(ctx, "div", { cls: "pf-pane pf-scope pf-stack" }, [
        K.el(ctx, "h3", { cls: "pf-pane__title", text: "Review" }),
        K.el(ctx, "p", { cls: "pf-pane__note", text: "Filter the queue here. The selected item opens below and in the inspector." }),
        search,
        K.kv(ctx, [
          ["Matching", items.length],
          ["Total", state.items.length],
          ["Selected", Object.keys(state.selected).filter(function (k) { return state.selected[k]; }).length],
          ["Detail", state.detailId || "—"]
        ]),
        state.detailId ? K.button(ctx, "Show queue", clearDetail, { ghost: true }) : null
      ]);
    }

    function reviewBand() {
      var history = (route && route.sub) === "history";
      var selected = Object.keys(state.selected).filter(function (key) {
        return state.selected[key];
      }).length;
      function cell(label, value, sub, tone) {
        return K.el(ctx, "div", { cls: "pf-band__cell", "data-tone": tone || "muted" }, [
          K.el(ctx, "span", { cls: "pf-micro", text: label }),
          K.el(ctx, "span", { cls: "pf-band__value", text: value }),
          K.el(ctx, "span", { cls: "pf-band__state", text: sub })
        ]);
      }
      return K.band(ctx, [
        cell(history ? "decided" : "pending", String(state.items.length),
          state.items.length ? (history ? "recorded" : "need a human") : "clear",
          history || !state.items.length ? "ok" : "warn"),
        cell("matching", String(visibleItems().length), "after filters", "ok"),
        cell("selected", String(selected), "page-scoped", selected ? "teal" : "muted"),
        cell("detail", state.detailId ? String(state.detailId).slice(0, 10) : "—",
          state.detailId ? "inspector" : "none", state.detailId ? "teal" : "muted"),
        cell("page size", String(state.pageSize), "preference", "ok")
      ], { label: "Review totals" });
    }

    function reviewInspector() {
      if (!ctx.inspect) return;
      var d = state.detail;
      if (!state.detailId || !d) {
        ctx.inspect([
          { title: "Review scope", rows: [
            [(route && route.sub) === "history" ? "decided" : "pending", state.items.length],
            ["matching", visibleItems().length],
            ["search", state.query || "—"],
            ["page size", state.pageSize]
          ] },
          { title: "Next", prose:
            "Select a queue row to see its diff, evidence, and the approve/reject controls." }
        ], "review queue");
        return;
      }
      ctx.inspect([
        { title: "Item scope", rows: [
          ["item", state.detailId],
          ["kind", d.kind || d.type || "item"],
          ["agent", d.agent || d.producing_agent || "—"],
          ["risk", d.risk || "—"],
          ["age", ageText(d)]
        ] },
        { title: "Decision", prose:
          "A rejection requires a reason. The decision is idempotent per item and is keyed to the run that produced it." }
      ], "review " + state.detailId);
    }

    function render() {
      if (!alive) return;
      if (route && route.sub === "conversations") {
        renderConversations();
        return;
      }
      reviewInspector();
      ctx.dom.mount(host, K.section(ctx, "Review", [
        reviewBand(),
        K.workbench(ctx, {
          scope: scopePanel(),
          focus: K.el(ctx, "div", { cls: "pf-stack" }, [
            listRegion(),
            state.detailId ? detailRegion() : null
          ])
        })
      ], {
        nav: K.subnav(ctx, "review", [
          { id: "queue", label: "Queue" },
          { id: "history", label: "History" },
          { id: "conversations", label: "Conversations" }
        ], (route && route.sub) === "history" ? "history" : "queue",
        { label: "Review sub-views", primary: 3 }),
        status: K.badge(ctx, state.items.length +
                        ((route && route.sub) === "history" ? " decided" : " pending"),
                        (route && route.sub) === "history" || !state.items.length ? "ok" : "warn"),
        updatedAt: Date.now(),
        purpose: "Adjudicate the artefacts that need a human. Selection is page-scoped; a decision is recorded."
      }));
      if (state.searchFocused) {
        var search = ctx.dom.qs(host, '[data-testid="review-search"]');
        if (search) {
          search.focus();
          if (typeof search.setSelectionRange === "function") {
            search.setSelectionRange(search.value.length, search.value.length);
          }
        }
      }
    }

    /* ---- keyboard ----------------------------------------------------- */

    function onKeydown(event) {
      if (!event || event.altKey || event.ctrlKey || event.metaKey) return;
      var target = event.target;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA")) return;
      if (event.key === "j" || event.key === "ArrowDown") { state.focusIndex = Math.min(visibleItems().length - 1, state.focusIndex + 1); render(); }
      else if (event.key === "k" || event.key === "ArrowUp") { state.focusIndex = Math.max(0, state.focusIndex - 1); render(); }
      else if (event.key === "x") {
        var item = state.items[state.focusIndex];
        if (item) toggle(idOf(item));
      } else if (event.key === "a") {
        var ids = selectedIds();
        if (ids.length) arm("approve");
        else if (state.items[state.focusIndex]) decide("approve", "", [idOf(state.items[state.focusIndex])]);
      } else if (event.key === "r") {
        var req = selectedIds();
        if (req.length) arm("reject");
      }
    }

    if (ctx.doc && ctx.doc.addEventListener) ctx.doc.addEventListener("keydown", onKeydown);

    render();
    pageSizeFromConfig();
    load();
    var initialItem = query().item || null;
    if (initialItem) loadDetail(initialItem);

    return {
      update: function (nextRoute) {
        var previousSub = route && route.sub;
        route = nextRoute;
        var wanted = query().item || null;
        if (previousSub !== route.sub) load();
        else if (wanted && wanted !== state.detailId) loadDetail(wanted);
        else render();
      },
      unmount: function () {
        alive = false;
        if (ctx.doc && ctx.doc.removeEventListener) ctx.doc.removeEventListener("keydown", onKeydown);
      }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["review"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
