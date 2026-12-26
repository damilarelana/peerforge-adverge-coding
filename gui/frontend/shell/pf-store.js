/* PeerForge Adverge — Part 341 §341.17.2 — single-store state container.
 *
 * One store per document. Surfaces read from it and dispatch patches; they
 * never read each other's DOM (§341.4.1 single-writer rule). Subscription is
 * selector-based so a statusbar tick does not re-render a 5,000-row table.
 *
 * No DOM access at load time: this module is unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  function shallowEqual(a, b) {
    if (a === b) return true;
    if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
    var ka = Object.keys(a), kb = Object.keys(b);
    if (ka.length !== kb.length) return false;
    for (var i = 0; i < ka.length; i += 1) {
      if (ka[i] !== kb[i]) return false;
      if (a[ka[i]] !== b[kb[i]]) return false;
    }
    return true;
  }

  /* createStore(initial, {logLimit}) -> {getState, dispatch, subscribe, actions, seq}
   *
   * dispatch(action):
   *   action.type     required, non-empty string (rejected otherwise: a silent
   *                   no-op dispatch is how state drift hides)
   *   action.patch    optional shallow merge into the next state
   *   action.replace  optional full replacement (used by restore/hydrate only)
   * Every dispatch bumps `seq` monotonically; consumers use seq for stale-read
   * rejection (§341.6.4) rather than timestamps, which are not monotonic across
   * clock changes.
   */
  function createStore(initial, options) {
    var opts = options || {};
    var logLimit = typeof opts.logLimit === "number" ? opts.logLimit : 200;
    var state = initial || {};
    var seq = 0;
    var subs = [];
    var log = [];

    function getState() { return state; }

    function dispatch(action) {
      if (!action || typeof action.type !== "string" || !action.type) {
        throw new TypeError("PF.store.dispatch: action.type must be a non-empty string");
      }
      var next;
      if (action.replace) {
        if (typeof action.replace !== "object" || action.replace === null) {
          throw new TypeError("PF.store.dispatch: replace must be an object");
        }
        next = action.replace;
      } else {
        next = Object.assign({}, state, action.patch || {});
      }
      seq += 1;
      next.seq = seq;
      state = next;
      log.push({ seq: seq, type: action.type, at: action.at || null });
      if (log.length > logLimit) log.splice(0, log.length - logLimit);
      notify();
      return state;
    }

    function notify() {
      var snapshot = subs.slice();
      for (var i = 0; i < snapshot.length; i += 1) {
        var sub = snapshot[i];
        if (!sub.active) continue;
        var value;
        try {
          value = sub.selector(state);
        } catch (error) {
          if (global.console && global.console.error) {
            global.console.error("PF.store: selector threw for subscription " + sub.id, error);
          }
          continue;
        }
        /* `first` is deliberately NOT part of this condition. A subscription
         * that has never fired has last === undefined, so the first dispatch
         * that changes the selected slice still fires; a dispatch that leaves
         * the slice alone does not. Emitting the initial value on the first
         * unrelated dispatch is how a statusbar tick repaints a table. */
        if (!sub.equals(value, sub.last)) {
          sub.last = value;
          sub.handler(value, state);
        }
      }
    }

    function subscribe(selector, handler, options) {
      var sel = typeof selector === "function" ? selector : function (s) { return s; };
      var fn = typeof selector === "function" ? handler : selector;
      if (typeof fn !== "function") {
        throw new TypeError("PF.store.subscribe: handler must be a function");
      }
      /* Seed `last` from the current state. Without this, the first dispatch of
       * any action compares against `undefined` and every subscription fires
       * once with a value that did not change — the classic "statusbar tick
       * repaints the table" bug. `immediate` opts in to the initial call
       * explicitly instead of getting it by accident. */
      var initial = sel(state);
      var sub = {
        id: subs.length + 1,
        selector: sel,
        handler: fn,
        equals: (options && options.equals) || shallowEqual,
        last: initial,
        active: true
      };
      subs.push(sub);
      if (options && options.immediate) fn(initial, state);
      return function unsubscribe() {
        sub.active = false;
        var at = subs.indexOf(sub);
        if (at >= 0) subs.splice(at, 1);
      };
    }

    return {
      getState: getState,
      dispatch: dispatch,
      subscribe: subscribe,
      log: function () { return log.slice(); },
      subscribers: function () { return subs.length; }
    };
  }

  /* persist(store, {key, version, storage, pick, debounceMs, schedule, migrate})
   *
   * Returns {load, save, flush, dispose}. Persistence never throws: a full or
   * corrupt store degrades to "settings do not survive reload" and reports the
   * reason so the statusbar can say so out loud instead of pretending.
   */
  function persist(store, options) {
    var opts = options || {};
    if (!opts.key) throw new TypeError("PF.store.persist: key is required");
    var version = opts.version || 1;
    var key = opts.key;
    var storage = opts.storage || global.localStorage;
    var pick = opts.pick || function (s) { return s; };
    var debounceMs = opts.debounceMs === undefined ? 250 : opts.debounceMs;
    var schedule = opts.schedule || function (fn, ms) { return global.setTimeout(fn, ms); };
    var cancel = opts.cancel || function (id) { global.clearTimeout(id); };
    var timer = null;
    var lastResult = { ok: true, error: null };

    function save() {
      if (!storage) { lastResult = { ok: false, error: "no-storage" }; return lastResult; }
      try {
        var payload = { v: version, at: opts.now ? opts.now() : null, state: pick(store.getState()) };
        storage.setItem(key, JSON.stringify(payload));
        lastResult = { ok: true, error: null };
      } catch (error) {
        var name = (error && (error.name || error.code)) || "Error";
        var quota = /quota|122/i.test(String(name));
        lastResult = { ok: false, error: quota ? "quota" : "write-failed" };
      }
      return lastResult;
    }

    function load() {
      if (!storage) return { ok: false, error: "no-storage" };
      var raw;
      try { raw = storage.getItem(key); } catch (error) { return { ok: false, error: "read-failed" }; }
      if (raw === null || raw === undefined) return { ok: false, error: "absent" };
      var payload;
      try { payload = JSON.parse(raw); } catch (error) {
        try { storage.removeItem(key); } catch (ignored) { /* nothing to do */ }
        return { ok: false, error: "corrupt" };
      }
      if (!payload || typeof payload !== "object" || typeof payload.state !== "object") {
        try { storage.removeItem(key); } catch (ignored) { /* nothing to do */ }
        return { ok: false, error: "corrupt" };
      }
      if (payload.v !== version) {
        if (typeof opts.migrate !== "function") return { ok: false, error: "stale-version" };
        var migrated = opts.migrate(payload.state, payload.v, version);
        if (!migrated) return { ok: false, error: "migration-refused" };
        return { ok: true, state: migrated, migratedFrom: payload.v };
      }
      return { ok: true, state: payload.state, migratedFrom: null };
    }

    var unsubscribe = typeof store.subscribe === "function"
      ? store.subscribe(function (s) { return s; }, function () {
        if (timer !== null) cancel(timer);
        timer = schedule(function () { timer = null; save(); }, debounceMs);
      })
      : null;

    return {
      load: load,
      save: save,
      lastResult: function () { return lastResult; },
      flush: function () { if (timer !== null) { cancel(timer); timer = null; } return save(); },
      dispose: function () { if (timer !== null) { cancel(timer); timer = null; } if (unsubscribe) unsubscribe(); }
    };
  }

  PF.store = { createStore: createStore, persist: persist, shallowEqual: shallowEqual };
})(typeof window !== "undefined" ? window : globalThis);
