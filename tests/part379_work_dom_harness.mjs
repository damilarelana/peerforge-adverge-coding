#!/usr/bin/env node
/* Part 379 — DOM harness for the Work surface's sequential chain view.
 *
 * The repo's surface-test pattern (scripts/ui_smoke_test.mjs) mounts a real
 * surface into a DOM small enough to understand. This harness does the same for
 * one thing only: a fake `GET /api/v3/sequential/status` payload fed into the
 * Work renderer, in the four states the surface must tell apart —
 *
 *   populated   a chain record with ordered steps;
 *   idle        no chain recorded yet;
 *   unavailable the route answered an error;
 *   run         the same record read for one open run (?task_id=).
 *
 * It prints one JSON snapshot; tests/test_part379_ui.py does the assertions, so
 * the expected values live in Python, not in this file.
 *
 *   node tests/part379_work_dom_harness.mjs <fixtures.json>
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
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    setTimeout, clearTimeout,
    setInterval: (fn, ms) => {
      const timer = setInterval(fn, ms);
      if (timer && typeof timer.unref === "function") timer.unref();
      return timer;
    },
    clearInterval,
    Date, JSON, Math, Object, Array, String,
    Number, Boolean, RegExp, Promise, isFinite,
    encodeURIComponent, decodeURIComponent,
    document: doc,
    sessionStorage: null
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  return sandbox;
}

function load(sandbox) {
  const files = [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "shell", "pf-registry.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-work.js")
  ];
  const ctx = vm.createContext(sandbox);
  for (const file of files) vm.runInContext(readFileSync(file, "utf8"), ctx, { filename: file });
  return sandbox;
}

const fixtures = JSON.parse(readFileSync(process.argv[2], "utf8"));

async function mountWork(options) {
  const sandbox = makeSandbox();
  load(sandbox);
  const PF = sandbox.PF;
  const document = sandbox.document;
  const host = document.createElement("main");
  host.ownerDocument = document;
  const requested = [];
  const responses = Object.assign({
    "/tasks": { ok: true, data: { tasks: [] }, at: Date.now() },
    "/settings/harness-status": { ok: true, data: { statuses: {}, routable: 1, total: 1 }, at: Date.now() }
  }, options.responses || {});
  const ctx = {
    doc: document,
    dom: PF.dom,
    registry: PF.registry,
    route: options.route,
    navigate() {},
    inspect() {},
    api: {
      get: (path) => {
        requested.push(path);
        return Promise.resolve(responses[path] || { ok: false, status: 404, data: null, error: "http", at: Date.now() });
      },
      status: options.status || (() => Promise.resolve({ ok: false, status: 404, data: null })),
      streamEvents: options.stream || (() => ({ close() {} })),
      poll: () => ({ close() {} })
    }
  };
  PF.surfaces.work.mount(host, ctx);
  await new Promise((resolve) => setTimeout(resolve, 60));
  return { PF, host, requested, document };
}

function snapshot(PF, host, requested) {
  const region = walk(host, (n) => n.getAttribute("data-region") === "work-sequential")[0] || null;
  const chain = walk(host, (n) => n.getAttribute("data-testid") === "sequential-chain")[0] || null;
  const table = chain ? walk(chain, (n) => n.tagName === "TABLE")[0] : null;
  const kv = chain ? walk(chain, (n) => (n.className || "").split(/\s+/).includes("pf-kv"))[0] : null;
  const countNode = region
    ? walk(region, (n) => (n.className || "").includes("pf-region__count"))[0]
    : null;
  const tbody = table ? walk(table, (n) => n.tagName === "TBODY")[0] : null;
  const submit = walk(host, (n) => n.getAttribute("data-testid") === "submit-task")[0] || null;
  const notice = walk(host, (n) => n.getAttribute("data-testid") === "sequence-cli-notice")[0] || null;
  return {
    region: !!region,
    regionCount: countNode ? countNode.textContent : null,
    chainText: chain ? chain.textContent : null,
    submitDisabled: submit ? submit.getAttribute("disabled") !== null : null,
    /* C-05: the disabled submit's accessible explanation points at the visible
     * CLI note (aria-describedby) and is also in title; the note carries the
     * id that describedby names. */
    submitDescribedby: submit ? submit.getAttribute("aria-describedby") : null,
    submitTitle: submit ? submit.getAttribute("title") : null,
    submitAriaDisabled: submit ? submit.getAttribute("aria-disabled") : null,
    noticeId: notice ? notice.getAttribute("id") : null,
    cliNotice: notice ? notice.textContent : null,
    tableHeaders: table ? texts(walk(table, (n) => n.tagName === "TH")) : [],
    tableRows: tbody
      ? tbody.childNodes.map((tr) => walk(tr, (n) => n.tagName === "TD").map((td) => td.textContent))
      : [],
    facts: kv
      ? { keys: texts(walk(kv, (n) => n.tagName === "DT")),
          values: texts(walk(kv, (n) => n.tagName === "DD")) }
      : null,
    emptyCard: chain ? !!walk(chain, (n) => n.getAttribute("data-state") === "empty")[0] : false,
    errorAlert: chain ? !!walk(chain, (n) => n.getAttribute("role") === "alert")[0] : false,
    unavailableNote: chain
      ? !!walk(chain, (n) => n.getAttribute("data-testid") === "sequential-unavailable")[0]
      : false,
    hasRefresh: region
      ? walk(region, (n) => n.tagName === "BUTTON").some((b) => b.textContent === "Refresh chain")
      : false,
    requested: requested.slice()
  };
}

/* 1-3: the composer sub-view, in its three states. */
const compose = { surface: "work", sub: "swarm_sequential", query: {} };
const results = {};

{
  const { PF, host, requested } = await mountWork({
    route: compose,
    responses: { "/sequential/status": { ok: true, data: fixtures.populated, at: Date.now() } }
  });
  results.populated = snapshot(PF, host, requested);
}
{
  const { PF, host, requested } = await mountWork({
    route: compose,
    responses: { "/sequential/status": { ok: true, data: fixtures.idle, at: Date.now() } }
  });
  results.idle = snapshot(PF, host, requested);
}
{
  const { PF, host, requested } = await mountWork({
    route: compose,
    responses: { "/sequential/status": { ok: false, status: 503, error: "http", data: null, at: Date.now() } }
  });
  results.unavailable = snapshot(PF, host, requested);
}

/* 4: one open run, read by task id. */
{
  const status = {
    task_id: fixtures.run.task_id,
    status: "completed",
    mode: "swarm_sequential",
    progress: []
  };
  const { PF, host, requested } = await mountWork({
    route: { surface: "work", sub: "swarm_sequential", query: { run: fixtures.run.task_id } },
    responses: {
      ["/sequential/status?task_id=" + fixtures.run.task_id]:
        { ok: true, data: fixtures.run, at: Date.now() },
      ["/run/" + fixtures.run.task_id + "/artefacts"]:
        { ok: true, data: { files: { sources: [], generated: [] }, verification: { items: [] } }, at: Date.now() }
    },
    status: () => Promise.resolve({ ok: true, data: status })
  });
  results.run = snapshot(PF, host, requested);
}

/* 5: one open run whose status route 404s: the runner wrote no chain record.
 * 404 for a concrete task is "no chain", not a transport failure. */
{
  const status = {
    task_id: fixtures.run.task_id,
    status: "failed",
    mode: "swarm_sequential",
    progress: []
  };
  const { PF, host, requested } = await mountWork({
    route: { surface: "work", sub: "swarm_sequential", query: { run: fixtures.run.task_id } },
    responses: {
      ["/run/" + fixtures.run.task_id + "/artefacts"]:
        { ok: true, data: { files: { sources: [], generated: [] }, verification: { items: [] } }, at: Date.now() }
    },
    status: () => Promise.resolve({ ok: true, data: status })
  });
  results.missing = snapshot(PF, host, requested);
}

/* 6: the pure mapping, independent of any DOM state. */
{
  const sandbox = makeSandbox();
  load(sandbox);
  results.pure = {
    rows: sandbox.PF.surfaces.work.sequentialRows(fixtures.populated),
    facts: sandbox.PF.surfaces.work.sequentialFacts(fixtures.populated),
    idleRows: sandbox.PF.surfaces.work.sequentialRows(fixtures.idle)
  };
}

process.stdout.write(JSON.stringify(results));
