"""The package installs a key-setup notice and never carries or reads a key."""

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

ROOT = _repo_root()
POSTINST = ROOT / "packaging/debian/postinst"


def _source() -> str:
    return POSTINST.read_text(encoding="utf-8")


def test_the_postinst_tells_the_user_where_keys_go_and_where_to_type_them():
    source = _source()
    assert "Settings -> Providers" in source
    assert "secrets.env" in source
    assert "key-setup-notice.txt" in source
    assert "0600" in source


def test_the_postinst_tries_a_desktop_popup_but_never_fails_the_install():
    source = _source()
    assert "notify-send" in source
    assert "DBUS_SESSION_BUS_ADDRESS" in source
    assert "|| true" in source


def test_the_postinst_checks_existence_only_and_never_reads_or_stores_a_key():
    source = _source()
    assert '[ -s "$_keyfile" ]' in source
    for forbidden in ('cat "$_keyfile"', '> "$_keyfile"', '>> "$_keyfile"',
                      "sk-", "nvapi-", "xai-"):
        assert forbidden not in source, forbidden
    assert "unix:path=$_bus" in source
