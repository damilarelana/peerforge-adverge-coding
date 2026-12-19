/* PeerForge Adverge — Part 341 §341.17.5 — focus management.
 *
 * The shell is a single document with eight surfaces that swap in place. Done
 * naively that breaks keyboard use in three specific ways, all of which are
 * fixed here rather than left to the surface author:
 *
 *   1. Focus is lost when the focused node is removed by a re-render, and the
 *      browser drops the caret to <body>. `restore()` puts it back on a
 *      sensible target (§341.10.2).
 *   2. A modal drawer must not let Tab walk into the page behind it, and must
 *      return focus to the opener on close (§341.10.3).
 *   3. A long, virtualised list must be reachable with arrow keys without
 *      putting 5,000 tab stops in the document (§341.10.5).
 *
 * No DOM access at load time: unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  var FOCUSABLE = [
    "a[href]",
    "button:not([disabled])",
    "input:not([disabled]):not([type=hidden])",
    "select:not([disabled])",
    "textarea:not([disabled])",
    "[tabindex]:not([tabindex='-1'])",
    "[contenteditable='true']"
  ].join(",");

  function isFocusable(node) {
    if (!node || node.nodeType !== 1) return false;
    if (node.hasAttribute && node.hasAttribute("disabled")) return false;
    if (node.getAttribute && node.getAttribute("aria-hidden") === "true") return false;
    return true;
  }

  function tabbables(root) {
    if (!root || typeof root.querySelectorAll !== "function") return [];
    return Array.prototype.slice.call(root.querySelectorAll(FOCUSABLE)).filter(isFocusable);
  }

  /* Roving tabindex over a set of nodes: exactly one is tabbable at a time, and
   * arrow keys move within the set. Home/End jump to the ends. This is the
   * standard listbox/toolbar pattern; it is implemented once here so no surface
   * hand-rolls it differently. */
  function roving(options) {
    var opts = options || {};
    var items = (opts.items || []).filter(function (n) { return !!n; });
    var index = typeof opts.index === "number" ? opts.index : 0;
    var orientation = opts.orientation === "vertical" ? "vertical" : "horizontal";
    var onActivate = opts.onActivate || function () {};

    if (index < 0 || index >= items.length) index = 0;

    function apply() {
      items.forEach(function (item, i) {
        item.setAttribute("tabindex", i === index ? "0" : "-1");
        item.setAttribute("aria-selected", i === index ? "true" : "false");
      });
      return index;
    }

    function focusAt(i) {
      if (!items.length) return index;
      index = ((i % items.length) + items.length) % items.length;
      apply();
      if (items[index].focus) items[index].focus();
      return index;
    }

    function next() { return focusAt(index + 1); }
    function prev() { return focusAt(index - 1); }
    function first() { return focusAt(0); }
    function last() { return focusAt(items.length - 1); }

    function handleKey(event) {
      var forward = orientation === "vertical" ? "ArrowDown" : "ArrowRight";
      var backward = orientation === "vertical" ? "ArrowUp" : "ArrowLeft";
      if (event.key === forward) { event.preventDefault(); next(); return true; }
      if (event.key === backward) { event.preventDefault(); prev(); return true; }
      if (event.key === "Home") { event.preventDefault(); first(); return true; }
      if (event.key === "End") { event.preventDefault(); last(); return true; }
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        onActivate(items[index], index);
        return true;
      }
      return false;
    }

    apply();
    return {
      apply: apply,
      focusAt: focusAt,
      next: next,
      prev: prev,
      index: function () { return index; },
      current: function () { return items[index] || null; },
      handleKey: handleKey,
      items: function () { return items.slice(); }
    };
  }

  /* A focus trap for one modal region. `activate()` remembers the opener so
   * `release()` can return focus to it — closing a drawer must not strand the
   * user at the top of the document. */
  function trap(options) {
    var opts = options || {};
    var container = opts.container;
    var doc = opts.doc || (container && container.ownerDocument) || global.document;
    var opener = null;
    var active = false;
    var onEscape = opts.onEscape || null;

    function onKeydown(event) {
      if (!active) return;
      if (event.key === "Escape" && onEscape) {
        event.preventDefault();
        onEscape();
        return;
      }
      if (event.key !== "Tab") return;
      var list = tabbables(container);
      if (!list.length) {
        /* Keep focus inside an empty modal rather than letting Tab jump to the
         * browser chrome and lose the context entirely. */
        event.preventDefault();
        if (container.focus) container.focus();
        return;
      }
      var firstNode = list[0];
      var lastNode = list[list.length - 1];
      var current = doc.activeElement;
      if (event.shiftKey && (current === firstNode || current === container || !container.contains(current))) {
        event.preventDefault();
        lastNode.focus();
        return;
      }
      if (!event.shiftKey && (current === lastNode || !container.contains(current))) {
        event.preventDefault();
        firstNode.focus();
      }
    }

    function activate() {
      if (active || !container) return false;
      if (doc && doc.activeElement && doc.activeElement !== doc.body) opener = doc.activeElement;
      active = true;
      if (container.setAttribute) {
        container.setAttribute("aria-modal", "true");
      }
      doc.addEventListener("keydown", onKeydown, true);
      var list = tabbables(container);
      if (list.length) list[0].focus();
      else if (container.focus) container.focus();
      return true;
    }

    function release() {
      if (!active) return false;
      active = false;
      doc.removeEventListener("keydown", onKeydown, true);
      if (container.setAttribute) container.removeAttribute("aria-modal");
      if (opener && opener.isConnected !== false && opener.focus) {
        opener.focus();
        opener = null;
        return true;
      }
      opener = null;
      return false;
    }

    return {
      activate: activate,
      release: release,
      isActive: function () { return active; },
      opener: function () { return opener; }
    };
  }

  /* Save/restore focus across a re-render. `save()` returns a token; `restore()`
   * prefers the node with the same `data-focus-key`, then the same CSS selector
   * path, then the surface's designated landing node. */
  function save(doc) {
    if (!doc || !doc.activeElement || doc.activeElement === doc.body) return null;
    var node = doc.activeElement;
    var key = node.getAttribute ? node.getAttribute("data-focus-key") : null;
    var path = [];
    var cursor = node;
    while (cursor && cursor.nodeType === 1 && cursor !== doc.body) {
      var parent = cursor.parentNode;
      if (!parent) break;
      path.unshift(Array.prototype.indexOf.call(parent.children, cursor));
      cursor = parent;
    }
    var selection = null;
    try {
      if (typeof node.selectionStart === "number") {
        selection = { start: node.selectionStart, end: node.selectionEnd };
      }
    } catch (error) {
      selection = null;
    }
    return { key: key, path: path, selection: selection };
  }

  function restore(doc, host, token, fallback) {
    if (!doc || !host) return null;
    var target = null;
    if (token && token.key) {
      target = host.querySelector('[data-focus-key="' + String(token.key).replace(/"/g, "") + '"]');
    }
    if (!target && token && token.path && token.path.length) {
      var cursor = host;
      for (var i = 0; i < token.path.length && cursor; i += 1) {
        cursor = cursor.children ? cursor.children[token.path[i]] : null;
      }
      target = cursor;
    }
    if (!target) target = fallback || tabbables(host)[0] || host;
    if (target && target.focus) target.focus({ preventScroll: true });
    if (target && token && token.selection && typeof target.setSelectionRange === "function") {
      try {
        target.setSelectionRange(token.selection.start, token.selection.end);
      } catch (error) {
        /* Not a text input any more; the focus itself is what matters. */
      }
    }
    return target;
  }

  /* Scroll the smallest amount that makes `node` fully visible inside a
   * scrollable ancestor, without the jump-to-top that scrollIntoView(true)
   * causes inside a virtualised list. */
  function reveal(container, node) {
    if (!container || !node) return false;
    var top = node.offsetTop;
    var height = node.offsetHeight;
    if (typeof top !== "number" || typeof height !== "number") return false;
    if (top < container.scrollTop) {
      container.scrollTop = top;
      return true;
    }
    if (top + height > container.scrollTop + container.clientHeight) {
      container.scrollTop = top + height - container.clientHeight;
      return true;
    }
    return false;
  }

  PF.focus = {
    FOCUSABLE: FOCUSABLE,
    tabbables: tabbables,
    roving: roving,
    trap: trap,
    save: save,
    restore: restore,
    reveal: reveal
  };
})(typeof window !== "undefined" ? window : globalThis);
