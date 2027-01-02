/* PeerForge Adverge — Part 341 §341.17.3 — surface + mode registry.
 *
 * This file is the single source of truth for "what the application is made
 * of". The router, the shell, the statusbar, the help drawer and the contract
 * verifier all read it. A surface or mode that is not in this file cannot be
 * reached, which is the anti-bloat rule from §341.14: adding one requires
 * editing the registry, and the registry has a fixed budget.
 *
 * No DOM access at load time: unit-testable under node.
 */
(function (global) {
  "use strict";

  var PF = global.PF || (global.PF = {});

  /* The AC selector. This list is normative and mirrors
   * `adverge/modes/registry.py:AC_MODES` (the selectable set). Batch, RSI and
   * System are integral capabilities, not modes: they compose runs and are
   * reached through `adverge run --capability`, never through this selector.
   * `swarm_phased` is the opt-in AMS structure (PART 488): explore apart,
   * prove together, judge independently, with a bounded retry from an archived
   * search state. It is not the default.
   * `swarm_sequential` is the v1.5 chain mode: ordered harnesses commit
   * between passes, so its ordered steps are read from the sequential status
   * route rather than from the phase graph. The order is the canonical order
   * the contract verifier checks. `counterexample_ac` is a phase runner and is
   * deliberately absent; `endurance_ac` does not exist and must not be added
   * (Part 5 / Part 15 selector reconciliation; Part 394 for the split).
   */
  var MODES = [
    { id: "swarm_solo", label: "Swarm · Solo", note: "single pass, no adversarial critic" },
    { id: "swarm_relay", label: "Swarm · Relay", note: "critic on selected phases" },
    { id: "swarm_sequential", label: "Swarm · Sequential", note: "ordered harnesses, one tree, committed between passes" },
    { id: "swarm_convergence", label: "Swarm · Convergence", note: "critic on every phase (default)" },
    { id: "swarm_sidekick", label: "Swarm · Sidekick", note: "two-role pairing" },
    { id: "swarm_verifier", label: "Swarm · Verifier", note: "N independent candidates; a verifier picks the grounded one" },
    { id: "swarm_reviewer", label: "Swarm · Reviewer", note: "human-in-the-loop reviewer gate" },
    { id: "swarm_phased", label: "Swarm · Phased", note: "explore apart, prove together, judge independently; bounded retry" },
    { id: "swarm_tasktree", label: "Swarm · Task Tree", note: "lead and helpers claim, split and land leaves on a shared task tree" }
  ];

  /* Integral capabilities. They keep their legacy mode ids so a saved link or
   * a CLI command still resolves, but they are not AC modes: the composer does
   * not submit them, and the Work route renders their entry point instead of a
   * mode form. The measured availability/integral state is served by
   * `/api/v3/modes.capabilities`, not re-typed here.
   */
  var CAPABILITIES = [
    { id: "swarm_batch", capability: "batch", label: "Batch",
      note: "independent work items, one AC run per item", entry: "adverge run --capability batch" },
    { id: "swarm_rsi", capability: "rsi", label: "RSI",
      note: "improve, measure, accept, record", entry: "adverge run --capability rsi" },
    { id: "swarm_system", capability: "system", label: "System",
      note: "fixed roles, fresh context per role", entry: "adverge run --capability system" }
  ];

  var MODE_IDS = MODES.map(function (m) { return m.id; });
  var CAPABILITY_IDS = CAPABILITIES.map(function (c) { return c.id; });

  /* Part 392: the honest call-shape preview. Exact call counts depend on the
   * agent pool and round convergence, so the composer labels the shape, not a
   * fabricated number. Kept separate from MODES so the normative one-line
   * registry remains parseable by the contract. The three capability shapes
   * describe their runners; they are not selector options. */
  var MODE_SHAPES = {
    swarm_solo: "one draft per stage",
    swarm_relay: "three role passes per stage",
    swarm_sequential: "one harness spawn per step",
    swarm_convergence: "2–4 agents × up to 3 rounds",
    swarm_sidekick: "two roles × rounds",
    swarm_verifier: "N drafts + one verifier",
    swarm_reviewer: "one draft + review budget",
    swarm_phased: "explorers + team × rounds + judge",
    swarm_tasktree: "lead + helpers claim/split/land a shared task tree",
    swarm_batch: "one decomposer + one pass per subtask",
    swarm_rsi: "inner × outer rounds",
    swarm_system: "system audit passes"
  };


  /* Every spelling the API accepts normalises to the canonical id. The router
   * uses this so a legacy link opens the mode it names instead of silently
   * falling back to the work default. Bare ids ("solo") are added below. */
  var MODE_ALIASES = {
    no_ac: "swarm_solo",
    noac: "swarm_solo",
    partial_ac: "swarm_relay",
    full_ac: "swarm_convergence",
    main_sidekick_ac: "swarm_sidekick",
    sidekick_ac: "swarm_sidekick",
    main_sidekick: "swarm_sidekick",
    llm_verifier_ac: "swarm_verifier",
    llm_verifier: "swarm_verifier",
    reviewer_ac: "swarm_reviewer",
    batch_ac: "swarm_batch",
    rsi_ac: "swarm_rsi",
    system_ac: "swarm_system"
  };
  MODE_IDS.forEach(function (id) {
    MODE_ALIASES[id.slice("swarm_".length)] = id;
  });
  /* Capabilities keep their bare spelling too ("batch" -> "swarm_batch"), so a
   * legacy link and a CLI spelling resolve to the same route. */
  CAPABILITY_IDS.forEach(function (id) {
    MODE_ALIASES[id.slice("swarm_".length)] = id;
  });

  function foldMode(value) {
    return String(value || "").trim().toLowerCase()
      .replace(/[\s.\/\-]+/g, "_").replace(/^_+|_+$/g, "");
  }

  function isCapability(value) {
    var folded = foldMode(value);
    if (!folded) return false;
    if (CAPABILITY_IDS.indexOf(folded) >= 0) return true;
    return CAPABILITY_IDS.indexOf(MODE_ALIASES[folded] || "") >= 0;
  }

  function capabilityFor(value) {
    var folded = foldMode(value);
    var id = CAPABILITY_IDS.indexOf(folded) >= 0 ? folded : MODE_ALIASES[folded];
    for (var i = 0; i < CAPABILITIES.length; i += 1) {
      if (CAPABILITIES[i].id === id) return CAPABILITIES[i];
    }
    return null;
  }

  function modeRoute(value) {
    var folded = foldMode(value);
    if (!folded) return null;
    if (MODE_IDS.indexOf(folded) >= 0) return folded;
    if (CAPABILITY_IDS.indexOf(folded) >= 0) return folded;
    var alias = MODE_ALIASES[folded];
    if (alias && (MODE_IDS.indexOf(alias) >= 0 || CAPABILITY_IDS.indexOf(alias) >= 0)) {
      return alias;
    }
    return null;
  }

  /* The eight surfaces. `help` is a drawer, not a surface (§341.7.1), so it
   * does not appear here and has no route. Order is the order of the work, not
   * the frequency of use (Part 347 §347.2.1).
   *
   * A sub-view is a destination. A predicate — status, kind, severity, age — is
   * a URL query value, never a sub (Part 347 §347.2.2). A surface that needs
   * more than seven subs is two surfaces.
   */
  var SURFACES = [
    {
      id: "overview",
      title: "Overview",
      headline: "System state at a glance",
      order: 1,
      defaultSub: "home",
      subs: ["home", "activity", "fleet"],
      primaryAction: "Start a run",
      invariant: "INV-5020",
      owner: "gui/frontend/surfaces/surface-overview.js",
      ariaLabel: "Overview: system state at a glance"
    },
    {
      id: "work",
      title: "Work",
      headline: "Compose and run a task",
      order: 2,
      defaultSub: "swarm_convergence",
      subs: MODE_IDS.slice(),
      primaryAction: "Submit task",
      invariant: "INV-5021",
      owner: "gui/frontend/surfaces/surface-work.js",
      ariaLabel: "Work: compose and run a task"
    },
    {
      id: "sources",
      title: "Sources",
      headline: "References runs read first",
      order: 3,
      defaultSub: "library",
      subs: ["library", "add", "patterns"],
      primaryAction: "Add references",
      invariant: "INV-5040",
      owner: "gui/frontend/surfaces/surface-sources.js",
      ariaLabel: "Sources: the references runs read before they generate"
    },
    {
      id: "review",
      title: "Review",
      headline: "Adjudicate pending artefacts",
      order: 4,
      defaultSub: "queue",
      subs: ["queue", "history", "conversations"],
      primaryAction: "Approve or reject",
      invariant: "INV-5022",
      owner: "gui/frontend/surfaces/surface-review.js",
      ariaLabel: "Review: adjudicate pending artefacts"
    },
    {
      id: "runs",
      title: "Runs",
      headline: "Every run, filterable and inspectable",
      order: 5,
      defaultSub: "all",
      subs: ["all", "graph", "experiments", "time-travel"],
      primaryAction: "Open run",
      invariant: "INV-5023",
      owner: "gui/frontend/surfaces/surface-runs.js",
      ariaLabel: "Runs: every run, filterable and virtualised"
    },
    {
      id: "quality",
      title: "Quality",
      headline: "Invariants and conformance checks",
      order: 6,
      defaultSub: "invariants",
      subs: ["invariants", "checks", "blind-spots", "ablation", "calibration", "research"],
      primaryAction: "Inspect failure",
      invariant: "INV-5024",
      owner: "gui/frontend/surfaces/surface-quality.js",
      ariaLabel: "Quality: invariants and conformance checks"
    },
    {
      id: "cost",
      title: "Cost",
      headline: "Tokens, spend and budget",
      order: 7,
      defaultSub: "today",
      subs: ["today", "modes", "budget", "pareto"],
      primaryAction: "Set budget",
      invariant: "INV-5025",
      owner: "gui/frontend/surfaces/surface-cost.js",
      ariaLabel: "Cost: tokens, spend, and budget"
    },
    {
      id: "settings",
      title: "Settings",
      headline: "Configure providers, behaviour and data",
      order: 8,
      defaultSub: "appearance",
      // "agents" is a legacy route alias; the editor lives under Providers so
      // the section control keeps the specification's six sections.
      subs: ["appearance", "behaviour", "providers", "data", "data-clean", "advanced", "about", "agents"],
      primaryAction: "Save preference",
      invariant: "INV-5026",
      owner: "gui/frontend/surfaces/surface-settings.js",
      ariaLabel: "Settings: appearance, behaviour, providers, data, data clean, advanced, about"
    }
  ];

  /* Part 362 §362.11 — the console metadata every surface must state in its
   * inspector: what it reads, what it writes, and where it sits in the run
   * chain. This is navigation, not a second route table: the values describe
   * the surface that already exists, and nothing here can create one. */
  var CONSOLE = {
    overview: {
      boundary: "Reads the daemon health, queue, runs, review total, agent fleet, provider readiness, spend, and storage. Writes nothing.",
      reads: ["/health", "/queue/depth", "/tasks", "/review/queue", "/agents", "/settings/harness-status", "/cost/summary", "/system/storage"],
      writes: []
    },
    work: {
      boundary: "Reads references, routing state, the selected run's status, event stream, and artefacts. Writes a run, a stop, an upload, and source edits.",
      reads: ["/sources", "/settings/harness-status", "/agent-plan", "/status/{id}", "/events/{id}", "/run/{id}/artefacts"],
      writes: ["/run", "/stop/{id}", "/upload", "/sources"]
    },
    sources: {
      boundary: "Reads the curated and discovered library, extraction status, and pattern observations. Writes sources, promotions, and deletions.",
      reads: ["/sources", "/sources/discovered", "/sources/{id}", "/sources/{id}/patterns"],
      writes: ["/sources/{id}", "/sources/promote", "/sources/{id}/patterns/{pattern}/promote"]
    },
    review: {
      boundary: "Reads the pending and decided review queue plus one item's evidence. Writes decisions and bulk decisions; it never edits a run.",
      reads: ["/review/queue", "/review/{id}"],
      writes: ["/review/bulk", "/review/{id}/decision"]
    },
    runs: {
      boundary: "Reads the run ledger, one run's status, artefacts, workflow graph, and membership. Writes membership decisions and withdrawals.",
      reads: ["/tasks", "/status/{id}", "/run/{id}/artefacts", "/membership/{id}"],
      writes: ["/membership/{id}/decision", "/membership/{id}/{target}/withdraw"]
    },
    quality: {
      boundary: "Reads invariants, checks, blind spots, calibration, ablation, and research signals. Writes a research start, a release gate, and a memory migration.",
      reads: ["/quality/summary", "/quality/invariants", "/quality/checks", "/quality/trend", "/research/status"],
      writes: ["/rsi/start", "/release-gate", "/migrate-memory"]
    },
    cost: {
      boundary: "Reads the cost ledger, pareto points, and the soft budget. Writes the budget only.",
      reads: ["/cost/summary", "/cost/pareto", "/cost/budget"],
      writes: ["/cost/budget"]
    },
    settings: {
      boundary: "Reads config, providers, mappings, roster and mode plans. Writes preferences and mappings only through Save.",
      reads: ["/config", "/config/effective", "/settings/providers", "/settings/mappings", "/settings/harness-status", "/agent-plan"],
      writes: ["/settings/providers", "/settings/mappings", "/agent-plan"]
    }
  };

  SURFACES.forEach(function (surface) {
    var meta = CONSOLE[surface.id] || {};
    surface.boundary = meta.boundary || "";
    surface.reads = meta.reads || [];
    surface.writes = meta.writes || [];
  });

  /* The run chain the inspector renders. It is the same eight surfaces; the
   * order is the order information moves, not a new navigation. */
  var FLOW_ORDER = ["sources", "work", "runs", "review", "quality", "cost"];
  var FLOW_LINKS = {
    sources: ["work"],
    work: ["runs"],
    runs: ["review", "quality", "cost"],
    review: ["runs", "quality"],
    quality: ["runs"],
    cost: ["runs"],
    settings: ["sources", "work", "runs", "cost"],
    overview: ["sources", "work", "runs", "review", "quality", "cost"]
  };

  var NOT_FOUND = {
    id: "not-found",
    title: "Not found",
    order: 99,
    defaultSub: "route",
    subs: ["route"],
    primaryAction: "Return to overview",
    invariant: "INV-5027",
    owner: "gui/frontend/surfaces/surface-not-found.js",
    ariaLabel: "Not found: the requested route does not exist"
  };

  /* Help topics are addressed by key inside the drawer, never by URL. */
  var HELP_TOPICS = [
    { id: "modes", title: "Modes", ref: "PART 341 §341.2.1" },
    { id: "sources", title: "References", ref: "PART 347 §347.6" },
    { id: "hints", title: "Hints and help", ref: "PART 347 §347.4" },
    { id: "shortcuts", title: "Keyboard", ref: "PART 341 §341.11" },
    { id: "routes", title: "Routes", ref: "PART 341 §341.4" },
    { id: "budget", title: "Budget", ref: "PART 341 §341.9.4" },
    { id: "limits", title: "Known limits", ref: "PART 341 §341.1, §341.13" }
  ];

  var ID_RE = /^[a-z][a-z0-9-]*$/;
  var SUB_RE = /^[a-z0-9][a-z0-9._-]*$/;

  function getSurface(id) {
    for (var i = 0; i < SURFACES.length; i += 1) {
      if (SURFACES[i].id === id) return SURFACES[i];
    }
    return null;
  }

  function isMode(id) {
    return MODE_IDS.indexOf(id) >= 0;
  }

  function modeById(id) {
    for (var i = 0; i < MODES.length; i += 1) {
      if (MODES[i].id === id) return MODES[i];
    }
    return null;
  }

  /* validateRegistry() returns an array of human-readable problems. An empty
   * array is the only acceptable state at boot (§341.14.2): a malformed
   * registry is a programming error, not a runtime condition.
   */
  function validateRegistry() {
    var problems = [];
    if (SURFACES.length !== 8) {
      problems.push("expected exactly 8 surfaces, found " + SURFACES.length);
    }
    var seen = Object.create(null);
    SURFACES.forEach(function (surface, index) {
      if (!ID_RE.test(surface.id)) problems.push("surface id is not kebab-case: " + surface.id);
      if (seen[surface.id]) problems.push("duplicate surface id: " + surface.id);
      seen[surface.id] = true;
      if (surface.order !== index + 1) {
        problems.push("surface " + surface.id + " has order " + surface.order + ", expected " + (index + 1));
      }
      if (surface.subs.indexOf(surface.defaultSub) < 0) {
        problems.push("surface " + surface.id + " defaultSub " + surface.defaultSub + " is not in subs");
      }
      if (!surface.invariant || !/^INV-\d+$/.test(surface.invariant)) {
        problems.push("surface " + surface.id + " has no INV- reference");
      }
      if (!surface.owner || surface.owner.indexOf("gui/frontend/surfaces/") !== 0) {
        problems.push("surface " + surface.id + " has no owner module under gui/frontend/surfaces/");
      }
      if (!surface.ariaLabel) problems.push("surface " + surface.id + " has no ariaLabel");
      /* Seven sub-views, excluding Work's mode routes (§341.2.2 rule 5).
         Settings keeps the legacy `agents` alias for bookmarked
         #/settings/agents routes; the alias renders inside Providers and is
         not a visible section, so it does not count toward the cap. */
      var visibleSubCount = surface.subs.filter(function (sub) {
        return !(surface.id === "settings" && sub === "agents");
      }).length;
      if (surface.id !== "work" && visibleSubCount > 7) {
        problems.push("surface " + surface.id + " exposes " + visibleSubCount +
          " sub-views; the cap is 7 (Part 347 §347.2.2)");
      }
      surface.subs.forEach(function (sub) {
        if (!SUB_RE.test(sub)) problems.push("surface " + surface.id + " has malformed sub " + sub);
      });
      if (surface.subs.length !== new Set(surface.subs).size) {
        problems.push("surface " + surface.id + " has duplicate subs");
      }
    });
    if (MODE_IDS.length !== 9) problems.push("expected exactly 9 AC modes, found " + MODE_IDS.length);
    if (!isMode("swarm_convergence")) problems.push("swarm_convergence is missing from MODES");
    if (CAPABILITY_IDS.length !== 3) {
      problems.push("expected exactly 3 capabilities, found " + CAPABILITY_IDS.length);
    }
    CAPABILITIES.forEach(function (capability) {
      if (MODE_IDS.indexOf(capability.id) >= 0) {
        problems.push("capability " + capability.id + " is also an AC mode");
      }
      if (!capability.label || !capability.note) {
        problems.push("capability " + capability.id + " has no label or hint");
      }
      if (capability.entry !== "adverge run --capability " + capability.capability) {
        problems.push("capability " + capability.id + " names the wrong entry point");
      }
    });
    if (isMode("endurance_ac")) problems.push("endurance_ac must not exist (Part 5.F)");
    if (isMode("counterexample_ac")) problems.push("counterexample_ac is a phase runner, not a mode");
    var work = getSurface("work");
    if (!work) {
      problems.push("surface work is missing");
    } else {
      MODE_IDS.forEach(function (mode) {
        if (work.subs.indexOf(mode) < 0) problems.push("work surface does not expose mode " + mode);
      });
      if (work.subs.length !== MODE_IDS.length) {
        problems.push("work surface exposes non-mode subs: " + work.subs.join(","));
      }
    }
    HELP_TOPICS.forEach(function (topic) {
      if (!topic.ref || !/[A-Z]/.test(topic.ref)) problems.push("help topic " + topic.id + " has no spec ref");
    });
    return problems;
  }

  PF.registry = {
    SURFACES: SURFACES,
    MODES: MODES,
    MODE_IDS: MODE_IDS,
    CAPABILITIES: CAPABILITIES,
    CAPABILITY_IDS: CAPABILITY_IDS,
    MODE_SHAPES: MODE_SHAPES,
    NOT_FOUND: NOT_FOUND,
    HELP_TOPICS: HELP_TOPICS,
    FLOW_ORDER: FLOW_ORDER,
    FLOW_LINKS: FLOW_LINKS,
    getSurface: getSurface,
    isMode: isMode,
    isCapability: isCapability,
    capabilityFor: capabilityFor,
    modeById: modeById,
    modeRoute: modeRoute,
    foldMode: foldMode,
    validateRegistry: validateRegistry
  };
})(typeof window !== "undefined" ? window : globalThis);
