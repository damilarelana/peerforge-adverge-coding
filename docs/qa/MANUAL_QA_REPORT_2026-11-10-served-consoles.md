# Manual QA — served consoles, 2026-11-10

Three UIs that had only harness-level proof were opened in a real browser. Numbers are
read from the DOM, not judged by eye.

## Method

    viewport   1600 x 1000 (Emulation.setDeviceMetricsOverride), dark theme, default zoom
    measured   document.scrollWidth vs innerWidth (horizontal overflow)
               every element's getBoundingClientRect().right vs innerWidth (clipping)
               computed font sizes across the DOM, counting anything under 7px
    evidence   one screenshot per console

## Results

| Console | URL | Body text | Overflow-x | Clipped elements | Fonts < 7px |
|---|---|---|---|---|---|
| PeerForge Adverge (coding) | `:8799/` | 1 846 chars | no (1600/1600) | 0 | 0 |
| Research (research) | `:8613/` | 1 539 chars | no (1585/1600) | 0 | not counted |
| Study Prep (study-prep) | `:9330/` | 2 153 chars | no | 0 | 0 |

Study Prep's font ladder, measured: 9px ×67, 10px ×58, 8px ×52, 16px ×51 (headings),
11px ×27, 12px ×16 — a coherent scale with no half-pixel residue.

## One finding that was NOT a defect

At a 780px harness viewport the research console appeared to clip its status strip and
show a horizontal scrollbar. Re-measured at 1600px: `scrollWidth` 1585 against a 1600
viewport, zero clipped elements. The console is laid out for a desktop width, and the
"defect" was the measurement window. Recorded because reporting it as a bug would have
sent someone editing CSS that was already correct.

## Limitation, stated plainly

Study Prep was served from its **built client** (`client/dist`) by a static file server,
not by its API: the page correctly reported "Backend offline" and its data surfaces were
empty. So this run proves markup, layout and typography at desktop width — it does not
prove data rendering. Coding and Research were served by their real backends.

## Not covered

- interaction paths (clicking through runs, saving providers) on these three consoles
- the Tk native GUI of Study Prep (programmatic render only, unchanged this session)
