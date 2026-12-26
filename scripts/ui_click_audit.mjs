#!/usr/bin/env node
/* PeerForge Adverge — click audit across every surface and sub-view.
 *
 * Static checks prove a control exists; this proves it *does something*.
 * For each registered surface and sub it mounts the surface against a stub
 * API, enumerates every button and internal link, clicks each one, and
 * records whether the click produced an observable effect:
 *
 *   - an API request was issued, or
 *   - the hash route changed (ctx.navigate), or
 *   - the rendered text changed, or
 *   - an acknowledgement/status line appeared.
 *
 * A control that produces none of those is reported as DEAD. The audit also
 * fails on an internal link whose target surface/sub is not in the registry,
 * and prints every API path the UI actually requests so the Python side can
 * compare them against the backend route table.
 *
 *   node scripts/ui_click_audit.mjs [--json]
 */
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..");
const FRONT = join(ROOT, "gui", "frontend");

/* ------------------------------------------------------------------ DOM */
class TextNode {
  constructor(text) { this.nodeType = 3; this._text = String(text); this.parentNode = null; }
  get textContent() { return this._text; }
  set textContent(v) { this._text = String(v); }
}

class Element {
  constructor(tag, doc) {
    this.nodeType = 1;
    this.tagName = String(tag).toUpperCase();
    this.ownerDocument = doc;
    this.childNodes = [];
    this.attributes = Object.create(null);
    this.parentNode = null;
    this.className = "";
    this.hidden = false;
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.style = {};
  }
  get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; }
  get id() { return this.getAttribute("id") || ""; }
  get dataset() {
    const out = {};
    Object.keys(this.attributes).forEach((k) => {
      if (k.indexOf("data-") === 0) out[k.slice(5)] = this.attributes[k];
    });
    return out;
  }
  appendChild(child) {
    if (child.nodeType === 11) {
      while (child.firstChild) this.appendChild(child.firstChild);
      return child;
    }
    if (child.parentNode) child.parentNode.removeChild(child);
    child.parentNode = this;
    this.childNodes.push(child);
    return child;
  }
  removeChild(child) {
    const i = this.childNodes.indexOf(child);
    if (i >= 0) this.childNodes.splice(i, 1);
    child.parentNode = null;
    return child;
  }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  focus() {}
  blur() {}
  select() {}
  setAttribute(key, value) {
    this.attributes[String(key).toLowerCase()] = String(value);
    if (String(key).toLowerCase() === "class") this.className = String(value);
  }
  getAttribute(key) { return this.attributes[String(key).toLowerCase()] ?? null; }
  removeAttribute(key) { delete this.attributes[String(key).toLowerCase()]; }
  addEventListener(type, fn) {
    (this._listeners || (this._listeners = {}));
    (this._listeners[type] || (this._listeners[type] = [])).push(fn);
  }
  removeEventListener(type, fn) {
    const list = this._listeners && this._listeners[type];
    if (list) this._listeners[type] = list.filter((f) => f !== fn);
  }
  dispatch(type, event) {
    if (type === "click" && this.tagName === "A" && this.getAttribute("download") !== null) {
      if (this.ownerDocument) this.ownerDocument.downloads = (this.ownerDocument.downloads || 0) + 1;
    }
    const list = (this._listeners && this._listeners[type]) || [];
    list.forEach((fn) => fn(Object.assign({ type, target: this, preventDefault() {}, stopPropagation() {} }, event || {})));
  }
  matches(selector) {
    if (selector.charAt(0) === ".") return (this.className || "").split(/\s+/).includes(selector.slice(1));
    if (selector.charAt(0) === "#") return this.id === selector.slice(1);
    if (selector.charAt(0) === "[") {
      const m = /^\[([a-z0-9-]+)\]$/.exec(selector);
      return m ? this.getAttribute(m[1]) !== null : false;
    }
    return this.tagName === selector.toUpperCase();
  }
  querySelectorAll(selector) {
    const parts = selector.trim().split(/\s+/);
    let pool = [this];
    for (const part of parts) {
      const next = [];
      for (const node of pool) collect(node, part, next);
      pool = next;
    }
    return pool;
  }
  querySelector(selector) {
    const found = this.querySelectorAll(selector);
    return found.length ? found[0] : null;
  }
  get textContent() { return this.childNodes.map((c) => c.textContent).join(""); }
  set textContent(value) { this.childNodes = []; this.appendChild(new TextNode(value)); }
}

function collect(node, selector, out) {
  if (node.nodeType !== 1) return;
  node.childNodes.forEach((child) => {
    if (child.nodeType === 1 && child.matches(selector)) out.push(child);
    collect(child, selector, out);
  });
}

class Document {
  createElement(tag) { return new Element(tag, this); }
  createTextNode(text) { return new TextNode(text); }
  createDocumentFragment() { const f = new Element("#fragment", this); f.nodeType = 11; return f; }
  querySelector(selector) { return collectFrom(this, selector); }
  execCommand() { return true; }
}

function collectFrom(doc, selector) {
  const all = [];
  doc.documentElement.childNodes.forEach((child) => {
    if (child.nodeType === 1 && child.matches(selector)) all.push(child);
    collect(child, selector, all);
  });
  return all.length ? all[0] : null;
}

/* --------------------------------------------------------------- registry */
function loadRegistry() {
  const sandbox = { PF: {} };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  const ctx = vm.createContext(sandbox);
  vm.runInContext(readFileSync(join(FRONT, "shell", "pf-registry.js"), "utf8"), ctx);
  return sandbox.PF.registry;
}

/* ------------------------------------------------------------------- boot */
function makeDom() {
  const doc = new Document();
  doc.documentElement = doc.createElement("html");
  doc.body = doc.createElement("body");
  doc.head = doc.createElement("head");
  doc.documentElement.appendChild(doc.head);
  doc.documentElement.appendChild(doc.body);
  return doc;
}

function loadSurface(sandbox, surface) {
  const files = [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "shell", "pf-store.js"),
    join(FRONT, "shell", "pf-registry.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    /* The real page loads these before any surface (index.html); a surface that
     * mounts a component (Settings -> Providers) needs them present. */
    join(FRONT, "components", "pf-stage-strip.js"),
    join(FRONT, "components", "pf-ingest.js"),
    join(FRONT, "components", "pf-providers.js"),
    join(FRONT, "surfaces", "surface-" + surface + ".js")
  ];
  const ctx = vm.createContext(sandbox);
  for (const file of files) vm.runInContext(readFileSync(file, "utf8"), ctx, { filename: file });
  return sandbox;
}

const FIXTURES = {
  "/health": { status: "ok", version: "9.10" },
  "/queue/depth": { depth: 0, max_depth: 8 },
  "/tasks": { tasks: [
    { task_id: "t-0001", mode: "swarm_convergence", status: "completed", started_at: 1, cost_usd: 0.2 },
    { task_id: "t-0002", mode: "swarm_solo", status: "failed", started_at: 2 }
  ] },
  "/agents": { agents: [{ id: "opencode", status: "ok" }, { id: "pi", status: "ok" }] },
  "/providers": { providers: [{ id: "deepseek", provider: "deepseek", model: "flash", key_state: "present" }] },
  "/settings/providers": { providers: [{ id: "deepseek", provider: "deepseek", model: "flash" }] },
  "/settings/mappings": { mappings: { opencode: { provider_id: "deepseek", model_id: "flash" } } },
  "/settings/harness-status": { statuses: {
    opencode: { current_endpoint: "deepseek", provider_id: "deepseek", enabled: true, key_state: "present", source: "config" },
    pi: { current_endpoint: "deepseek", provider_id: "deepseek", enabled: true, key_state: "missing", source: "config" }
  }, routable: 1, total: 2 },
  "/settings/mappings/patch": { ok: true },
  "/preflight": { checks: [
    { check: "tools", scope: "host", result: "pass", reason: "pytest present" },
    { check: "providers", scope: "config", result: "unknown", reason: "key not set" }
  ] },
  "/config/effective": { prefix: "", values: { "ui.event_page_size": 200 } },
  "/info": { service_name: "PeerForge Adverge", version: "9.10", api_version: "v3" },
  "/modes": { modes: {} },
  "/review/queue": { items: [
    { id: "r1", ref: "T-1", agent: "opencode", invariants: "INV-1", age: "1h", risk: "low", requested: "approve" }
  ] },
  "/review/r1": { id: "r1", ref: "T-1", agent: "opencode", reason: "", evidence: "e" },
  "/quality/invariants": { invariants: [{ id: "INV-1", status: "pass" }, { id: "INV-2", status: "fail" }] },
  "/quality/checks": { checks: [{ id: "CHK-1", status: "pass" }] },
  "/quality/trend": { series: [{ day: "d1", pass: 1, fail: 0 }] },
  "/quality/blind-spots": { items: [{ id: "b1", title: "blind spot" }] },
  "/quality/ablation": { items: [{ id: "a1", title: "ablation" }] },
  "/quality/calibration": { items: [{ id: "c1", title: "calibration" }] },
  "/cost/summary": { total_usd: 1.5, runs: 3, by_mode: { swarm_convergence: 1.5 }, budget: { usd: 5 } },
  "/cost/pareto": { points: [{ id: "p1", label: "swarm_convergence", cost_usd: 1, quality: 0.9 }] },
  "/cost/budget": { usd: 5 },
  "/sources": { items: [
    { id: "s1", title: "Reference", url: "https://example.org/a", status: "ready", kind: "text" }
  ] },
  "/sources/discovered": { items: [{ id: "d1", title: "Discovered", url: "https://example.org/d", status: "discovered" }] },
  "/sources/s1/patterns": { items: [{ id: "p1", name: "pattern", status: "candidate" }] },
  "/status/t-0001": { task_id: "t-0001", status: "completed", progress: [] },
  "/result/t-0001": { task_id: "t-0001", output: "# Result" },
  "/membership/t-0001": [{ agent_id: "opencode", harness: "opencode", provider_id: "deepseek", model_id: "flash", state: "active" }],
  "/runs": { runs: [{ task_id: "t-0001", status: "completed" }] }
};

function fixtureFor(path) {
  if (FIXTURES[path]) return FIXTURES[path];
  const clean = path.split("?")[0];
  if (FIXTURES[clean]) return FIXTURES[clean];
  for (const key of Object.keys(FIXTURES)) {
    if (clean.indexOf(key) === 0) return FIXTURES[key];
  }
  return {
    items: [], series: [], points: [], checks: [], invariants: [],
    providers: [], agents: [], tasks: [], runs: [], statuses: {}, mappings: {},
    values: {}, total_usd: 0, runs_count: 0, ok: true, observed: false
  };
}

/* ---------------------------------------------------------------- helpers */
function walk(node, pred, out = []) {
  if (node.nodeType === 1) {
    if (pred(node)) out.push(node);
    node.childNodes.forEach((child) => walk(child, pred, out));
  }
  return out;
}

function attached(node, root) {
  let current = node;
  while (current) {
    if (current === root) return true;
    current = current.parentNode;
  }
  return false;
}

function snapshot(node) {
  /* Text alone misses a toggle whose only effect is a class or an attribute
   * (an active tab, a pressed filter). Include the identity of every node. */
  return walk(node, () => true).map((n) => [
    n.tagName, n.className || "", n.getAttribute("href") || "",
    n.getAttribute("aria-pressed") || "", n.getAttribute("aria-selected") || "",
    n.getAttribute("aria-expanded") || "", n.hidden ? "hidden" : "",
    n.getAttribute("data-state") || "", (n.style && (n.style.display || "")) || "",
    (n.style && (n.style.visibility || "")) || "", (n.textContent || "").trim()
  ].join("~")).join("|");
}

function internalLinks(node) {
  return walk(node, (n) => n.tagName === "A" && String(n.getAttribute("href") || "").indexOf("#/") === 0);
}

function routeOf(href) {
  const raw = String(href || "").replace(/^#\/?/, "");
  const [pathPart] = raw.split("?");
  const [surface, sub] = pathPart.split("/");
  return { surface, sub: sub || "" };
}

async function auditSurface(registry, surface) {
  const doc = makeDom();
  const recorded = [];
  const navigations = [];
  let pending = 0;
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    setTimeout, clearTimeout,
    setInterval: () => 1, clearInterval: () => {},
    Date, JSON, Math, Object, Array, String, Number, Boolean, RegExp, Promise,
    isFinite, encodeURIComponent, decodeURIComponent, URLSearchParams,
    Blob: class Blob { constructor(parts) { this.parts = parts || []; } },
    URL: { createObjectURL: () => "blob:audit", revokeObjectURL: () => {} },
    navigator: { clipboard: { writeText: () => Promise.resolve() } },
    document: doc,
    localStorage: {
      _v: null, writes: 0,
      getItem() { return this._v; },
      setItem(_k, value) { this._v = String(value); this.writes += 1; },
      removeItem() { this._v = null; this.writes += 1; }
    }
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  loadSurface(sandbox, surface.id);

  /* Requests are stored as "METHOD /path" so the Python side can check the
   * method as well as the path: a route that exists only as GET is still a
   * dead button when the UI calls POST. */
  function record(method, path) {
    const entry = method + " " + path;
    recorded.push(entry);
    seenPaths.add(entry);
    return Promise.resolve({ ok: true, status: 200, data: fixtureFor(path), at: Date.now() });
  }

  const mode = sandbox.PF.surfaces && sandbox.PF.surfaces[surface.id];
  if (!mode || typeof mode.mount !== "function") {
    return { surface: surface.id, mounted: false, error: "no mount()", buttons: [], dead: [], links: [] };
  }

  const results = [];
  const seenPaths = new Set();
  /* A sub-view can carry query-driven tabs that change which controls exist
   * (Settings -> Providers -> status/routing/checks). Audit those too, or the
   * routing editor is never mounted and its Save button is never clicked. */
  const variants = surface.id === "settings" ? ["", "?tab=routing", "?tab=checks"] : [""];
  const cases = [];
  for (const sub of surface.subs) {
    for (const variant of variants) cases.push({ sub, variant });
  }
  for (const { sub, variant } of cases) {
    const host = doc.createElement("main");
    host.ownerDocument = doc;
    doc.documentElement.appendChild(host);
    recorded.length = 0;
    navigations.length = 0;
    const ctx = {
      doc,
      dom: sandbox.PF.dom,
      route: Object.assign({ surface: surface.id, sub },
        variant ? { query: Object.fromEntries(new URLSearchParams(variant.slice(1))) } : {}),
      navigate: (s, t) => { navigations.push((s || "") + "/" + (t || "")); },
      api: {
        get: (path) => record("GET", path),
        post: (path) => record("POST", path),
        request: (method, path) => record(String(method || "GET").toUpperCase(), path)
      },
      registry: sandbox.PF.registry,
      kit: sandbox.PF.kit,
      store: null
    };

    let mounted = null;
    try {
      mounted = mode.mount(host, ctx);
    } catch (error) {
      results.push({ sub, mountError: String(error && error.message || error) });
      continue;
    }
    await new Promise((resolve) => setTimeout(resolve, 15));

    /* A click may re-render and replace the nodes we were about to click. Walk
     * by identity (label), not by index: a control that appears after another
     * click (an inline editor's Save) must still be clicked. */
    const collectControls = () => walk(host, (n) => n.tagName === "BUTTON"
      || (n.tagName === "A" && n.getAttribute("href")));
    const clicked = new Set();
    const clickedNodes = new WeakSet();
    let guard = 0;
    while (guard < 200) {
      guard += 1;
      const control = collectControls().find((candidate) => {
        if (clickedNodes.has(candidate)) return false;
        const name = (candidate.textContent || candidate.getAttribute("aria-label")
          || candidate.getAttribute("href") || "?").trim().slice(0, 60);
        return !clicked.has(name);
      });
      if (!control) break;
      const label = (control.textContent || control.getAttribute("aria-label")
        || control.getAttribute("href") || "?").trim().slice(0, 60);
      clicked.add(label);
      clickedNodes.add(control);
      if (control.disabled || control.getAttribute("disabled") !== null
          || control.getAttribute("aria-disabled") === "true") {
        results.push({ sub: sub + variant, label, outcome: "disabled" });
        continue;
      }
      if (control.getAttribute("aria-pressed") === "true") {
        results.push({ sub: sub + variant, label, outcome: "active" });
        continue;
      }
      const href = control.getAttribute("href");
      if (href) {
        results.push({ sub: sub + variant, label, outcome: "link", href });
        continue;
      }
      recorded.length = 0;
      navigations.length = 0;
      const before = snapshot(doc.documentElement);
      const writesBefore = sandbox.localStorage.writes;
      const downloadsBefore = doc.downloads || 0;
      let thrown = null;
      try { control.dispatch("click"); } catch (error) { thrown = String(error && error.message || error); }
      await new Promise((resolve) => setTimeout(resolve, 15));
      const after = snapshot(doc.documentElement);
      const effect = thrown ? "threw"
        : recorded.length ? "api"
        : navigations.length ? "navigate"
        : before !== after ? "dom"
        : sandbox.localStorage.writes > writesBefore ? "storage"
        : (doc.downloads || 0) > downloadsBefore ? "download"
        : "none";
      results.push({ sub: sub + variant, label, outcome: effect,
                     requests: recorded.slice(0, 5), error: thrown });
    }
    if (mounted && typeof mounted.unmount === "function") { try { mounted.unmount(); } catch (e) { /* ignore */ } }
    host.remove();
  }

  const buttons = results.filter((r) => r.outcome !== "link" || !r.href);
  const dead = buttons.filter((r) => r.outcome === "none" || r.outcome === "threw");
  const links = results.filter((r) => r.outcome === "link");
  return { surface: surface.id, mounted: true, results, buttons: buttons.length, dead, links, paths: Array.from(seenPaths) };
}

/* ------------------------------------------------------------------- main */
const registry = loadRegistry();
const surfaceFiles = new Set(readdirSync(join(FRONT, "surfaces")).filter((f) => f.startsWith("surface-")).map((f) => f.replace(/\.js$/, "")));
const report = { surfaces: [], dead: [], links: [], unknownTargets: [], requests: [] };
const allPaths = new Set();

for (const surface of registry.SURFACES) {
  if (!surfaceFiles.has("surface-" + surface.id)) {
    report.dead.push({ surface: surface.id, label: "(surface file)", outcome: "missing-file" });
    continue;
  }
  const result = await auditSurface(registry, surface);
  (result.paths || []).forEach((path) => allPaths.add(path));
  report.surfaces.push({
    id: surface.id,
    subs: surface.subs.length,
    buttons: result.buttons,
    dead: result.dead.length,
    mounted: result.mounted
  });
  for (const row of result.dead) report.dead.push({ surface: surface.id, ...row });
  for (const row of result.links) {
    const target = routeOf(row.href);
    const known = registry.SURFACES.find((s) => s.id === target.surface);
    if (!known || (target.sub && known.subs.indexOf(target.sub) < 0)) {
      report.unknownTargets.push({ surface: surface.id, sub: row.sub, href: row.href, target });
    }
    report.links.push({ surface: surface.id, href: row.href });
  }
}

report.requests = Array.from(allPaths).sort();
const json = process.argv.includes("--json");
if (json) {
  process.stdout.write(JSON.stringify(report, null, 2) + "\n");
} else {
  for (const row of report.surfaces) {
    console.log(`${row.mounted ? "mount" : "FAIL "}  ${row.id.padEnd(9)} subs=${row.subs}  controls=${row.buttons}  dead=${row.dead}`);
  }
  for (const row of report.dead) console.log(`DEAD   ${row.surface}/${row.sub || "?"}  ${row.label}  (${row.outcome})`);
  for (const row of report.unknownTargets) console.log(`BADLINK ${row.surface}/${row.sub} -> ${row.href}`);
  console.log(`\nsurfaces=${report.surfaces.length} dead=${report.dead.length} badLinks=${report.unknownTargets.length} requests=${report.requests.length}`);
}
process.exit(report.dead.length || report.unknownTargets.length ? 1 : 0);
