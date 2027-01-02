"""The kept reader of Saved history: same pages, no second proof, never an old answer."""

import sqlite3
from contextlib import closing, contextmanager
from types import SimpleNamespace

import pytest

from beta_engine.api import gen2_managed_history as history
from beta_engine.experiment_gen2 import native_qmain, saved_reader, strict_events, verified_heads
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.api.test_gen2_native_qmain_season_campaign import (
    GROUPS,
    _advance_to,
    _approve_pair,
    _campaign_root,
    _play_and_confirm_pair,
)


def _pages(runtime, revision, edition):
    def sport(kind, **options):
        return history.saved_sport_history(runtime, revision, kind=kind, **options)

    matches = sport("matches", edition_id=edition)
    ids = [row["match_id"] for row in matches["rows"]]
    player = sport("players")["rows"][0]["player_id"]
    return [
        history.saved_ranking(runtime, revision), history.saved_ranking(runtime, revision, ordinal=1),
        *(sport(kind) for kind in ("editions", "entry-editions", "seasons", "players", "publications")),
        sport("player-rankings", player_id=player), sport("results", edition_id=edition), matches,
        history.saved_match_details(runtime, revision, match_ids=ids[:3], rally_offset=0),
        history.saved_match_details(runtime, revision, match_ids=ids[-1:], rally_offset=5),
    ]


@pytest.mark.smoke
def test_kept_reader_serves_equal_pages_and_never_outlives_a_write(tmp_path, monkeypatch):
    career = _campaign_root(tmp_path)
    first_group, second_group = GROUPS
    with career.serve() as tour:
        fields = _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        _play_and_confirm_pair(tour, fields)
        old = _advance_to(tour, 0, 5)["saved_head_revision_id"]
        fields = _approve_pair(tour, 1, _advance_to(tour, 1, 3))
        _advance_to(tour, 1, 5)
        _play_and_confirm_pair(tour, fields)
        _advance_to(tour, 1, 6)

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    monkeypatch.setattr(runtime_l2, "INCR", True)  # read on import, which another test may have done
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    # That switch skips a repeated proof of the same head, and this test counts them.
    monkeypatch.delenv(verified_heads.FLAG, raising=False)

    proofs, verify = [], native_qmain.verify_live_sources
    monkeypatch.setattr(native_qmain, "verify_live_sources",
                        lambda runtime, *rest: proofs.append(runtime.head_id) or verify(runtime, *rest))
    with (closing(L5Store(career.database, run_id=career.run)) as store,
          closing(L5Runtime(store, career.run, career.source)) as runtime):
        runtime._load_head(semantic=True)
        head = runtime.head_id
        assert proofs == [head]
        monkeypatch.delenv(saved_reader.FLAG, raising=False)
        expected = {head: _pages(runtime, head, second_group[0]), old: _pages(runtime, old, first_group[1])}
        assert len(proofs) > 20 and runtime.kept_reader is None

        monkeypatch.setenv(saved_reader.FLAG, "1")
        proofs.clear()
        assert _pages(runtime, head, second_group[0]) == expected[head]
        assert set(runtime.shown_facts) == {"listed-entry-editions", ("played", second_group[0])}
        assert runtime.kept_reader is None  # the open career itself answered
        assert _pages(runtime, old, first_group[1]) == expected[old]
        reader = runtime.kept_reader[1]
        assert reader.display_only and reader.head_id == old and not proofs
        history.saved_ranking(runtime, old)
        assert runtime.kept_reader[1] is reader
        with pytest.raises(ValueError):  # a later Edition does not exist there
            history.saved_sport_history(runtime, old, kind="results", edition_id=second_group[0])
        assert runtime.kept_reader[1] is reader  # a refused request says nothing about the reader

        # A write of another connection, also one that keeps the HEAD, ends the reader.
        history.saved_ranking(runtime, old)
        reader = runtime.kept_reader[1]
        with closing(sqlite3.connect(career.database)) as other, other:
            other.execute("CREATE TABLE unrelated (id INTEGER)")
        assert history.saved_ranking(runtime, old) == expected[old][0]
        assert runtime.kept_reader[1] is not reader
        # Damage is found on the next opening as before.
        saved_reader.drop(runtime)
        root = next(row[1] for row in store.authenticated_lineage(career.run, career.source,
                    expected_head=(runtime.head_id, runtime.head_root)) if row[0] == old)
        summary = store.read_header(career.run, old, root)["summary"]
        with store.db:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", summary))
        with pytest.raises(G2IntegrityError):
            history.saved_ranking(runtime, old)
        assert runtime.kept_reader is None


def _fake(monkeypatch, path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS probe (id INTEGER)")
    db.commit()
    state, checkpoint = object(), object()
    head = ["head", "root"]
    runtime = SimpleNamespace(
        store=SimpleNamespace(db=db, assert_same_file=lambda: None, branch_head=lambda *_: tuple(head)),
        run_id="run", branch_id="sport", pointer_id="branch", head_id="head", head_root="root",
        pending=[], sink=SimpleNamespace(pending={}), state=state, signed=state, cp=checkpoint, saved=checkpoint,
        kept_reader=None, shown_facts=None, shown_at=None, _check_head=lambda: None)
    opened, closed = [], []

    def open_reader(*key):
        opened.append(key[1:])
        return SimpleNamespace(shown_facts={}, close=lambda: closed.append(key[1:]))

    monkeypatch.setattr(saved_reader, "_open", open_reader)
    return runtime, db, head, opened, closed


@pytest.mark.pr_critical
def test_only_a_clean_saved_head_of_the_same_branch_answers_directly(tmp_path, monkeypatch):
    runtime, db, _, opened, closed = _fake(monkeypatch, tmp_path / "probe.db")
    with closing(db):
        live = ("sport", "branch", ("head", "root"))
        with saved_reader.saved_reader(runtime, *live) as reader:
            assert reader is runtime and not opened
        dirty = {"pending": [1], "state": object(), "cp": object(), "sink": SimpleNamespace(pending={"d": "t"})}
        for name, value in dirty.items():
            clean = getattr(runtime, name)
            setattr(runtime, name, value)
            with saved_reader.saved_reader(runtime, *live) as reader:
                assert reader is not runtime
            saved_reader.drop(runtime)
            setattr(runtime, name, clean)
        for other in (("parent", "branch", ("head", "root")), ("sport", "fork", ("head", "root")),
                      ("sport", "branch", ("older", "root")), ("sport", "branch", ("head", "other"))):
            with saved_reader.saved_reader(runtime, *other) as reader:
                assert reader is not runtime
        assert len(opened) == 8 and len(closed) == 7  # only the last one is still kept


@pytest.mark.pr_critical
def test_any_write_error_or_drop_ends_the_kept_reader(tmp_path, monkeypatch):
    path = tmp_path / "probe.db"
    runtime, db, head, opened, closed = _fake(monkeypatch, path)

    def read():
        with saved_reader.saved_reader(runtime, "sport", "branch", ("older", "root")) as reader:
            return reader

    with closing(db), closing(sqlite3.connect(path)) as other:
        first = read()
        assert read() is first and len(opened) == 1
        with other:
            other.execute("INSERT INTO probe VALUES (1)")
        second = read()
        with db:
            db.execute("INSERT INTO probe VALUES (2)")
        third = read()
        head[0] = "later"
        assert len({id(r) for r in (first, second, third, read())}) == 4 and len(closed) == 3
        saved_reader.drop(runtime)
        saved_reader.drop(runtime)
        assert runtime.kept_reader is None and len(closed) == 4

        with pytest.raises(KeyError), saved_reader.saved_reader(runtime, "sport", "branch", ("older", "root")):
            raise KeyError("page")
        assert runtime.kept_reader is None
        with pytest.raises(ValueError), saved_reader.saved_reader(runtime, "sport", "branch", ("older", "root")):
            raise ValueError("outside this revision")
        assert runtime.kept_reader is not None
        for error in (G2IntegrityError, G2ConflictError):
            read()
            with pytest.raises(error), saved_reader.saved_reader(runtime, "sport", "branch", ("older", "root")):
                raise error("damaged")
            assert runtime.kept_reader is None
        # A commit during the read refuses the page.
        with (pytest.raises(G2ConflictError, match="changed"),
              saved_reader.saved_reader(runtime, "sport", "branch", ("older", "root")), other):
            other.execute("INSERT INTO probe VALUES (3)")
            other.commit()
        assert runtime.kept_reader is None and len(opened) == len(closed) == 8
        db.execute("INSERT INTO probe VALUES (4)")
        with (pytest.raises(G2ConflictError, match="transaction"),
              saved_reader.saved_reader(runtime, "sport", "branch", ("older", "root"))):
            pass


@pytest.mark.pr_critical
def test_previous_reader_loan_is_local_to_the_unchanged_position_and_owner(tmp_path, monkeypatch):
    path = tmp_path / "probe.db"
    runtime, db, head, _, _ = _fake(monkeypatch, path)
    calls = []
    monkeypatch.setattr(strict_events, "events_beside",
                        lambda active, previous: calls.append((active, previous)))

    def read(revision, *, pointer="branch"):
        with saved_reader.saved_reader(runtime, "sport", pointer, (revision, "root")) as reader:
            return reader

    with closing(db), closing(sqlite3.connect(path)) as other:
        first = read("first")
        assert calls[-1] == (runtime, None)
        second = read("second")
        assert calls[-1] == (runtime, first)
        assert read("second") is second and len(calls) == 2

        with other:
            other.execute("INSERT INTO probe VALUES (1)")
        read("third")
        assert calls[-1] == (runtime, None)
        with db:
            db.execute("INSERT INTO probe VALUES (2)")
        read("fourth")
        assert calls[-1] == (runtime, None)
        read("fifth", pointer="fork")
        assert calls[-1] == (runtime, None)
        head[0] = "later"
        read("sixth", pointer="fork")
        assert calls[-1] == (runtime, None)
        saved_reader.drop(runtime)
        read("seventh", pointer="fork")
        assert calls[-1] == (runtime, None)

        # A failed attempt to collect a loan closes the old reader too.
        def failed_loan(active, previous):
            raise G2IntegrityError("invalid loan")

        monkeypatch.setattr(strict_events, "events_beside", failed_loan)
        with pytest.raises(G2IntegrityError, match="invalid loan"):
            read("eighth", pointer="fork")
        assert runtime.kept_reader is None


@pytest.mark.pr_critical
def test_values_shown_by_several_pages_end_with_their_position(tmp_path, monkeypatch):
    runtime, db, *_ = _fake(monkeypatch, tmp_path / "probe.db")
    built = []

    def value(key, saved=("head", "root")):
        with saved_reader.saved_reader(runtime, "sport", "branch", saved) as probe:
            return saved_reader.shown(probe, key, lambda: built.append(key) or len(built))

    with closing(db):
        assert saved_reader.shown(runtime, "a", lambda: "built") == "built"  # nothing is kept outside a reader
        assert value("a") == value("a") == 1
        with db:
            db.execute("INSERT INTO probe VALUES (1)")
        assert value("a") == 2
        for key in range(saved_reader.MAX_SHOWN):
            value(key)
        assert len(runtime.shown_facts) == saved_reader.MAX_SHOWN and "a" not in runtime.shown_facts
        saved_reader.drop(runtime)
        assert runtime.shown_facts is None and value("a") == len(built)


@pytest.mark.pr_critical
def test_a_viewer_page_proves_each_exact_revision_once(monkeypatch):
    monkeypatch.setattr(saved_reader, "_proven", {})
    monkeypatch.setattr(saved_reader, "_public_facts", {})
    loads, broken, version = [], [], [7]

    def career(branch="branch", **state):
        return SimpleNamespace(**{
            "run_id": "run", "pointer_id": branch, "branch_id": branch, "display_only": False, "shown_facts": None,
            "store": SimpleNamespace(
                path="career.sqlite", file_identity=(1, 2),
                db=SimpleNamespace(execute=lambda query: SimpleNamespace(fetchone=lambda: (version[-1],)))),
            **state})

    def load(root, *, branch="branch", ancestor=False):
        def _load_head(*, semantic, head):
            assert semantic
            loads.append(runtime.display_only)
            if broken:
                raise G2IntegrityError("damaged")

        runtime = career(branch, _load_head=_load_head)
        saved_reader.load_shown(runtime, ("revision", root), ancestor=ancestor)
        facts.append(runtime.shown_facts)
        return loads.pop()

    facts = []

    monkeypatch.delenv(saved_reader.FLAG, raising=False)
    assert not load("a") and not load("a") and not saved_reader._proven
    monkeypatch.setenv(saved_reader.FLAG, "1")
    broken.append(True)
    with pytest.raises(G2IntegrityError):
        load("a")
    broken.clear()
    loads.clear()
    assert [load("a"), load("a"), load("b"), load("a", branch="fork")] == [False, True, False, False]
    # Pages of one revision share their facts, also when each page loads its HEAD first.
    for root in ("b", "a", "b", "a", "newer", "a"):
        load(root)
    b, a, b_again, a_again, newer, last = facts[-6:]
    assert a is a_again is last and b is b_again and len({id(a), id(b), id(newer)}) == 3
    assert list(map(id, saved_reader._public_facts.values())) == [id(newer), id(a)]
    # An ancestor of a loaded HEAD is only shown, which proves nothing about it.
    assert load("older", ancestor=True) and not load("older")
    # The open career proved its own HEAD, unless it is itself a mere reader or in doubt.
    good = {"head_id": "revision", "head_root": "live", "_semantic": True, "_half_adopted": False, "_replay": False}
    for doubt in ({"_semantic": False}, {"display_only": True}, {"_half_adopted": True}, {"_replay": True}):
        assert not saved_reader.vouch(career(**{**good, **doubt}), 7)
        assert not load("live")
        saved_reader._proven.clear()
    version.append(8)  # someone else wrote to the file since the career was opened
    assert not saved_reader.vouch(career(**good), 7)
    assert not load("live")
    saved_reader._proven.clear()
    assert saved_reader.vouch(career(**good), 8)
    assert load("live") and not load("live", branch="fork")
    for number in range(saved_reader.MAX_PROVEN):
        load(str(number))
    assert len(saved_reader._proven) == saved_reader.MAX_PROVEN and not load("a")
    monkeypatch.delenv(saved_reader.FLAG)
    saved_reader._proven.clear()
    saved_reader.vouch(career(**good), 8)
    assert not load("a") and not load("a", ancestor=True) and not saved_reader._proven  # the switch alone decides


@pytest.mark.pr_critical
def test_switch_is_off_by_default(monkeypatch):
    for value, expected in ((None, False), ("0", False), ("verify", False), ("1", True)):
        monkeypatch.delenv(saved_reader.FLAG, raising=False)
        if value is not None:
            monkeypatch.setenv(saved_reader.FLAG, value)
        assert saved_reader.enabled() is expected


@pytest.mark.pr_critical
def test_a_viewer_page_uses_the_open_career_only_for_its_own_saved_head(monkeypatch):
    from beta_engine.api import gen2_managed_viewer as viewer

    monkeypatch.setenv(saved_reader.FLAG, "1")
    loaded, kept = [], []
    head, older = ("rev-2", "root-2"), ("rev-1", "root-1")

    payload = {"run": {"viewer_branch_id": "main"}}

    class Loaded:
        borrows_heap = False

        def __init__(self, store, run, branch):
            assert (store, run, branch) == ("reader", "run", "main")
            self.payload = payload

        def close(self):
            pass

    @contextmanager
    def reader(career, sporting, pointer, saved):
        assert (sporting, pointer) == ("main", "main")
        kept.append(saved)
        yield career

    monkeypatch.setattr(viewer, "L5Runtime", Loaded)
    monkeypatch.setattr(viewer, "load_shown", lambda runtime, saved, ancestor=False: loaded.append((saved, ancestor)))
    monkeypatch.setattr(viewer, "saved_reader", reader)

    def career(**changed):
        return SimpleNamespace(**{
            "run_id": "run", "pointer_id": "main", "branch_id": "main", "head_id": head[0], "head_root": head[1],
            "store": SimpleNamespace(db=SimpleNamespace(in_transaction=False)), "payload": payload, **changed})

    def page(open_career, target=head):
        loaded.clear()
        kept.clear()
        opened = SimpleNamespace(run=SimpleNamespace(run_id="run", branch_id="main"), career=open_career,
                                 path="career.sqlite")
        with viewer._viewer_probe(opened, "reader", head, target) as probe:
            return probe

    live = career()
    assert page(live) is live and page(live, older) is live and kept == [older] and not loaded
    # A Fork, a HEAD that moved, a running command or no open career: the page loads its own proof.
    for other in (None, career(pointer_id="fork"), career(branch_id="fork"), career(run_id="other"),
                  career(head_id="rev-3"), career(head_root="other"),
                  career(store=SimpleNamespace(db=SimpleNamespace(in_transaction=True)))):
        assert isinstance(page(other), Loaded) and loaded == [(head, False)] and not kept
        assert isinstance(page(other, older), Loaded) and loaded == [(head, False), (older, True)] and not kept
    with pytest.raises(viewer.ViewerUnavailable):
        page(career(payload={"run": {"viewer_branch_id": "fork"}}))
    assert not kept
