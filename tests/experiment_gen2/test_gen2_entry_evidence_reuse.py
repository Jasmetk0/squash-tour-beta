"""Facts of Saved decision receipts are reused only for the same re-read bytes. Real SQLite."""

import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.experiment_gen2 import entry_evidence, history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

pytestmark = pytest.mark.pr_critical


class Application(FrozenInput):
    player_id: str


class Receipt(FrozenInput):
    command_id: str
    result: dict


def receipt(command_id, *players, portfolio="p"):
    return Receipt(command_id=command_id, result={"entry": {"portfolio": portfolio, "players": list(players)}})


class Archive:
    def __init__(self, path):
        self.store = L5Store(path, create=True)
        self.sink, self.seq = _Sink(self.store), ClosedSeq("tour.receipts")
        self.decoded = []
        self.rt = SimpleNamespace(
            store=self.store, sink=self.sink, counters=self.store.counters, closed={"tour.receipts": self.seq},
            signed=SimpleNamespace(receipts=()), _replay=False, _entry_evidence=None,
        )
        self.rt._segment_element = lambda name, key: history_lookup.locate(self.rt, name, key)
        self.rt.history_receipt_row = self.row

    def row(self, command_id):
        found = history_lookup.receipt_row(self.rt, command_id, Receipt)
        self.decoded.append(command_id)
        return found

    def append(self, *rows):
        digests = [self.store.put_blob(row.model_dump_json()) for row in rows]
        self.seq.append(self.store, digests, ["cmd:" + row.command_id for row in rows], start=self.seq.base)
        return digests

    def fact(self, memo, command_id, *, portfolio="p", name="players"):
        def bind(row):
            entry = row.result["entry"] if row is not None else {}
            if entry.get("portfolio") != portfolio:
                raise G2IntegrityError("no exact Saved history")
            return entry

        return memo.fact(self.rt, command_id, name, portfolio, bind,
                         lambda entry: tuple(Application(player_id=p) for p in entry["players"]))


@pytest.fixture
def archive(tmp_path):
    value = Archive(tmp_path / "career.sqlite")
    yield value
    value.store.close()


def names(value):
    return [row.player_id for row in value]


@pytest.mark.parametrize("verify", [False, True])
def test_archived_receipt_is_read_again_but_decoded_once(archive, verify):
    archive.append(receipt("before", "x"), receipt("close", "b", "a"))
    memo = entry_evidence.EntryEvidence(verify=verify)
    first = archive.fact(memo, "close")
    reads = archive.store.counters.blobs_read
    assert archive.fact(memo, "close") is first and names(first) == ["b", "a"]
    assert archive.store.counters.blobs_read >= reads + 2  # both rows of the segment
    assert archive.decoded == ["close"] * (2 if verify else 1)
    assert (memo.hits, memo.misses) == (1, 1)


def test_corrupt_or_missing_archive_is_never_hidden_by_the_memo(archive):
    before, close = archive.append(receipt("before", "x"), receipt("close", "a"))
    memo = entry_evidence.EntryEvidence()
    archive.fact(memo, "close")
    db = archive.store.db
    table = next(name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")
                 if any(row[1] == "digest" for row in db.execute(f"PRAGMA table_info({name})"))
                 and db.execute(f"SELECT count(*) FROM {name} WHERE digest=?", (before,)).fetchone()[0])
    db.execute("SAVEPOINT damage")
    for damaged in (before, close):
        db.execute(f"DELETE FROM {table} WHERE digest=?", (damaged,))
        with pytest.raises(Exception, match=r".+"):
            archive.fact(memo, "close")
        db.execute("ROLLBACK TO damage")
    assert names(archive.fact(memo, "close")) == ["a"]


def test_foreign_portfolio_and_absent_command_keep_failing(archive):
    archive.append(receipt("close", "a"))
    memo = entry_evidence.EntryEvidence()
    archive.fact(memo, "close")
    for command, portfolio in (("close", "other"), ("absent", "p")):
        with pytest.raises(G2IntegrityError):
            archive.fact(memo, command, portfolio=portfolio)
    assert len(memo) == 1


def test_window_receipt_follows_its_current_content(archive):
    row = receipt("close", "a")
    archive.rt.signed.receipts = (row,)
    memo = entry_evidence.EntryEvidence()
    first = archive.fact(memo, "close")
    assert archive.fact(memo, "close") is first
    row.result["entry"]["players"].append("b")
    assert names(archive.fact(memo, "close")) == ["a", "b"]
    archive.rt.signed.receipts = ()
    archive.append(receipt("close", "a", "b"))
    assert names(archive.fact(memo, "close")) == ["a", "b"]
    assert (memo.hits, memo.misses) == (1, 3) and archive.decoded == ["close"]


def test_changed_retained_value_is_rebuilt(archive):
    archive.append(receipt("close", "a"))
    memo = entry_evidence.EntryEvidence()
    object.__setattr__(archive.fact(memo, "close")[0], "player_id", "forged")
    assert names(archive.fact(memo, "close")) == ["a"] and memo.hits == 0


def test_verify_rejects_a_different_retained_fact(archive):
    archive.append(receipt("close", "a"))
    memo = entry_evidence.EntryEvidence(verify=True)
    archive.fact(memo, "close")
    (key, fact), = memo._facts.items()
    forged = (Application(player_id="z"),)
    memo._facts[key] = fact._replace(value=forged, guard=entry_evidence._guard(forged))
    with pytest.raises(G2IntegrityError, match="differs"):
        archive.fact(memo, "close")


def test_retention_is_bounded(archive):
    archive.append(*(receipt(f"c{n}", str(n)) for n in range(4)))
    memo = entry_evidence.EntryEvidence(limit=2)
    for n in range(4):
        archive.fact(memo, f"c{n}")
    assert [command for command, _ in memo._facts] == ["c2", "c3"] and set(memo._rows) == {"c2", "c3"}


def test_only_the_newest_application_lists_are_kept(archive):
    archive.append(*(receipt(f"c{n}", str(n)) for n in range(4)))
    memo = entry_evidence.EntryEvidence()
    archive.fact(memo, "c0", name="origin")
    for n in range(4):
        archive.fact(memo, f"c{n}", name="applications")
    assert list(memo._facts) == [("c0", "origin"), ("c2", "applications"), ("c3", "applications")]
    # The row of c0 still belongs to its other fact, the one of c1 to none.
    assert set(memo._rows) == {"c0", "c2", "c3"}
    assert names(archive.fact(memo, "c1", name="applications")) == ["1"]


def test_flag_replay_and_head_reload(monkeypatch):
    rt = object.__new__(L5Runtime)
    rt._replay, rt._persist = False, None
    monkeypatch.delenv(entry_evidence.FLAG, raising=False)
    assert entry_evidence.active(rt) is None
    monkeypatch.setenv(entry_evidence.FLAG, "1")
    memo = entry_evidence.active(rt)
    assert memo is entry_evidence.active(rt) and not memo.verify
    rt._discard_retained_terminal_projections()
    assert entry_evidence.active(rt) is not memo
    monkeypatch.setenv(entry_evidence.FLAG, "verify")
    assert entry_evidence.active(rt).verify
    monkeypatch.delenv(history_lookup.REPLAY_FLAG, raising=False)
    rt._replay = True
    assert entry_evidence.active(rt) is None
    monkeypatch.setenv(history_lookup.REPLAY_FLAG, "verify")
    assert entry_evidence.active(rt).verify
    # The replay switch alone never changes live commands.
    monkeypatch.delenv(entry_evidence.FLAG)
    rt._replay = False
    assert entry_evidence.active(rt) is None


def test_guard_separates_structure_and_values():
    a, b = Application(player_id="a"), Application(player_id="b")
    values = [(), ((),), (a,), (b,), (a, b), (b, a), ((a,), (b,)), (("a", "b"),), (("a",), ("b",)), json.dumps("a")]
    assert len({entry_evidence._guard(value) for value in values}) == len(values)
