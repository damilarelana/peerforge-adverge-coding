"""The server entry point must be installable from the declared Depends.

gui/backend/main.py imports FastAPI at module import and adverge/cli.py serve
imports uvicorn; both must be Depends (not Recommends) so a plain dpkg/apt
install can start the service on a clean machine.
"""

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

CONTROL = _repo_root() / "packaging" / "debian" / "control"


def _field(name: str) -> str:
    for line in CONTROL.read_text().splitlines():
        if line.lower().startswith(name.lower() + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def test_server_runtime_packages_are_declared_as_dependencies():
    depends = _field("Depends")
    assert "python3-fastapi" in depends
    assert "python3-uvicorn" in depends


def test_optional_yaml_is_not_required():
    assert "python3-yaml" not in _field("Depends")
