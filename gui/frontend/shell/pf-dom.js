/* PeerForge Adverge — Part 341 §341.17.1 — safe DOM primitives.
 *
 * Loaded as a CLASSIC script (Part 15 loads classic <script> tags; §341.4.3
 * keeps that loader contract). Everything the shell and the surfaces write
 * into the document goes through this module, so two invariants become
 * mechanically checkable instead of aspirational:
 *
 *   INV-5028  no untrusted value is ever assigned to innerHTML, and there is
 *             no eval / new Function anywhere in the frontend.
 *
 * `h()` refuses a tag or attribute that can execute, and refuses to accept an
 * `innerHTML` / `outerHTML` / `on*` attribute at all. Callers that need an
 * event use on().
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  var TAG_RE = /^[a-z][a-z0-9-]*$/;
  var ATTR_RE = /^[a-z][a-z0-9:_-]*$/;
  var FORBIDDEN_ATTR = /^(innerhtml|outerhtml|on[a-z]+)$/;
  var FORBIDDEN_TAG = /^(script|iframe|object|embed|link|meta|base|form)$/;
  var SAFE_URL = /^(?:#|\/(?!\/)|https?:\/\/)/i;

  function isNode(value) {
    return !!value && typeof value === "object" && typeof value.nodeType === "number";
  }

  function text(value) {
    return value === null || value === undefined ? "" : String(value);
  }

  /* Count agreement. Every surface that writes "N things" asks this one rule,
   * so a count of one never renders a plural: exactly one takes the singular,
   * zero and every other count take the plural. It lives beside text() because
   * it is a text primitive, not a surface's private convention. */
  function plural(n, one, many) {
    return Number(n) === 1 ? one : many;
  }

  /* Create an element. `attrs` keys are plain attributes, with three aliases:
   *   text     -> textContent (never parsed as markup)
   *   cls      -> className
   *   dataset  -> {k: v} mapped to data-k
   * Any value that is null/undefined/false is skipped, so callers can pass
   * conditional attributes without building strings.
   */
  function h(doc, tag, attrs, children) {
    if (typeof tag !== "string" || !TAG_RE.test(tag)) {
      throw new TypeError("PF.dom.h: unsafe tag " + JSON.stringify(tag));
    }
    if (FORBIDDEN_TAG.test(tag)) {
      throw new Error("PF.dom.h: tag <" + tag + "> is forbidden in the shell");
    }
    var node = doc.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        var value = attrs[key];
        if (value === null || value === undefined || value === false) return;
        var lower = key.toLowerCase();
        if (key === "text") { node.textContent = text(value); return; }
        if (key === "cls") { node.className = text(value); return; }
        if (lower === "style") {
          /* CSP forbids a style *attribute*; the CSSOM property path is the
           * supported way to set an element's own layout. The DOM stub used by
           * the node harness has no `style` object, so it keeps the attribute
           * path there and never runs under a browser CSP. */
          if (node.style) node.style.cssText = text(value);
          else node.setAttribute("style", text(value));
          return;
        }
        if (key === "dataset") {
          Object.keys(value).forEach(function (k) {
            node.setAttribute("data-" + k, text(value[k]));
          });
          return;
        }
        if (FORBIDDEN_ATTR.test(lower)) {
          throw new Error("PF.dom.h: attribute " + key + " is forbidden; use PF.dom.on()/setText()");
        }
        if (!ATTR_RE.test(lower)) {
          throw new Error("PF.dom.h: malformed attribute name " + JSON.stringify(key));
        }
        node.setAttribute(lower, value === true ? "" : text(value));
      });
    }
    append(node, children);
    return node;
  }

  function append(parent, children) {
    if (children === null || children === undefined || children === false) return parent;
    if (Array.isArray(children)) {
      children.forEach(function (child) { append(parent, child); });
      return parent;
    }
    if (isNode(children)) { parent.appendChild(children); return parent; }
    parent.appendChild(parent.ownerDocument.createTextNode(text(children)));
    return parent;
  }

  function clear(node) {
    while (node && node.firstChild) node.removeChild(node.firstChild);
    return node;
  }

  /* Commit a subtree in one operation so the browser never paints a partial
   * state (§341.9.2: no intermediate layout the user can see or tab into). */
  function mount(host, children) {
    if (!host) throw new Error("PF.dom.mount: no host node");
    var doc = host.ownerDocument;
    var frag = doc.createDocumentFragment();
    var holder = doc.createElement("div");
    append(holder, children);
    while (holder.firstChild) frag.appendChild(holder.firstChild);
    clear(host);
    host.appendChild(frag);
    return host;
  }

  function setText(node, value) {
    if (!node) return null;
    node.textContent = text(value);
    return node;
  }

  function on(node, type, handler, options) {
    if (!node || typeof handler !== "function") {
      throw new TypeError("PF.dom.on: node and handler are required");
    }
    node.addEventListener(type, handler, options || false);
    return function off() { node.removeEventListener(type, handler, options || false); };
  }

  function qs(root, selector) {
    return root ? root.querySelector(selector) : null;
  }

  function qsa(root, selector) {
    return root ? Array.prototype.slice.call(root.querySelectorAll(selector)) : [];
  }

  /* Only allow same-document, same-origin-path, or absolute http(s) targets.
   * Anything else (javascript:, data:, vbscript:, protocol-relative) is
   * rejected rather than sanitised. */
  function safeHref(url) {
    if (typeof url !== "string") return null;
    var value = url.trim();
    if (!value) return null;
    return SAFE_URL.test(value) ? value : null;
  }

  function link(doc, url, label) {
    var href = safeHref(url);
    if (href === null) {
      return h(doc, "span", { cls: "pf-link-disabled", text: label });
    }
    var external = /^https?:/i.test(href);
    var attrs = { href: href, text: label };
    if (external) { attrs.rel = "noopener noreferrer"; attrs.target = "_blank"; }
    return h(doc, "a", attrs);
  }

  /* Part 347 §347.4 — one hint per control.
   *
   * The sentence lives on `data-hint` and is rendered by the shell's single
   * popover, so no per-control node is created and no layout shifts. The same
   * sentence is mirrored into one shared visually-hidden element referenced by
   * `aria-describedby`, which is what makes a hint reachable without a pointer
   * event (a hover-only affordance is forbidden by §341.3).
   *
   * The 80-character ceiling is enforced here rather than in review: a hint
   * that needs more than one sentence is a Help topic, not a hint.
   */
  var HINT_NODE_ID = "pf-hint-text";
  var HINT_MAX = 80;

  function hint(node, message) {
    if (!node) throw new TypeError("PF.dom.hint: a node is required");
    if (typeof message !== "string" || !message) return node;
    if (message.length > HINT_MAX) {
      throw new RangeError("PF.dom.hint: hint exceeds " + HINT_MAX + " characters: " + message);
    }
    node.setAttribute("data-hint", message);
    node.setAttribute("aria-describedby", HINT_NODE_ID);
    return node;
  }

  PF.dom = {
    h: h,
    append: append,
    clear: clear,
    mount: mount,
    setText: setText,
    on: on,
    qs: qs,
    qsa: qsa,
    safeHref: safeHref,
    link: link,
    text: text,
    plural: plural,
    isNode: isNode,
    hint: hint,
    HINT_NODE_ID: HINT_NODE_ID,
    HINT_MAX: HINT_MAX
  };
})(typeof window !== "undefined" ? window : globalThis);

/* pf-dialog.js — the in-app confirmation/prompt primitive.
 *
 * `window.confirm` / `alert` / `prompt` are browser chrome, not page DOM: they
 * block the event loop, cannot carry a product label or evidence, cannot be
 * styled, and are suppressed by the browser after repeated use. This module
 * provides the same three intents as a Promise over one <dialog> element.
 *
 *   PF.dialog.confirm({title, body, confirmLabel, cancelLabel, danger})
 *     -> Promise<boolean>
 *   PF.dialog.prompt({title, body, label, value, confirmLabel, cancelLabel})
 *     -> Promise<string|null>
 *   PF.dialog.alert({title, body, confirmLabel})
 *     -> Promise<void>
 *
 * The dialog owns focus (`showModal`), Escape is a cancel, and the destructive
 * default focuses Cancel rather than Confirm.
 */
(function () {
  "use strict";

  var PF = window.PF || (window.PF = {});
  if (PF.dialog) { return; }

  var active = null;

  function node(tag, cls, text) {
    var el = document.createElement(tag);
    if (cls) { el.className = cls; }
    if (text != null) { el.textContent = String(text); }
    return el;
  }

  function close(dialog, value) {
    try { dialog.close(value); } catch (ignored) {
      dialog.remove();
      active = null;
    }
  }

  function open(options) {
    var opts = options || {};
    if (active) { close(active, "cancel"); }
    return new Promise(function (resolve) {
      var dialog = node("dialog", "pf-dialog");
      var form = node("form", "pf-dialog__form");
      form.method = "dialog";
      var titleId = "pf-dialog-title";
      var bodyId = "pf-dialog-body";
      dialog.setAttribute("aria-labelledby", titleId);
      if (opts.body) { dialog.setAttribute("aria-describedby", bodyId); }

      var title = node("h2", "pf-dialog__title", opts.title || "Confirm");
      title.setAttribute("id", titleId);
      form.appendChild(title);

      if (opts.body) {
        var body = node("p", "pf-dialog__body", opts.body);
        body.setAttribute("id", bodyId);
        form.appendChild(body);
      }

      var input = null;
      if (opts.input) {
        var label = node("label", "pf-dialog__label", opts.label || "Value");
        input = node("input", "pf-input");
        input.type = "text";
        input.value = opts.value || "";
        input.required = opts.required !== false;
        label.appendChild(input);
        form.appendChild(label);
      }

      var actions = node("div", "pf-dialog__actions");
      var cancel = node("button", "pf-btn pf-btn--ghost", opts.cancelLabel || "Cancel");
      cancel.type = "submit";
      cancel.value = "cancel";
      cancel.setAttribute("formnovalidate", "");
      var confirm = node("button", "pf-btn " + (opts.danger ? "pf-btn--danger" : "pf-btn--primary"),
        opts.confirmLabel || "Confirm");
      confirm.type = "submit";
      confirm.value = "confirm";
      if (!opts.single) { actions.appendChild(cancel); }
      actions.appendChild(confirm);
      form.appendChild(actions);
      dialog.appendChild(form);

      dialog.addEventListener("cancel", function (event) {
        event.preventDefault();
        close(dialog, "cancel");
      });
      dialog.addEventListener("close", function () {
        var confirmed = dialog.returnValue === "confirm";
        var value = null;
        if (confirmed) {
          value = input ? String(input.value || "") : true;
        }
        dialog.remove();
        active = null;
        resolve(value);
      });

      document.body.appendChild(dialog);
      active = dialog;
      if (typeof dialog.showModal === "function") {
        dialog.showModal();
      } else {
        dialog.setAttribute("open", "");
      }
      if (input) {
        input.focus();
        if (input.select) { input.select(); }
      } else if (opts.danger && cancel.focus) {
        cancel.focus();
      } else if (confirm.focus) {
        confirm.focus();
      }
    });
  }

  PF.dialog = {
    confirm: function (options) {
      var opts = Object.assign({}, options, { input: false });
      return open(opts).then(function (value) { return value === true; });
    },
    prompt: function (options) {
      var opts = Object.assign({}, options, { input: true });
      return open(opts).then(function (value) {
        return value === true ? "" : value;
      });
    },
    alert: function (options) {
      var opts = Object.assign({}, options, {
        confirmLabel: options && options.confirmLabel ? options.confirmLabel : "OK",
        single: true
      });
      return open(opts).then(function () { return undefined; });
    }
  };
})();
