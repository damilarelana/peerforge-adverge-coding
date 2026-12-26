#!/usr/bin/env node
/* PeerForge Adverge — Part 341 §341.17 CHK-631..CHK-650 and Part 347 §347.12.1
 * CHK-661..CHK-680 runtime contract test.
 *
 * Loads the shell's pure modules into a sandbox and asserts the behaviour the
 * specification promises: the registry shape, the whole route table, store
 * notification semantics, persistence failure modes, and hash-router dedupe.
 *
 * These modules are written to be DOM-free at load time precisely so that this
 * test is real rather than a `grep`. The DOM-dependent modules are checked
 * separately by scripts/verify_ui_contract.py (parse + forbidden-pattern +
 * required-id checks); that split is stated in the spec so nobody mistakes one
 * for the other.
 *
 *   node scripts/ui_contract_test.mjs            human-readable
 *   node scripts/ui_contract_test.mjs --json     machine-readable
 *
 * Exit 0 only when every assertion passes.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..");
const SHELL = join(ROOT, "gui", "frontend", "shell");
const JSON_OUT = process.argv.includes("--json");

const results = [];
function check(name, fn) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (error) {
    results.push({ name, ok: false, error: error && error.message ? error.message : String(error) });
  }
}
function eq(actual, expected, what) {
  const a = JSON.stringify(actual);
  const b = JSON.stringify(expected);
  if (a !== b) throw new Error(`${what}: expected ${b}, got ${a}`);
}
function ok(value, what) {
  if (!value) throw new Error(what);
}

/* ---- sandbox ----------------------------------------------------------- */
function makeSandbox() {
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    setTimeout,
    clearTimeout,
    Date,
    JSON,
    Object,
    Array,
    String,
    Number,
    RegExp,
    Math,
    encodeURIComponent,
    decodeURIComponent
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  const ctx = vm.createContext(sandbox);
  for (const file of ["pf-dom.js", "pf-store.js", "pf-registry.js", "pf-router.js", "pf-statusbar.js"]) {
    vm.runInContext(readFileSync(join(SHELL, file), "utf8"), ctx, { filename: file });
  }
  return sandbox;
}

const W = makeSandbox();
const PF = W.PF;

/* ---- status bar: the agent-pool cell (Part 348 §348.11.1) -------------- */
check("status bar exposes one agents cell with stale and warn rules", () => {
  const now = 1000000;
  let v = PF.statusbar.derive({ agents: { present: 3, configured: 4, worst: "quarantined", at: now - 1000 } }, now);
  eq(v.agents, "agents 3/4 · quarantined", "fresh pool text");
  eq(v.agentsWarn, true, "short pool warns");
  v = PF.statusbar.derive({ agents: { present: 4, configured: 4, at: now - 1000 } }, now);
  eq(v.agents, "agents 4/4", "full pool text");
  eq(v.agentsWarn, false, "full pool does not warn");
  v = PF.statusbar.derive({ agents: { present: 3, configured: 4, at: now - 20000 } }, now);
  eq(v.agents, "agents — (stale)", "stale pool renders the dash");
  eq(v.agentsTitle, "Not measured", "stale pool names the reason");
  v = PF.statusbar.derive({}, now);
  eq(v.agents, "agents —", "absent pool is unknown, not zero");
  eq(v.agentsWarn, false, "absent pool never warns");
});

/* ---- mode registry: the AC selector, each with a hint (Part 394) -----
 * The seven historical AC modes plus the opt-in AMS phased mode (PART 488). */
check("registry carries the canonical AC modes, each with a hint", () => {
  const modes = PF.registry.MODES;
  eq(modes.length, 9, "nine AC modes");
  const ids = modes.map((m) => m.id);
  eq(ids.join(","), "swarm_solo,swarm_relay,swarm_sequential,swarm_convergence,swarm_sidekick,swarm_verifier,swarm_reviewer,swarm_phased,swarm_tasktree", "canonical order and ids");
  for (const m of modes) {
    ok(typeof m.note === "string" && m.note.trim().length > 0, "hint present for " + m.id);
    ok(m.note.length <= 80, "hint within 80 chars for " + m.id);
  }
  ok(!ids.includes("endurance_ac"), "endurance_ac is not a mode");
  ok(!ids.includes("counterexample_ac"), "counterexample_ac is a phase runner, not a mode");
});

/* ---- registry ---------------------------------------------------------- */
check("registry validates with zero problems", () => {
  eq(PF.registry.validateRegistry(), [], "validateRegistry()");
});

check("registry exposes exactly the eight surfaces in register order", () => {
  eq(PF.registry.SURFACES.map((s) => s.id),
    ["overview", "work", "sources", "review", "runs", "quality", "cost", "settings"], "surface ids");
  eq(PF.registry.SURFACES.map((s) => s.order), [1, 2, 3, 4, 5, 6, 7, 8], "surface order");
});

check("the sources surface is surface 3 and owns three sub-views", () => {
  const surface = PF.registry.getSurface("sources");
  eq(surface.subs, ["library", "add", "patterns"], "sources subs");
  eq(surface.defaultSub, "library", "sources default sub");
  eq(surface.invariant, "INV-5040", "sources invariant");
});

check("no sub-view list contains a status predicate", () => {
  const predicates = ["active", "failed", "archive", "trend", "diff", "overlays"];
  for (const surface of PF.registry.SURFACES) {
    for (const sub of surface.subs) {
      ok(predicates.indexOf(sub) < 0,
        `${surface.id}/${sub} is a filter or detail pane, not a sub-view`);
    }
  }
});

check("no surface exposes more than seven sub-views, modes excepted", () => {
  for (const surface of PF.registry.SURFACES) {
    if (surface.id === "work") continue;
    ok(surface.subs.length <= 7, `${surface.id} exposes ${surface.subs.length} sub-views`);
  }
});

check("settings exposes advanced as its own sub-view", () => {
  ok(PF.registry.getSurface("settings").subs.indexOf("advanced") >= 0,
    "settings must own advanced configuration (INV-5044)");
});

check("help topics cover the reference surface and hints", () => {
  const ids = PF.registry.HELP_TOPICS.map((topic) => topic.id);
  ok(ids.indexOf("sources") >= 0, "a references help topic is required");
  ok(ids.indexOf("hints") >= 0, "a hints help topic is required");
  for (const topic of PF.registry.HELP_TOPICS) {
    ok(typeof topic.ref === "string" && /PART \d/.test(topic.ref),
      `help topic ${topic.id} must cite a Part`);
  }
});

check("registry exposes exactly the AC selector", () => {
  eq(PF.registry.MODE_IDS,
    ["swarm_solo", "swarm_relay", "swarm_sequential", "swarm_convergence", "swarm_sidekick",
      "swarm_verifier", "swarm_reviewer", "swarm_phased", "swarm_tasktree"], "mode ids");
});

check("capabilities are separate from the AC modes", () => {
  eq(PF.registry.CAPABILITY_IDS,
    ["swarm_batch", "swarm_rsi", "swarm_system"], "capability ids");
  for (const id of PF.registry.CAPABILITY_IDS) {
    ok(!PF.registry.isMode(id), id + " must not be an AC mode");
    ok(PF.registry.isCapability(id), id + " must be a capability");
    ok(PF.registry.modeRoute(id) === id, id + " keeps its route");
  }
  ok(PF.registry.isCapability("batch"), "the bare spelling resolves to a capability");
});

check("registry rejects endurance_ac and counterexample_ac as modes", () => {
  ok(!PF.registry.isMode("endurance_ac"), "endurance_ac must not be a mode");
  ok(!PF.registry.isMode("counterexample_ac"), "counterexample_ac is a phase runner");
});

check("work surface subs are exactly the AC selector", () => {
  const work = PF.registry.getSurface("work");
  eq(work.subs.slice().sort(), PF.registry.MODE_IDS.slice().sort(), "work subs");
  eq(work.defaultSub, "swarm_convergence", "work default sub");
});

/* ---- router: accepted routes ------------------------------------------ */
const accepted = [
  ["", "overview", "home", "normalized", "empty-hash"],
  ["#", "overview", "home", "normalized", "empty-hash"],
  ["#/", "overview", "home", "normalized", "empty-hash"],
  ["#/overview", "overview", "home", "normalized", "default-sub"],
  ["#/overview/home", "overview", "home", "ok", null],
  ["#/overview/activity", "overview", "activity", "ok", null],
  ["#/work", "work", "swarm_convergence", "normalized", "default-sub"],
  ["#/work/swarm_convergence", "work", "swarm_convergence", "ok", null],
  ["#/work/swarm_solo", "work", "swarm_solo", "ok", null],
  ["#/work/swarm_rsi?run=abc123", "work", "swarm_rsi", "ok", null],
  ["#/work/main_sidekick_ac", "work", "swarm_sidekick", "normalized", "legacy-mode"],
  ["#/work/full_ac", "work", "swarm_convergence", "normalized", "legacy-mode"],
  ["#/work/llm_verifier", "work", "swarm_verifier", "normalized", "legacy-mode"],
  ["#/SETTINGS/APPEARANCE", "settings", "appearance", "ok", null],
  ["#/settings/appearance/", "settings", "appearance", "ok", null],
  ["#//runs//all", "runs", "all", "ok", null],
  ["#/runs", "runs", "all", "normalized", "default-sub"],
  ["#/quality/checks?filter=fail&sort=name", "quality", "checks", "ok", null],
  ["#/review/queue?tab=diff&item=r1", "review", "queue", "ok", null],
  ["#/runs/all?tab=x&evil=1", "runs", "all", "normalized", "query-dropped"],
  ["#/work/swarm_convergence?mode=swarm_relay", "work", "swarm_convergence", "normalized", "query-dropped"],
  ["#/sources", "sources", "library", "normalized", "default-sub"],
  ["#/sources/add", "sources", "add", "ok", null],
  ["#/sources/patterns?q=hardware", "sources", "patterns", "ok", null],
  ["#/runs/failed", "runs", "all", "normalized", "unknown-sub"],
  ["#/settings/advanced", "settings", "advanced", "ok", null],
  ["#/settings/agents?mode=swarm_tasktree", "settings", "agents", "ok", null]
];

for (const [hash, surface, sub, status, reason] of accepted) {
  check(`route ${JSON.stringify(hash)} -> ${surface}/${sub}`, () => {
    const route = PF.router.resolve(hash);
    eq(route.surface, surface, "surface");
    eq(route.sub, sub, "sub");
    eq(route.status, status, "status");
    if (reason !== null) eq(route.reason, reason, "reason");
    ok(route.canonical === "#/" + surface + "/" + sub ||
       route.canonical.startsWith("#/" + surface + "/" + sub + "?"),
      `canonical ${route.canonical} must address ${surface}/${sub}`);
  });
}

check("unknown mode is an explicit not-found, never a silent default", () => {
  const route = PF.router.resolve("#/work/endurance_ac");
  eq(route.surface, "not-found", "surface");
  eq(route.status, "not-found", "status");
  eq(route.reason, "unknown-mode", "reason");
  const bogus = PF.router.resolve("#/work/bogus");
  eq(bogus.status, "not-found", "bogus status");
  eq(bogus.canonical, "#/work/bogus", "the requested URL is preserved");
});

check("mode query parameter is dropped: mode lives in the path", () => {
  const route = PF.router.resolve("#/work/swarm_rsi?mode=swarm_batch");
  eq(route.dropped, ["mode"], "dropped");
  eq(route.mode, "swarm_rsi", "mode");
});

check("the settings Agents editor keeps ?mode= for its deep link", () => {
  const route = PF.router.resolve("#/settings/agents?mode=swarm_tasktree");
  eq(route.surface, "settings", "surface");
  eq(route.sub, "agents", "sub");
  eq(route.query.mode, "swarm_tasktree", "query mode");
  eq(route.canonical, "#/settings/agents?mode=swarm_tasktree", "canonical");
});

/* ---- router: rejected routes ------------------------------------------ */
const rejected = [
  ["#/nope", "unknown-surface"],
  ["#/overview/bogus", "unknown-sub"],
  ["#/overview/home/extra", "too-deep"],
  ["#/overview/..%2Fetc", "traversal"],
  ["#/overview/%E0%A4%A", "bad-encoding"],
  ["overview", "missing-root"],
  ["#/" + "a".repeat(600), "too-long"]
];

for (const [hash, reason] of rejected) {
  check(`reject ${JSON.stringify(hash.slice(0, 40))} -> ${reason}`, () => {
    const route = PF.router.resolve(hash);
    if (reason === "unknown-sub") {
      eq(route.status, "normalized", "status");
      eq(route.sub, "home", "sub");
    } else {
      eq(route.surface, "not-found", "surface");
      eq(route.status, "not-found", "status");
    }
    eq(route.reason, reason, "reason");
  });
}

check("404 preserves the requested URL instead of rewriting it", () => {
  const route = PF.router.resolve("#/nope");
  eq(route.canonical, "#/nope", "canonical");
  eq(route.requested, "#/nope", "requested");
});

check("query values with markup are dropped, not escaped into the DOM", () => {
  const route = PF.router.resolve("#/runs/all?q=%3Cscript%3E");
  ok(route.query.q === undefined, "q must be dropped");
  eq(route.status, "normalized", "status");
});

/* ---- store ------------------------------------------------------------ */
check("dispatch advances seq monotonically and merges patches", () => {
  const store = PF.store.createStore({ a: 1 });
  store.dispatch({ type: "a/inc", patch: { a: 2 } });
  store.dispatch({ type: "b/set", patch: { b: 3 } });
  const state = store.getState();
  eq(state.a, 2, "a");
  eq(state.b, 3, "b");
  eq(state.seq, 2, "seq");
});

check("dispatch rejects an action without a type", () => {
  const store = PF.store.createStore({});
  let threw = false;
  try { store.dispatch({ patch: { a: 1 } }); } catch (error) { threw = true; }
  ok(threw, "dispatch must throw on a missing type");
});

check("selector subscriptions do not fire on unrelated keys", () => {
  const store = PF.store.createStore({ mode: "swarm_convergence", tokens: 0 });
  const seen = [];
  store.subscribe((s) => s.mode, (mode) => seen.push(mode));
  store.dispatch({ type: "tokens", patch: { tokens: 10 } });
  store.dispatch({ type: "mode", patch: { mode: "swarm_rsi" } });
  store.dispatch({ type: "mode", patch: { mode: "swarm_rsi" } });
  eq(seen, ["swarm_rsi"], "mode changes observed");
});

check("unsubscribe stops delivery", () => {
  const store = PF.store.createStore({ n: 0 });
  let count = 0;
  const off = store.subscribe((s) => s.n, () => { count += 1; });
  store.dispatch({ type: "n", patch: { n: 1 } });
  off();
  store.dispatch({ type: "n", patch: { n: 2 } });
  eq(count, 1, "deliveries");
  eq(store.subscribers(), 0, "subscribers");
});

check("action log is bounded", () => {
  const store = PF.store.createStore({}, { logLimit: 5 });
  for (let i = 0; i < 20; i += 1) store.dispatch({ type: "tick", patch: { i } });
  eq(store.log().length, 5, "log length");
  eq(store.log()[4].seq, 20, "newest entry");
});

/* ---- persistence ------------------------------------------------------ */
function fakeStorage(initial) {
  const map = new Map(Object.entries(initial || {}));
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => { map.set(k, String(v)); },
    removeItem: (k) => { map.delete(k); },
    dump: () => Object.fromEntries(map)
  };
}

check("persistence round-trips a picked slice", () => {
  const store = PF.store.createStore({ keep: 1, drop: 2 });
  const storage = fakeStorage();
  const p = PF.store.persist(store, {
    key: "pf", version: 3, storage, schedule: () => 0, cancel: () => {},
    pick: (s) => ({ keep: s.keep })
  });
  store.dispatch({ type: "keep", patch: { keep: 7 } });
  eq(p.save(), { ok: true, error: null }, "save");
  const loaded = p.load();
  eq(loaded.ok, true, "load ok");
  eq(loaded.state, { keep: 7 }, "loaded state");
  eq(loaded.migratedFrom, null, "no migration");
});

check("corrupt payload is removed and reported, never silently used", () => {
  const storage = fakeStorage({ pf: "{not json" });
  const store = PF.store.createStore({});
  const p = PF.store.persist(store, { key: "pf", version: 1, storage, schedule: () => 0, cancel: () => {} });
  eq(p.load(), { ok: false, error: "corrupt" }, "load");
  ok(storage.getItem("pf") === null, "corrupt key must be removed");
});

check("schema drift without a migration is refused", () => {
  const storage = fakeStorage({ pf: JSON.stringify({ v: 1, state: { a: 1 } }) });
  const store = PF.store.createStore({});
  const p = PF.store.persist(store, { key: "pf", version: 2, storage, schedule: () => 0, cancel: () => {} });
  eq(p.load(), { ok: false, error: "stale-version" }, "load");
});

check("schema drift with a migration is applied", () => {
  const storage = fakeStorage({ pf: JSON.stringify({ v: 1, state: { theme: "dark" } }) });
  const store = PF.store.createStore({});
  const p = PF.store.persist(store, {
    key: "pf", version: 2, storage, schedule: () => 0, cancel: () => {},
    migrate: (state, from, to) => ({ theme: state.theme, migrated: `${from}->${to}` })
  });
  const loaded = p.load();
  eq(loaded.ok, true, "load ok");
  eq(loaded.state, { theme: "dark", migrated: "1->2" }, "migrated state");
});

check("quota exhaustion is reported as a distinct failure", () => {
  const storage = {
    getItem: () => null,
    removeItem: () => {},
    setItem: () => { const e = new Error("full"); e.name = "QuotaExceededError"; throw e; }
  };
  const store = PF.store.createStore({ a: 1 });
  const p = PF.store.persist(store, { key: "pf", version: 1, storage, schedule: () => 0, cancel: () => {} });
  eq(p.save(), { ok: false, error: "quota" }, "save");
});

check("persistence writes are debounced, and flush forces a write", () => {
  const store = PF.store.createStore({ n: 0 });
  const storage = fakeStorage();
  const queued = [];
  const p = PF.store.persist(store, {
    key: "pf", version: 1, storage,
    schedule: (fn) => { queued.push(fn); return queued.length; },
    cancel: () => {}
  });
  store.dispatch({ type: "n", patch: { n: 1 } });
  store.dispatch({ type: "n", patch: { n: 2 } });
  eq(queued.length, 2, "two scheduled writes");
  eq(storage.getItem("pf"), null, "nothing written yet");
  p.flush();
  ok(storage.getItem("pf") !== null, "flush must write");
});

/* ---- hash router ------------------------------------------------------ */
function fakeWindow(hash) {
  const listeners = {};
  const replaced = [];
  return {
    location: { hash },
    history: { replaceState: (_s, _t, url) => { replaced.push(url); } },
    addEventListener: (type, fn) => { (listeners[type] || (listeners[type] = [])).push(fn); },
    removeEventListener: (type, fn) => {
      listeners[type] = (listeners[type] || []).filter((f) => f !== fn);
    },
    fire: (type) => (listeners[type] || []).forEach((fn) => fn()),
    replaced,
    listenerCount: (type) => (listeners[type] || []).length
  };
}

check("router boot canonicalises an empty hash with replaceState", () => {
  const win = fakeWindow("");
  const seen = [];
  const router = PF.router.createHashRouter({ win, onRoute: (r) => seen.push(r.canonical) });
  router.start();
  eq(seen, ["#/overview/home"], "routes");
  eq(win.replaced, ["#/overview/home"], "replaceState calls");
  router.stop();
});

check("router does not re-emit an identical canonical route", () => {
  const win = fakeWindow("#/runs/all");
  let count = 0;
  const router = PF.router.createHashRouter({ win, onRoute: () => { count += 1; } });
  router.start();
  router.handle();
  router.handle();
  eq(count, 1, "emissions");
  win.location.hash = "#/runs/all/";
  win.fire("hashchange");
  eq(count, 1, "emissions after equivalent hash");
  win.location.hash = "#/runs/graph";
  win.fire("hashchange");
  eq(count, 2, "emissions after real change");
  router.stop();
  eq(win.listenerCount("hashchange"), 0, "listener removed");
});

check("start is idempotent and stop then start rebinds once", () => {
  const win = fakeWindow("#/cost/today");
  const router = PF.router.createHashRouter({ win, onRoute: () => {} });
  router.start();
  router.start();
  eq(win.listenerCount("hashchange"), 1, "listeners after double start");
  router.stop();
  router.start();
  eq(win.listenerCount("hashchange"), 1, "listeners after rebind");
  router.stop();
});

/* ---- Part 351 §351.2 — the run cell (INV-5193) ------------------------ */
check("status bar: mode cell becomes the run cell while a run is active", () => {
  const now = 5_000_000;
  const idle = PF.statusbar.derive({ mode: "swarm_convergence", surface: "overview", sub: "home" }, now);
  eq(idle.runActive, false, "idle has no run");
  eq(idle.modeText, "mode · swarm_convergence", "idle text");
  eq(idle.modeHref, "#/work/swarm_convergence", "idle href");

  const run = PF.statusbar.derive({
    mode: "swarm_convergence",
    run: { id: "t-8f31", mode: "swarm_convergence", started_at: now / 1000 - 192, at: now - 1000 }
  }, now);
  eq(run.runActive, true, "active run detected");
  eq(run.runText, "run · t-8f31 · swarm_convergence · 03:12", "run text carries id, mode and elapsed");
  eq(run.runHref, "#/work/swarm_convergence?run=t-8f31", "run link targets the run");
  eq(run.hrefs.run, run.runHref, "hrefs map exposes the run link");
});

check("status bar: a stale run renders the dash, never the last clock", () => {
  const now = 5_000_000;
  const stale = PF.statusbar.derive({
    run: { id: "t-1", mode: "swarm_convergence", started_at: now / 1000 - 60, at: now - 20_000 }
  }, now);
  eq(stale.runText, "run — (stale)", "stale run text");
  eq(stale.runTitle, "Not measured", "stale run names the reason");
});

check("status bar: elapsed formatting crosses minute and hour", () => {
  eq(PF.statusbar.elapsedText(0), "00:00", "zero");
  eq(PF.statusbar.elapsedText(65), "01:05", "minute");
  eq(PF.statusbar.elapsedText(3661), "1:01:01", "hour");
  eq(PF.statusbar.elapsedText(-5), "00:00", "never negative");
});

/* ---- Part 349 §349.5.5 — the providers chip (INV-5185) ---------------- */
check("status bar: providers chip is conditional, never a permanent warning", () => {
  const now = 1_000_000;
  let v = PF.statusbar.derive({}, now);
  eq(v.providersShow, false, "absent providers do not warn");
  v = PF.statusbar.derive({ providers: { ready: 10, total: 10, at: now } }, now);
  eq(v.providersShow, false, "a fully routed pool hides the chip");
  v = PF.statusbar.derive({ providers: { ready: 8, total: 10, at: now } }, now);
  eq(v.providersShow, true, "a missing route shows the chip");
  eq(v.providers, "providers 8/10", "the chip names the count");
});

/* ---- Part 351 §351.2 rule 7 — states are not destinations ------------- */
check("status bar: only destination cells are links", () => {
  const v = PF.statusbar.derive({ surface: "sources", sub: "add", mode: "swarm_solo" }, 1);
  eq(Object.keys(v.hrefs).sort(), ["agents", "mode", "providers", "queue", "route", "run", "spend"], "destination set");
  ok(!("persistence" in v.hrefs) && !("connection" in v.hrefs), "states are not destinations");
  eq(v.hrefs.route, "#/sources/add", "route points at the current location");
  eq(v.hrefs.queue, "#/runs/all?filter=active", "queue points at the active run list");
  eq(v.hrefs.spend, "#/cost/today", "spend points at cost today");
  eq(v.hrefs.providers, "#/settings/providers?tab=checks", "providers points at preflight");
});

/* ---- report ----------------------------------------------------------- */
const failed = results.filter((r) => !r.ok);
if (JSON_OUT) {
  console.log(JSON.stringify({ ok: failed.length === 0, passed: results.length - failed.length, failed }, null, 2));
} else {
  for (const failure of failed) console.error(`FAIL ${failure.name}\n     ${failure.error}`);
  console.log(`${results.length - failed.length}/${results.length} UI contract assertions passed`);
}
process.exit(failed.length === 0 ? 0 : 1);
