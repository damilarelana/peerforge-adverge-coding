"""PART 388: the offline toolchain bundle."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import toolchain_bundle


def _fake_home(tmp_path: Path) -> Path:
    root = tmp_path / "home"
    (root / ".local/node_modules/typescript").mkdir(parents=True)
    (root / ".local/node_modules/typescript/tsc.js").write_text("// tsc\n")
    (root / ".local/node_modules/@types/node").mkdir(parents=True)
    (root / ".local/node_modules/@types/node/index.d.ts").write_text("// types\n")
    (root / ".local/go/bin").mkdir(parents=True)
    (root / ".local/go/bin/go").write_text("#!/bin/sh\necho go\n")
    (root / ".local/go/bin/go").chmod(0o755)
    (root / ".cargo/bin").mkdir(parents=True)
    (root / ".cargo/bin/cargo-llvm-cov").write_text("#!/bin/sh\necho cov\n")
    (root / ".cargo/bin/cargo-llvm-cov").chmod(0o755)
    return root


def test_build_and_extract_preserve_files_and_modes(tmp_path: Path):
    home = _fake_home(tmp_path)
    built = toolchain_bundle.build(tmp_path / "out", "9.10.32", home)
    dest = tmp_path / "dest"
    result = toolchain_bundle.extract(Path(built["archive"]), dest)
    assert result["files"] == 4
    assert (dest / "node_modules/typescript/tsc.js").is_file()
    assert (dest / "go/bin/go").stat().st_mode & 0o111
    manifest = json.loads(Path(built["manifest_file"]).read_text())
    assert toolchain_bundle.verify(dest, manifest) == []
    (dest / "go/bin/go").write_text("tampered")
    assert toolchain_bundle.verify(dest, manifest) == ["drift:go/bin/go"]


def test_the_script_accepts_an_offline_bundle():
    text = (toolchain_bundle.ROOT / "scripts/ensure_toolchains.sh").read_text()
    assert "--from-bundle" in text
    assert "toolchain_bundle.py" in text


def test_a_bundle_can_be_signed_and_fetched_with_a_signature(tmp_path: Path):
    from scripts import shared_artefact

    home = _fake_home(tmp_path)
    built = toolchain_bundle.build(tmp_path / "out", "9.10.32", home)
    key = tmp_path / "toolchain.key"
    keys = tmp_path / "keys.json"
    assert shared_artefact.main(["keygen", "--id", "k1", "--private-out",
                                 str(key), "--keys", str(keys)]) == 0
    signed = toolchain_bundle.sign(Path(built["archive"]), key, "k1")
    result = toolchain_bundle.fetch(built["archive"], tmp_path / "fetch",
                                    built["sha256"],
                                    Path(signed["signature"]), keys)
    assert result["signature_verified"] is True
    assert Path(result["archive"]).is_file()
    tampered = tmp_path / "tampered.tar.gz"
    tampered.write_bytes(Path(built["archive"]).read_bytes() + b"x")
    with pytest.raises(ValueError):
        toolchain_bundle.fetch(tampered, tmp_path / "fetch2", built["sha256"],
                               Path(signed["signature"]), keys)
