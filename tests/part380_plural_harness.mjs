#!/usr/bin/env node
/* Part 380 — DOM harness for count agreement in the coding console.
 *
 * The repo's surface-test pattern mounts a real surface into a DOM small enough
 * to understand (see tests/part379_work_dom_harness.mjs). This harness does the
 * same for one thing only: it loads the two shipped shell modules and asks
 * them, under node, for the strings a browser would paint —
 *
 *   plural    PF.dom.plural for 0/1/2 and the verbs (is/are, was/were);
 *   timeline  PF.kit.timeline with one event and with several, reading the bar
 *             title and aria-label the user sees.
 *
 * It prints one JSON snapshot; tests/test_part380_plural.py does the
 * assertions, so the expected values live in Python, not in this file.
 *
 *   node tests/part380_plural_harness.mjs
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..");
const SHELL = join(ROOT, "gui", "frontend", "shell");
const SURFACES = join(ROOT, "gui", "frontend", "surfaces");

class TextNode {
  constructor(text) { this.nodeType = 3; this._text = String(text); }
  get textContent() { return this._text; }
  set textContent(value) { this._text = String(value); }
}

class Element {
  constructor(tag) {
    this.nodeType = 1;
    this.tagName = String(tag).toUpperCase();
    this.childNodes = [];
    this.attributes = Object.create(null);
    this.className = "";
    this.style = {};
  }
  get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; }
  appendChild(child) { this.childNodes.push(child); return child; }
  setAttribute(key, value) { this.attributes[String(key).toLowerCase()] = String(value); }
  getAttribute(key) { return this.attributes[String(key).toLowerCase()] ?? null; }
  removeAttribute(key) { delete this.attributes[String(key).toLowerCase()]; }
  addEventListener() {}
  removeEventListener() {}
  get textContent() { return this.childNodes.map((c) => c.textContent).join(""); }
  set textContent(value) { this.childNodes = [new TextNode(String(value))]; }
}

function makeSandbox() {
  const sandbox = { console };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  sandbox.document = {
    createElement: (tag) => new Element(tag),
    createTextNode: (text) => new TextNode(text),
    addEventListener() {},
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementById: () => null,
    body: new Element("body"),
    documentElement: { getAttribute: () => "dark", setAttribute() {} }
  };
  sandbox.addEventListener = () => {};
  return sandbox;
}

function load(sandbox, file) {
  vm.runInContext(readFileSync(file, "utf8"), vm.createContext(sandbox), { filename: file });
}

const sandbox = makeSandbox();
load(sandbox, join(SHELL, "pf-dom.js"));
load(sandbox, join(SURFACES, "surface-kit.js"));

const PF = sandbox.PF;
const ctx = { dom: PF.dom, doc: sandbox.document };

function bars(buckets) {
  const chart = PF.kit.timeline(ctx, buckets, { bucketLabel: (i) => "bucket " + i });
  const strip = chart.childNodes[0];
  return strip.childNodes.map((bar) => ({
    title: bar.getAttribute("title"),
    aria: bar.getAttribute("aria-label")
  }));
}

const snapshot = {
  plural: {
    zero: PF.dom.plural(0, "file", "files"),
    one: PF.dom.plural(1, "file", "files"),
    two: PF.dom.plural(2, "file", "files"),
    oneIs: PF.dom.plural(1, "is", "are"),
    twoAre: PF.dom.plural(2, "is", "are"),
    oneWas: PF.dom.plural(1, "was", "were"),
    zeroWere: PF.dom.plural(0, "was", "were"),
    numericString: PF.dom.plural("1", "endpoint", "endpoints")
  },
  timeline: {
    one: bars([{ total: 1 }]),
    many: bars([{ total: 2 }, { total: 5 }])
  }
};

process.stdout.write(JSON.stringify(snapshot));
