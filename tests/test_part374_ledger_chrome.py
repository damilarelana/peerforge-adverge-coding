"""Part 374 — the ledger page carries four cells and a filter that knows its own rows.

The Runs page had accumulated chrome that repeated itself:

* a seven-cell band where "matching" restated the caption of the table beneath
  it, "completed" counted `winner_selected` beside the delivered cell that
  exists because those two numbers differ, and "selected" restated the
  Inspector's own scope section;
* a status filter hardcoded to seven statuses, so a run that ended
  `winner_selected`, `timeout`, `error` or `stopped` could not be filtered at
  all, and no count was visible before choosing;
* a "Clear filters" button beside two other ways back to the unfiltered list.

Four cells, a filter whose options are the statuses the ledger actually holds
(most common first, each with its count), and one fewer button.
"""
from gui.backend import main as service

SOURCE = (service.FRONTEND_DIR / "surfaces" / "surface-runs.js").read_text(encoding="utf-8")


# ------------------------------------------------------------------ the band

def test_the_band_keeps_the_cells_an_operator_acts_on():
    for label in ('cell("recorded"', 'cell("active"', 'cell("delivered"', 'cell("failed"'):
        assert label in SOURCE


def test_the_band_no_longer_repeats_the_table_or_the_inspector():
    assert 'cell("matching"' not in SOURCE, "the table caption already says how many match"
    assert 'cell("selected"' not in SOURCE, "the Inspector already shows the selection"
    assert 'cell("completed"' not in SOURCE, (
        "completed counted winner_selected beside the delivered cell that exists "
        "because those two differ")


def test_the_band_takes_no_visible_rows_because_it_no_longer_counts_them():
    assert "function runsBand()" in SOURCE
    assert "runsBand(visible)" not in SOURCE


# ---------------------------------------------------------------- the filter

def test_the_filter_options_come_from_the_rows_in_hand():
    assert "var counts = {};" in SOURCE
    assert "Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; })" in SOURCE
    assert 'text: "All statuses ("' in SOURCE


def test_every_option_carries_its_count():
    assert 'text: key + " (" + (counts[key] === undefined ? 0 : counts[key]) + ")"' in SOURCE


def test_a_link_cannot_ask_for_a_status_the_ledger_does_not_hold():
    assert "if (q.filter && keys.indexOf(q.filter) < 0) keys.push(q.filter);" in SOURCE


def test_the_filter_explains_itself():
    assert 'title: "Filter by the status each run recorded"' in SOURCE


# ---------------------------------------------------------------- the columns

def test_the_ledger_keeps_six_columns_and_pays_for_the_reason_line():
    """Measured at 1440 px: seven columns plus the reason line overflowed the
    pane by 45 px; dropping the per-run cost column brings it to 0. Cost per run
    is in the Inspector and the status bar's daily spend, and it is not an
    action the list offers, so it is the column the reason line buys its width
    from."""
    assert '{ key: "cost"' not in SOURCE
    for key in ("task_id", "status", "outcome", "checks", "started", "duration"):
        assert '{ key: "%s"' % key in SOURCE, "the %s column is part of the ledger" % key


# ---------------------------------------------------------------- the button

def test_clear_filters_is_offered_once_where_it_is_needed():
    assert 'K.button(ctx, "Clear filters"' not in SOURCE, (
        "the toolbar does not need a third way back")
    assert 'K.empty(ctx, "No runs match these filters.", "Clear filters"' in SOURCE, (
        "the empty state keeps the action, where it is the only one that helps")
