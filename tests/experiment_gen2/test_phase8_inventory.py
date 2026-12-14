"""Offline Drive pagination and conservative accounting, no provider credentials."""
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from tools import phase8_budget as budget
from tools import phase8_inventory as inventory

pytestmark = pytest.mark.smoke


def _item(key, parent, size=None):
    item = dict(id=key, ownedByMe=True, shared=False, trashed=False, parents=[parent],
                permissions=[dict(type="user", role="owner")], version="2",
                mimeType="application/vnd.google-apps.folder", quotaBytesUsed="0")
    if size is not None:
        item.update(mimeType="application/octet-stream", headRevisionId="current",
                    size=str(size), quotaBytesUsed=str(size))
    return item


class _Reader:
    folder_id = "refs"

    def __init__(self):
        self.items = {
            "project": _item("project", "external"),
            "refs": _item("refs", "project"),
            "pack": dict(_item("pack", "refs", 80), sha256Checksum="c" * 64),
            "archive": _item("archive", "external"),
            "copy": _item("copy", "archive", 80),
            "discard": dict(_item("discard", "external", 20), trashed=True, quotaBytesUsed="55"),
        }
        self.quota = dict(limit="3000", usage="1500")
        self.checks = 0

    def check_folder(self):
        self.checks += 1

    def _read(self, route, limit=16384):
        part = urlsplit(route)
        query = parse_qs(part.query)
        assert not part.netloc and "alt" not in query
        assert "name" not in query["fields"][0]
        data = self.page(part.path, query)
        raw = json.dumps(data).encode()
        assert len(raw) <= limit
        return raw

    def page(self, path, query):
        if path == "/drive/v3/about":
            return {"storageQuota": self.quota}
        if path == "/drive/v3/files":
            assert query["corpora"] == ["user"]
            key = query["q"][0].split("'")[1]
            assert query["q"] == [f"'{key}' in parents"]
            if "pageToken" not in query:
                return dict(files=[], nextPageToken="more+&=x", incompleteSearch=False)
            assert query["pageToken"] == ["more+&=x"]
            children = [v for v in self.items.values() if v["parents"] == [key]]
            return dict(files=children, incompleteSearch=False)
        if path.endswith("/revisions"):
            key = path.split("/")[-2]
            if key == "pack" and "pageToken" not in query:
                return dict(revisions=[dict(id="prior", size="25")], nextPageToken="next")
            return dict(revisions=[dict(id="current", size=self.items[key]["size"])])
        assert path.startswith("/drive/v3/files/")
        return self.items[path.split("/")[-1]]


def _options():
    return dict(coverage=dict.fromkeys(budget.SCOPES, True), reserved_bytes=10, staging_bytes=5)


def _collect(reader, **changes):
    args = dict(roots={"project": "other", "archive": "archive"}, kinds={"refs": "pack"},
                detached={"discard": "backup"}, **_options())
    return inventory.collect(reader, **{**args, **changes})


def test_recursive_paginated_private_inventory_counts_versions_trash_and_copies():
    reader = _Reader()
    result = _collect(reader)
    assert reader.checks == 2 and result["account_free_bytes"] == 1500
    check = budget.plan(result, {"c" * 64: 80, "d" * 64: 11}, logical_bytes=600, local_bytes=900,
                        reuse_ids={"c" * 64: "pack"})
    assert check["by_kind"] == {"pack": 105, "archive": 80, "trash": 55}
    assert check["physical_bytes"] == 240
    assert check["peak_bytes"] == 266 and check["allowed"]
    partial = _collect(reader, coverage={"all_pages": True})
    assert not budget.plan(partial, {}, logical_bytes=0, local_bytes=0)["allowed"]


@pytest.mark.parametrize("bad", [
    {"size": None}, {"quotaBytesUsed": None}, {"headRevisionId": "foreign"},
    {"shared": True}, {"ownedByMe": False}, {"permissions": []},
    {"mimeType": "application/vnd.google-apps.document"},
    {"mimeType": "application/vnd.google-apps.shortcut"},
])
def test_unverifiable_file_blocks_scan(bad):
    reader = _Reader()
    reader.items["pack"].update(bad)
    with pytest.raises((ValueError, PermissionError)):
        _collect(reader)


def test_refuse_unknown_space_unscoped_roots_and_unaccounted_destinations():
    reader = _Reader()
    for changes in (dict(roots={"root": "other"}), dict(roots={"archive": "archive"}, kinds={}),
                    dict(roots={"project": "other", "refs": "pack"})):
        with pytest.raises(ValueError):
            _collect(reader, **changes)
    del reader.items["refs"]["quotaBytesUsed"]
    with pytest.raises(ValueError):
        _collect(reader)
    reader = _Reader()
    del reader.quota["limit"]
    with pytest.raises(ValueError):
        _collect(reader)


@pytest.mark.parametrize("fault", ["cycle", "gap", "duplicate", "changed", "wrong_size"])
def test_broken_pagination_and_concurrent_changes_block_scan(fault):
    class Broken(_Reader):
        def page(self, path, query):
            data = super().page(path, query)
            if path == "/drive/v3/files" and fault == "gap":
                data["incompleteSearch"] = True
            if path.endswith("/pack/revisions") and "pageToken" in query:
                if fault == "cycle":
                    data["nextPageToken"] = "next"
                elif fault == "duplicate":
                    data["revisions"].append(dict(id="prior", size="25"))
                elif fault == "changed":
                    self.items["pack"]["version"] = "3"
                elif fault == "wrong_size":
                    data["revisions"][0]["size"] = "79"
            return data

    with pytest.raises(ValueError):
        _collect(Broken())


def test_ceiling_requires_authoritative_extra_bound_and_never_reports_exact_usage():
    reader = _Reader()

    def estimate(extra, **options):
        return inventory.plan_ceiling(reader, {"f" * 64: 5}, owner_extra_bytes=extra,
                                      logical_bytes=100, local_bytes=200, **{**_options(), **options})

    assert not estimate(None)["allowed"]
    assert not estimate(1, coverage={})["allowed"]
    check = estimate(60)
    assert check["allowed"] and check["physical_bytes"] is None
    assert check["peak_ceiling_bytes"] == 1580
    assert estimate(budget.LIMIT - 1520)["reason"] == "project_limit"
    reader.quota["limit"] = "1519"
    assert estimate(60)["reason"] == "account_space"


def test_out_of_band_document_history_is_bound_to_size_and_version():
    reader = _Reader()
    doc = _item("locator", "refs", 1024)
    doc.update(mimeType="application/vnd.google-apps.document")
    del doc["headRevisionId"]
    reader.items["locator"] = doc
    with pytest.raises(ValueError):
        _collect(reader)
    ledger = dict(version=2, size=1024, previous_bytes=88)
    for wrong in (dict(version=3), dict(size=1), dict(previous_bytes=-1), dict(previous_bytes=None)):
        with pytest.raises(ValueError):
            _collect(reader, documents={"locator": {**ledger, **wrong}})
    report = _collect(reader, documents={"locator": ledger})
    report.verify(reader)
    assert report.direct_ids == {"pack"}
    assert next(r for r in report["files"] if r["id"]=="locator")["previous_bytes"] == 88
    with pytest.raises(PermissionError):
        report.verify(_Reader())
    reader._root = "other"
    with pytest.raises(ValueError):
        _collect(reader)
