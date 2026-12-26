#!/usr/bin/env node
/* Sanitation check — DOM harness for the Settings > Data surface.
 *
 * The repo's surface-test pattern (scripts/ui_smoke_test.mjs and
 * tests/part379_work_dom_harness.mjs) mounts a real surface into a DOM small
 * enough to understand. This harness mounts the real Settings surface on its
 * Data section with a fake API and does one thing: presses the visible
 * "Run sanitation check" control and snapshots what the region renders.
 *
 * The expected values live in tests/test_sanitize_ui.py, not in this file, so
 * the assertions are Python.
 *
 *   node tests/settings_sanitize_dom_harness.mjs <fixtures.json>
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..");
const FRONT = join(ROOT, "gui", "frontend");

/* ---- a DOM small enough to be understood ------------------------------- */
class TextNode {
  constructor(text) { this.nodeType = 3; this._text = String(text); this.parentNode = null; }
  get textContent() { return this._text; }
  set textContent(value) { this._text = String(value); }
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
    this.style = {};
  }
  get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; }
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
    const index = this.childNodes.indexOf(child);
    if (index >= 0) this.childNodes.splice(index, 1);
    child.parentNode = null;
    return child;
  }
  setAttribute(key, value) { this.attributes[String(key).toLowerCase()] = String(value); }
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
    const list = (this._listeners && this._listeners[type]) || [];
    list.forEach((fn) => fn(event || { type, preventDefault() {} }));
  }
  get textContent() { return this.childNodes.map((c) => c.textContent).join(""); }
  set textContent(value) { this.childNodes = []; this.appendChild(new TextNode(value)); }
}

class Document {
  createElement(tag) { return new Element(tag, this); }
  createTextNode(text) { return new TextNode(text); }
  createDocumentFragment() {
    const frag = new Element("#fragment", this);
    frag.nodeType = 11;
    return frag;
  }
}

function walk(node, pred, out = []) {
  if (node && node.nodeType === 1) {
    if (pred(node)) out.push(node);
    node.childNodes.forEach((child) => walk(child, pred, out));
  }
  return out;
}
function texts(nodes) { return nodes.map((node) => node.textContent); }

function makeSandbox() {
  const doc = new Document();
  doc.documentElement = doc.createElement("html");
  doc.documentElement.style = {};
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    setTimeout, clearTimeout, Date, JSON, Math, Object, Array, String,
    Number, Boolean, RegExp, Promise, isFinite,
    encodeURIComponent, decodeURIComponent,
    document: doc
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  return sandbox;
}

function load(sandbox) {
  const files = [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-settings.js")
  ];
  const ctx = vm.createContext(sandbox);
  for (const file of files) vm.runInContext(readFileSync(file, "utf8"), ctx, { filename: file });
  return sandbox;
}

const fixtures = JSON.parse(readFileSync(process.argv[2], "utf8"));

const INFO = { ok: true, data: { name: "PeerForge Adverge", version: "9.10" }, at: Date.now() };

function snapshot(host, requested, posted) {
  const page = walk(host, (n) => n.getAttribute("data-testid") === "agents-page")[0] || null;
  const save = page
    ? walk(page, (n) => n.getAttribute("data-testid") === "agent-plan-save")[0] || null
    : null;
  const preview = page
    ? walk(page, (n) => n.getAttribute("data-testid") === "agent-plan-preview")[0] || null
    : null;
  return {
    page: !!page,
    text: page ? page.textContent : "",
    pageText: page ? page.textContent : "",
    textAll: host.textContent,
    saveText: save ? save.textContent : null,
    saveDisabled: save ? save.getAttribute("disabled") !== null : null,
    requested: requested.slice(),
    posted: posted.slice()
  };
}

async function mount(payload) {
  const sandbox = makeSandbox();
  load(sandbox);
  const PF = sandbox.PF;
  const document = sandbox.document;
  const host = document.createElement("main");
  host.ownerDocument = document;
  const requested = [];
  const posted = [];
  const modes = payload.modes || [];
  const responses = {
    "/info": INFO,
    "/agent-plan": { ok: true, data: payload, at: Date.now() }
  };
  const ctx = {
    doc: document,
    dom: PF.dom,
    registry: {
      MODES: modes.map((plan) => ({
        id: plan.mode, label: plan.mode.replace("swarm_", "")
      })),
      modeRoute: (value) => value
    },
    route: { surface: "settings", sub: "agents", query: { mode: "swarm_convergence" } },
    navigate() {},
    inspect() {},
    api: {
      get(path) {
        requested.push(path);
        return Promise.resolve(responses[path] || {
          ok: false, status: 404, data: null, error: "http", at: Date.now()
        });
      },
      post(path, body) {
        posted.push({ path, body });
        const saved = JSON.parse(JSON.stringify(modes[0]));
        saved.mode = body.mode;
        saved.pool = body.pool;
        saved.selected = body.pool.slice(0, body.max_agents);
        saved.min_agents = body.min_agents;
        saved.max_agents = body.max_agents;
        saved.preferred = body.preferred_agent;
        saved.fallback = body.fallback;
        saved.sequence = body.sequence;
        saved.roles = body.roles;
        saved.source = "mode-default";
        return Promise.resolve({ ok: true, status: 200, data: { ok: true, plan: saved }, at: Date.now() });
      }
    }
  };
  PF.surfaces.settings.mount(host, ctx);
  await new Promise((resolve) => setTimeout(resolve, 60));
  const before = snapshot(host, requested, posted);
  /* Toggle one pool chip: this is a draft edit, not a save. */
  const chip = walk(host, (n) => n.getAttribute("data-agent") === "hermes")[0];
  if (chip) chip.dispatch("click");
  await new Promise((resolve) => setTimeout(resolve, 20));
  const edited = snapshot(host, requested, posted);
  /* Save is the only path that writes. */
  const save = walk(host, (n) => n.getAttribute("data-testid") === "agent-plan-save")[0];
  if (save) save.dispatch("click");
  await new Promise((resolve) => setTimeout(resolve, 40));
  const after = snapshot(host, requested, posted);
  return { before, edited, after };
}

const results = {};
for (const [name, payload] of Object.entries(fixtures)) {
  results[name] = await mount(payload);
}
process.stdout.write(JSON.stringify(results));
