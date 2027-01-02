/* Resolve the persisted theme before first paint.
 *
 * This used to be an inline <script> in index.html. The shell now ships a CSP
 * with `script-src 'self'` and no `'unsafe-inline'`, so the same code lives in
 * its own classic script and runs synchronously in <head>, before the
 * stylesheet paints. Keep it dependency-free: shell modules load later.
 */
(function () {
  try {
    var raw = localStorage.getItem("pf.preferences");
    var payload = raw ? JSON.parse(raw) : {};
    var prefs = payload && payload.state && typeof payload.state === "object"
      ? payload.state : (payload || {});
    var theme = prefs && prefs.theme ? prefs.theme : "dark";
    var light = window.matchMedia &&
      window.matchMedia("(prefers-color-scheme: light)").matches;
    var resolved = theme === "auto" ? (light ? "light" : "dark") : theme;
    if (resolved !== "dark" && resolved !== "light") resolved = "dark";
    document.documentElement.setAttribute("data-theme", resolved);
    document.documentElement.style.colorScheme = resolved;
    document.documentElement.setAttribute(
      "data-density", prefs && prefs.density === "compact" ? "compact" : "comfortable");
  } catch (ignored) {
    document.documentElement.setAttribute("data-theme", "dark");
    document.documentElement.style.colorScheme = "dark";
    document.documentElement.setAttribute("data-density", "comfortable");
  }
})();
