/* PeerForge Adverge — Part 341 §341.17.6 — error boundary.
 *
 * A surface that throws must not take the shell down with it. The rule from
 * §341.8.3 is: the failing region is replaced by an explicit, readable failure
 * card that names the surface, the error, and the recovery action — and the
 * rest of the application keeps working. A blank white page is the one
 * outcome that is forbidden, because it is indistinguishable from "the build
 * is broken" and hides the actual cause.
 *
 * This boundary does not swallow errors: every catch also records the failure
 * in the store and (when a reporter is configured) forwards it. "Fail open"
 * here means "degrade visibly", not "pretend it worked" (§341.22.4).
 *
 * No DOM access at load time: unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  var SEVERITY = { recoverable: "recoverable", fatal: "fatal" };
  var MAX_ERRORS = 50;

  function normalise(error, where) {
    var message;
    var stack = null;
    if (error && typeof error === "object") {
      message = error.message || String(error);
      stack = error.stack || null;
    } else {
      message = String(error);
    }
    return {
      where: where || "unknown",
      message: message.slice(0, 500),
      stack: stack ? String(stack).slice(0, 2000) : null,
      at: Date.now()
    };
  }

  /* createBoundary({store, report, onFatal})
   *
   * `run(where, fn, options)` executes fn and returns {ok, value, error}. It
   * never rethrows: callers get a value shaped result so a render loop cannot
   * be interrupted mid-way through building a subtree.
   */
  function createBoundary(options) {
    var opts = options || {};
    var store = opts.store || null;
    var report = typeof opts.report === "function" ? opts.report : null;
    var onFatal = typeof opts.onFatal === "function" ? opts.onFatal : null;
    var errors = [];

    function record(entry, severity) {
      entry.severity = severity;
      errors.push(entry);
      if (errors.length > MAX_ERRORS) errors.splice(0, errors.length - MAX_ERRORS);
      if (store && typeof store.dispatch === "function") {
        try {
          store.dispatch({
            type: "error/recorded",
            patch: { lastError: entry, errorCount: (store.getState().errorCount || 0) + 1 }
          });
        } catch (ignored) {
          /* Recording a failure must never itself throw. */
        }
      }
      if (report) {
        try { report(entry); } catch (ignored) { /* reporter is best-effort */ }
      }
      return entry;
    }

    function run(where, fn, runOptions) {
      var severity = (runOptions && runOptions.severity) || SEVERITY.recoverable;
      try {
        return { ok: true, value: fn(), error: null };
      } catch (error) {
        var entry = record(normalise(error, where), severity);
        if (severity === SEVERITY.fatal && onFatal) {
          try { onFatal(entry); } catch (ignored) { /* last resort */ }
        }
        return { ok: false, value: undefined, error: entry };
      }
    }

    /* Async variant with the same contract. Rejections become values.
     * A surface that awaits an API call and forgets .catch() is the most
     * common way to get an unhandled rejection in production. */
    function runAsync(where, fn, runOptions) {
      var severity = (runOptions && runOptions.severity) || SEVERITY.recoverable;
      var result;
      try {
        result = fn();
      } catch (error) {
        var entry = record(normalise(error, where), severity);
        return Promise.resolve({ ok: false, value: undefined, error: entry });
      }
      if (!result || typeof result.then !== "function") {
        return Promise.resolve({ ok: true, value: result, error: null });
      }
      return result.then(
        function (value) { return { ok: true, value: value, error: null }; },
        function (error) {
          var failed = record(normalise(error, where), severity);
          if (severity === SEVERITY.fatal && onFatal) {
            try { onFatal(failed); } catch (ignored) { /* last resort */ }
          }
          return { ok: false, value: undefined, error: failed };
        }
      );
    }

    return {
      run: run,
      runAsync: runAsync,
      errors: function () { return errors.slice(); },
      count: function () { return errors.length; },
      clear: function () { errors = []; },
      SEVERITY: SEVERITY
    };
  }

  /* renderFallback(doc, dom, error, actions) -> node
   *
   * The failure card. It states what broke, offers a retry and a way back to a
   * surface that is known to work, and exposes the detail behind a <details>
   * so the happy path stays calm. No stack trace is shown by default: it is
   * available but not shouted.
   */
  function renderFallback(doc, dom, error, actions) {
    var acts = actions || {};
    var card = dom.h(doc, "div", { cls: "pf-error", role: "alert", "data-testid": "error-boundary" });
    dom.append(card, [
      dom.h(doc, "h2", { cls: "pf-error__title", text: "This view could not be rendered" }),
      dom.h(doc, "p", {
        cls: "pf-error__where",
        text: "Surface: " + error.where
      }),
      dom.h(doc, "p", { cls: "pf-error__message", text: error.message }),
      dom.h(doc, "div", { cls: "pf-error__actions" }, [
        acts.onRetry
          ? dom.h(doc, "button", {
            type: "button",
            cls: "pf-btn pf-btn--primary",
            "data-testid": "error-retry",
            text: "Try again",
            "data-focus-key": "error-retry"
          })
          : null,
        acts.onHome
          ? dom.h(doc, "button", {
            type: "button",
            cls: "pf-btn",
            "data-testid": "error-home",
            text: "Back to Overview"
          })
          : null
      ]),
      dom.h(doc, "details", { cls: "pf-error__detail" }, [
        dom.h(doc, "summary", { text: "Technical detail" }),
        dom.h(doc, "pre", { cls: "pf-error__stack", text: error.stack || "(no stack captured)" })
      ])
    ]);
    if (acts.onRetry) {
      var retry = dom.qs(card, '[data-testid="error-retry"]');
      dom.on(retry, "click", acts.onRetry);
    }
    if (acts.onHome) {
      var home = dom.qs(card, '[data-testid="error-home"]');
      dom.on(home, "click", acts.onHome);
    }
    return card;
  }

  PF.errors = {
    createBoundary: createBoundary,
    renderFallback: renderFallback,
    normalise: normalise,
    SEVERITY: SEVERITY
  };
})(typeof window !== "undefined" ? window : globalThis);
