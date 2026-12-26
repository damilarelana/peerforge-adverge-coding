#!/usr/bin/env python3
"""Build or install an offline toolchain bundle (PART 388).

`ensure_toolchains.sh` needs the network to fetch TypeScript, Go and
cargo-llvm-cov. A release can carry one archive instead, so a clean host installs
the measured versions without a package manager:

    python3 scripts/toolchain_bundle.py build --out dist
    python3 scripts/toolchain_bundle.py extract \
        --from dist/peerforge-toolchains-9.10.32.tar.gz --into "$HOME/.local"
    python3 scripts/toolchain_bundle.py check --manifest ... --root "$HOME/.local"

The bundle carries only the three optional tools the verifier probes, at the
layout `$HOME/.local` uses. It is deterministic (sorted members, zero metadata,
gzip mtime 0) and its manifest pins every file.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
HOME = Path.home()
MANIFEST = "toolchains.json"
SCHEMA_VERSION = 1
#: source (under $HOME) -> destination (under the install root)
SOURCES = (
    (Path(".local/node_modules/typescript"), Path("node_modules/typescript")),
    (Path(".local/node_modules/@types/node"), Path("node_modules/@types/node")),
    (Path(".local/node_modules/.bin"), Path("node_modules/.bin")),
    (Path(".local/go"), Path("go")),
    (Path(".cargo/bin/cargo-llvm-cov"), Path("bin/cargo-llvm-cov")),
)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _collect(source_root: Path) -> List[Dict[str, Any]]:
    files: List[Dict[str, Any]] = []
    for source, destination in SOURCES:
        origin = source_root / source
        if not origin.exists():
            continue
        if origin.is_file():
            files.append({"source": str(origin),
                          "path": str(destination),
                          "sha256": _digest(origin),
                          "mode": 0o755})
            continue
        for child in sorted(origin.rglob("*")):
            if not child.is_file():
                continue
            relative = child.relative_to(origin)
            files.append({"source": str(child),
                          "path": str(destination / relative),
                          "sha256": _digest(child),
                          "mode": 0o755 if child.stat().st_mode & 0o111 else 0o644})
    return files


def build(out_dir: Path, version: str = "", source_root: Path = HOME
          ) -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = _collect(Path(source_root))
    if not files:
        raise SystemExit("no toolchain to bundle under %s" % source_root)
    manifest = {"schema_version": SCHEMA_VERSION, "name": "peerforge-toolchains",
                "version": version or "9.10.32", "files": files}
    archive = out_dir / ("peerforge-toolchains-%s.tar.gz" % manifest["version"])
    with tempfile.TemporaryDirectory(prefix="pf-toolchains-") as temp:
        payload = Path(temp) / "payload"
        for row in files:
            target = payload / row["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(row["source"], target)
            os.chmod(target, row["mode"])
        (payload / MANIFEST).write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        with open(archive, "wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode="w") as handle:
                    for relative in [MANIFEST, *[row["path"] for row in files]]:
                        info = handle.gettarinfo(str(payload / relative),
                                                 arcname=relative)
                        info.mtime = 0
                        info.uid = info.gid = 0
                        info.uname = info.gname = "root"
                        info.mode = 0o755 if relative in {
                            row["path"] for row in files if row["mode"] == 0o755
                        } else info.mode
                        with open(payload / relative, "rb") as stream:
                            handle.addfile(info, stream)
    sidecar = archive.with_suffix(archive.suffix + ".sha256")
    sidecar.write_text("%s  %s\n" % (_digest(archive), archive.name),
                       encoding="utf-8")
    manifest_file = out_dir / "toolchains" / MANIFEST
    manifest_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_file.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"archive": str(archive), "sha256": _digest(archive),
            "sidecar": str(sidecar), "manifest_file": str(manifest_file),
            "files": len(files)}


def verify(root: Path, manifest: Dict[str, Any]) -> List[str]:
    root = Path(root)
    failures = []
    for row in manifest.get("files") or []:
        target = root / row["path"]
        if not target.is_file():
            failures.append("missing:%s" % row["path"])
        elif _digest(target) != row["sha256"]:
            failures.append("drift:%s" % row["path"])
    return failures


def extract(archive: Path, into: Path) -> Dict[str, Any]:
    into = Path(into)
    with tempfile.TemporaryDirectory(prefix="pf-toolchains-") as temp:
        temp_path = Path(temp)
        with tarfile.open(archive, "r:gz") as handle:
            members = handle.getmembers()
            for member in members:
                name = Path(member.name)
                if name.is_absolute() or ".." in name.parts:
                    raise ValueError("refusing unsafe member %r" % member.name)
                if not (member.isfile() or member.isdir()):
                    raise ValueError("refusing non-file member %r" % member.name)
            handle.extractall(temp_path, members=members, filter="data")
        manifest = json.loads((temp_path / MANIFEST).read_text(encoding="utf-8"))
        failures = verify(temp_path, manifest)
        if failures:
            raise ValueError("bundle does not match its manifest: %s"
                             % ", ".join(failures))
        for row in manifest.get("files") or []:
            target = into / row["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(temp_path / row["path"], target)
            os.chmod(target, int(row.get("mode") or 0o644))
    failures = verify(into, manifest)
    if failures:
        raise ValueError("extract left a mismatch: %s" % ", ".join(failures))
    return {"into": str(into), "files": len(manifest.get("files") or []),
            "manifest": manifest}


def sign(archive: Path, key_path: Path, key_id: str = "") -> Dict[str, Any]:
    """Write a detached Ed25519 signature beside a bundle."""
    try:
        from scripts import shared_artefact
    except ImportError:  # run as scripts/toolchain_bundle.py
        import shared_artefact

    archive = Path(archive)
    signature = shared_artefact.sign_archive(archive, Path(key_path), key_id)
    return {"archive": str(archive), "signature": str(signature),
            "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}


def fetch(source: str, into: Path, expected_sha: str = "",
          signature: Optional[Path] = None,
          keys: Optional[Path] = None) -> Dict[str, Any]:
    """Download or copy a signed bundle and verify it before landing it."""
    import tempfile
    import urllib.request

    try:
        from scripts import shared_artefact
    except ImportError:  # run as scripts/toolchain_bundle.py
        import shared_artefact

    into = Path(into)
    into.mkdir(parents=True, exist_ok=True)
    if str(source).startswith(("http://", "https://")):
        temp = tempfile.NamedTemporaryFile(prefix="pf-bundle-", suffix=".tar.gz",
                                           delete=False)
        temp.close()
        urllib.request.urlretrieve(str(source), temp.name)
        archive = Path(temp.name)
        name = Path(str(source).split("?")[0]).name or "peerforge-toolchains.tar.gz"
    else:
        archive = Path(source)
        name = archive.name
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if expected_sha and actual != expected_sha:
        raise ValueError("bundle SHA-256 mismatch: %s != %s" % (actual, expected_sha))
    if signature is not None:
        if keys is None:
            raise ValueError("a signature needs the key registry")
        shared_artefact.verify_with_keys(archive, Path(signature), Path(keys))
    target = into / name
    if archive.resolve() != target.resolve():
        target.write_bytes(archive.read_bytes())
    (into / (name + ".sha256")).write_text("%s  %s\n" % (actual, name),
                                            encoding="utf-8")
    return {"archive": str(target), "sha256": actual,
            "signature_verified": signature is not None}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build_cmd = sub.add_parser("build")
    build_cmd.add_argument("--out", default=str(CHECKOUT / "releases" / "work"))
    build_cmd.add_argument("--version", default="9.10.32")
    build_cmd.add_argument("--source-root", default=str(HOME))
    extract_cmd = sub.add_parser("extract")
    extract_cmd.add_argument("--from", dest="archive", required=True)
    extract_cmd.add_argument("--into", default=str(HOME / ".local"))
    check_cmd = sub.add_parser("check")
    check_cmd.add_argument("--manifest", required=True)
    check_cmd.add_argument("--root", default=str(HOME / ".local"))
    sign_cmd = sub.add_parser("sign")
    sign_cmd.add_argument("--archive", required=True)
    sign_cmd.add_argument("--key", required=True)
    sign_cmd.add_argument("--key-id", default="")
    fetch_cmd = sub.add_parser("fetch")
    fetch_cmd.add_argument("--from", dest="source", required=True)
    fetch_cmd.add_argument("--into", default=str(CHECKOUT / "releases" / "work"))
    fetch_cmd.add_argument("--sha256", default="")
    fetch_cmd.add_argument("--signature", default="")
    fetch_cmd.add_argument("--keys", default="")
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command == "sign":
        print(json.dumps(sign(Path(args.archive), Path(args.key), args.key_id),
                         indent=2, sort_keys=True))
        return 0
    if args.command == "fetch":
        result = fetch(args.source, Path(args.into), args.sha256,
                       Path(args.signature) if args.signature else None,
                       Path(args.keys) if args.keys else None)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.command == "build":
        result = build(Path(args.out), args.version, Path(args.source_root))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.command == "check":
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        failures = verify(Path(args.root), manifest)
        if failures:
            print("toolchain bundle drift: %s" % ", ".join(failures),
                  file=sys.stderr)
            return 1
        print("toolchain bundle: clean")
        return 0
    result = extract(Path(args.archive), Path(args.into))
    print(json.dumps({"into": result["into"], "files": result["files"]},
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
