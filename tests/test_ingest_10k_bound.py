"""A9: repeated real upload-route calls stay one object."""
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



import asyncio
import io
import sys
from pathlib import Path

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_500_real_upload_route_calls_are_one_object(tmp_path, monkeypatch):
    from starlette.datastructures import UploadFile
    import gui.backend.main as main

    monkeypatch.setattr(main, "TASKS_DIR", tmp_path)

    async def run():
        last = None
        for _ in range(500):
            upload = UploadFile(filename="same.txt",
                                file=io.BytesIO(b"same bytes for the A9 bound"))
            last = await main.upload_files([upload], task_id="a9")
        return last

    last = asyncio.run(run())
    assert last["count"] == 1 and last["duplicates"]
    assert len(main._load_objects("a9")) == 1
    assert len([path for path in tmp_path.rglob("*") if path.is_file()]) <= 2
