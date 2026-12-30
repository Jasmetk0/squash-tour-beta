"""Differentiate Compact source failures from an intact but non-portable sporting position."""

import lzma
import sqlite3
import zlib
from contextlib import closing
from hashlib import sha256
from shutil import copyfile

import pytest

from beta_engine.experiment_gen2 import portable
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import u_text
from beta_engine.experiment_gen2.portable import container, packed_blob
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, acc_fold
from tests.support.gen2_compact_ancestry import build
from tests.support.gen2_legacy_rng import audit

pytestmark = pytest.mark.smoke
TOUR = "calendar_tour_authority"


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    path = tmp_path_factory.mktemp("opening") / "source.sqlite"
    with configured_l5_verification_env():
        run, _, branch, steps = build(path, "ordinary")
        audit(path, run, branch, steps)
        with closing(L5Store(path, run_id=run)) as store:
            header = store.authenticated_lineage(run, branch)[0][2]
            tour = store.get_json(header["components"][TOUR])
            first, = tour["seqs"]["tour.receipts"]["window"]
    return path, run, branch, first


@pytest.fixture
def career(tmp_path, clean):
    original, run, branch, first = clean
    path = tmp_path / "source.sqlite"
    copyfile(original, path)
    return path, run, branch, first


def _replace_body(path, digest, body):
    with closing(sqlite3.connect(path)) as db, db:
        changed = db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest))
        assert changed.rowcount == 1


def _reject(path, branch, code, **options):
    before = sha256(path.read_bytes()).digest()
    with pytest.raises(portable.PortableArchiveError) as error:
        portable.preview_compact_snapshot(path, branch_id=branch, **options)
    assert error.value.code == code
    assert sha256(path.read_bytes()).digest() == before
    return str(error.value)


@pytest.mark.parametrize("change", ["wrong-root", "unreachable", "self"])
def test_authenticated_but_wrong_sporting_link(career, change):
    """Rebuild the digest chain on an isolated copy so blob verification succeeds."""
    path, run, branch, first = career
    with closing(L5Store(path, run_id=run)) as store:
        rid, _, header = store.authenticated_lineage(run, branch)[0]
        tour = store.get_json(header["components"][TOUR])
        if change == "wrong-root":
            tour["frame"]["competition_root_saved_head"] = "other-creation"
        else:
            receipt = store.get_json(first)
            receipt["request"]["command"]["expected_saved_head"] = rid if change == "self" else "no-such-revision"
            seq = tour["seqs"]["tour.receipts"]
            seq["window"] = [store.put_blob(u_text(receipt))]
            seq["acc"] = acc_fold(seq["closed_acc"], seq["window"])
        header["components"][TOUR] = store.put_blob(u_text(tour))
        header["tour_fingerprint"] = digest_text(u_text(L5Runtime._logical(tour)))
        header["change_summary"]["tour_fingerprint"] = header["tour_fingerprint"]
        text = u_text(header)
        root = digest_text(text)
        store.db.execute("UPDATE l5_revisions SET root=?, header=? WHERE revision_id=?", (root, text.encode(), rid))
        store.db.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (root, branch))
        assert store.authenticated_lineage(run, branch)[0][:2] == (rid, root)
    _reject(path, branch, "invalid_source_lineage")


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress], ids=["zlib", "xz"])
@pytest.mark.parametrize("limit", ["packed", "decoded"])
def test_source_limit_precedes_bad_digest(career, monkeypatch, pack, limit):
    path, _, branch, first = career
    # Keep even XZ larger than the preceding Tour and root documents.
    raw = b"".join(sha256(str(i).encode()).hexdigest().encode() for i in range(1024))
    body = pack(raw)
    _replace_body(path, first, body)
    if limit == "packed":
        monkeypatch.setattr(container, "MAX_SINGLE_BLOB_BYTES", len(body) - 1)
    else:
        monkeypatch.setattr(packed_blob, "MAX_BODY_BYTES", len(raw) - 1)
    assert first[:12] in _reject(path, branch, "archive_too_large")


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress], ids=["zlib", "xz"])
def test_cancellation_inside_first_receipt_precedes_bad_digest(career, monkeypatch, pack):
    path, _, branch, first = career
    _replace_body(path, first, pack(b" " * (packed_blob._BLOCK * 3)))
    original = container.iter_source_blobs
    armed = False
    checks = 0

    def observe(*args, **kwargs):
        nonlocal armed
        for digest, body in original(*args, **kwargs):
            if digest == first:
                armed = True
            yield digest, body

    def cancel():
        nonlocal checks
        if armed:
            checks += 1
        return checks == 2

    monkeypatch.setattr(container, "iter_source_blobs", observe)
    _reject(path, branch, "operation_cancelled", cancel_check=cancel)
    assert checks == 2
    assert first[:12] in _reject(path, branch, "corrupt_source_blob")


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress], ids=["zlib", "xz"])
def test_verified_read_accepts_exact_limits_and_rejects_trailing_data(career, monkeypatch, pack):
    path, run, _, first = career
    with closing(L5Store(path, run_id=run)) as store:
        raw = store.get_blob(first).encode()
    body = pack(raw)
    _replace_body(path, first, body)
    monkeypatch.setattr(container, "MAX_SINGLE_BLOB_BYTES", len(body))
    monkeypatch.setattr(packed_blob, "MAX_BODY_BYTES", len(raw))
    with closing(L5Store(path, run_id=run)) as store:
        assert container.read_verified_source_blob(store, first, cancel_check=None) == raw
    monkeypatch.setattr(container, "MAX_SINGLE_BLOB_BYTES", len(body) + 1)
    _replace_body(path, first, body + b"x")
    with closing(L5Store(path, run_id=run)) as store:
        with pytest.raises(portable.PortableArchiveError, match="trailing") as exc:
            container.read_verified_source_blob(store, first, cancel_check=None)
        assert exc.value.code == "corrupt_source_blob"
