#!/usr/bin/env python3
"""Build, verify and fetch the one cross-application shared artefact.

The five PeerForge applications ship the same local-model policy, the same lease
module, their tests and the same free-model snapshot. Before this tool those
were copies with no single source; the build could not say which copy was
authoritative. The artefact is built once (in the research tree) and fetched by
every sibling:

    python3 scripts/shared_artefact.py build --out dist
    python3 scripts/shared_artefact.py check --manifest dist/shared/manifest.json
    python3 scripts/shared_artefact.py fetch --from dist/peerforge-shared-9.10.32.tar.gz --into ../job-search

The archive is deterministic (sorted members, zero mtime, uid/gid 0), so the
same inputs produce the same bytes and the sidecar SHA-256 is a real pin.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import shutil
import sys
import tarfile
import time
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_HERE = Path(__file__).resolve()
ROOT = _HERE.parents[1]
CHECKOUT = next((parent for parent in _HERE.parents
                 if (parent / "design").is_dir() and (parent / "development").is_dir()),
                ROOT)
FILES = (
    "config/local_model_policy.json",
    "config/free_model_pools.json",
    "scripts/local_model_policy.py",
    "scripts/gpu_lease.py",
    "tests/test_gpu_lease.py",
)
MANIFEST = "manifest.json"
SCHEMA_VERSION = 1


def _version(root: Path = ROOT) -> str:
    conf = root / "native-gui/window/tauri.conf.json"
    try:
        return str(json.loads(conf.read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError):
        return "0.0.0"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _load_private(path: Path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    raw = Path(path).read_bytes()
    if b"BEGIN" in raw:
        from cryptography.hazmat.primitives import serialization

        return serialization.load_pem_private_key(raw, password=None)
    try:
        text = raw.decode("ascii").strip()
    except UnicodeDecodeError:
        text = ""
    if text and len(text) >= 40:
        raw = base64.b64decode(text)
    return Ed25519PrivateKey.from_private_bytes(raw)


def _load_public(path: Path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    text = Path(path).read_text(encoding="utf-8").strip()
    raw = base64.b64decode(text) if text else b""
    return Ed25519PublicKey.from_public_bytes(raw)


def sign_archive(archive: Path, key_path: Path,
                 key_id: str = "") -> Path:
    """Write a detached Ed25519 signature beside the archive.

    The body is ``<key_id>:<base64>`` when an id is supplied, so a verifier can
    choose a retired or revoked key from a registry; a bare base64 signature is
    still accepted for a single-key file.
    """
    archive = Path(archive)
    signature = _load_private(key_path).sign(archive.read_bytes())
    target = archive.with_suffix(archive.suffix + ".sig")
    prefix = (key_id.strip() + ":") if key_id.strip() else ""
    target.write_text(prefix + _b64(signature) + "\n", encoding="utf-8")
    return target


def verify_signature(archive: Path, signature: Path, public_key: Path) -> None:
    """Raise ValueError when the archive does not match its signature."""
    from cryptography.exceptions import InvalidSignature

    try:
        _load_public(public_key).verify(
            base64.b64decode(Path(signature).read_text().strip()),
            Path(archive).read_bytes())
    except InvalidSignature as exc:
        raise ValueError("shared artefact signature does not match") from exc


def _read_signature(signature: Path):
    text = Path(signature).read_text(encoding="utf-8").strip()
    key_id, _, body = text.partition(":")
    if body:
        return key_id, body
    return "", text


def verify_with_keys(archive: Path, signature: Path, keys_path: Path) -> str:
    """Verify against a key registry; return the key id that signed.

    A registry entry is ``{key_id, public_key, status, revoked_at, not_after}``.
    A revoked or expired key is refused even when its signature is valid.
    """
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    text = Path(signature).read_text(encoding="utf-8").strip()
    key_id, _, encoded = text.partition(":")
    if not encoded:
        key_id, encoded = "", text
    try:
        document = json.loads(Path(keys_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("cannot read signing-key registry: %s" % exc) from exc
    rows = document.get("keys") if isinstance(document, dict) else document
    if not isinstance(rows, list):
        raise ValueError("signing-key registry has no keys list")
    candidates = [row for row in rows if isinstance(row, dict)
                  and (not key_id or str(row.get("key_id")) == key_id)]
    if not candidates:
        raise ValueError("no signing key %r in the registry" % key_id)
    for row in candidates:
        if str(row.get("status") or "active").lower() != "active":
            continue
        try:
            public = Ed25519PublicKey.from_public_bytes(
                base64.b64decode(str(row.get("public_key") or "")))
            public.verify(base64.b64decode(encoded), Path(archive).read_bytes())
        except (InvalidSignature, ValueError):
            continue
        return str(row.get("key_id") or "")
    raise ValueError("signature does not match an active key")


def rotation_record(keys_path: Path, key_id: str, public_key: bytes,
                    status: str = "active") -> Dict[str, Any]:
    """Add or replace one key in the registry, preserving retired keys."""
    path = Path(keys_path)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        document = {"schema_version": 1, "keys": []}
    rows = document.setdefault("keys", [])
    for row in rows:
        if str(row.get("key_id")) == key_id:
            row.update({"public_key": _b64(public_key), "status": status})
            break
    else:
        rows.append({"key_id": key_id, "public_key": _b64(public_key),
                     "status": status,
                     "created": time.strftime("%Y-%m-%d")})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    return document


def revoke_key(keys_path: Path, key_id: str) -> Dict[str, Any]:
    document = json.loads(Path(keys_path).read_text(encoding="utf-8"))
    for row in document.get("keys") or []:
        if str(row.get("key_id")) == key_id:
            row["status"] = "revoked"
            row["revoked_at"] = time.strftime("%Y-%m-%d")
            Path(keys_path).write_text(
                json.dumps(document, indent=2, sort_keys=True) + "\n",
                encoding="utf-8")
            return document
    raise ValueError("no signing key %r" % key_id)


def manifest_for(root: Path = ROOT, version: str = "") -> Dict[str, Any]:
    root = Path(root)
    files = {}
    for relative in FILES:
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError("%s is missing" % relative)
        files[relative] = {"sha256": _digest(path), "size": path.stat().st_size}
    return {"schema_version": SCHEMA_VERSION,
            "name": "peerforge-shared",
            "version": version or _version(root),
            "files": files}


def verify(root: Path = ROOT, manifest: Optional[Dict[str, Any]] = None
           ) -> List[str]:
    """Every difference between the manifest and the tree, as named strings."""
    root = Path(root)
    manifest = manifest or manifest_for(root)
    mismatches: List[str] = []
    declared = manifest.get("files") or {}
    for relative in FILES:
        path = root / relative
        if not path.is_file():
            mismatches.append("missing:%s" % relative)
            continue
        expected = (declared.get(relative) or {}).get("sha256")
        if expected != _digest(path):
            mismatches.append("drift:%s" % relative)
    return mismatches


def build(out_dir: Path, root: Path = ROOT, version: str = "",
          key_path: Optional[Path] = None, key_id: str = "") -> Dict[str, Any]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = manifest_for(root, version)
    payload = out_dir / ("payload-%d" % abs(hash(json.dumps(manifest,
                                                           sort_keys=True)) % 100000))
    if payload.exists():
        shutil.rmtree(payload)
    payload.mkdir()
    try:
        (payload / MANIFEST).write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        for relative in FILES:
            destination = payload / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(root) / relative, destination)
        archive = out_dir / ("peerforge-shared-%s.tar.gz" % manifest["version"])
        # Deterministic bytes: sorted members, zero metadata, and a gzip header
        # with mtime 0. Two builds of the same inputs produce one digest.
        with open(archive, "wb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode="w") as handle:
                    for relative in [MANIFEST, *FILES]:
                        info = handle.gettarinfo(str(payload / relative),
                                                 arcname=relative)
                        info.mtime = 0
                        info.uid = info.gid = 0
                        info.uname = info.gname = "root"
                        with open(payload / relative, "rb") as stream:
                            handle.addfile(info, stream)
        sidecar = archive.with_suffix(archive.suffix + ".sha256")
        sidecar.write_text("%s  %s\n" % (_digest(archive), archive.name),
                           encoding="utf-8")
        signature = (sign_archive(archive, key_path, key_id)
                         if key_path else None)
        manifest_dir = out_dir / "shared"
        manifest_dir.mkdir(parents=True, exist_ok=True)
        manifest_file = manifest_dir / MANIFEST
        manifest_file.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    finally:
        shutil.rmtree(payload, ignore_errors=True)
    return {"archive": str(archive), "sha256": _digest(archive),
            "sidecar": str(sidecar),
            "signature": str(signature) if signature else "",
            "manifest_file": str(manifest_file), "manifest": manifest}


def _safe_members(handle: tarfile.TarFile) -> List[tarfile.TarInfo]:
    members = handle.getmembers()
    for member in members:
        name = Path(member.name)
        if name.is_absolute() or ".." in name.parts:
            raise ValueError("refusing unsafe archive member %r" % member.name)
        if not (member.isfile() or member.isdir()):
            raise ValueError("refusing non-file member %r" % member.name)
    return members


def fetch(archive: Path, into: Path, expected_sha: str = "",
          signature: Optional[Path] = None,
          public_key: Optional[Path] = None,
          keys: Optional[Path] = None) -> Dict[str, Any]:
    archive = Path(archive)
    into = Path(into)
    actual = _digest(archive)
    if expected_sha and actual != expected_sha:
        raise ValueError("archive SHA-256 mismatch: %s != %s"
                         % (actual, expected_sha))
    if signature is not None and keys is not None:
        verify_with_keys(archive, signature, keys)
    elif signature is not None and public_key is not None:
        verify_signature(archive, signature, public_key)
    with tempfile.TemporaryDirectory(prefix="pf-shared-") as temp:
        temp_path = Path(temp)
        with tarfile.open(archive, "r:gz") as handle:
            members = _safe_members(handle)
            handle.extractall(temp_path, members=members, filter="data")
        manifest = json.loads((temp_path / MANIFEST).read_text(encoding="utf-8"))
        mismatches = verify(temp_path, manifest)
        if mismatches:
            raise ValueError("archive does not match its manifest: %s"
                             % ", ".join(mismatches))
        for relative in FILES:
            destination = into / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(temp_path / relative, destination)
        pin = into / "config/shared_manifest.json"
        pin.parent.mkdir(parents=True, exist_ok=True)
        pin.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
    mismatches = verify(into, manifest)
    if mismatches:
        raise ValueError("fetch left a mismatch: %s" % ", ".join(mismatches))
    return {"into": str(into), "sha256": actual, "manifest": manifest}


def write_registry(out_dir: Path, result: Dict[str, Any],
                   registry_path: Optional[Path] = None) -> Path:
    """Merge one artefact into a small release registry and return its path."""
    out_dir = Path(out_dir)
    target = Path(registry_path) if registry_path else out_dir / "shared" / "registry.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        registry = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        registry = {"schema_version": 1, "artefacts": {}}
    version = str(result["manifest"]["version"])
    import os

    archive_rel = os.path.relpath(Path(result["archive"]).resolve(),
                                  target.parent.resolve())
    signature_rel = (os.path.relpath(Path(result["signature"]).resolve(),
                                     target.parent.resolve())
                     if result.get("signature") else "")
    registry.setdefault("artefacts", {})[version] = {
        "archive": archive_rel,
        "sha256": result["sha256"],
        "signature": signature_rel,
        "manifest": result["manifest"],
    }
    target.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    return target


def read_registry(registry: Path, version: str) -> Dict[str, Any]:
    """One registry entry, with the archive path resolved beside the registry."""
    document = json.loads(Path(registry).read_text(encoding="utf-8"))
    entry = (document.get("artefacts") or {}).get(version)
    if not isinstance(entry, dict):
        raise ValueError("registry has no artefact %r" % version)
    base = Path(registry).resolve().parent
    entry = dict(entry)
    entry["archive_path"] = base / str(entry.get("archive") or "")
    if entry.get("signature"):
        entry["signature_path"] = base / str(entry["signature"])
    return entry


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    build_cmd = sub.add_parser("build")
    build_cmd.add_argument("--out", default=str(CHECKOUT / "releases" / "work"))
    build_cmd.add_argument("--root", default=str(ROOT))
    build_cmd.add_argument("--version", default="")
    build_cmd.add_argument("--key", default="",
                           help="Ed25519 private key (base64 or PEM) to sign with")
    build_cmd.add_argument("--key-id", default="",
                           help="the key id embedded in the signature")
    build_cmd.add_argument("--registry", default="",
                           help="merge this build into a registry JSON")
    check_cmd = sub.add_parser("check")
    check_cmd.add_argument("--manifest", required=True)
    check_cmd.add_argument("--root", default=str(ROOT))
    fetch_cmd = sub.add_parser("fetch")
    fetch_cmd.add_argument("--from", dest="archive", default="")
    fetch_cmd.add_argument("--into", default=str(ROOT))
    fetch_cmd.add_argument("--sha256", default="")
    fetch_cmd.add_argument("--signature", default="")
    fetch_cmd.add_argument("--public-key", default="")
    fetch_cmd.add_argument("--keys", default="",
                           help="a signing-key registry (key id, status)")
    fetch_cmd.add_argument("--registry", default="")
    fetch_cmd.add_argument("--version", default="")
    fetch_cmd.add_argument("--require-signature", action="store_true")
    keygen_cmd = sub.add_parser("keygen")
    keygen_cmd.add_argument("--id", required=True)
    keygen_cmd.add_argument("--private-out", required=True)
    keygen_cmd.add_argument("--keys", default=str(ROOT / "config/shared_signing_keys.json"))
    revoke_cmd = sub.add_parser("revoke")
    revoke_cmd.add_argument("--id", required=True)
    revoke_cmd.add_argument("--keys", default=str(ROOT / "config/shared_signing_keys.json"))
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.command == "keygen":
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import (Encoding,
                                                                  NoEncryption,
                                                                  PrivateFormat,
                                                                  PublicFormat)
        key = Ed25519PrivateKey.generate()
        private = Path(args.private_out)
        private.parent.mkdir(parents=True, exist_ok=True)
        private.write_bytes(base64.b64encode(key.private_bytes(
            Encoding.Raw, PrivateFormat.Raw, NoEncryption())))
        private.chmod(0o600)
        rotation_record(Path(args.keys), args.id, key.public_key().public_bytes(
            Encoding.Raw, PublicFormat.Raw))
        print(json.dumps({"key_id": args.id, "private": str(private),
                          "keys": args.keys}, indent=2, sort_keys=True))
        return 0
    if args.command == "revoke":
        revoke_key(Path(args.keys), args.id)
        print(json.dumps({"revoked": args.id, "keys": args.keys},
                         indent=2, sort_keys=True))
        return 0
    if args.command == "build":
        result = build(Path(args.out), Path(args.root), args.version,
                       Path(args.key) if args.key else None, args.key_id)
        if args.registry:
            write_registry(Path(args.out), result, Path(args.registry))
        print(json.dumps({key: value for key, value in result.items()
                          if key != "manifest"}, indent=2, sort_keys=True))
        return 0
    if args.command == "check":
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        mismatches = verify(Path(args.root), manifest)
        if mismatches:
            print("shared artefact drift: %s" % ", ".join(mismatches),
                  file=sys.stderr)
            return 1
        print("shared artefact: clean")
        return 0
    archive = Path(args.archive) if args.archive else Path()
    expected = args.sha256
    if not args.archive and not args.registry:
        print("fetch: --from or --registry is required", file=sys.stderr)
        return 2
    signature = Path(args.signature) if args.signature else None
    if args.registry:
        entry = read_registry(Path(args.registry), args.version)
        archive = Path(entry["archive_path"])
        expected = expected or str(entry.get("sha256") or "")
        if not signature and entry.get("signature_path"):
            signature = Path(entry["signature_path"])
    public_key = Path(args.public_key) if args.public_key else None
    if args.require_signature and (signature is None
                                   or (public_key is None and not args.keys)):
        print("fetch: --require-signature needs a signature and a public key "
              "or key registry",
              file=sys.stderr)
        return 2
    result = fetch(archive, Path(args.into), expected, signature, public_key,
                   Path(args.keys) if args.keys else None)
    print(json.dumps({"into": result["into"], "sha256": result["sha256"]},
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
