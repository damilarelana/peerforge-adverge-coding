/* PeerForge Adverge — Part 341 §341.17.8 — help drawer.
 *
 * Help is a drawer, never a route (§341.7.1). Making it a route would give it
 * a URL, and a URL implies it is part of the navigation model — which means
 * back-button history fills with help pages and a deep link can open the
 * application in a state that is not the application. The drawer is modal,
 * focus-trapped, dismissible with Escape, and restores focus to the control
 * that opened it.
 *
 * Content comes from PF.registry.HELP_TOPICS and from the per-surface help
 * text the surface modules register. There is no free-text help: every topic
 * carries a spec reference, which is what makes the help auditable rather
 * than decorative (§341.15.2).
 *
 * No DOM access at load time: unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  /* register(store) — the surface help contributions.
   *
   * Each entry is {topic, surface, title, body: [paragraph strings], ref}.
   * `ref` must point at a real Part/section; the contract verifier rejects a
   * topic whose ref does not match the spec citation pattern.
   */
  function contributions() {
    return [
      {
        topic: "modes",
        surface: "work",
        title: "Choosing a mode",
        body: [
          "The workflow has nine AC modes. The mode decides whether a critic agent " +
          "reviews each phase and how many agents are involved. Batch, RSI and " +
          "System are integral capabilities, not modes: launch them with " +
          "adverge run --capability <name>.",
          "Convergence is the default: an adversarial critic on every phase. Solo is cheapest and least safe; read its output yourself.",
          "Batch shares a critic pool. RSI runs the pipeline against its own output, so it costs more.",
          "The mode is part of the URL, for example #/work/swarm_convergence, so a run is reproducible from a link."
        ],
        ref: "PART 341 §341.2.1"
      },
      {
        topic: "help-numbers",
        surface: null,
        title: "Where the numbers live",
        body: [
          "Quality and Cost are surfaces, not Settings tabs. Overview links each number to its owner.",
          "A dash means unknown, never zero. A number that a failure would change is a link to its evidence."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-providers",
        surface: "settings",
        title: "Providers and keys",
        body: [
          "A harness row says what the run can use, where it routes, and whether its key is present.",
          "Key state is tri-state: present, missing, or none. None is not a warning: a local harness needs no key."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-routing",
        surface: "settings",
        title: "Routing a harness",
        body: [
          "A route picks the provider and model a harness uses. It changes cost and latency.",
          "A route never changes whether verification runs or what counts as converged."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-preflight",
        surface: "settings",
        title: "Preflight checks",
        body: [
          "Preflight explains why a run will not start: a missing key, a missing route, a binary that does not resolve.",
          "Checking writes nothing. A result of unknown is never reported as pass."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-sources",
        surface: "sources",
        title: "References",
        body: [
          "Ready references are the ones you chose (stored as curated); Discovered is what the system fetched and you have not kept.",
          "Extraction runs on the server. A page with no readable text is stored and skipped, never read as empty."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-patterns",
        surface: "sources",
        title: "Pattern candidates",
        body: [
          "A candidate is a quoted block from your references, with the method that found it and where it sits.",
          "These are not findings of this run. A candidate never reaches verification, and promoting one makes it available to the gates, not a rule."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-density",
        surface: null,
        title: "Reading a dense page",
        body: [
          "Columns shows the columns hidden at rest; More shows detail for the region already on screen.",
          "Density changes row height and text size; it never hides a column or a region."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "help-advanced",
        surface: "settings",
        title: "Advanced settings",
        body: [
          "Advanced holds the controls a default run does not need. A change applies to the next run.",
          "A nested value is edited as JSON behind More; a scalar is a form. No switch in Advanced disables verification."
        ],
        ref: "PART 350 §350.3"
      },
      {
        topic: "shortcuts",
        surface: null,
        title: "Keyboard",
        body: [
          "Tab and Shift+Tab move between controls. Arrow keys move inside lists and toolbars without adding a tab stop per row.",
          "Alt+1 through Alt+8 jump to the eight surfaces, in the order they appear in the navigation bar.",
          "Alt+H opens this drawer. Escape closes it and returns focus to where you were.",
          "Ctrl+Enter submits the task on the Work surface. Enter alone inserts a newline, because a task description is prose."
        ],
        ref: "PART 341 §341.11"
      },
      {
        topic: "routes",
        surface: null,
        title: "Routes",
        body: [
          "Every screen has an address of the form #/<surface>/<sub>. Eight surfaces exist: overview, work, sources, review, runs, quality, cost and settings.",
          "An unknown surface shows a Not Found page that keeps the address you typed, so a broken link can be reported without retyping it.",
          "An unknown sub-screen falls back to that surface's default rather than failing, because an out-of-date bookmark should still land somewhere useful."
        ],
        ref: "PART 341 §341.4"
      },
      {
        topic: "budget",
        surface: "cost",
        title: "Budget",
        body: [
          "The Cost surface reports tokens and spend per mode for the selected window (today by default). The status bar shows today's total.",
          "A budget is a soft ceiling: the application warns at ninety percent and does not silently stop work. Stopping a run is always an explicit action.",
          "If spend cannot be measured the status bar shows a dash rather than zero. A dash means unknown; zero means free."
        ],
        ref: "PART 341 §341.9.4"
      },
      {
        topic: "limits",
        surface: null,
        title: "Known limits",
        body: [
          "The interface is served from the same origin as the API and authenticates with the same key. There is no separate login screen.",
          "Settings persist in local storage; if storage fails, the status bar says so and defaults apply.",
          "Streaming falls back to polling; the status bar shows Polling instead of Live."
        ],
        ref: "PART 341 §341.1, §341.13"
      }
    ];
  }

  function createHelpDrawer(options) {
    var opts = options || {};
    var doc = opts.doc;
    var dom = opts.dom;
    var focus = opts.focus || PF.focus;
    var extra = opts.contributions || [];
    if (!doc || !dom) throw new TypeError("PF.help: doc and dom are required");

    var topics = contributions().concat(extra);
    var selected = topics.length ? topics[0].topic : null;
    var trap = null;
    var open = false;

    var backdrop = dom.h(doc, "div", {
      cls: "pf-drawer__backdrop",
      "data-testid": "help-backdrop",
      hidden: true
    });
    var panel = dom.h(doc, "aside", {
      cls: "pf-drawer",
      id: "pf-help-drawer",
      role: "dialog",
      "aria-labelledby": "pf-help-title",
      "aria-hidden": "true",
      tabindex: "-1",
      hidden: true
    });

    var title = dom.h(doc, "h2", { cls: "pf-drawer__title", id: "pf-help-title", text: "Help" });
    var close = dom.h(doc, "button", {
      type: "button",
      cls: "pf-btn pf-btn--ghost",
      "data-testid": "help-close",
      "aria-label": "Close help",
      text: "Close"
    });
    var list = dom.h(doc, "ul", { cls: "pf-drawer__nav", role: "tablist", "aria-orientation": "vertical" });
    var body = dom.h(doc, "div", { cls: "pf-drawer__body", role: "tabpanel", id: "pf-help-panel" });

    dom.append(panel, [
      dom.h(doc, "header", { cls: "pf-drawer__header" }, [title, close]),
      dom.h(doc, "div", { cls: "pf-drawer__columns" }, [list, body])
    ]);

    var tabButtons = [];
    var roving = null;

    function renderList() {
      dom.clear(list);
      tabButtons = topics.map(function (topic) {
        var button = dom.h(doc, "button", {
          type: "button",
          role: "tab",
          cls: "pf-drawer__topic",
          "data-topic": topic.topic,
          "aria-controls": "pf-help-panel",
          "aria-selected": topic.topic === selected ? "true" : "false",
          "data-focus-key": "help-topic-" + topic.topic,
          text: topic.title
        });
        dom.on(button, "click", function () { select(topic.topic); });
        dom.append(list, dom.h(doc, "li", { role: "presentation" }, button));
        return button;
      });
      roving = focus && focus.roving
        ? focus.roving({
          items: tabButtons,
          orientation: "vertical",
          index: Math.max(0, topics.findIndex(function (t) { return t.topic === selected; })),
          onActivate: function (node) {
            if (node && node.getAttribute) select(node.getAttribute("data-topic"));
          }
        })
        : null;
      if (roving) {
        tabButtons.forEach(function (button) {
          dom.on(button, "keydown", function (event) { roving.handleKey(event); });
        });
      }
    }

    function renderBody() {
      var topic = topics.filter(function (t) { return t.topic === selected; })[0] || topics[0];
      dom.clear(body);
      if (!topic) {
        dom.append(body, dom.h(doc, "p", { text: "No help topics are registered." }));
        return;
      }
      dom.append(body, dom.h(doc, "h3", { cls: "pf-drawer__heading", text: topic.title }));
      (topic.body || []).forEach(function (paragraph) {
        dom.append(body, dom.h(doc, "p", { text: paragraph }));
      });
      dom.append(body, dom.h(doc, "p", {
        cls: "pf-drawer__ref",
        text: "Reference: " + topic.ref
      }));
    }

    function select(topicId) {
      if (!topicId || topicId === selected) return;
      selected = topicId;
      tabButtons.forEach(function (button) {
        button.setAttribute("aria-selected", button.getAttribute("data-topic") === selected ? "true" : "false");
      });
      renderBody();
    }

    function show(topicId) {
      if (open) {
        if (topicId) select(topicId);
        return;
      }
      open = true;
      if (topicId) select(topicId);
      backdrop.hidden = false;
      panel.hidden = false;
      panel.setAttribute("aria-hidden", "false");
      trap = focus && focus.trap
        ? focus.trap({ container: panel, doc: doc, onEscape: hide })
        : null;
      if (trap) trap.activate();
    }

    function hide() {
      if (!open) return;
      open = false;
      if (trap) { trap.release(); trap = null; }
      panel.setAttribute("aria-hidden", "true");
      panel.hidden = true;
      backdrop.hidden = true;
    }

    function toggle(topicId) {
      if (open) hide();
      else show(topicId);
    }

    dom.on(close, "click", hide);
    dom.on(backdrop, "click", hide);

    renderList();
    renderBody();

    return {
      backdrop: backdrop,
      panel: panel,
      show: show,
      hide: hide,
      toggle: toggle,
      isOpen: function () { return open; },
      topics: function () { return topics.slice(); },
      selected: function () { return selected; }
    };
  }

  PF.help = { createHelpDrawer: createHelpDrawer, contributions: contributions };
})(typeof window !== "undefined" ? window : globalThis);
