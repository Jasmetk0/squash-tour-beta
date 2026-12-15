"""Internal private checkpoint launcher. Never places credentials on argv.

Use separate local directories for the object store, out-of-band authority
and disposable workspace. No cloud writes from this command line.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile
import uuid

from tools import phase8_catalog as catalog
from tools import phase8_packs as packs
from tools.phase7_reference import _identifier
from tools.phase8_drive import Drive

v1 = packs.v1


class Vault:
    """A local, immutable binary store for offline operation, never a synced mount."""

    local_only = True

    def __init__(self, path):
        self.path = packs.private(path)
        self.folder_id = _identifier(v1.bounded_file(packs.private(self.path / "namespace"), 256).decode("ascii"))
        self.files = packs.private(self.path / "objects")
        if not self.files.is_dir():
            raise ValueError("Missing local vault")

    def get(self, item, limit):
        return v1.bounded_file(packs.private(self.files / _identifier(item)), limit)

    def reserve(self):
        return uuid.uuid4().hex

    def put(self, data, *, file_id):
        dest = packs.private(self.files / _identifier(file_id))
        if not os.path.lexists(dest):
            with tempfile.TemporaryDirectory(dir=self.path) as temp:
                src = Path(temp) / "stage"
                src.write_bytes(data)
                src.chmod(0o600)
                packs.cp._sync(src)
                os.link(src, dest)
                packs.cp._sync_directory(self.files)
        if self.get(file_id, len(data)) != data:
            raise ValueError("Conflicting local object")
        return file_id

    def inventory(self):
        """For the isolated local vault only. Cannot attest cloud coverage."""
        rows = []
        for obj in self.files.iterdir():
            path = packs.private(obj)
            _identifier(path.name)
            if not path.is_file():
                raise ValueError("Unexpected local object")
            size = path.stat().st_size
            rows.append(dict(id=path.name, size=size, charged_bytes=size, previous_bytes=0,
                             sha256=packs.cp._sha(path), kind="pack"))
        usage = dict(files=rows, account_free_bytes=packs.shutil.disk_usage(self.path).free)
        return catalog.Snapshot(self, (r["id"] for r in rows), usage)


def initialize(path, state):
    path, state = packs.private(path), packs.private(state)
    packs.separate(path, state)
    packs.cp._absent([path,state])
    path.mkdir(mode=0o700)
    folder = uuid.uuid4().hex
    namespace = path / "namespace"
    namespace.write_text(folder, encoding="ascii")
    packs.cp._sync(namespace)
    (path / "objects").mkdir(mode=0o700)
    packs.cp._sync_directory(path)
    packs.cp._sync_directory(path.parent)
    catalog.initialize(state, folder)


def _previous(vault, pin, name, stage):
    if not name:
        return None
    data = catalog.catalog_at(vault, pin)
    entry = data["entries"][name]
    source = catalog._Source(vault, data["objects"])
    prior = entry["index"], entry["manifest"]
    cache = v1.LocalObjects(stage)
    raw = v1._verified(source, prior[0], packs.MAX_INDEX)
    index = packs.Index(raw, *prior)
    cache.put(raw)
    packs.populate(index, cache, source)
    return prior


def save(vault, state, work, name, archive, manifest, previous=None, *, dry_run=False):
    """Use a fresh temporary staging area. The Phase 6 source remains intact."""
    if type(vault) is not Vault:
        raise TypeError("Local vault required")
    archive, state, work = map(packs.private, (archive,state,work))
    for a,b in ((archive,vault.path),(state,vault.path),(work,vault.path),
                (archive,state),(archive,work),(state,work)):
        packs.separate(a,b)
    pin = catalog.trusted(state, vault.folder_id)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        stage = Path(temp) / "stage"
        audit = Path(temp) / "audit"
        stage.mkdir(mode=0o700)
        audit.mkdir(mode=0o700)
        prior = _previous(vault, pin, previous, stage)
        receipt = packs.pack(archive, stage, manifest, previous=prior)
        _, cost = catalog.publish(vault, state, pin, name, stage, receipt, vault.inventory, audit,
                                  dry_run=dry_run)
    return dict(dry_run=dry_run, local_vault_bytes=cost["projected_bytes"], new_bytes=cost["delta_bytes"],
                database_bytes=receipt["database_bytes"], packs=receipt["packs"])


def main():
    token = os.environ.pop("SQUASH_DRIVE_ACCESS_TOKEN", None)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trust", type=Path, required=True, help="Local independent trust directory")
    parser.add_argument("--vault", type=Path, help="Offline local vault only")
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("init-local")
    add = cmds.add_parser("save-local")
    add.add_argument("key")
    add.add_argument("archive", type=Path)
    add.add_argument("receipt", type=Path, help="Independent Phase 6 JSON receipt")
    add.add_argument("--dry-run", action="store_true", help="Verify and estimate without publication")
    add.add_argument("--previous", help="Prior reference key on the same timeline")
    add.add_argument("--work", type=Path, required=True)
    for mode in ("local","drive"):
        cmds.add_parser("list-" + mode)
        restore = cmds.add_parser("restore-" + mode)
        restore.add_argument("key")
        restore.add_argument("target", type=Path)
        restore.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    state = packs.private(args.trust)
    if args.action.endswith("-drive"):
        if args.vault or os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
            raise PermissionError("Use a private Drive reader")
        remote = Drive(token, os.environ["SQUASH_REFERENCE_FOLDER"],
                       project_id=os.environ["SQUASH_PROJECT_FOLDER"])
    else:
        if not args.vault:
            parser.error("Provide a local vault")
        if args.action == "init-local":
            initialize(args.vault, state)
            return {"initialized": True}
        remote = Vault(args.vault)
        packs.separate(state, remote.path)
        if args.action == "save-local":
            receipt = packs.private(args.receipt)
            packs.separate(packs.private(args.archive), receipt)
            return save(remote,state,args.work,args.key,args.archive,
                        catalog._read(receipt)["manifest_sha256"],args.previous,dry_run=args.dry_run)
    pin = catalog.trusted(state, remote.folder_id)
    if args.action.startswith("list-"):
        return {"references": sorted(catalog.catalog_at(remote,pin)["entries"]) if pin else []}
    for path in (args.target, args.cache):
        packs.separate(packs.private(path),state)
        if isinstance(remote, Vault):
            packs.separate(packs.private(path),remote.path)
    result = catalog.recover(remote,pin,args.key,args.cache,args.target)
    return dict(restored=True, replayed=result["replay"] is not None)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable verification")
    try:
        print(json.dumps(main()))
    except Exception as exc:
        # Private keys, locations, HTTP responses and identifiers stay off public logs.
        raise SystemExit(f"Reference operation stopped ({type(exc).__name__})") from None
