#!/usr/bin/env node
/* Build the same-origin print stylesheets the coding console links.
 *
 * Coding enforces `style-src 'self'`; an inline <style> in the preview's
 * srcdoc document is blocked. This script asks the shipped style engine for
 * the exact CSS of each style x format combination and writes it beside the
 * canvas, where the server already serves `gui/`. The engine remains the one
 * source of truth: `tests/test_doc_style.py` regenerates the CSS through the
 * Node harness and compares it with these files.
 *
 *   node scripts/build_doc_print_css.mjs
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..");
const MODULE = join(ROOT, "gui", "shared", "pf-doc-style.js");
const OUT = join(ROOT, "gui", "shared", "doc-print");

const sandbox = {
  console, setTimeout, clearTimeout, Date, JSON, Math, Object, Array, String,
  Number, Boolean, RegExp, Promise, isFinite, encodeURIComponent, decodeURIComponent,
  TextEncoder, Uint8Array, DataView, ArrayBuffer, Blob: globalThis.Blob,
  URL: globalThis.URL, global: null, module: { exports: {} }, exports: {}
};
sandbox.globalThis = sandbox;
sandbox.global = sandbox;
vm.createContext(sandbox);
vm.runInContext(readFileSync(MODULE, "utf8"), sandbox, { filename: MODULE });
const M = sandbox.PFDocStyle;
if (!M || typeof M._cssFor !== "function") {
  throw new Error("pf-doc-style.js did not publish _cssFor");
}
mkdirSync(OUT, { recursive: true });
let written = 0;
for (const style of M.styleOrder) {
  for (const format of M.formatOrder) {
    const name = style + "-" + format + ".css";
    writeFileSync(join(OUT, name), M._cssFor(style, format), "utf8");
    written += 1;
  }
}
console.log("wrote " + written + " print stylesheet(s) to " + OUT);
