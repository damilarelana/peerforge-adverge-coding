#!/usr/bin/env node
/* PeerForge Adverge — DOM smoke test.
 *
 * The contract test (ui_contract_test.mjs) loads the pure modules; the static
 * verifier reads source text. Neither mounts a surface. This test builds a
 * minimal DOM, mounts the two surfaces that every other page depends on, and
 * asserts the structure the specification promises:
 *
 *   Part 349 §349.4  Overview = exactly three regions at rest (plus the
 *                    conditional orientation): a 4-cell band, a 5-row runs
 *                    table with six columns, and a collapsed Diagnostics
 *                    disclosure for the remaining counts.
 *                    table with six columns, and at most 3 actions / 2 notices.
 *   Part 351 §351.2  Status bar = at most 8 cells; the mode cell becomes the
 *                    run cell while a run is active; the providers chip is
 *                    hidden when healthy and shown when a route is missing.
 *
 * A page that passes every static check and cannot mount is the failure this
 * test exists to catch.
 *
 *   node scripts/ui_smoke_test.mjs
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
  }
  get firstChild() { return this.childNodes.length ? this.childNodes[0] : null; }
  appendChild(child) {
    /* A real DOM moves a fragment's children, not the fragment node. Without
     * this the test tree had an extra level no browser ever creates. */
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
  get textContent() {
    return this.childNodes.map((c) => c.textContent).join("");
  }
  set textContent(value) {
    this.childNodes = [];
    this.appendChild(new TextNode(value));
  }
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

/* ---- helpers ------------------------------------------------------------ */
process.on("unhandledRejection", (e) => console.error("UNHANDLED:", e && e.stack || e));
const results = [];
async function check(name, fn) {
  try { await fn(); results.push({ name, ok: true }); }
  catch (e) { results.push({ name, ok: false, error: e.message }); }
}
function eq(actual, expected, what) {
  const a = JSON.stringify(actual), b = JSON.stringify(expected);
  if (a !== b) throw new Error(`${what}: expected ${b}, got ${a}`);
}
function ok(value, what) { if (!value) throw new Error(what); }
function walk(node, pred, out = []) {
  if (node.nodeType === 1) {
    if (pred(node)) out.push(node);
    node.childNodes.forEach((c) => walk(c, pred, out));
  }
  return out;
}
function byClass(node, cls) {
  return walk(node, (n) => (n.className || "").split(/\s+/).includes(cls));
}
function byTag(node, tag) {
  return walk(node, (n) => n.tagName === tag.toUpperCase());
}
function byText(root, text) {
  return walk(root, (n) => (n.tagName === "BUTTON" || n.tagName === "A") && n.textContent.trim() === text);
}
function click(node) { node.dispatch("click"); }

function load(sandbox, files) {
  const ctx = vm.createContext(sandbox);
  for (const f of files) vm.runInContext(readFileSync(f, "utf8"), ctx, { filename: f });
  return sandbox;
}

function makeSandbox() {
  const doc = new Document();
  doc.documentElement = doc.createElement("html");
  doc.documentElement.style = {};
  const sandbox = {
    console: { log() {}, warn() {}, error() {} },
    setTimeout, clearTimeout, setInterval, clearInterval, Date, JSON, Math,
    Object, Array, String, Number, Boolean, RegExp, Promise, isFinite, encodeURIComponent, URL, URLSearchParams,
    document: doc,
    localStorage: {
      _v: JSON.stringify({ v: 1, orientationDismissed: true }),
      getItem() { return this._v; },
      setItem(_k, v) { this._v = String(v); }
    }
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  return sandbox;
}

/* ---- status bar --------------------------------------------------------- */
function mountStatusBar() {
  const sandbox = makeSandbox();
  load(sandbox, [join(FRONT, "shell", "pf-dom.js"), join(FRONT, "shell", "pf-statusbar.js")]);
  const PF = sandbox.PF;
  const bar = PF.statusbar.createStatusBar({ doc: sandbox.document, dom: PF.dom });
  return { PF, bar, doc: sandbox.document };
}

await check("[T-UX-26] status bar mounts with eight cells and no ninth", () => {
  const { bar } = mountStatusBar();
  const cells = walk(bar.el, (n) => n.getAttribute("data-cell") && n.getAttribute("data-cell") !== "announcer");
  eq(cells.length, 8, "cell count");
  const ids = cells.map((c) => c.getAttribute("data-cell"));
  eq(ids, ["route", "mode", "queue", "spend", "persistence", "agents", "connection", "providers"], "cell order");
  ok(walk(bar.el, (n) => n.getAttribute("aria-live")).length === 1, "one live region");
});

await check("[T-UX-26] status bar: idle mode cell, active run cell, providers chip", () => {
  const { PF, bar } = mountStatusBar();

  bar.update({ mode: "swarm_convergence", surface: "overview", sub: "home", providers: { ready: 10, total: 10 } });
  let cells = walk(bar.el, (n) => n.getAttribute("data-cell") && n.getAttribute("data-cell") !== "announcer");
  let modeCell = cells.find((c) => c.getAttribute("data-cell") === "mode");
  ok(!!modeCell, "idle mode cell exists");
  ok(modeCell.textContent.includes("mode · swarm_convergence"), "idle mode text");
  eq(modeCell.getAttribute("href"), "#/work/swarm_convergence", "idle mode link");
  const providersCell = cells.find((c) => c.getAttribute("data-cell") === "providers");
  eq(providersCell.hidden, true, "providers chip hidden when healthy");

  bar.update({
    mode: "swarm_convergence",
    run: { id: "t-8f31", mode: "swarm_convergence", started_at: Date.now() / 1000 - 192, at: Date.now() }
  });
  cells = walk(bar.el, (n) => n.getAttribute("data-cell") && n.getAttribute("data-cell") !== "announcer");
  const runCell = cells.find((c) => c.getAttribute("data-cell") === "run");
  ok(!!runCell, "run cell replaces the mode cell");
  ok(runCell.textContent.startsWith("run · t-8f31"), "run cell text: " + runCell.textContent);
  eq(runCell.getAttribute("href"), "#/work/swarm_convergence?run=t-8f31", "run cell link");
  eq(cells.length, 8, "still eight cells with a run active");

  bar.update({ mode: "swarm_convergence", providers: { ready: 8, total: 10 } });
  cells = walk(bar.el, (n) => n.getAttribute("data-cell") && n.getAttribute("data-cell") !== "announcer");
  const chip = cells.find((c) => c.getAttribute("data-cell") === "providers");
  eq(chip.hidden, false, "providers chip shown when a route is missing");
  eq(chip.textContent, "providers 8/10", "chip names the count");
  eq(chip.getAttribute("href"), "#/settings/providers?tab=checks", "chip links to preflight");
});

/* ---- overview ----------------------------------------------------------- */
const TASKS = [
  { task_id: "t-0005", mode: "swarm_convergence", status: "running", started_at: Date.now() / 1000 - 120, cost_usd: 0.42 },
  { task_id: "t-0004", mode: "swarm_relay", status: "completed", started_at: Date.now() / 1000 - 900, finished_at: Date.now() / 1000 - 400, cost_usd: 1.18 },
  { task_id: "t-0003", mode: "swarm_solo", status: "failed", started_at: Date.now() / 1000 - 3000, finished_at: Date.now() / 1000 - 2900 },
  { task_id: "t-0002", mode: "swarm_convergence", status: "completed", started_at: Date.now() / 1000 - 9000, finished_at: Date.now() / 1000 - 8000, cost_usd: 0.5 },
  { task_id: "t-0001", mode: "swarm_sidekick", status: "completed", started_at: Date.now() / 1000 - 20000, finished_at: Date.now() / 1000 - 19000 }
];

async function mountOverview(overrides) {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-overview.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  host.ownerDocument = sandbox.document;
  const responses = Object.assign({
    "/health": { ok: true, data: { status: "ok", version: "9.10" }, at: Date.now() },
    "/queue/depth": { ok: true, data: { depth: 2, max_depth: 8 }, at: Date.now() },
    "/tasks": { ok: true, data: { tasks: TASKS }, at: Date.now() },
    "/review/queue?status=pending&page_size=1": { ok: true, data: { items: [{ id: "r1" }] }, at: Date.now() },
    "/agents": { ok: true, data: { agents: [{ id: "opencode", status: "ok" }, { id: "pi", status: "ok" }] }, at: Date.now() },
    "/settings/harness-status": { ok: true, data: { statuses: { opencode: { provider_id: "p1" }, pi: {} } }, at: Date.now() }
  }, overrides || {});
  const ctx = {
    doc: sandbox.document,
    dom: PF.dom,
    route: { surface: "overview", sub: "home" },
    navigate() {},
    api: { get: (path) => Promise.resolve(responses[path] || { ok: false, status: 404, data: null, at: Date.now() }) }
  };
  try { PF.surfaces.overview.mount(host, ctx); } catch (e) { console.error('MOUNT ERROR:', e && e.stack || e); throw e; }
  await new Promise((r) => setTimeout(r, 20));
  return { host, sandbox, PF };
}

await check("[T-UX-01] overview mounts exactly three regions and a 4-cell band", async () => {
  const { host } = await mountOverview();
  const sections = byClass(host, "pf-region");
  eq(sections.length, 3, "region count at rest");
  const keys = sections.map((s) => s.getAttribute("data-region"));
  eq(keys, ["situation", "runs", "next"], "region order");
  const band = byClass(host, "pf-band")[0];
  ok(!!band, "band exists");
  const cells = byClass(band, "pf-band__cell");
  eq(cells.length, 4, "run-critical band cells");
  const diagnostics = walk(host, (n) => n.getAttribute("data-testid") === "overview-diagnostics")[0];
  ok(!!diagnostics, "the diagnostics disclosure exists");
  eq(diagnostics.tagName, "DETAILS", "diagnostics is a native details element");
  eq(diagnostics.attributes.open === undefined || diagnostics.getAttribute("open") === null, true,
     "diagnostics starts collapsed");
});

await check("[T-UX-01] overview: runs region has six columns and five rows", async () => {
  const { host } = await mountOverview();
  const table = byTag(host, "table")[0];
  ok(!!table, "runs table exists");
  eq(byTag(table, "th").length, 6, "column count");
  eq(byTag(table, "tbody")[0].childNodes.length, 5, "row count");
});

await check("[T-UX-01] overview: next region has at most 3 actions and 2 notices", async () => {
  const { host } = await mountOverview();
  const next = byClass(host, "pf-region").find((r) => r.getAttribute("data-region") === "next");
  const buttons = byTag(next, "button");
  ok(buttons.length <= 3, "actions: " + buttons.length);
  const notices = byClass(next, "pf-notice");
  ok(notices.length <= 2, "notices: " + notices.length);
});

await check("[T-UX-01] overview: unknown values render —, never 0", async () => {
  const { host } = await mountOverview({
    "/settings/harness-status": { ok: false, status: 500, data: null, at: Date.now() },
    "/agents": { ok: false, status: 500, data: null, at: Date.now() }
  });
  const cells = byClass(host, "pf-band__cell");
  const providers = cells.find((c) => c.getAttribute("data-cell") === "providers");
  eq(providers.textContent.includes("—"), true, "providers unknown renders a dash");
  const storage = cells.find((c) => c.getAttribute("data-cell") === "storage");
  eq(storage.textContent.includes("—"), true, "storage unknown renders a dash");
  ok(!storage.textContent.includes("0"), "storage never renders 0");
});

/* ---- providers (Part 363) ---------------------------------------------- */
const STATUS_OK = {
  opencode: { provider_id: "p1", route_provider: "openrouter", route_model: "inkling:free",
              base_url: "https://openrouter.ai/api/v1", api_protocol: "openai-chat",
              enabled: true, bound: true, key_state: "present", key_source: "stored",
              schedulable: true, source: "workflow", declared: true },
  pi: { provider_id: "deepseek/deepseek-v4-flash", route_provider: "deepseek",
        route_model: "deepseek-v4-flash", base_url: "https://api.deepseek.com/v1",
        api_protocol: "openai-chat", enabled: true, bound: false, key_state: "missing",
        key_source: "none", schedulable: false, last_error: "key OPENROUTER_API_KEY is missing",
        source: "config", declared: true },
  omp: { provider_id: "", route_provider: "deepseek", route_model: "deepseek-v4-flash",
         base_url: "https://api.deepseek.com/v1", api_protocol: "openai-chat",
         enabled: false, bound: false, key_state: "none", key_source: "none",
         schedulable: false, last_error: "disabled by the operator",
         source: "config", declared: true }
};

const PROVIDER_RECORD = {
  id: "p1", provider: "openrouter", display_name: "OpenRouter Inkling",
  base_url: "https://openrouter.ai/api/v1", api_protocol: "openai-chat",
  api_key_env: "OPENROUTER_API_KEY", key_state: "present", key_source: "stored",
  key_required: true, model: "inkling:free",
  models: [{ id: "inkling:free", name: "Inkling" }], model_count: 1,
  source: "ui", updated_at: Date.now()
};

/* §363.18 — a record with two subsets and a labelled free id. */
const PROVIDER_SETS = {
  ...PROVIDER_RECORD, id: "p2", display_name: "Sets Relay",
  model: "flint-v1", model_count: 2, default_status: "ok",
  models: [{ id: "inkling:free", name: "Inkling (free)" },
           { id: "flint-v1", name: "Flint" }],
  curated: ["flint-v1"], curated_count: 1, curated_candidates: ["flint-v1"],
  free: ["flint-v1"], free_count: 1,
  free_candidates: ["flint-v1", "inkling:free"]
};

async function mountProviders(overrides) {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "components", "pf-providers.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  const responses = Object.assign({
    "/settings/harness-status": { ok: true, data: { statuses: STATUS_OK, routable: 1, total: 3, agent_mode: "http" }, at: Date.now() },
    "/settings/providers": { ok: true, data: { providers: [PROVIDER_RECORD], catalog: [], protocols: [
      { id: "openai-chat", label: "OpenAI Chat Completions" },
      { id: "openai-responses", label: "OpenAI Responses" },
      { id: "anthropic-messages", label: "Anthropic Messages" }
    ] }, at: Date.now() },
    "/settings/mappings": { ok: true, data: { mappings: { opencode: { provider_id: "p1", model_id: "inkling:free", enabled: true } } }, at: Date.now() },
    "/preflight": { ok: true, data: { checks: [{ check: "route:opencode", scope: "routing", result: "pass", reason: "—", action: "" }] }, at: Date.now() }
  }, overrides || {});
  const ctx = {
    doc: sandbox.document,
    dom: PF.dom,
    route: { surface: "settings", sub: "providers", query: {} },
    navigate() {},
    api: {
      get: (path) => Promise.resolve(responses[path] || { ok: false, status: 404, data: null, at: Date.now() }),
      post: () => Promise.resolve({ ok: true, data: {} }),
      request: () => Promise.resolve({ ok: true, data: {} })
    }
  };
  const component = PF.components.providers.create({ ctx, host, route: ctx.route });
  await new Promise((r) => setTimeout(r, 10));
  return { PF, host, ctx, component };
}

function tabByText(host, label) {
  return byClass(host, "pf-tab").filter((node) => node.textContent.trim() === label)[0];
}

await check("[T-RT-02] providers: a record shows a key presence dot and words, never a value", async () => {
  const { host } = await mountProviders();
  const cards = byClass(host, "pf-provider-card");
  eq(cards.length, 1, "one provider record");
  const key = byClass(cards[0], "pf-provider-card__key")[0];
  ok(!!key, "key state is a fact on the card");
  eq(key.getAttribute("data-health"), "ok", "a stored key carries an ok ring");
  ok(key.textContent.includes("present"), "the key word renders");
  ok(!!byClass(cards[0], "pf-dot")[0], "the key has a dot");
  eq(walk(host, (n) => n.tagName === "INPUT" && n.getAttribute("type") === "password").length, 0,
     "no key value is rendered at rest");
  ok(byText(cards[0], "Edit").length && byText(cards[0], "Delete").length, "edit and delete are present");
});

await check("[T-RT-03] providers: the add form has a write-only key field and both modes", async () => {
  const { host } = await mountProviders();
  click(byText(host, "Add provider")[0]);
  const form = byClass(host, "pf-form")[0];
  ok(!!form, "the form opens");
  const passwords = walk(form, (n) => n.tagName === "INPUT" && n.getAttribute("type") === "password");
  eq(passwords.length, 1, "exactly one secret input");
  eq(passwords[0].getAttribute("autocomplete"), "new-password", "browser autofill is refused");
  ok(form.textContent.includes("Third-party provider"), "catalog mode is visible");
  ok(form.textContent.includes("Custom model API"), "custom mode is visible");
  ok(byText(form, "Show").length === 1, "the key can be revealed while typing");
});

await check("[T-RT-04] providers: custom mode exposes fetch, filter, free-only and model rows", async () => {
  const { host } = await mountProviders();
  click(byText(host, "Add provider")[0]);
  click(byText(host, "Custom model API")[0]);
  const form = byClass(host, "pf-form")[0];
  ok(form.textContent.includes("Fetch available models"), "the endpoint can be tested");
  ok(form.textContent.includes("Free only"), "the free filter is present");
  ok(byText(form, "Restore defaults").length === 1, "a fetched list can be restored");
  ok(byText(form, "Add model").length === 1, "a model can be added by hand");
});

await check("[T-RT-05] providers: routing binds one harness with provider, model, key and state", async () => {
  const { host } = await mountProviders();
  click(tabByText(host, "Routing"), {});
  const table = byTag(host, "table")[0];
  eq(byTag(table, "th").length, 6, "six columns");
  const row = walk(host, (n) => n.getAttribute && n.getAttribute("data-testid") === "routing-row")[0];
  ok(!!row, "a harness row exists");
  eq(byTag(row, "select").length, 1, "provider select");
  eq(walk(row, (n) => n.tagName === "INPUT" && n.getAttribute("type") === "text").length, 1, "model input");
  ok(byText(row, "Save").length === 1, "the row saves");
  ok(byText(row, "Unbind").length === 1, "the row can unbind");
  ok(/ready|blocked/i.test(row.textContent), "the state word renders");
});

await check("[T-RT-06] providers: checks render a result word and an action", async () => {
  const { host } = await mountProviders();
  click(tabByText(host, "Checks"), {});
  const table = byTag(host, "table")[0];
  eq(byTag(table, "th").length, 5, "five columns");
  ok(table.textContent.includes("pass"), "result word renders");
});

await check("[T-RT-06b] providers: a record shows its sets and sets the default from a select", async () => {
  const calls = [];
  const { host, ctx } = await mountProviders({
    "/settings/providers": { ok: true, data: { providers: [PROVIDER_SETS], catalog: [], protocols: [] }, at: Date.now() }
  });
  const post = ctx.api.request;
  ctx.api.request = (method, path, body) => {
    calls.push({ method, path, body });
    return post(method, path, body);
  };
  const card = byClass(host, "pf-provider-card")[0];
  ok(!!card, "the record renders");
  const sets = byClass(card, "pf-model-set");
  eq(sets.length, 2, "one block per set");
  eq(sets.map((s) => s.getAttribute("data-set")), ["free", "curated"], "free then curated");
  ok(card.textContent.includes("flint-v1"), "the curated set is displayed");
  const selects = walk(card, (n) => n.getAttribute && n.getAttribute("data-testid") === "model-set-select");
  eq(selects.length, 2, "a select per set");
  eq(walk(selects[0], (n) => n.tagName === "OPTION").length, 3, "placeholder + two free candidates");
  // Choosing a candidate writes the default through the record route.
  selects[1].value = "flint-v1";
  selects[1].dispatch("change");
  await new Promise((r) => setTimeout(r, 10));
  eq(calls.length, 1, "one write");
  eq(calls[0].method, "POST", "the default is a POST");
  eq(calls[0].path, "/settings/providers/p2/default", "the default route");
  eq(calls[0].body, { model: "flint-v1" }, "the chosen model is written");
});

await check("[T-RT-06c] providers: the saved-list editor ticks, counts and marks the sets", async () => {
  const calls = [];
  const { host, ctx } = await mountProviders({
    "/settings/providers": { ok: true, data: { providers: [PROVIDER_SETS], catalog: [], protocols: [] }, at: Date.now() }
  });
  const post = ctx.api.request;
  ctx.api.request = (method, path, body) => {
    calls.push({ method, path, body });
    return post(method, path, body);
  };
  click(byText(byClass(host, "pf-provider-card")[0], "Edit")[0]);
  const editor = walk(host, (n) => n.getAttribute && n.getAttribute("data-testid") === "model-selection")[0];
  ok(!!editor, "the editor opens on edit");
  const count = walk(editor, (n) => n.getAttribute && n.getAttribute("data-testid") === "selection-count")[0];
  eq(count.textContent, "2 of 2 shown", "the filter states shown/total");
  eq(byClass(editor, "pf-sel-row").length, 2, "a row per saved model");
  eq(walk(editor, (n) => n.tagName === "INPUT" && n.getAttribute("type") === "checkbox").length, 2,
     "a tick box per saved model");
  ["Curated", "Free", "Unmark", "All"].forEach((label) => {
    ok(byText(editor, label).length === 1, label + " action exists");
  });
  const row = byClass(editor, "pf-sel-row").filter((n) => n.getAttribute("data-model") === "inkling:free")[0];
  eq(byClass(row, "pf-chip").length, 0, "an unmarked model carries no set chip");
  const defaultRow = byClass(editor, "pf-sel-row").filter((n) => n.getAttribute("data-model") === "flint-v1")[0];
  eq(byClass(defaultRow, "pf-chip").map((n) => n.textContent), ["curated", "free", "default"],
     "a marked model names all three facts");
  const box = walk(row, (n) => n.tagName === "INPUT")[0];
  box.checked = true;
  box.dispatch("change");
  click(byText(editor, "Free")[0]);
  await new Promise((r) => setTimeout(r, 10));
  eq(calls.length, 1, "one write");
  eq(calls[0].path, "/settings/providers/p2/selection", "the selection route");
  // Curated and free are separate writes to the same record.
  eq(calls[0].body.free, ["flint-v1", "inkling:free"], "the ticked model joins the free set");
  ok(!("curated" in calls[0].body), "the curated set is untouched by a free write");
});

await check("[T-RT-07] settings mounts the providers section", async () => {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "components", "pf-providers.js"),
    join(FRONT, "surfaces", "surface-settings.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  const ctx = {
    doc: sandbox.document,
    dom: PF.dom,
    route: { surface: "settings", sub: "providers", query: {} },
    navigate() {},
    api: {
      get: (path) => Promise.resolve(path === "/settings/harness-status"
        ? { ok: true, data: { statuses: STATUS_OK, routable: 1, total: 3 }, at: Date.now() }
        : path === "/settings/providers"
          ? { ok: true, data: { providers: [PROVIDER_RECORD], catalog: [], protocols: [] }, at: Date.now() }
          : { ok: false, status: 404, data: null, at: Date.now() }),
      post: () => Promise.resolve({ ok: true, data: {} }),
      request: () => Promise.resolve({ ok: true, data: {} })
    }
  };
  PF.surfaces.settings.mount(host, ctx);
  await new Promise((r) => setTimeout(r, 20));
  ok(byClass(host, "pf-providers__tabs").length >= 1, "providers tab control mounted");
  ok(byClass(host, "pf-region").some((r) => r.getAttribute("data-region") === "provider-records"), "provider region mounted");
});

/* ---- ingest (Part 349 §349.8, §349.7.2) --------------------------------- */
async function mountIngest() {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "components", "pf-stage-strip.js"),
    join(FRONT, "components", "pf-ingest.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  const ctx = {
    doc: sandbox.document,
    dom: PF.dom,
    route: { surface: "sources", sub: "add" },
    navigate() {},
    api: {
      get: () => Promise.resolve({ ok: true, data: {}, at: Date.now() }),
      post: () => Promise.resolve({ ok: true, data: { id: "s-1" }, at: Date.now() })
    }
  };
  const calls = [];
  const post = ctx.api.post;
  ctx.api.post = (path, body) => { calls.push(path); return post(path, body); };
  const controller = PF.components.ingest.mount(host, ctx);
  await new Promise((r) => setTimeout(r, 0));
  return { PF, host, ctx, controller, calls };
}

function inputByTestId(root, id) {
  return walk(root, (n) => n.getAttribute("data-testid") === id)[0];
}

await check("[T-UX-11] ingest: three stages, four lanes, stage 1 current", async () => {
  const { host } = await mountIngest();
  const stages = byClass(host, "pf-stage");
  eq(stages.length, 3, "three stages");
  eq(stages[0].getAttribute("aria-current"), "step", "stage 1 is current");
  const lanes = byClass(host, "pf-lanes")[0].childNodes.filter((n) => n.tagName === "BUTTON");
  eq(lanes.length, 4, "four lanes");
});

await check("[T-UX-09] ingest: a pasted list stages, dedupes, and moves to stage 2", async () => {
  const { host } = await mountIngest();
  click(byText(host, "Links")[0]);
  const area = inputByTestId(host, "ingest-links");
  ok(!!area, "links textarea");
  area.value = "https://a.example/x\nhttps://a.example/x\nhttps://b.example/y";
  area.dispatch("input");
  click(byText(host, "Stage links")[0]);
  const stages = byClass(host, "pf-stage");
  eq(stages[1].getAttribute("aria-current"), "step", "stage 2 is current");
  ok(host.textContent.includes("2 links staged"), "two links staged: " + host.textContent.slice(0, 160));
  ok(host.textContent.includes("1 duplicate skipped"), "duplicate reported");
});

await check("[T-UX-09] ingest: a batch over 50 is refused with the cap named", async () => {
  const { host } = await mountIngest();
  click(byText(host, "Links")[0]);
  const area = inputByTestId(host, "ingest-links");
  area.value = Array.from({ length: 51 }, (_, i) => `https://e.example/${i}`).join("\n");
  area.dispatch("input");
  click(byText(host, "Stage links")[0]);
  ok(host.textContent.includes("50 links per batch"), "cap named in the error");
  ok(host.textContent.includes("50 links staged"), "50 staged, the 51st refused");
});

await check("[T-UX-10] ingest: an oversize file is refused before any request", async () => {
  const { host, calls, controller } = await mountIngest();
  const input = inputByTestId(host, "ingest-file");
  input.files = [{ name: "huge.pdf", size: 99 * 1024 * 1024 }];
  input.dispatch("change");
  ok(host.textContent.includes("the limit is"), "the limit is named: " + host.textContent.slice(0, 200));
  eq(calls.length, 0, "nothing was sent");
  eq(controller.stagedIds().length, 0, "nothing was stored");
});

await check("[T-UX-11] ingest: staging does not clear the box or drop the strip", async () => {
  const { host } = await mountIngest();
  click(byText(host, "Links")[0]);
  const area = inputByTestId(host, "ingest-links");
  area.value = "https://a.example/x\nhttps://b.example/y";
  area.dispatch("input");
  click(byText(host, "Stage links")[0]);
  eq(inputByTestId(host, "ingest-links").value, "https://a.example/x\nhttps://b.example/y", "the draft is kept");
  eq(byClass(host, "pf-stage").length, 3, "the strip is still mounted");
});

/* ---- review queue (Part 351 §351.3) ------------------------------------- */
const REVIEW_ITEMS = [
  { id: "r-1", agent: "agent-3", invariants: [{ invariant_id: "INV-1", passed: true }], age_seconds: 240, risk: "low", requested: "approve", kind: "draft" },
  { id: "r-2", agent: "agent-3", invariants: [{ invariant_id: "INV-4681", passed: false }], age_seconds: 780, risk: "high", requested: "reject", kind: "draft" },
  { id: "r-3", agent: "agent-7", invariants: [], age_seconds: 30, risk: "medium", requested: "approve", kind: "diff" }
];

async function mountReview() {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-review.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  const calls = [];
  const ctx = {
    doc: sandbox.document,
    dom: PF.dom,
    route: { surface: "review", sub: "queue", query: {} },
    navigate() {},
    api: {
      get: (path) => Promise.resolve(path.indexOf("/review/queue") === 0
        ? { ok: true, data: { items: REVIEW_ITEMS }, at: Date.now() }
        : { ok: true, data: {}, at: Date.now() }),
      post: () => Promise.resolve({ ok: true, data: {} }),
      request: (method, path, body) => { calls.push({ method, path, body }); return Promise.resolve({ ok: true, data: {} }); }
    }
  };
  const controller = PF.surfaces.review.mount(host, ctx);
  await new Promise((r) => setTimeout(r, 10));
  return { host, ctx, controller, calls };
}

await check("[T-UX-27] review: six data columns and a non-column gutter", async () => {
  const { host } = await mountReview();
  const table = byTag(host, "table")[0];
  ok(!!table, "queue table exists");
  const ths = byTag(table, "th");
  eq(ths.length, 7, "gutter + six data columns");
  eq(byTag(ths[0], "input").length, 1, "select-all lives in the gutter");
  eq(byTag(table, "tbody")[0].childNodes.length, 3, "three rows");
});

await check("[T-UX-32] review: a selection is counted, confirmed, and sent as one intent", async () => {
  const { host, calls } = await mountReview();
  const rowBox = walk(byTag(host, "tbody")[0], (n) => n.tagName === "INPUT" && n.getAttribute("type") === "checkbox")[0];
  rowBox.checked = true;
  rowBox.dispatch("change");
  ok(host.textContent.includes("1 selected"), "selection counted");
  click(byText(host, "Approve 1")[0]);
  ok(host.textContent.includes("approve 1 item?"), "confirmation names the count");
  click(byText(host, "Confirm")[0]);
  await new Promise((r) => setTimeout(r, 5));
  eq(calls.length, 1, "one request");
  eq(calls[0].path, "/review/bulk", "bulk route for a selection");
  eq(calls[0].body.ids, ["r-1"], "the selected id");
  ok(host.textContent.includes("No items pending review.") === false, "remaining rows stay");
});

/* ---- event ledger (Part 350 §350.7) ------------------------------------- */
await check("[T-UX-33] event ledger: newest first, five fields, capped", () => {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-work.js")
  ]);
  const rows = sandbox.PF.surfaces.work.ledgerRows([
    { at: "2026-11-02T01:00:00Z", type: "run", level: "info", message: "started", task_id: "t-1" },
    { at: "2026-11-02T01:01:00Z", type: "route", level: "warn", message: "no key", agent: "pi" },
    { at: "2026-11-02T01:02:00Z", type: "verify", level: "error", message: "check failed", task_id: "t-1" }
  ]);
  eq(rows.length, 3, "three rows");
  eq(rows[0].kind, "verify", "newest first");
  eq(rows[0].severity, "error", "level maps to a severity word");
  eq(rows[0].time.length > 0, true, "time is formatted");
  eq(rows[1].ref, "pi", "ref falls back to the agent");
  eq(sandbox.PF.surfaces.work.ledgerRows([1, 2, 3], 2).length, 2, "cap applies");
});

/* ---- help register (Part 350 §350.3, Part 355) ------------------------- */
await check("[T-UX-21] help: thirteen topics, each with a spec reference", () => {
  const sandbox = makeSandbox();
  load(sandbox, [join(FRONT, "shell", "pf-dom.js"), join(FRONT, "shell", "pf-help-drawer.js")]);
  const topics = sandbox.PF.help.contributions();
  eq(topics.length, 13, "thirteen topics");
  const ids = topics.map((t) => t.topic);
  ["help-numbers", "help-providers", "help-routing", "help-preflight", "help-sources", "help-patterns", "help-density", "help-advanced"].forEach((id) => {
    ok(ids.indexOf(id) >= 0, "missing " + id);
  });
  topics.forEach((t) => {
    ok(/^PART \d+/.test(t.ref || ""), t.topic + " has a spec ref");
    ok(Array.isArray(t.body) && t.body.length > 0, t.topic + " has a body");
  });
});

/* ---- settings section control (Part 355 §355.4) ------------------------ */
await check("[T-UX-34] settings: six-section control writes the route", async () => {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-settings.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  const calls = [];
  const ctx = {
    doc: sandbox.document, dom: PF.dom,
    route: { surface: "settings", sub: "appearance", query: {} },
    navigate: (surface, sub) => calls.push([surface, sub]),
    api: { get: () => Promise.resolve({ ok: false, status: 404, data: null, at: Date.now() }) }
  };
  PF.surfaces.settings.mount(host, ctx);
  await new Promise((r) => setTimeout(r, 0));
  const tabs = byClass(host, "pf-set-scope__item");
  eq(tabs.length, 6, "six sections");
  eq(tabs[0].getAttribute("data-section"), "appearance", "order starts at appearance");
  const providers = tabs.filter((n) => n.getAttribute("data-section") === "providers")[0];
  click(providers);
  eq(calls[0], ["settings", "providers"], "control writes the route");
});

await check("[T-UX-20] overview: absent configuration renders the same structure", async () => {
  const fail = { ok: false, status: 404, data: null, at: Date.now() };
  const { host } = await mountOverview({
    "/health": fail, "/queue/depth": fail, "/tasks": fail,
    "/review/queue?status=pending&page_size=1": fail, "/agents": fail, "/settings/harness-status": fail
  });
  eq(byClass(host, "pf-region").length, 3, "three regions without config");
  eq(byClass(byClass(host, "pf-band")[0], "pf-band__cell").length, 4, "four run facts without config");
});


/* ---- Part 362 §362.12 — the observability board ------------------------- */
const OBS = {
  measured_at: Date.now() / 1000,
  window_minutes: 1440,
  bucket_minutes: 60,
  totals: { runs: 2, running: 0, failed: 0, interrupted: 1, events: 3,
            artefacts: 1, artefact_bytes: 602, phases: 4 },
  flow: [
    { key: "INGESTION", label: "Ingest", total: 1, completed: 1, tone: "ok" },
    { key: "GENERATE", label: "Generate", total: 1, completed: 1, tone: "ok" },
    { key: "VERIFY", label: "Verify", total: 1, completed: 1, tone: "ok" },
    { key: "FINAL", label: "Publish", total: 1, completed: 1, tone: "ok" }
  ],
  buckets: [
    { minute: 0, total: 0, ok: 0, warn: 0, fail: 0, info: 0 },
    { minute: 1, total: 3, ok: 1, warn: 1, fail: 0, info: 1 }
  ],
  bucket_start: new Date(Date.now() - 2 * 3600 * 1000).toISOString(),
  events: [
    { task_id: "t-0003", at: new Date().toISOString(), severity: "warn",
      kind: "run_finished", message: "status=interrupted", ref: "t-0003",
      href: "#/work/swarm_convergence?run=t-0003" },
    { task_id: "t-0002", at: new Date().toISOString(), severity: "ok",
      kind: "run_finished", message: "status=completed", ref: "t-0002",
      href: "#/work/swarm_convergence?run=t-0002" },
    { task_id: "t-0002", at: new Date().toISOString(), severity: "info",
      kind: "run_started", message: "mode=swarm_convergence", ref: "t-0002",
      href: "#/work/swarm_convergence?run=t-0002" }
  ],
  jobs: [
    { task_id: "t-0003", mode: "swarm_convergence", status: "interrupted", phases: 2,
      completed: 2, duration_ms: 24000, cost_usd: 0.0001, has_result: true,
      href: "#/work/swarm_convergence?run=t-0003" }
  ],
  artefacts: [
    { path: "final/stage_output.md", name: "stage_output.md", kind: "final",
      bytes: 602, added_at: new Date().toISOString(), task_id: "t-0003",
      href: "#/work/swarm_convergence?run=t-0003" }
  ],
  checks: [
    { label: "Failed runs", tone: "ok", mark: "[ok]", meta: "0 of 2" },
    { label: "Interrupted runs", tone: "warn", mark: "[warn]", meta: "1 recorded" }
  ]
};

async function mountActivity() {
  const sandbox = makeSandbox();
  load(sandbox, [
    join(FRONT, "shell", "pf-dom.js"),
    join(FRONT, "surfaces", "surface-kit.js"),
    join(FRONT, "surfaces", "surface-overview.js")
  ]);
  const PF = sandbox.PF;
  const host = sandbox.document.createElement("main");
  host.ownerDocument = sandbox.document;
  const responses = {
    "/health": { ok: true, data: { status: "ok", version: "9.10" }, at: Date.now() },
    "/queue/depth": { ok: true, data: { depth: 0, max_depth: 100 }, at: Date.now() },
    "/tasks": { ok: true, data: { tasks: TASKS }, at: Date.now() },
    "/review/queue?status=pending&page_size=200": { ok: true, data: { items: [], total: 0 }, at: Date.now() },
    "/agents": { ok: true, data: { agents: [] }, at: Date.now() },
    "/settings/harness-status": { ok: true, data: { statuses: {} }, at: Date.now() },
    "/cost/summary?window=today": { ok: true, data: { total_usd: 0 }, at: Date.now() },
    "/system/storage": { ok: true, data: { total_bytes: 0 }, at: Date.now() },
    "/observability?limit=200&window_minutes=1440&bucket_minutes=60": { ok: true, data: OBS, at: Date.now() }
  };
  const ctx = {
    doc: sandbox.document,
    dom: PF.dom,
    route: { surface: "overview", sub: "activity" },
    navigate() {},
    api: { get: (path) => Promise.resolve(responses[path] || { ok: false, status: 404, data: null, at: Date.now() }) }
  };
  PF.surfaces.overview.mount(host, ctx);
  await new Promise((r) => setTimeout(r, 40));
  return { host, PF };
}

await check("[T-UX-51] Activity renders the observability board", async () => {
  const { host } = await mountActivity();
  const regions = byClass(host, "pf-region").map((r) => r.getAttribute("data-region"));
  for (const key of ["obs-flow", "obs-timeline", "obs-jobs", "obs-ledger", "obs-checks", "obs-artefacts"]) {
    ok(regions.includes(key), "region " + key);
  }
  eq(byClass(host, "pf-flow__stage").length, 4, "four flow stages");
  ok(byClass(host, "pf-timeline-bars").length === 1, "one timeline");
  ok(byClass(host, "pf-ledger__row").length === 3, "three ledger rows");
  ok(byClass(host, "pf-health__row").length >= 2, "health rows");
});

await check("[T-UX-50] interrupted is not failed in the Activity band", async () => {
  const { host } = await mountActivity();
  const failed = byClass(host, "pf-band__cell").find((c) => c.textContent.startsWith("failed"));
  const interrupted = byClass(host, "pf-band__cell").find((c) => c.textContent.startsWith("interrupted"));
  eq(failed.textContent.includes("0"), true, "failed is zero");
  eq(interrupted.textContent.includes("1"), true, "interrupted is one");
});

/* ---- QA RC P2: accessibility semantics and discoverable text -------------- */
await check("[C-01] the shared sub-nav is a tab set with a selected tab", async () => {
  const { host } = await mountOverview();
  const subnav = byClass(host, "pf-subnav")[0];
  ok(!!subnav, "a sub-nav is mounted");
  const list = walk(subnav, (n) => n.getAttribute("role") === "tablist")[0];
  ok(!!list, "the sub-nav contains a tablist");
  const tabs = byClass(list, "pf-tab");
  ok(tabs.length >= 2, "the tab set has tabs");
  tabs.forEach((tab) => {
    eq(tab.getAttribute("role"), "tab", "every sub-nav control is a tab");
    ok(["true", "false"].includes(tab.getAttribute("aria-selected")),
       "every tab states aria-selected");
  });
  eq(tabs.filter((tab) => tab.getAttribute("aria-selected") === "true").length, 1,
     "exactly one tab is selected");
});

await check("[C-02] ingest file inputs have programmatic names", async () => {
  const files = await mountIngest();
  const file = inputByTestId(files.host, "ingest-file");
  ok(!!file && !!file.getAttribute("aria-label"), "the file input is named");
  const links = await mountIngest();
  click(byText(links.host, "Links")[0]);
  const reading = inputByTestId(links.host, "ingest-reading-list");
  ok(!!reading && !!reading.getAttribute("aria-label"), "the reading-list input is named");
});

await check("[C-06] a provider card meta line carries its full text in title", async () => {
  const { host } = await mountProviders();
  const meta = byClass(host, "pf-provider-card__meta")[0];
  ok(!!meta, "the provider card has a meta line");
  const title = meta.getAttribute("title");
  ok(!!title, "the meta line has a title");
  eq(title, meta.textContent, "the title is the full untruncated text");
});

/* ---- report ------------------------------------------------------------- */
const failed = results.filter((r) => !r.ok);
for (const f of failed) console.error(`FAIL ${f.name}\n     ${f.error}`);
console.log(`${results.length - failed.length}/${results.length} UI smoke assertions passed`);
process.exit(failed.length === 0 ? 0 : 1);
