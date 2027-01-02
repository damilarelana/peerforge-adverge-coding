"""The package must ship every runtime Python dependency itself.

gui/backend/main.py imports FastAPI at module import and adverge/cli.py serve
imports uvicorn.  Their pinned versions are newer than the distro packages, so
the .deb bundles the requirements closure under /opt/.../site-packages and
does not depend on the host's python3-fastapi/python3-uvicorn versions.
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


def test_server_runtime_packages_are_bundled_not_user_installed():
    build = (_repo_root() / "scripts" / "build_deb.sh").read_text(encoding="utf-8")
    assert "site-packages" in build
    assert "--target" in build and "requirements.txt" in build
    postinst = (_repo_root() / "packaging" / "debian" / "postinst").read_text(
        encoding="utf-8")
    assert "pip install" not in postinst
    depends = _field("Depends")
    assert "python3-fastapi" not in depends
    assert "python3-uvicorn" not in depends


def test_maintainer_scripts_never_install_dependencies():
    for name in ("postinst", "prerm", "postrm"):
        text = (_repo_root() / "packaging" / "debian" / name).read_text(encoding="utf-8")
        for forbidden in ("pip install", "npm install", "apt-get install",
                          "apt install", "aptitude", "dpkg -i"):
            assert forbidden not in text, f"{name}: {forbidden}"


def test_installer_uses_apt_for_local_deb():
    text = (_repo_root() / "scripts" / "install.sh").read_text(encoding="utf-8")
    assert 'apt-get install -y "$APT_TMP/$(basename "$DEB")"' in text
    assert "dpkg -i" in text  # explicit fallback only when apt-get is absent


def test_optional_yaml_is_not_required():
    assert "python3-yaml" not in _field("Depends")
