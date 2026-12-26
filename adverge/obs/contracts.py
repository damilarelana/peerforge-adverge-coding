"""Part 356 — observation integrity, as pure functions.

No storage, no daemon, no engine import. The module exists so the four
contracts are implementable and testable as data; the build wires the callers.

READ_OUTCOMES   SUCCESS_WITH_DATA, SUCCESS_EMPTY, UNREADABLE, PARTIAL, STALE
WRITE_STATES    ATTEMPTED, CONFIRMED, FAILED, AMBIGUOUS
"""

READ_OUTCOMES = ("SUCCESS_WITH_DATA", "SUCCESS_EMPTY", "UNREADABLE", "PARTIAL", "STALE")
ADVANCING_OUTCOMES = ("SUCCESS_WITH_DATA", "SUCCESS_EMPTY")
WRITE_STATES = ("ATTEMPTED", "CONFIRMED", "FAILED", "AMBIGUOUS")


class ContractError(ValueError):
    """An unknown outcome or state: a programming error, never a data value."""


class PreferencesUnreadable(RuntimeError):
    """A required configuration file could not be read (INV-5204)."""

    status = "PREFERENCES_UNREADABLE"

    def __init__(self, path, reason="unreadable"):
        super().__init__(f"{path}: {reason}")
        self.path = str(path)
        self.reason = reason


def read_result(outcome, source, cursor=None, records=0, detail=""):
    """One external read's result. The cursor advances only on a real success."""
    if outcome not in READ_OUTCOMES:
        raise ContractError(f"unknown read outcome: {outcome!r}")
    advance = outcome in ADVANCING_OUTCOMES
    line = "" if advance else f"unavailable: {source} ({detail or outcome.lower()})"
    return {
        "outcome": outcome,
        "source": source,
        "records": int(records),
        "advance_cursor": advance,
        "cursor": cursor,
        "detail": detail,
        "coverage_line": line,
    }


def write_state(state, effect_id, acknowledged=False):
    """One external write. State advances only on an acknowledgement.

    CONFIRMED without `acknowledged` is a contradiction and is rejected;
    AMBIGUOUS never advances and requires an existence check before a retry.
    """
    if state not in WRITE_STATES:
        raise ContractError(f"unknown write state: {state!r}")
    if state == "CONFIRMED" and not acknowledged:
        raise ContractError("CONFIRMED requires an acknowledgement from the destination")
    return {
        "state": state,
        "effect_id": effect_id,
        "advance": state == "CONFIRMED",
        "check_before_retry": state == "AMBIGUOUS",
        "acknowledged": bool(acknowledged),
    }


def load_config(path, read=None, parse=None):
    """Human-owned configuration: read or stop. Never a silent default.

    `read`/`parse` are injectable for tests; defaults use the filesystem.
    """
    import json

    read = read or (lambda p: open(p, "r", encoding="utf-8").read())
    parse = parse or json.loads
    try:
        raw = read(str(path))
    except (OSError, UnicodeError) as exc:
        raise PreferencesUnreadable(path, type(exc).__name__) from exc
    try:
        data = parse(raw)
    except ValueError as exc:
        raise PreferencesUnreadable(path, "invalid-json") from exc
    if not isinstance(data, dict):
        raise PreferencesUnreadable(path, "not-an-object")
    return data


def budget_status(spent, cap):
    """A cap hit is a visible terminal state, never a quiet completion."""
    if cap is None:
        return {"state": "OK", "completed": False, "quiet": False, "warning": False}
    spent, cap = float(spent), float(cap)
    if spent > cap:
        return {"state": "BUDGET_STOPPED", "completed": False, "quiet": False,
                "spent": spent, "cap": cap}
    return {"state": "OK", "completed": False, "quiet": False,
            "warning": cap > 0 and spent / cap >= 0.9, "spent": spent, "cap": cap}
