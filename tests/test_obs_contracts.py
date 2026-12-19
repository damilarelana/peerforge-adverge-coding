"""T-OBS-01..04 — Part 356 contracts, exercised as data. No backend needed."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from adverge.obs.contracts import (  # noqa: E402
    ContractError, PreferencesUnreadable, budget_status, load_config, read_result, write_state,
)


def test_obs_01_failed_read_is_not_empty():
    """T-OBS-01."""
    failed = read_result("UNREADABLE", "provider-b", cursor="c1", detail="401")
    healthy = read_result("SUCCESS_WITH_DATA", "provider-a", cursor="c2", records=3)
    assert failed["advance_cursor"] is False and failed["cursor"] == "c1"
    assert healthy["advance_cursor"] is True
    assert failed["outcome"] != "SUCCESS_EMPTY"
    assert "provider-b" in failed["coverage_line"] and "401" in failed["coverage_line"]
    assert read_result("PARTIAL", "mcp-docs", "c3")["advance_cursor"] is False


def test_obs_02_ambiguous_write_never_advances():
    """T-OBS-02."""
    a = write_state("AMBIGUOUS", "e-1")
    assert a["advance"] is False and a["check_before_retry"] is True
    assert write_state("CONFIRMED", "e-2", acknowledged=True)["advance"] is True
    assert write_state("ATTEMPTED", "e-3")["advance"] is False
    try:
        write_state("CONFIRMED", "e-4", acknowledged=False)
    except ContractError:
        pass
    else:
        raise AssertionError("CONFIRMED without an acknowledgement must be rejected")


def test_obs_03_missing_config_stops_rather_than_defaults():
    """T-OBS-03."""
    assert load_config("x", read=lambda p: '{"a": 1}', parse=__import__("json").loads) == {"a": 1}
    for reader in (lambda p: (_ for _ in ()).throw(OSError("gone")), lambda p: "not json"):
        try:
            load_config("x", read=reader, parse=__import__("json").loads)
        except PreferencesUnreadable as exc:
            assert exc.status == "PREFERENCES_UNREADABLE"
        else:
            raise AssertionError("an unreadable config must stop the run")


def test_obs_04_budget_stop_is_visible_and_not_completed():
    """T-OBS-04."""
    stop = budget_status(12.5, 10)
    assert stop["state"] == "BUDGET_STOPPED"
    assert stop["completed"] is False and stop["quiet"] is False
    assert budget_status(5, 10)["state"] == "OK"
    assert budget_status(9.5, 10)["warning"] is True
    assert budget_status(5, None)["state"] == "OK"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("4/4 observation contract tests passed")
