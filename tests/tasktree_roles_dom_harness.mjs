#!/usr/bin/env node
/* Minimal DOM harness for the Task Tree role editor in Settings Agents. */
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
    this.nodeType = 1; this.tagName = String(tag).toUpperCase();
    this.ownerDocument = doc; this.childNodes = []; this.attributes = Object.create(null);
    this.parentNode = null; this.className = ""; this.hidden = false; this.value = "";
    this.checked = false; this.style = {};
  }
  get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; }
  appendChild(child) {
    if (child.nodeType === 11) { while (child.firstChild) this.appendChild(child.firstChild); return child; }
    if (child.parentNode) child.parentNode.removeChild(child);
    child.parentNode = this; this.childNodes.push(child); return child;
  }
  removeChild(child) {
    const index = this.childNodes.indexOf(child);
    if (index >= 0) this.childNodes.splice(index, 1);
    child.parentNode = null; return child;
  }
  setAttribute(key, value) { this.attributes[String(key).toLowerCase()] = String(value); }
  getAttribute(key) { const v = this.attributes[String(key).toLowerCase()]; return v === undefined ? null : v; }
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
  createDocumentFragment() { const f = new Element("#fragment", this); f.nodeType = 11; return f; }
}
function walk(node, pred, out = []) {
  if (node && node.nodeType === 1) {
    if (pred(node)) out.push(node);
    node.childNodes.forEach((child) => walk(child, pred, out));
  }
  return out;
}
function makeSandbox() {
  const doc = new Document();
  doc.documentElement = doc.createElement("html");
  doc.documentElement.style = {};
  const sandbox = {
    console: { log() {}, warn() {}, error() {} }, setTimeout, clearTimeout,
    Date, JSON, Math, Object, Array, String, Number, Boolean, RegExp, Promise, isFinite,
    encodeURIComponent, decodeURIComponent, document: doc,
  };
  sandbox.window = sandbox; sandbox.globalThis = sandbox;
  return sandbox;
}
function load(sandbox) {
  const files = [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-settings.js"),
  ];
  const ctx = vm.createContext(sandbox);
  for (const file of files) vm.runInContext(readFileSync(file, "utf8"), ctx, { filename: file });
  return sandbox;
}
const payload = JSON.parse(readFileSync(process.argv[2], "utf8"));
const INFO = { ok: true, data: { name: "PeerForge Adverge", version: "9.10" }, at: Date.now() };
const sandbox = makeSandbox();
load(sandbox);
const PF = sandbox.PF;
const document = sandbox.document;
const host = document.createElement("main");
host.ownerDocument = document;
const requested = [];
const posted = [];
const ctx = {
  doc: document, dom: PF.dom,
  registry: { MODES: [{ id: "swarm_tasktree", label: "Swarm · Task Tree" }], modeRoute: (v) => v },
  route: { surface: "settings", sub: "agents", query: { mode: "swarm_tasktree" } },
  navigate() {}, inspect() {},
  api: {
    get(path) {
      requested.push(path);
      if (path === "/agent-plan") return Promise.resolve({ ok: true, data: payload, at: Date.now() });
      if (path === "/info") return Promise.resolve(INFO);
      return Promise.resolve({ ok: false, status: 404, data: null, error: "http", at: Date.now() });
    },
    post(path, body) {
      posted.push({ path, body });
      const saved = JSON.parse(JSON.stringify(payload.modes[0]));
      saved.roles = body.roles; saved.min_agents = body.min_agents;
      saved.max_agents = body.max_agents; saved.pool = body.pool;
      saved.selected = body.pool.slice(0, body.min_agents);
      saved.source = "mode-default";
      return Promise.resolve({ ok: true, status: 200, data: { ok: true, plan: saved }, at: Date.now() });
    }
  }
};
PF.surfaces.settings.mount(host, ctx);
await new Promise((resolve) => setTimeout(resolve, 80));
const page = walk(host, (n) => n.getAttribute("data-testid") === "agents-page")[0] || null;
const beforeText = page ? page.textContent : "";
const routeNodes = walk(host, (n) => n.getAttribute("data-role") === "role-route")
  .map((n) => ({ harness: n.getAttribute("data-harness"), text: n.textContent }));
const selects = walk(host, (n) => n.getAttribute("data-role") === "role-select");
const selectValuesBefore = selects.map((n) => n.value);
/* Swap the lead slot to hermes (currently helper-2). */
const leadSelect = selects[0];
if (leadSelect) {
  leadSelect.value = "hermes";
  leadSelect.dispatch("change");
}
await new Promise((resolve) => setTimeout(resolve, 30));
const pageAfter = walk(host, (n) => n.getAttribute("data-testid") === "agents-page")[0] || null;
const afterSwapText = pageAfter ? pageAfter.textContent : "";
const save = walk(host, (n) => n.getAttribute("data-testid") === "agent-plan-save")[0];
if (save) save.dispatch("click");
await new Promise((resolve) => setTimeout(resolve, 40));
process.stdout.write(JSON.stringify({
  requested: requested.slice(), posted: posted.slice(),
  beforeText, afterSwapText, routeNodes, selectValuesBefore,
  saveExists: !!save
}));
