"""The Sources intake contract (cross-app, 2026-11-22).

The library view must offer an add control ABOVE the list, not only on a
separate route. The quick composer is a link add; the full ingest component
stays one click away for files, images and text.
"""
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



from pathlib import Path

ROOT = _repo_root()
SRC = (ROOT / "gui/frontend/surfaces/surface-sources.js").read_text(encoding="utf-8")


def test_the_quick_add_is_declared_and_rendered_before_the_list():
    assert "function quickAddRegion()" in SRC
    render = SRC[SRC.index("function render()"):]
    quick = render.index("children.push(quickAddRegion())")
    assert quick < render.index("children.push(sourcesBand())")
    assert quick < render.index("K.workbench(ctx")


def test_the_quick_add_posts_to_the_link_route_and_validates_the_scheme():
    block = SRC[SRC.index("function quickAddRegion()"):SRC.index("function libraryRegion()")]
    for needle in ('ctx.api.post("/sources/links"', "urls: [url]",
                   "https?:\\/\\/", "aria-invalid", '"sources-quick-url"'):
        assert needle in block, needle


def test_the_full_composer_is_still_reachable():
    block = SRC[SRC.index("function quickAddRegion()"):SRC.index("function libraryRegion()")]
    assert 'ctx.navigate("sources", "add")' in block
    assert "Files, images or text" in block


def test_the_status_is_announced_to_assistive_technology():
    block = SRC[SRC.index("function quickAddRegion()"):SRC.index("function libraryRegion()")]
    assert 'role", "alert"' in block or '"role", "status"' in block
