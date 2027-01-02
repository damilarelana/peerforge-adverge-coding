"""freeze_list entries must resolve to a real file, directly or via the rename
alias table. The frozen registry (FOUNDATIONS/freeze_list.yaml) is byte-identical
by design and still cites legacy paths; every cited path must exist as written or
be a renamed alias, so the fence cannot silently reference a dead file."""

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



from pathlib import Path
import re
import sys

ROOT = _repo_root()
sys.path.insert(0, str(ROOT))
from adverge.modes.aliases import MODE_ALIAS, RESERVED_ALIAS  # noqa: E402

_ALIAS = {**MODE_ALIAS, **RESERVED_ALIAS}


def _entry_exists(entry: str) -> bool:
    if (ROOT / entry).exists():
        return True
    name = Path(entry).name
    if not name.endswith(".py"):
        return False
    stem = name[:-3]
    canonical = _ALIAS.get(stem)
    if canonical is None:
        return False
    return (ROOT / entry).with_name(entry.split("/")[-1].replace(stem + ".py", canonical + ".py")).exists()


def test_every_freeze_list_entry_resolves():
    lines = (ROOT / "FOUNDATIONS" / "freeze_list.yaml").read_text(encoding="utf-8").splitlines()
    entries = [
        re.sub(r"""^[-\s']+|[\s"]+$""", "", line)
        for raw in lines
        if (line := raw.strip()).startswith("-") and line.lstrip("- ").strip().endswith((".py", ".csv", ".yaml", ".yml"))
    ]
    assert entries, "freeze_list.yaml has no parseable entries"
    missing = [e for e in entries if not _entry_exists(e)]
    assert not missing, f"freeze_list entries resolve to nothing: {missing}"
