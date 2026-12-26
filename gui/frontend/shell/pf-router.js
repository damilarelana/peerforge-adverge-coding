/* PeerForge Adverge — Part 341 §341.17.4 — hash router.
 *
 * Grammar (§341.3.1):
 *     route  := "#" "/" surface [ "/" sub ] [ "?" query ]
 *     surface:= kebab-case id listed in pf-registry.js
 *     sub    := kebab/dot/underscore id listed under that surface
 *     query  := key "=" value ( "&" key "=" value )*
 *
 * `resolve()` is a pure function of the hash string. That is deliberate: every
 * rule in §341.3 — normalisation, the 404 surface, unknown-sub recovery, query
 * allowlisting, traversal rejection — is exercised by table-driven tests
 * without a browser.
 *
 * No DOM access at load time: unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});
  var MAX_HASH = 512;
  var MAX_VALUE = 120;
  var SEG_RE = /^[a-z0-9][a-z0-9._-]*$/;
  var VALUE_RE = /^[A-Za-z0-9 ._~:@+-]*$/;
  var QUERY_ALLOW = { run: true, item: true, tab: true, filter: true, q: true, sort: true, mode: true };
  var QUERY_ORDER = ["run", "item", "tab", "filter", "q", "sort", "mode"];

  function registry() {
    if (!PF.registry) throw new Error("PF.router: pf-registry.js must load first");
    return PF.registry;
  }

  function decode(segment) {
    try {
      return decodeURIComponent(segment.replace(/\+/g, "%20"));
    } catch (error) {
      return null;
    }
  }

  function parseQuery(raw, allowMode) {
    var query = {};
    var dropped = [];
    if (!raw) return { query: query, dropped: dropped };
    raw.split("&").forEach(function (pair) {
      if (!pair) return;
      var at = pair.indexOf("=");
      var key = at < 0 ? pair : pair.slice(0, at);
      var value = at < 0 ? "" : pair.slice(at + 1);
      var k = decode(key);
      var v = decode(value);
      if (k === null || v === null) { dropped.push(key); return; }
      k = k.toLowerCase().trim();
      if (k === "mode" && !allowMode) { dropped.push("mode"); return; }
      if (!QUERY_ALLOW[k]) { dropped.push(k); return; }
      v = v.trim();
      if (v.length > MAX_VALUE || !VALUE_RE.test(v)) { dropped.push(k); return; }
      query[k] = v;
    });
    return { query: query, dropped: dropped };
  }

  function formatQuery(query) {
    if (!query) return "";
    var parts = [];
    QUERY_ORDER.forEach(function (key) {
      if (Object.prototype.hasOwnProperty.call(query, key) && query[key] !== "") {
        parts.push(key + "=" + encodeURIComponent(query[key]));
      }
    });
    return parts.length ? "?" + parts.join("&") : "";
  }

  function canonical(surface, sub, query) {
    return "#/" + surface + "/" + sub + formatQuery(query);
  }

  /* A 404 keeps the requested URL intact (§341.3.5). Rewriting it to
   * "#/not-found/route" would erase the only evidence of what the user typed
   * and make a broken link impossible to report. The canonical string is the
   * requested hash itself, so the dedupe rule still holds. */
  function notFound(requested, reason) {
    var shown = String(requested || "");
    if (shown.length > MAX_HASH) shown = shown.slice(0, MAX_HASH);
    var canonicalHash = shown.charAt(0) === "#" ? shown : "#" + shown;
    if (!canonicalHash || canonicalHash === "#") canonicalHash = "#/";
    return {
      status: "not-found",
      surface: "not-found",
      sub: "route",
      query: {},
      canonical: canonicalHash,
      reason: reason,
      requested: shown.slice(0, MAX_VALUE),
      dropped: []
    };
  }

  function resolve(hash) {
    var reg = registry();
    var raw = typeof hash === "string" ? hash : "";
    if (raw.length > MAX_HASH) return notFound(raw, "too-long");
    var body = raw.charAt(0) === "#" ? raw.slice(1) : raw;
    body = body.trim();
    body = body.replace(/\\/g, "/").replace(/\/{2,}/g, "/");
    if (!body || body === "/") {
      return {
        status: "normalized",
        surface: "overview",
        sub: "home",
        query: {},
        canonical: canonical("overview", "home", {}),
        reason: "empty-hash",
        requested: raw,
        dropped: []
      };
    }
    if (body.charAt(0) !== "/") {
      return notFound(raw, "missing-root");
    }

    var qAt = body.indexOf("?");
    var path = qAt < 0 ? body : body.slice(0, qAt);
    var rawQuery = qAt < 0 ? "" : body.slice(qAt + 1);
    var segments = path.split("/").filter(function (s) { return s.length > 0; });

    var decoded = [];
    for (var i = 0; i < segments.length; i += 1) {
      var seg = decode(segments[i]);
      if (seg === null) return notFound(raw, "bad-encoding");
      if (seg.indexOf("/") >= 0 || seg === "." || seg === "..") {
        return notFound(raw, "traversal");
      }
      decoded.push(seg.toLowerCase());
    }
    if (!decoded.length) return notFound(raw, "empty-path");
    if (decoded.length > 2) return notFound(raw, "too-deep");
    for (var d = 0; d < decoded.length; d += 1) {
      /* Work's second segment is a mode: foldMode() accepts spaces and
       * punctuation, so the generic segment grammar is not applied to it. */
      if (d === 1 && decoded[0] === "work") continue;
      if (!SEG_RE.test(decoded[d])) return notFound(raw, "malformed-segment");
    }

    var surface = reg.getSurface(decoded[0]);
    if (!surface) return notFound(raw, "unknown-surface");

    var sub = decoded.length > 1 ? decoded[1] : surface.defaultSub;
    var status = "ok";
    var reason = null;
    if (decoded.length > 1 && surface.id === "work") {
      /* Work's subs are modes. Resolve every accepted spelling before the
       * membership test: a legacy link must open the mode it names, and an
       * unknown one is an explicit 404 (never a silent switch to the default). */
      var routed = reg.modeRoute(sub);
      if (!routed) return notFound(raw, "unknown-mode");
      if (routed !== sub) {
        sub = routed;
        status = "normalized";
        reason = "legacy-mode";
      }
    } else if (!SEG_RE.test(sub) || surface.subs.indexOf(sub) < 0) {
      sub = surface.defaultSub;
      status = "normalized";
      reason = "unknown-sub";
    }
    /* Mode lives in the Work path. The one routed exception is the Agents plan
     * editor (#/settings/agents?mode=<mode>), whose "Plan agents" link names
     * the mode the reader was configuring; without this the editor always
     * opened on the first mode. Work still drops ?mode= so two sources of a
     * run's mode cannot disagree. */
    var parsedQuery = parseQuery(rawQuery, surface.id === "settings" && sub === "agents");
    if (decoded.length === 1 && status === "ok") {
      status = "normalized";
      reason = "default-sub";
    }
    if (parsedQuery.dropped.length) {
      if (status === "ok") { status = "normalized"; reason = "query-dropped"; }
    }
    return {
      status: status,
      surface: surface.id,
      sub: sub,
      mode: surface.id === "work" ? sub : null,
      query: parsedQuery.query,
      canonical: canonical(surface.id, sub, parsedQuery.query),
      reason: reason,
      requested: raw,
      dropped: parsedQuery.dropped
    };
  }

  /* createHashRouter({win, onRoute}) -> {start, stop, current, navigate}
   *
   * Canonicalisation uses history.replaceState so that booting on "" does not
   * create a history entry the user has to press Back through, while a real
   * navigation still pushes. Identical consecutive routes are not re-emitted:
   * a hashchange that resolves to the same canonical string must not re-mount
   * a surface (§341.3.6).
   */
  function createHashRouter(options) {
    var opts = options || {};
    var win = opts.win || global;
    var onRoute = opts.onRoute;
    if (typeof onRoute !== "function") throw new TypeError("PF.router: onRoute is required");
    var lastCanonical = null;
    var bound = false;

    function readHash() {
      if (!win.location) return "";
      return typeof win.location.hash === "string" ? win.location.hash : "";
    }

    function replaceHash(next) {
      try {
        if (win.history && typeof win.history.replaceState === "function") {
          win.history.replaceState(null, "", next);
          return true;
        }
      } catch (error) {
        if (win.console && win.console.warn) win.console.warn("PF.router: replaceState refused", error);
      }
      return false;
    }

    function handle() {
      var raw = readHash();
      var route = resolve(raw);
      if (raw !== route.canonical) replaceHash(route.canonical);
      if (route.canonical === lastCanonical) return route;
      lastCanonical = route.canonical;
      onRoute(route);
      return route;
    }

    function navigate(surface, sub, query) {
      var next = canonical(surface, sub, query || {});
      if (readHash() === next) return handle();
      if (win.location && win.location.hash !== undefined) {
        win.location.hash = next;
      } else {
        replaceHash(next);
        handle();
      }
      return resolve(next);
    }

    return {
      start: function () {
        if (bound) return;
        bound = true;
        if (win.addEventListener) win.addEventListener("hashchange", handle);
        handle();
      },
      stop: function () {
        if (!bound) return;
        bound = false;
        if (win.removeEventListener) win.removeEventListener("hashchange", handle);
      },
      navigate: navigate,
      handle: handle,
      current: function () { return lastCanonical; }
    };
  }

  PF.router = {
    resolve: resolve,
    canonical: canonical,
    formatQuery: formatQuery,
    createHashRouter: createHashRouter,
    MAX_HASH: MAX_HASH,
    QUERY_ALLOW: QUERY_ALLOW
  };
})(typeof window !== "undefined" ? window : globalThis);
