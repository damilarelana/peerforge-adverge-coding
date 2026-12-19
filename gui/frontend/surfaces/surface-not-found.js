/* PeerForge Adverge — Part 341 surface: Not found (INV-5027).
 *
 * Keeps the requested hash visible and offers navigation. It never rewrites
 * the address bar, so a broken link can be copied and reported.
 */
(function (global) {
  "use strict";
  var PF = global.PF || (global.PF = {});
  var K = PF.kit;

  function mount(host, ctx) {
    var route = ctx.route || {};
    var requested = String(route.requested || route.canonical || "").slice(0, 120);
    var reason = route.reason || "unknown-surface";
    var body = K.card(ctx, "This address does not resolve", K.el(ctx, "div", { cls: "pf-stack" }, [
      K.el(ctx, "p", { cls: "pf-muted", text: "Requested: " + (requested || "(empty)") }),
      K.el(ctx, "p", { cls: "pf-dim", text: "Reason: " + reason }),
      K.el(ctx, "p", { cls: "pf-muted", text: "The address was kept, so you can copy it into a bug report." }),
      K.el(ctx, "div", { cls: "pf-row" }, [
        K.button(ctx, "Overview", function () { ctx.navigate("overview", "home"); }, { primary: true }),
        K.button(ctx, "Work", function () { ctx.navigate("work", "swarm_convergence"); }),
        K.button(ctx, "Help", function () { ctx.help.show("routes"); })
      ])
    ]));
    ctx.dom.mount(host, K.section(ctx, "Not found", [body]));
    return {
      update: function (nextRoute) {
        route = nextRoute || route;
      },
      unmount: function () { /* no listeners */ }
    };
  }

  PF.surfaces = PF.surfaces || {};
  PF.surfaces["not-found"] = { mount: mount };
})(typeof window !== "undefined" ? window : globalThis);
