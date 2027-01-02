"""The key audit: store posture, slot coverage, and no value ever printed."""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import json
import subprocess
import sys
from pathlib import Path

ROOT = _repo_root()
SCRIPT = ROOT / "scripts" / "audit_keys.py"
sys.path.insert(0, str(ROOT / "scripts"))

import audit_keys  # noqa: E402


def test_the_audit_reports_the_store_posture_without_values():
    store = audit_keys.store_report()
    assert store["path"].endswith("secrets.env")
    assert store["exists"] is True
    assert store["mode"] == "0o600"
    assert store["too_open"] is False
    assert store["in_checkout"] is False


def test_every_expected_provider_slot_is_reported_by_name_only():
    slots = audit_keys.slot_report()
    assert set(slots) == set(audit_keys.EXPECTED_SLOTS)
    for name in slots:
        assert isinstance(slots[name], bool)


def test_the_json_output_never_contains_a_secret_value():
    proc = subprocess.run([sys.executable, str(SCRIPT), "--json"],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode in (0, 1)
    payload = json.loads(proc.stdout)
    assert set(payload) == {"store", "slots", "records", "probes"}
    store = payload["store"]
    assert "path" in store and "mode" in store
    # The payload has no field that could carry key material: names and booleans.
    for name, present in payload["slots"].items():
        assert name.isupper() and isinstance(present, bool)
    for row in payload["records"]:
        assert set(row) <= {"id", "env", "set"}
