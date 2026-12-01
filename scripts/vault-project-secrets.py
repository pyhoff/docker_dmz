#!/usr/bin/env python3
"""Migrate and restore workstation project .secrets paths through Vault KV v2."""

import argparse
import base64
import gzip
import hashlib
import http.client
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import ssl
import stat
import subprocess
import sys
import tarfile
import tempfile


PROJECTS = ("artex-lab", "cert-manager", "k8-monitoring", "seclab/lab-infra")
HOST = "vault.local.4hoff.com"
KV_ROOT = "/v1/base-infra/data/projects"
CHUNK_SIZE = 384 * 1024 - 1024
MAX_ARCHIVE_SIZE = 128 * 1024 * 1024


class MigrationError(Exception):
    pass


class Vault:
    def __init__(self, token_file):
        self.token_file = token_file
        self.context = ssl.create_default_context()

    def request(self, method, path, body=None):
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(self.token_file, flags), "rb") as token_file:
            info = os.fstat(token_file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise MigrationError("The Vault Agent token file is not private.")
            token = token_file.read(8193).strip().decode("ascii")
        if not re.fullmatch(r"[!-~]{1,8192}", token):
            raise MigrationError("The Vault Agent token has an invalid format.")
        headers = {"X-Vault-Token": token, "Content-Type": "application/json"}
        encoded = json.dumps(body, separators=(",", ":")).encode() if body is not None else None
        connection = http.client.HTTPSConnection(HOST, context=self.context, timeout=20)
        try:
            connection.request(method, path, body=encoded, headers=headers)
            response = connection.getresponse()
            content = response.read(2 * CHUNK_SIZE)
            return response.status, content
        finally:
            connection.close()

    def read(self, path):
        status, content = self.request("GET", path)
        if status == 404:
            return None
        if status != 200:
            raise MigrationError(f"Vault read failed (HTTP {status}).")
        result = json.loads(content)["data"]
        if result["metadata"]["deletion_time"] or result["metadata"]["destroyed"]:
            raise MigrationError("A Vault record has scheduled deletion or is destroyed.")
        return result["data"]

    def create(self, path, record):
        status, _ = self.request("POST", path, {"options": {"cas": 0}, "data": record})
        if status in (200, 204):
            return
        if status == 400 and self.read(path) == record:
            return
        raise MigrationError(f"Vault create-only write failed (HTTP {status}).")


def source_signature(source):
    signature = {}
    device = source.lstat().st_dev
    for item in [source, *source.rglob("*")]:
        info = item.lstat()
        if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            raise MigrationError("A source contains a symbolic link or special file.")
        if info.st_uid != os.getuid() or info.st_dev != device:
            raise MigrationError("A source contains a different owner or filesystem.")
        signature[item.relative_to(source)] = (
            info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
        )
    return signature


def pack(source):
    before = source_signature(source)
    with io.BytesIO() as buffer:
        with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|", dereference=True) as archive:
                archive.add(source, arcname=".secrets")
        content = buffer.getvalue()
    if source_signature(source) != before:
        raise MigrationError("A source changed while it was being archived.")
    return content, before


def stash(vault, root, content):
    digest = hashlib.sha256(content).hexdigest()
    chunks = range(0, len(content), CHUNK_SIZE)
    manifest = {"format": "tar+gzip", "sha256": digest, "size": len(content), "chunks": len(chunks)}
    manifest_path = f"{root}/manifest"
    previous = vault.read(manifest_path)
    if previous is not None:
        if previous != manifest:
            raise MigrationError("Vault already has a different archive at this path.")
        return
    for index, start in enumerate(chunks):
        encoded = base64.b64encode(content[start : start + CHUNK_SIZE]).decode("ascii")
        vault.create(f"{root}/archives/{digest}/{index:05d}", {"base64": encoded})
    vault.create(manifest_path, manifest)


def fetch(vault, root):
    manifest = vault.read(f"{root}/manifest")
    if manifest is None:
        raise MigrationError("The Vault archive manifest is missing.")
    digest, size, chunks = (manifest[key] for key in ("sha256", "size", "chunks"))
    if (
        manifest["format"] != "tar+gzip"
        or not re.fullmatch(r"[0-9a-f]{64}", digest)
        or not 0 < size <= MAX_ARCHIVE_SIZE
        or chunks != (size + CHUNK_SIZE - 1) // CHUNK_SIZE
    ):
        raise MigrationError("The Vault archive manifest is invalid.")
    content = bytearray()
    for index in range(chunks):
        chunk = vault.read(f"{root}/archives/{digest}/{index:05d}")
        if chunk is None:
            raise MigrationError(f"Vault archive chunk {index} is missing.")
        data = base64.b64decode(chunk["base64"], validate=True)
        if len(data) != min(CHUNK_SIZE, size - len(content)):
            raise MigrationError(f"Vault archive chunk {index} has an invalid size.")
        content.extend(data)
    if hashlib.sha256(content).hexdigest() != digest:
        raise MigrationError("The downloaded archive does not match its checksum.")
    return content


def extract(content, directory):
    def private_filter(member, destination):
        parts = PurePosixPath(member.name).parts
        if not parts or parts[0] != ".secrets" or ".." in parts:
            raise MigrationError("The archive contains a path outside .secrets.")
        if not (member.isdir() or member.isfile()):
            raise MigrationError("The archive contains a link or special file.")
        checked = tarfile.tar_filter(member, destination)
        mode = member.mode & (0o700 if len(parts) == 1 else 0o777)
        return checked.replace(mode=mode, uid=None, gid=None, uname=None, gname=None)

    with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
        archive.extractall(directory, filter=private_filter)
    if not (directory / ".secrets").exists():
        raise MigrationError("The archive has no .secrets root.")


def relocate(source, destination):
    result = subprocess.run(
        ["mv", "--no-copy", "--update=none-fail", "-T", "--", source, destination],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode:
        raise MigrationError(f"Could not move {source} to {destination}.")


def remove_sources(verified):
    staged = []
    try:
        for source, signature in verified:
            if source_signature(source) != signature:
                raise MigrationError("A verified source changed before removal.")
            holding = Path(tempfile.mkdtemp(prefix=".vault-migration-", dir=source.parent))
            try:
                relocate(source, holding / source.name)
            except (OSError, MigrationError):
                holding.rmdir()
                raise
            staged.append((source, holding))
            relocated = source_signature(holding / source.name)
            root = Path(".")
            # Renaming the root changes its ctime without changing its contents.
            relocated[root] = (*relocated[root][:-1], signature[root][-1])
            if relocated != signature:
                raise MigrationError("A verified source changed during removal.")
    except (OSError, MigrationError):
        for source, holding in reversed(staged):
            try:
                relocate(holding / source.name, source)
                holding.rmdir()
            except (OSError, MigrationError):
                print(f"An original copy remains at {holding / source.name}.", file=sys.stderr)
        raise
    for source, holding in staged:
        try:
            shutil.rmtree(holding)
        except OSError:
            raise MigrationError(f"Could not clean up the staged copy at {holding}.") from None
        print(f"{source}: removed local copy", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("copy", "move", "restore"))
    parser.add_argument("projects", nargs="+", choices=PROJECTS)
    args = parser.parse_args()
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    vault = Vault(runtime / "vault-agent/token")
    verified = []
    for project in dict.fromkeys(args.projects):
        source = Path.home() / "projects" / project / ".secrets"
        root = f"{KV_ROOT}/{project}/.secrets"
        if args.action == "restore":
            if os.path.lexists(source):
                raise MigrationError(f"{source} already exists.")
            with tempfile.TemporaryDirectory(prefix=".vault-restore-", dir=source.parent) as directory:
                extract(fetch(vault, root), Path(directory))
                relocate(Path(directory) / source.name, source)
            print(f"{source}: restored with owner-only access", flush=True)
            continue
        content, signature = pack(source)
        if len(content) > MAX_ARCHIVE_SIZE:
            raise MigrationError(f"{project}: archive exceeds the migration size limit.")
        print(f"{project}: archiving {len(signature)} paths in {len(content):,} compressed bytes", flush=True)
        stash(vault, root, content)
        restored = fetch(vault, root)
        if restored != content:
            raise MigrationError(f"{project}: Vault readback differs from the local archive.")
        with tempfile.TemporaryDirectory(prefix="vault-restore-test-", dir=runtime) as directory:
            extract(restored, Path(directory))
        verified.append((source, signature))
        print(f"{project}: verified Vault readback and test restore", flush=True)
    if args.action == "move":
        remove_sources(verified)


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except MigrationError as error:
        sys.exit(str(error))
    except (OSError, ValueError, TypeError, KeyError, tarfile.TarError, http.client.HTTPException) as error:
        sys.exit(f"Migration stopped due to {type(error).__name__}.")
