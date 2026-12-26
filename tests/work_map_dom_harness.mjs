#!/usr/bin/env node
/* DOM harness for the bounded 2D workflow map in Work -> Workflow. */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..");
const FRONT = join(ROOT, "gui", "frontend");

class TextNode {
  constructor(text) { this.nodeType = 3; this._text = String(text); this.parentNode = null; }
  get textContent() { return this._text; }
  set textContent(value) { this._text = String(value); }
}
class Element {
  constructor(tag, doc) {
    this.nodeType = 1; this.tagName = String(tag).toUpperCase(); this.ownerDocument = doc;
    this.childNodes = []; this.attributes = Object.create(null); this.parentNode = null;
    this.className = ""; this.hidden = false; this.value = "";
  }
  get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; }
  appendChild(child) {
    if (child.nodeType === 11) { while (child.firstChild) this.appendChild(child.firstChild); return child; }
    if (child.parentNode) child.parentNode.removeChild(child);
    child.parentNode = this; this.childNodes.push(child); return child;
  }
  removeChild(child) { const i = this.childNodes.indexOf(child); if (i >= 0) this.childNodes.splice(i, 1); child.parentNode = null; return child; }
  setAttribute(k, v) { this.attributes[String(k).toLowerCase()] = String(v); }
  getAttribute(k) { return this.attributes[String(k).toLowerCase()] ?? null; }
  removeAttribute(k) { delete this.attributes[String(k).toLowerCase()]; }
  addEventListener(type, fn) { (this._listeners || (this._listeners = {})); (this._listeners[type] || (this._listeners[type] = [])).push(fn); }
  removeEventListener(type, fn) { const l = this._listeners && this._listeners[type]; if (l) this._listeners[type] = l.filter((f) => f !== fn); }
  dispatch(type, event) { const l = (this._listeners && this._listeners[type]) || []; l.forEach((fn) => fn(event || { type, preventDefault() {} })); }
  click() { this.dispatch("click", { type: "click", preventDefault() {} }); }
  querySelector(sel) { return walk(this, (n) => (sel.startsWith(".") ? (n.className || "").split(/\s+/).includes(sel.slice(1)) : n.tagName === sel.toUpperCase()))[0] || null; }
  querySelectorAll(sel) { return walk(this, (n) => (sel.startsWith(".") ? (n.className || "").split(/\s+/).includes(sel.slice(1)) : n.tagName === sel.toUpperCase())); }
  get textContent() { return this.childNodes.map((c) => c.textContent).join(""); }
  set textContent(value) { this.childNodes = []; this.appendChild(new TextNode(value)); }
}
class Document {
  createElement(tag) { return new Element(tag, this); }
  createTextNode(text) { return new TextNode(text); }
  createDocumentFragment() { const f = new Element("#fragment", this); f.nodeType = 11; return f; }
}
function walk(node, pred, out = []) {
  if (node && node.nodeType === 1) {
    if (pred(node)) out.push(node);
    node.childNodes.forEach((c) => walk(c, pred, out));
  }
  return out;
}
function makeSandbox() {
  const doc = new Document();
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    setTimeout, clearTimeout,
    setInterval: (fn, ms) => { const t = setInterval(fn, ms); if (t && typeof t.unref === "function") t.unref(); return t; },
    clearInterval, Date, JSON, Math, Object, Array, String, Number, Boolean, RegExp, Promise, isFinite,
    encodeURIComponent, decodeURIComponent, document: doc, sessionStorage: null,
  };
  sandbox.window = sandbox; sandbox.globalThis = sandbox;
  return sandbox;
}
function load(sandbox) {
  const files = [
    join(FRONT, "shell", "pf-dom.js"), join(FRONT, "shell", "pf-registry.js"),
    join(FRONT, "surfaces", "surface-kit.js"), join(FRONT, "surfaces", "surface-work.js"),
  ];
  const ctx = vm.createContext(sandbox);
  for (const file of files) vm.runInContext(readFileSync(file, "utf8"), ctx, { filename: file });
  return sandbox;
}

const fixtures = JSON.parse(readFileSync(process.argv[2], "utf8"));
const sandbox = makeSandbox();
load(sandbox);
const PF = sandbox.PF;
const document = sandbox.document;
const host = document.createElement("main");
host.ownerDocument = document;
const runId = "t1";
const responses = {
  "/tasks": { ok: true, data: { tasks: [] }, at: Date.now() },
  "/settings/harness-status": { ok: true, data: { statuses: {}, routable: 1, total: 1 }, at: Date.now() },
  ["/run/" + runId + "/artefacts"]: { ok: true, data: {
    files: { sources: [], generated: [] }, verification: { items: [] },
    workflow: fixtures.workflow,
  }, at: Date.now() },
};
const status = { task_id: runId, status: "completed", mode: "swarm_convergence", progress: [] };
const ctx = {
  doc: document, dom: PF.dom, registry: PF.registry,
  route: { surface: "work", sub: "swarm_convergence", query: { run: runId } },
  navigate() {}, inspect() {},
  api: {
    get: (path) => Promise.resolve(responses[path] || { ok: false, status: 404, data: null, error: "http", at: Date.now() }),
    status: () => Promise.resolve({ ok: true, data: status }),
    streamEvents: () => {
      let handlers = {};
      const stream = { close() {} };
      setTimeout(() => { if (handlers.onOpen) handlers.onOpen(); }, 0);
      return { close() {}, set handlers(v) {} };
    },
    poll: () => ({ close() {} }),
  },
};
// streamEvents is called with handlers; deliver onOpen once.
ctx.api.streamEvents = function (id, handlers) {
  const stream = { close() {} };
  setTimeout(() => { if (handlers && handlers.onOpen) handlers.onOpen(); }, 0);
  return stream;
};
PF.surfaces.work.mount(host, ctx);
await new Promise((resolve) => setTimeout(resolve, 100));
const tab = walk(host, (n) => n.tagName === "BUTTON" && n.textContent === "Workflow")[0];
if (tab) tab.click();
await new Promise((resolve) => setTimeout(resolve, 100));

const map = walk(host, (n) => n.getAttribute("data-testid") === "workflow-map")[0] || null;
const nodes = map ? walk(map, (n) => n.getAttribute("data-testid") === "workflow-map-node") : [];
const edges = map ? walk(map, (n) => n.getAttribute("data-testid") === "workflow-map-edge") : [];
const tables = map ? [] : walk(host, (n) => n.getAttribute("data-region") === "run-workflow");
const workflowRegion = walk(host, (n) => n.getAttribute("data-region") === "run-workflow")[0] || null;
const fallbackTables = workflowRegion ? walk(workflowRegion, (n) => n.tagName === "TABLE") : [];
const fallbackRows = fallbackTables.map((table) => {
  const body = walk(table, (n) => n.tagName === "TBODY")[0];
  return body ? body.childNodes.length : 0;
});
const fallbackTable = fallbackRows.length ? fallbackTables[fallbackRows.indexOf(Math.max(...fallbackRows))] : null;
process.stdout.write(JSON.stringify({
  mapPresent: !!map,
  transport: map ? map.getAttribute("data-transport") : null,
  mapText: map ? map.textContent : "",
  nodeCount: nodes.length,
  nodes: nodes.map((n) => ({
    id: n.getAttribute("data-node-id"),
    status: n.getAttribute("data-status"),
    shape: n.getAttribute("data-shape"),
    text: n.textContent,
  })),
  edgeCount: edges.length,
  edges: edges.map((n) => n.textContent),
  fallbackRows: fallbackRows.length ? Math.max(...fallbackRows) : 0,
  workflowRegion: !!workflowRegion,
}));
