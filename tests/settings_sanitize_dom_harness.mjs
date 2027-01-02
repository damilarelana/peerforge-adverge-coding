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

const STORAGE = {
  ok: true,
  data: {
    tasks: { bytes: 21, files: 1 },
    sources: { bytes: 0, files: 0 },
    ledger: { bytes: 0, files: 0 },
    total_bytes: 21,
    disk: null,
    observed: true
  },
  at: Date.now()
};
const INFO = { ok: true, data: { name: "PeerForge Adverge", version: "9.10" }, at: Date.now() };

function snapshot(PF, host, requested) {
  const card = walk(host, (n) => n.getAttribute("data-testid") === "sanitation-card")[0] || null;
  const button = card
    ? walk(card, (n) => n.getAttribute("data-testid") === "sanitation-check")[0] || null
    : null;
  const tables = card ? walk(card, (n) => n.tagName === "TABLE") : [];
  const table = tables[0] || null;
  const tbody = table ? walk(table, (n) => n.tagName === "TBODY")[0] : null;
  const buttons = card ? walk(card, (n) => n.tagName === "BUTTON") : [];
  const text = card ? card.textContent : "";
  return {
    card: !!card,
    text,
    buttonText: button ? button.textContent : null,
    buttonDisabled: button ? button.getAttribute("disabled") !== null : null,
    buttons: texts(buttons),
    hasApplyOrDeleteControl: buttons.some((b) => /apply|delete/i.test(b.textContent)),
    noDeleteSentence: /scan only: no trash, nothing deleted/i.test(text),
    tableHeaders: table ? texts(walk(table, (n) => n.tagName === "TH")) : [],
    tableRows: tbody
      ? tbody.childNodes.map((tr) => walk(tr, (n) => n.tagName === "TD").map((td) => td.textContent))
      : [],
    requested: requested.slice()
  };
}

async function mountAndScan(payload) {
  const sandbox = makeSandbox();
  load(sandbox);
  const PF = sandbox.PF;
  const document = sandbox.document;
  const host = document.createElement("main");
  host.ownerDocument = document;
  const requested = [];
  const responses = {
    "/info": INFO,
    "/system/storage": STORAGE,
    "/system/sanitize?policy=keep_newest": { ok: true, data: payload, at: Date.now() }
  };
  const ctx = {
    doc: document,
    dom: PF.dom,
    registry: { MODES: [], getSurface: () => null },
    route: { surface: "settings", sub: "data", query: {} },
    navigate() {},
    inspect() {},
    api: {
      get(path) {
        requested.push(path);
        return Promise.resolve(responses[path] || {
          ok: false, status: 404, data: null, error: "http", at: Date.now()
        });
      }
    }
  };
  PF.surfaces.settings.mount(host, ctx);
  await new Promise((resolve) => setTimeout(resolve, 40));
  const before = snapshot(PF, host, requested);
  const button = walk(host, (n) => n.getAttribute("data-testid") === "sanitation-check")[0];
  if (button) button.dispatch("click");
  await new Promise((resolve) => setTimeout(resolve, 40));
  return { before, after: snapshot(PF, host, requested) };
}

const results = {};
for (const [name, payload] of Object.entries(fixtures)) {
  results[name] = await mountAndScan(payload);
}
process.stdout.write(JSON.stringify(results));
