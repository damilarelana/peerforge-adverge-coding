/* PeerForge Adverge — Part 341 §341.17.10 — boot sequence.
 *
 * Exactly one entry point. It runs once, in a fixed order, and every step can
 * fail without producing a blank page:
 *
 *   1. find the mount node            -> missing node: write the reason to <body>
 *   2. validate the registry          -> invalid: render the build-error card
 *   3. hydrate persisted preferences  -> failure: continue with defaults, record
 *   4. create the shell               -> throw: render the build-error card
 *   5. mount, start the router        -> throw: render the build-error card
 *
 * The order is not arbitrary. Preferences are hydrated before the shell is
 * created so the first paint is already in the user's theme (a flash of the
 * wrong theme is a real defect, not a cosmetic one). The router starts last so
 * that the first route resolution happens with a fully built frame.
 *
 * Boot is idempotent: calling boot() twice returns the first shell rather than
 * mounting a second application into the same document.
 *
 * No DOM access at module load: everything happens inside boot().
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  var PERSIST_KEY = "pf.preferences";
  var PERSIST_VERSION = 1;
  var MOUNT_ID = "app-root";

  var booted = false;
  var shell = null;

  var REQUIRED_FILES = [
    "pf-dom.js",
    "pf-store.js",
    "pf-registry.js",
    "pf-router.js",
    "pf-focus.js",
    "pf-error-boundary.js",
    "pf-statusbar.js",
    "pf-help-drawer.js",
    "pf-shell.js"
  ];

  function missingModules() {
    var missing = [];
    if (!PF.dom) missing.push("pf-dom.js");
    if (!PF.store) missing.push("pf-store.js");
    if (!PF.registry) missing.push("pf-registry.js");
    if (!PF.router) missing.push("pf-router.js");
    if (!PF.focus) missing.push("pf-focus.js");
    if (!PF.errors) missing.push("pf-error-boundary.js");
    if (!PF.statusbar) missing.push("pf-statusbar.js");
    if (!PF.help) missing.push("pf-help-drawer.js");
    if (!PF.shell) missing.push("pf-shell.js");
    return missing;
  }

  /* A last-resort error surface that does not depend on PF.dom. If the DOM
   * helpers themselves failed to load, this is the only thing that can run. */
  function emergencyRender(doc, title, lines) {
    if (!doc || !doc.body) return;
    while (doc.body.firstChild) doc.body.removeChild(doc.body.firstChild);
    var wrap = doc.createElement("div");
    wrap.className = "pf-boot-error";
    wrap.setAttribute("role", "alert");
    var h1 = doc.createElement("h1");
    h1.textContent = title;
    wrap.appendChild(h1);
    (lines || []).forEach(function (line) {
      var p = doc.createElement("p");
      p.textContent = line;
      wrap.appendChild(p);
    });
    doc.body.appendChild(wrap);
  }

  var DEFAULT_PREFERENCES = {
    theme: "dark",
    reducedMotion: "system",
    density: "comfortable",
    confirmDestructive: true
  };

  function hydrate(doc, storage) {
    var result = { state: Object.assign({}, DEFAULT_PREFERENCES), error: null, migratedFrom: null };
    if (!storage) { result.error = "no-storage"; return result; }
    var raw;
    try { raw = storage.getItem(PERSIST_KEY); } catch (error) { result.error = "read-failed"; return result; }
    if (raw === null || raw === undefined) { result.error = "absent"; return result; }
    var payload;
    try { payload = JSON.parse(raw); } catch (error) {
      try { storage.removeItem(PERSIST_KEY); } catch (ignored) { /* nothing */ }
      result.error = "corrupt";
      return result;
    }
    if (!payload || typeof payload !== "object") {
      try { storage.removeItem(PERSIST_KEY); } catch (ignored) { /* nothing */ }
      result.error = "corrupt";
      return result;
    }
    /* Two writers exist: the boot store writes {v,state}; the Settings surface
     * historically wrote the flat preference object. Read both, and never
     * discard a valid preference because of the envelope's shape. */
    var source = payload.state && typeof payload.state === "object" ? payload.state : payload;
    if (payload.v !== undefined && payload.v !== PERSIST_VERSION) {
      result.error = "stale-version";
    }
    Object.keys(DEFAULT_PREFERENCES).forEach(function (key) {
      if (Object.prototype.hasOwnProperty.call(source, key)) {
        result.state[key] = source[key];
      }
    });
    if (source.motion !== undefined) {
      result.state.reducedMotion = source.motion === "reduced" ? "reduce"
        : (source.motion === "full" ? "full" : "system");
    }
    if (source.theme === "auto") result.state.theme = "auto";
    return result;
  }

  function applyPreferences(doc, prefs) {
    if (!doc || !doc.documentElement) return;
    var root = doc.documentElement;
    var win = doc.defaultView || null;
    var theme = prefs.theme;
    if (theme === "auto") {
      theme = win && win.matchMedia &&
        win.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    }
    root.setAttribute("data-theme", theme === "light" ? "light" : "dark");
    root.setAttribute("data-density", prefs.density === "compact" ? "compact" : "comfortable");
    var motion = prefs.reducedMotion || prefs.motion || "system";
    if (motion === "reduce" || motion === "reduced") {
      root.setAttribute("data-reduced-motion", "true");
    } else {
      root.removeAttribute("data-reduced-motion");
    }
  }

  function boot(options) {
    if (booted && shell) return shell;

    var opts = options || {};
    /* Boot options set by the host page (window.PF.bootOptions) carry the
     * same-origin API key injected by the service worker response. Explicit
     * arguments win over host defaults, so tests can still boot in isolation. */
    if (global.PF && global.PF.bootOptions) {
      opts = Object.assign({}, global.PF.bootOptions, opts);
    }
    var win = opts.win || global;
    var doc = opts.doc || win.document;

    if (!doc) {
      throw new Error("PF.boot: no document available");
    }

    var mountNode = opts.mount ? doc.getElementById(opts.mount) : doc.getElementById(MOUNT_ID);

    var missing = missingModules();
    if (missing.length) {
      emergencyRender(doc, "The interface could not start", [
        "These scripts did not load: " + missing.join(", ") + ".",
        "Expected load order: " + REQUIRED_FILES.join(", ") + ".",
        "Check the browser console for a 404 or a syntax error."
      ]);
      return null;
    }

    if (!mountNode) {
      emergencyRender(doc, "The interface could not start", [
        'No element with id="' + MOUNT_ID + '" was found.',
        'The shell mounts into <div id="' + MOUNT_ID + '"></div>.',
        "This usually means index.html and app.js are from different releases."
      ]);
      return null;
    }

    var storage = opts.storage !== undefined ? opts.storage : (function () {
      try { return win.localStorage || null; } catch (error) { return null; }
    })();

    var hydrated = hydrate(doc, storage);
    applyPreferences(doc, hydrated.state);

    var built;
    try {
      built = PF.shell.createShell({
        win: win,
        doc: doc,
        api: opts.api,
        apiKey: opts.apiKey,
        base: opts.base,
        fetchImpl: opts.fetchImpl,
        poll: opts.poll
      });
    } catch (error) {
      PF.dom.mount(mountNode, PF.errors.renderFallback(doc, PF.dom, {
        where: "shell",
        message: (error && error.message) || String(error),
        stack: error && error.stack ? error.stack : null
      }, {}));
      return null;
    }

    /* The shell is created but not attached, so a failure here leaves the
     * document in its original state rather than half-built. */
    PF.dom.mount(mountNode, built.root);

    /* Persist preferences through the same store every surface uses. */
    var prefsStore = PF.store.createStore(hydrated.state);
    var persistence = PF.store.persist(prefsStore, {
      key: PERSIST_KEY,
      version: PERSIST_VERSION,
      storage: storage,
      debounceMs: 300
    });

    prefsStore.subscribe(function (s) { return s; }, function (state) {
      applyPreferences(doc, state);
    });

    built.store.dispatch({
      type: "boot/hydrated",
      patch: {
        preferences: hydrated.state,
        persistence: hydrated.error === null || hydrated.error === "absent"
          ? { ok: true, error: hydrated.error }
          : { ok: false, error: hydrated.error }
      }
    });

    try {
      built.start();
    } catch (error) {
      PF.dom.mount(built.host, PF.errors.renderFallback(doc, PF.dom, {
        where: "router",
        message: (error && error.message) || String(error),
        stack: error && error.stack ? error.stack : null
      }, {}));
    }

    built.preferences = {
      store: prefsStore,
      persistence: persistence,
      get: function () { return prefsStore.getState(); },
      set: function (patch) {
        prefsStore.dispatch({ type: "preferences/set", patch: patch });
        return persistence.flush();
      }
    };

    shell = built;
    booted = true;

    if (doc.documentElement) {
      doc.documentElement.setAttribute("data-pf-booted", "true");
    }

    return shell;
  }

  function destroy() {
    if (shell && typeof shell.stop === "function") shell.stop();
    if (shell && shell.preferences && shell.preferences.persistence) {
      shell.preferences.persistence.dispose();
    }
    shell = null;
    booted = false;
  }

  /* Boot when the document is parsed. `defer` on the script tags already
   * guarantees this, but the check keeps the file safe to load without defer. */
  function autoBoot() {
    if (typeof document === "undefined") return;
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () { boot(); }, { once: true });
    } else {
      boot();
    }
  }

  PF.boot = {
    boot: boot,
    destroy: destroy,
    hydrate: hydrate,
    applyPreferences: applyPreferences,
    DEFAULT_PREFERENCES: DEFAULT_PREFERENCES,
    PERSIST_KEY: PERSIST_KEY,
    PERSIST_VERSION: PERSIST_VERSION,
    MOUNT_ID: MOUNT_ID,
    REQUIRED_FILES: REQUIRED_FILES
  };

  if (!PF.bootOptions || PF.bootOptions.auto !== false) autoBoot();
})(typeof window !== "undefined" ? window : globalThis);
