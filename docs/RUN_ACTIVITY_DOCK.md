# Run activity dock (interaction feedback)

The Work surface keeps its Summary, Files, Events, Workflow and Agents tabs.
Above the tabs, the run header now includes a compact **Run activity** copy:

- phase chips with completed/running/failed counts;
- the newest three events;
- the final deliverable path and a verdict badge when one exists; or an honest
  "No final file yet".

The copy reads `state.status.progress`, the existing event stream and
`state.artefacts`; it adds no model call and does not replace the tabs. **Open
events** and **Open files** switch to the canonical tabs.

Source: `gui/frontend/surfaces/surface-work.js` (`activityDock`),
`gui/frontend/shell/shell.css` (`.pf-run-activity`).
Test: `tests/test_work_activity_dock.py`.
