"""Small, deterministic contracts around the L5 recovery read boundaries."""

import gc
from contextlib import closing
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import native_finals_admission as admission
from beta_engine.experiment_gen2.archive_facts import FLAG
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

pytestmark = pytest.mark.pr_critical


@pytest.fixture(autouse=True)
def complete_reads(monkeypatch):
    """The runtime doubles here model the complete pass; test_archive_facts.py covers the memo."""
    monkeypatch.delenv(FLAG, raising=False)


@pytest.mark.parametrize("enabled", [True, False])
def test_checkpoint_decode_restores_collector_on_failure(enabled, tmp_path):
    previous = gc.isenabled()
    try:
        gc.enable() if enabled else gc.disable()
        with closing(L5Store(tmp_path / "test.sqlite", create=True)) as store:

            def strict(*args):
                assert not gc.isenabled()
                raise ValueError("invalid root")

            rt = SimpleNamespace(store=store, _strict=strict)
            with pytest.raises(ValueError, match="invalid root"):
                L5Runtime._decode_cp(rt, {"root_cp": store.put_blob("{}")}, {})
            assert gc.isenabled() == enabled
    finally:
        gc.enable() if previous else gc.disable()


@pytest.mark.parametrize("fail", [False, True])
def test_encoder_covers_the_complete_load_and_ends_with_it(fail):
    from beta_engine.domain.canonical_records import scoped_writer

    seen = []

    def decode_head(*_, **__):
        seen.append(scoped_writer.get()({}))
        if fail:
            raise ValueError("invalid head")

    rt = SimpleNamespace(borrows_heap=True, _native_writer=lambda value: b"native", _decode_head=decode_head)
    if fail:
        with pytest.raises(ValueError, match="invalid head"):
            L5Runtime._decode(rt, "r", "root", {}, expected_head=None)
    else:
        L5Runtime._decode(rt, "r", "root", {}, expected_head=None)
    assert seen == [b"native"] and scoped_writer.get() is None


@pytest.fixture
def archived(tmp_path, monkeypatch):
    # Real SQLite and version guards. Small controlled projections replace
    # the sporting models here. The native career test covers the full path.
    with closing(L5Store(tmp_path / "archive.sqlite", create=True)) as store:
        specs = tuple(
            SimpleNamespace(
                announcement_week=SimpleNamespace(ordinal=w),
                cutoff_week=SimpleNamespace(ordinal=w + 8),
            )
            for w in (1, 53)
        )
        pilot = SimpleNamespace(editions=())
        reads = []

        def records(rt, sequence, active, model):
            reads.append(sequence)
            return iter(active)

        def rankings(weeks):
            reads.append(sorted(weeks))
            return {week: str(week) for week in weeks}

        monkeypatch.setattr(admission, "_records", records)
        rt = SimpleNamespace(
            store=store,
            sink=_Sink(store),
            _replay=False,
            pending=[],
            draft_version=0,
            run_id="run",
            branch_id="branch",
            pointer_id="pointer",
            head_id="head",
            head_root="root",
            signed=SimpleNamespace(receipts=[], transitions=("first", "second")),
            _check_head=lambda: None,
            rankings_at=rankings,
        )
        yield rt, pilot, specs, reads


def test_archived_finals_share_one_complete_pass_only_inside_batch(archived):
    rt, pilot, specs, reads = archived
    with admission._archive_batch(rt, pilot, specs) as history:
        assert history.transitions == rt.signed.transitions
        assert history.rankings == {1: "1", 9: "9", 53: "53", 61: "61"}
    expected = ["tour.receipts", "tour.transitions", [1, 9, 53, 61]]
    assert reads == expected
    with admission._archive_batch(rt, pilot, specs):
        pass
    assert reads == expected * 2
    rt._replay = True
    with admission._archive_batch(rt, pilot, specs) as history:
        assert history is None
    assert reads == expected * 2


@pytest.mark.parametrize(
    "change", ["rollback", "external", "branch", "owner", "head", "draft", "file"]
)
def test_archived_finals_reject_changed_read_position(archived, change):
    rt, pilot, specs, _ = archived
    with pytest.raises(G2ConflictError), admission._archive_batch(rt, pilot, specs):
        if change == "rollback":
            rt.store.db.execute("BEGIN")
            rt.store.put_blob("temporary")
            rt.store.db.rollback()
        elif change == "external":
            with closing(L5Store(rt.store.path)) as writer:
                writer.put_blob("concurrent")
        elif change == "file":
            rt.store.assert_same_file()
            rt.store.file_identity = (0, 0)
            rt._check_head = rt.store.assert_same_file
        elif change == "draft":
            rt.pending.append("draft")
        elif change == "owner":
            rt.run_id = "another"
        elif change == "branch":
            rt.pointer_id = "another"
        else:
            rt.head_root = "other"


def _checkpoint(store, closed, window, *, damage=None):
    """Independent whole-document oracle including Unicode, duplicate positions and an empty tail."""
    import hashlib

    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.l5hash import CheckpointHash, Sha256State
    from beta_engine.experiment_gen2.l5store import HEADER_L5, ClosedSeq
    from beta_engine.experiment_gen2.ledger import u_text

    frame = {"branch_id": "branch", "run_id": "run", "schema_version": "test"}
    root = {"source": "číslo 1"}
    raw = u_text(
        {**frame, "competition_root": root, "events": closed + window}
    ).encode()
    prefix = (
        u_text({**frame, "competition_root": root, "events": closed})
        .encode()
        .split(b'],"run_id":')[0]
    )
    state = Sha256State().update(prefix + (b" " if damage == "prefix" else b""))
    saved = CheckpointHash(state, len(closed), None)
    seq = ClosedSeq("cp.events")
    if closed:
        seq.append(
            store, [store.put_blob(u_text(event)) for event in closed], (), start=0
        )
    if damage in ("start", "seq"):
        # Rebuild all enclosing hashes around false segment metadata.
        # The concatenated event stream itself would still hash correctly.
        segment = store.get_json(seq.tail[-1])
        segment[damage] = 1 if damage == "start" else "tour.receipts"
        seq.tail[-1] = store.put_blob(u_text(segment))
    part = {
        "window": [store.put_blob(u_text(event)) for event in window],
        "base": len(closed),
        "count": len(closed) + len(window),
        "closed_root": seq.root,
    }
    if damage == "manifest":
        part["closed_root"] = "0" * 64
    if damage in ("count", "base"):
        part[damage] += 1
    manifest = {
        "frame": frame,
        "root_cp": store.put_blob(u_text(root)),
        "seqs": {"cp.events": part},
    }
    summary = {"closed": {"cp.events": seq.to_json()}, "cp_hash": saved.to_json()}
    fingerprint = hashlib.sha256(raw).hexdigest()
    header = {
        "format": HEADER_L5,
        "run_id": "run",
        "branch_id": "branch",
        "revision_id": "r",
        "sequence": 1,
        "components": {CP_KEY: store.put_blob(u_text(manifest))},
        "summary": store.put_blob(u_text(summary)),
        "checkpoint_fingerprint": "0" * 64 if damage == "fingerprint" else fingerprint,
    }
    return store.put_revision(header), fingerprint


@pytest.mark.parametrize("cut", [0, 1, 2, 4])
def test_checkpoint_stream_equals_whole_document(tmp_path, cut):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    events = [{"id": name} for name in ("α", "b", "b", "😀")]
    with closing(L5Store(tmp_path / "events.sqlite", create=True)) as store:
        root, expected = _checkpoint(store, events[:cut], events[cut:])
        assert audit_checkpoint(store, "run", "r", root) == {
            "events": len(events),
            "fingerprint": expected,
            "revision_id": "r",
        }


@pytest.mark.parametrize(
    "damage",
    [
        "manifest",
        "start",
        "seq",
        "base",
        "count",
        "prefix",
        "fingerprint",
        "missing",
        "hash",
        "trailing",
    ],
)
def test_checkpoint_stream_rejects_damage(tmp_path, damage):
    import zlib

    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    with closing(L5Store(tmp_path / "events.sqlite", create=True)) as store:
        root, _ = _checkpoint(store, [1, 2], [3, 4], damage=damage)
        digest = store.put_blob("4")
        if damage == "missing":
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
        elif damage in ("hash", "trailing"):
            body = (
                zlib.compress(b"4") + b"x"
                if damage == "trailing"
                else zlib.compress(b"5")
            )
            store.db.execute(
                "UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest)
            )
        with pytest.raises(G2IntegrityError):
            audit_checkpoint(store, "run", "r", root)


def test_authenticated_bytes_still_require_valid_utf8_and_xz_end(tmp_path):
    import hashlib
    import lzma

    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    with closing(L5Store(tmp_path / "events.sqlite", create=True)) as store:
        for raw in (b"ascii", "ž".encode(), b"\xff"):
            digest = hashlib.sha256(raw).hexdigest()
            store.db.execute(
                "INSERT INTO l5_blobs VALUES (?,?)", (digest, lzma.compress(raw))
            )
            if raw == b"\xff":
                with pytest.raises(UnicodeDecodeError):
                    store.get_utf8_bytes(digest)
            else:
                assert (
                    store.get_utf8_bytes(digest)
                    == store.get_blob(digest).encode()
                    == raw
                )
            store.db.execute(
                "UPDATE l5_blobs SET body=? WHERE digest=?",
                (lzma.compress(raw) + b"x", digest),
            )
            with pytest.raises(G2IntegrityError, match="trailing"):
                store.get_utf8_bytes(digest)


@pytest.mark.parametrize("damage", ["duplicate", "missing"])
def test_archive_rejects_late_duplicate_and_missing_completion(
    archived, monkeypatch, damage
):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    rt, pilot, specs, _ = archived

    def sources(pilot, *, spec):
        return [SimpleNamespace(edition_id=str(spec.cutoff_week.ordinal))]

    monkeypatch.setattr(admission, "eligible_sources", sources)
    ids = ("9", "61", "unrelated", "9") if damage == "duplicate" else ("9", "unrelated")
    rt.signed.receipts = [
        SimpleNamespace(result={"completed_editions": {eid: {}}}) for eid in ids
    ]
    with (
        pytest.raises(G2IntegrityError, match="cutoff sources"),
        admission._archive_batch(rt, pilot, specs),
    ):
        pytest.fail("A partial archive was offered for verification")


@pytest.mark.parametrize("kind", ["transaction", "pending", "sink"])
def test_no_shared_archive_on_dirty_reads(archived, kind):
    rt, pilot, specs, reads = archived
    if kind == "transaction":
        rt.store.db.execute("BEGIN")
    elif kind == "pending":
        rt.pending.append("draft")
    else:
        rt.sink.pending["unknown"] = "draft"
    with admission._archive_batch(rt, pilot, specs) as history:
        assert history is None and not reads


def test_archive_batches_stop_before_active_and_future_reservations(
    archived, monkeypatch
):
    from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio

    rt, pilot, _, reads = archived
    pilot.all_finals = tuple(
        SimpleNamespace(
            week=SimpleNamespace(ordinal=w),
            cutoff_week=SimpleNamespace(ordinal=w - 1),
            announcement_week=SimpleNamespace(ordinal=w - 5),
        )
        for w in range(10, 400, 52)
    )
    rt.state = SimpleNamespace(week=pilot.all_finals[6].week)
    seen = []

    def verify(rt, pilot, chain, spec, *, archive=None, portfolio_fingerprint):
        seen.append((spec.week.ordinal, len(archive.rankings) if archive else 0))

    monkeypatch.setattr(portfolio, "_verify_finals_reservation", verify)
    portfolio.verify_finals_reservation_presence(rt, pilot, ())
    assert seen == list(zip(range(10, 400, 52), [8, 8, 8, 8, 4, 4, 0, 0], strict=True))
    assert reads.count("tour.receipts") == reads.count("tour.transitions") == 2


def test_nested_week_audit_uses_private_memo_even_on_failure():
    from beta_engine.domain.replay_scope import active_memo, replay_value_scope

    with replay_value_scope():
        original = active_memo()
        with pytest.raises(ValueError), replay_value_scope(fresh=True):
            assert active_memo() is not original
            raise ValueError
        assert active_memo() is original


@pytest.mark.parametrize("proofs", ["", "process"])
@pytest.mark.parametrize("fail", [False, True])
def test_probe_graph_is_released_without_waiting_for_gc(monkeypatch, fail, proofs):
    import weakref

    from beta_engine.experiment_gen2.verified_heads import FLAG

    monkeypatch.setenv(FLAG, proofs)
    references = []

    class Reader:
        def __init__(self, store, run, branch, *, pointer):
            self.store, self.run_id, self.branch_id, self.pointer_id = store, run, branch, pointer
            self.summary, self._field_sets = {}, None
            self.windows = {"cp.events": SimpleNamespace(digests=["digest"], objs=["event"])}

        def _load_head(self, **kwargs):
            references.append(weakref.ref(self))
            self.cp_hash = SimpleNamespace(text_of=self._load_head)
            self.receipt_ids = SimpleNamespace(rt=self)
            if fail:
                raise ValueError("invalid")

        def close(self):
            self.store.append("closed")

    log = []
    owner = Reader(log, "r", "b", pointer="p")
    enabled = gc.isenabled()
    try:
        gc.disable()
        if fail:
            with pytest.raises(ValueError, match="invalid"):
                L5Runtime._verify_ancestor(owner, ("head", "root"), semantic=True)
        else:
            decoded = L5Runtime._verify_ancestor(owner, ("head", "root"), semantic=True)
            assert decoded == (({"digest": "event"}, None) if proofs else None)
        assert log == ["closed"] and references[0]() is None
        assert not gc.isenabled()
    finally:
        if enabled:
            gc.enable()


@pytest.mark.parametrize("fail", [False, True])
def test_saved_projection_preserves_sporting_owner_and_releases_probe(monkeypatch, fail):
    import weakref

    from beta_engine.api import gen2_managed_history as history

    references = []

    class Reader:
        def __init__(self, store, run, branch, *, pointer):
            self.store, self.run_id = store, run
            self.branch_id, self.pointer_id = branch, pointer

        def _load_head(self, *, semantic, head):
            assert (self.branch_id, self.pointer_id) == ("sporting", "ancestor")
            assert semantic and head == ("target", "root")
            self.cp_hash = SimpleNamespace(text_of=self._load_head)
            self.receipt_ids = SimpleNamespace(rt=self)

        def close(self):
            self.store.append("closed")

    def read(probe):
        references.append(weakref.ref(probe))
        if fail:
            raise ValueError("invalid projection")
        return {"rows": []}

    header = {"sporting_branch_id": "sporting", "branch_id": "ancestor"}
    # The reader that outlives one request has its own tests (tests/api/test_gen2_saved_reader.py).
    monkeypatch.delenv("SQUASH_GEN2_SAVED_READER", raising=False)
    monkeypatch.setattr(history, "_consistent_history", lambda _, inspect: inspect([("target", "root", header)]))
    owner = Reader([], "run", "sporting", pointer="child")
    if fail:
        with pytest.raises(ValueError, match="invalid projection"):
            history._revision(owner, "target", read)
    else:
        response = history._revision(owner, "target", read)
        assert response["branch_id"] == "child" and response["rows"] == []
    assert owner.store == ["closed"] and references[0]() is None
