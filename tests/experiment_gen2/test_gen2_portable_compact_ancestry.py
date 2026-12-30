"""Compact must not promise a playable archive after dropping required Saved evidence."""

import json
import lzma
import sqlite3
import zlib
from contextlib import closing
from hashlib import sha256

import pytest

from beta_engine.experiment_gen2 import portable
from beta_engine.experiment_gen2.l5store import XZ_MAGIC
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)
from beta_engine.experiment_gen2.runtime_l5 import l5_unchanged_root
from tests.experiment_gen2.test_gen2_portable_full_archive import (
    _resign_manifest_entry,
    _rewrite_zip,
)
from tests.support.gen2_compact_ancestry import (
    archive,
    build,
    opened,
    reject_compact,
    transfer,
)
from tests.support.gen2_legacy_rng import audit

pytestmark = pytest.mark.smoke


@pytest.fixture(autouse=True)
def verification():
    with configured_l5_verification_env():
        yield


@pytest.mark.parametrize("scenario", ["unplayed", "early-fork", "restore"])
@pytest.mark.parametrize("cohorts", [False, True], ids=["v2", "v3"])
def test_requires_ancestry_before_publication(tmp_path, scenario, cohorts):
    source = tmp_path / "source.sqlite"
    info = build(source, scenario, cohorts=cohorts)
    run, _, pointer, steps = info
    audit(source, run, pointer, steps)
    reject_compact(source, pointer)
    full = transfer(source, tmp_path / "full.sqlite", info, "full")
    custom = transfer(source, tmp_path / "custom.sqlite", info, "custom")
    assert full == custom


@pytest.mark.parametrize("scenario", ["ordinary", "late-fork", "restore-played", "closed-fork"])
def test_compact_uses_selected_sporting_position(tmp_path, scenario):
    source = tmp_path / "source.sqlite"
    info = build(source, scenario)
    transfer(source, tmp_path / "import.sqlite", info, "compact")


def test_compact_again_uses_native_origin_not_the_previous_compact_id(tmp_path):
    source = tmp_path / "source.sqlite"
    run, base, pointer, steps = build(source, "ordinary", cohorts=True)
    audit(source, run, pointer, steps)
    raw = archive(source, pointer, "compact")
    imported = tmp_path / "first.sqlite"
    portable.import_standalone_archive(raw, imported)
    transfer(imported, tmp_path / "second.sqlite", (run, base, pointer, 0), "compact")


def test_restore_reopens_indirect_receipt_and_invalidates_review(tmp_path):
    source = tmp_path / "source.sqlite"
    run, base, pointer, steps = build(source, "closed-fork")
    audit(source, run, pointer, steps)
    review = portable.preview_compact_snapshot(source, branch_id=pointer)
    with opened(source, run, base, pointer) as rt:
        rt.restore("rev-second", "back-to-first-command")
        assert rt.windows["tour.receipts"].base == 0
    audit(source, run, pointer, steps)
    before = sha256(source.read_bytes()).digest()
    destination = tmp_path / "previous.sqg2"
    destination.write_bytes(b"untouched")
    with pytest.raises(portable.PortableArchiveError) as exc:
        portable.export_compact_snapshot(
            source, destination, branch_id=pointer,
            expected_branch_heads=review["expected_branch_heads"],
            expected_archive_digest=review["archive_digest"],
        )
    assert exc.value.code == "compact_snapshot_requires_saved_ancestry"
    assert destination.read_bytes() == b"untouched"
    assert sha256(source.read_bytes()).digest() == before


@pytest.mark.parametrize("dependency", ["first", "root_tour"])
@pytest.mark.parametrize("code", ["missing_dependency", "corrupt_source_blob"])
def test_damaged_source_receipt_is_not_an_ancestry_refusal(tmp_path, dependency, code):
    source = tmp_path / "invalid.sqlite"
    run, base, pointer, steps = build(source, "ordinary")
    audit(source, run, pointer, steps)
    review = portable.preview_compact_snapshot(source, branch_id=pointer)
    with opened(source, run, base, pointer) as rt:
        tour = rt.store.get_json(rt.header["components"]["calendar_tour_authority"])
        first, = tour["seqs"]["tour.receipts"]["window"]
        digest = first if dependency == "first" else tour["root_tour"]
    with closing(sqlite3.connect(source)) as db, db:
        if code == "missing_dependency":
            changed = db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
        else:
            changed = db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (zlib.compress(b"{}"), digest))
        assert changed.rowcount == 1
    before = sha256(source.read_bytes()).digest()
    with pytest.raises(portable.PortableArchiveError, match=digest[:12]) as exc:
        portable.preview_compact_snapshot(source, branch_id=pointer)
    assert exc.value.code == code
    assert sha256(source.read_bytes()).digest() == before
    install = tmp_path / "install"
    install.mkdir()
    with pytest.raises(portable.PortableArchiveError, match=digest[:12]) as exporting:
        portable.export_compact_snapshot(
            source, install / "career.sqg2", branch_id=pointer,
            expected_branch_heads=review["expected_branch_heads"],
            expected_archive_digest=review["archive_digest"],
        )
    assert exporting.value.code == code
    assert not list(install.iterdir())
    assert sha256(source.read_bytes()).digest() == before


def test_compact_still_rejects_damaged_evidence(tmp_path):
    source = tmp_path / "source.sqlite"
    run, base, pointer, steps = build(source, "ordinary")
    audit(source, run, pointer, steps)
    with opened(source, run, base, pointer) as rt:
        tour = rt.store.get_json(rt.header["components"]["calendar_tour_authority"])
        digest, = tour["seqs"]["tour.receipts"]["window"]
        receipt, = rt.signed.receipts
        assert l5_unchanged_root(rt.signed, rt) is rt.signed
        changed = receipt.model_copy(deep=True)
        changed.request["command"]["expected_saved_head"] = "missing-ancestor"
        with pytest.raises(ValueError, match="lacks its actual Saved root"):
            l5_unchanged_root(rt.signed.model_copy(update={"receipts": (changed,)}), rt)

    def wrong_manifest(members):
        name = "manifest.json"
        doc = json.loads(members[name][0])
        doc["compact_source"]["source_root"] = "0" * 64
        members[name] = u_text(doc).encode(), members[name][1]

    def wrong_root(members):
        name = "revisions.jsonl"
        row = json.loads(members[name][0])
        row["root"] = "0" * 64
        members[name] = (u_text(row) + "\n").encode(), members[name][1]
        _resign_manifest_entry(members, name)

    def wrong_receipt(members):
        name = "blobs/" + digest
        packed, codec = members[name]
        compression = lzma if packed.startswith(XZ_MAGIC) else zlib
        record = json.loads(compression.decompress(packed))
        record["request"]["command"]["expected_saved_head"] = "missing-ancestor"
        members[name] = compression.compress(u_text(record).encode()), codec
        _resign_manifest_entry(members, name)

    before = sha256(source.read_bytes()).digest()
    raw = archive(source, pointer, "compact")
    install = tmp_path / "install"
    install.mkdir()
    for change, code, message in (
        (wrong_manifest, "invalid_manifest", "source_root differs"),
        (wrong_root, "hash_mismatch", "header SHA-256 differs"),
        (wrong_receipt, "hash_mismatch", digest[:12]),
    ):
        damaged = _rewrite_zip(raw, change)
        with pytest.raises(portable.PortableArchiveError, match=message) as validation:
            portable.validate_archive_file(damaged)
        with pytest.raises(portable.PortableArchiveError, match=message) as importing:
            portable.import_standalone_archive(damaged, install / "target.sqlite")
        assert validation.value.code == importing.value.code == code
        assert not list(install.iterdir())
        assert sha256(source.read_bytes()).digest() == before
