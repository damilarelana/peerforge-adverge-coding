/* PeerForge Adverge — Part 349 §349.8.1 component: the ingest stage strip.
 *
 * Three stages, all visible, state marked from the data — never from a click.
 * It is a progress model, not a wizard: the operator can move back to lane 1
 * while staged rows remain, and the strip follows. It creates no route and is
 * not a tablist.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  var STAGES = [
    { n: 1, label: "CHOOSE", hint: "files · images · links · text" },
    { n: 2, label: "REVIEW", hint: "validate · dedupe · per-row reason" },
    { n: 3, label: "EXTRACT", hint: "queued → extracting → ready" }
  ];

  function create(options) {
    var ctx = options.ctx;
    var current = 1;
    var items = [];

    var el = K.el(ctx, "ol", {
      cls: "pf-stage-strip",
      "aria-label": "Add references: choose, review, extract"
    });

    function set(stage) {
      current = Math.max(1, Math.min(3, Number(stage) || 1));
      ctx.dom.mount(el, items.map(function (stage) {
        var state = stage.n < current ? "done" : stage.n === current ? "current" : "next";
        return K.el(ctx, "li", {
          cls: "pf-stage",
          "data-stage": String(stage.n),
          "data-state": state,
          "aria-current": state === "current" ? "step" : null
        }, [
          K.el(ctx, "span", { cls: "pf-stage__num", text: "①②③".charAt(stage.n - 1) }),
          K.el(ctx, "span", { cls: "pf-stage__label", text: stage.label }),
          K.el(ctx, "span", { cls: "pf-stage__hint", text: stage.hint })
        ]);
      }));
      return current;
    }

    function render() { return set(current); }

    items = STAGES.map(function (s) { return s; });
    render();

    return { el: el, set: set, render: render, current: function () { return current; } };
  }

  PF.components = PF.components || {};
  PF.components.stageStrip = { create: create, STAGES: STAGES };
})(typeof window !== "undefined" ? window : globalThis);
