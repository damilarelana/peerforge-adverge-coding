"""Buffered I/O tests (Part 119)."""
from __future__ import annotations

from pathlib import Path

import pytest

from adverge.performance.io import (LineWriter, read_chunks, read_text,
                                    tail_lines)

NL = chr(10)

def test_read_chunks_splits_by_size(tmp_path: Path) -> None:
    target = tmp_path / "blob.bin"
    target.write_bytes(b"x" * 10)
    chunks = list(read_chunks(target, chunk_size=4))
    assert [len(chunk) for chunk in chunks] == [4, 4, 2]
    assert b"".join(chunks) == b"x" * 10

def test_read_chunks_rejects_zero(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        list(read_chunks(tmp_path / "x", chunk_size=0))

def test_read_text_reports_truncation(tmp_path: Path) -> None:
    target = tmp_path / "t.txt"
    target.write_text("hello world")
    whole = read_text(target)
    assert whole["text"] == "hello world" and whole["truncated"] is False
    part = read_text(target, max_bytes=5)
    assert part["text"] == "hello" and part["truncated"] is True

def test_line_writer_flushes_in_batches(tmp_path: Path) -> None:
    target = tmp_path / "out.log"
    writer = LineWriter(target, flush_every=255)
    writer.write("only-line")
    assert writer.written == 0 and not target.exists()
    writer.flush()
    assert target.read_text() == "only-line" + NL
    assert writer.written == 1 and writer.flushes == 1

def test_line_writer_normalises_newlines(tmp_path: Path) -> None:
    target = tmp_path / "n.log"
    writer = LineWriter(target, flush_every=1)
    writer.write("a" + NL)
    writer.write("b")
    assert target.read_text() == "a" + NL + "b" + NL

def test_tail_lines_returns_bounded_tail(tmp_path: Path) -> None:
    target = tmp_path / "many.log"
    target.write_text(NL.join("row %d" % n for n in range(100)) + NL)
    assert tail_lines(target, 3) == ["row 97", "row 98", "row 99"]
    assert tail_lines(target, 500) == ["row %d" % n for n in range(100)]
    assert tail_lines(tmp_path / "absent.log") == []
