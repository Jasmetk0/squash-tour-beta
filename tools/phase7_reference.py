"""Opt-in private reference retrieval. No publication, auth provisioning or token storage."""
from __future__ import annotations

import argparse
from contextlib import closing
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re

from tools import phase7_blocks as blocks

CATALOG = "squash.private.reference-catalog.v1"
MAX_CATALOG = 32 * 1024 * 1024


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,256}", value):
        raise ValueError("Invalid Drive object ID")
    return value


def _unique(items):
    mapping = {}
    for key, value in items:
        if key in mapping:
            raise ValueError("Duplicate reference or object")
        mapping[key] = value
    return mapping


class ReadOnlyDrive:
    """Fixed Google API endpoint. No redirects, writes, discovery by file name or fallback."""

    def __init__(self, token):
        if not token or any(char.isspace() for char in token):
            raise ValueError("Provide a scoped access token via the local credential provider")
        self._token = token

    def _read(self, object_id, query, limit):
        route = "/drive/v3/files/" + _identifier(object_id) + "?" + query
        headers = {"Authorization": "Bearer " + self._token, "Accept-Encoding": "identity"}
        with closing(HTTPSConnection("www.googleapis.com", timeout=30)) as client:
            client.request("GET", route, headers=headers)
            with client.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f"Drive read refused (HTTP {response.status})")
                return blocks.bounded_read(response, limit)

    def metadata(self, object_id):
        fields = "id,parents,trashed,ownedByMe,shared,driveId,mimeType"
        meta = json.loads(self._read(object_id, "fields=" + fields, 16384))
        if meta["id"] != object_id or meta.get("driveId") or meta.get("ownedByMe") is not True:
            raise ValueError("Expected private My Drive ownership")
        if meta.get("trashed") is not False or meta.get("shared") is not False:
            raise ValueError("Shared, deleted or indeterminate Drive item")
        return meta

    def download(self, object_id, folder, limit):
        metadata = self.metadata(object_id)
        if metadata["parents"] != [folder] or metadata["mimeType"].startswith("application/vnd.google-apps."):
            raise ValueError("Wrong parent or non-binary object")
        return self._read(object_id, "alt=media", limit)


class RemoteObjects:
    def __init__(self, drive, folder, mapping):
        self.drive = drive
        self.folder = folder
        self.mapping = mapping

    def get(self, key, limit):
        return self.drive.download(_identifier(self.mapping[blocks.checked_id(key)]), self.folder, limit)


def resolve(drive, folder, catalogue_id, pinned_digest, name):
    """The bootstrap pins come from outside Drive. Never infer them from an untrusted catalogue."""
    folder = _identifier(folder)
    if drive.metadata(folder)["mimeType"] != "application/vnd.google-apps.folder":
        raise ValueError("Not a reference folder")
    raw = drive.download(_identifier(catalogue_id), folder, MAX_CATALOG)
    if blocks.digest(raw) != blocks.checked_id(pinned_digest):
        raise ValueError("Untrusted catalogue version")
    catalogue = json.loads(raw, object_pairs_hook=_unique)
    if catalogue["schema"] != CATALOG or catalogue["folder_id"] != folder:
        raise ValueError("Wrong catalogue or reference namespace")
    entry = catalogue["entries"][name]
    if entry["status"] != "verified":
        raise ValueError("Reference is not verified")
    return (RemoteObjects(drive, folder, catalogue["objects"]),
            blocks.checked_id(entry["recipe_sha256"]), blocks.checked_id(entry["manifest_sha256"]))


def _restore_named(target, name, replay):
    # Remove the secret before the verifier starts any local Git commands.
    drive = ReadOnlyDrive(os.environ.pop("SQUASH_DRIVE_ACCESS_TOKEN", None))
    store, recipe, manifest = resolve(
        drive, os.environ["SQUASH_REFERENCE_FOLDER"], os.environ["SQUASH_CATALOG_ID"],
        os.environ["SQUASH_CATALOG_SHA256"], name)
    return blocks.restore(store, target, recipe, manifest, replay=replay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    pack = sub.add_parser("pack")
    pack.add_argument("archive", type=Path)
    pack.add_argument("store", type=Path)
    pack.add_argument("--manifest-sha256", required=True)
    local = sub.add_parser("restore-local")
    local.add_argument("store", type=Path)
    local.add_argument("--manifest-sha256", required=True)
    local.add_argument("--recipe-sha256", required=True)
    remote = sub.add_parser("restore-drive")
    remote.add_argument("name")
    for recover in (local, remote):
        recover.add_argument("target", type=Path)
        recover.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.action == "restore-drive":
        return _restore_named(args.target, args.name, args.replay)
    os.environ.pop("SQUASH_DRIVE_ACCESS_TOKEN", None)
    if args.action == "pack":
        return blocks.pack(args.archive, args.store, args.manifest_sha256)
    return blocks.restore(blocks.LocalObjects(args.store), args.target,
                          args.recipe_sha256, args.manifest_sha256, replay=args.replay)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with verification enabled")
    print(json.dumps(main()))
