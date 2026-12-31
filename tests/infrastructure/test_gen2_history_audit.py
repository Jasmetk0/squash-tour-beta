"""K-27 replay of stored Lifecycle/Health weeks: same verdict with and without the compiled writer."""

import base64
from collections import OrderedDict
from concurrent.futures import Future
from contextlib import closing, nullcontext
import hashlib
import json
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_lifecycle import advance_calendar_lifecycle
from beta_engine.domain.players.calendar_native_health_transition import advance_native_health_week
from beta_engine.domain.players.calendar_prospect_birth import (
    advance_calendar_lifecycle_with_prospects,
    build_calendar_prospect_birth_event,
)
from beta_engine.experiment_gen2 import history_readers, k27, load_readers, verified_heads
from beta_engine.experiment_gen2.l5hash import STATE_KIND, Sha256State
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError
from beta_engine.experiment_gen2.native_encoding import LocalWriter, _load, _load_models
from beta_engine.experiment_gen2.runtime_l5 import _Sink, acc_fold
from tests.domain.test_calendar_prospect_admission_bundle import health_for
from tests.domain.test_calendar_prospect_birth_event import birth_row, lifecycle, source, week

WEEKS = 5


def text(body):
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def careers():
    clock = RunCalendar(52, 35, 2030, 3)
    lives = [lifecycle(clock, week(clock, 0, 1))]
    target = week(clock, 0, 2)
    event = build_calendar_prospect_birth_event(
        predecessor=lives[0], target=target, source=source(birth_row(target, pid="born")),
        world_package_id="world",
    )
    lives.append(advance_calendar_lifecycle_with_prospects(lives[0], event))
    while len(lives) < WEEKS:
        lives.append(advance_calendar_lifecycle(lives[-1], week(clock, 0, len(lives) + 1)))
    healths = [health_for(lives[0])]
    for before, after in zip(lives, lives[1:]):
        healths.append(advance_native_health_week(
            previous_health=healths[-1], previous_lifecycle=before, next_lifecycle=after))
    return [state.model_dump(mode="json") for state in lives], [state.model_dump(mode="json") for state in healths]


def rechain(states, start):
    """Give changed states consistent predecessors again, as a consistent forger would."""
    for i in range(start, len(states)):
        if i:
            states[i]["predecessor_fingerprint"] = hashlib.sha256(text(states[i - 1]).encode()).hexdigest()


# The required critical shards have no compiled writer and allow no skip. The
# native variant runs in the Gen II platform workflow, which builds it.
@pytest.fixture(params=[pytest.param("python", marks=pytest.mark.pr_critical), "native"])
def audited(request, tmp_path, monkeypatch):
    writer = None
    if request.param == "native":
        pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
        writer = LocalWriter(_load(), False, {}, _load_models())
    monkeypatch.setattr(k27, "check_head", lambda rt: None)
    monkeypatch.setattr(k27, "_submissions", lambda rt: ())
    monkeypatch.setattr(k27, "_applications", lambda *_: ())
    monkeypatch.setattr(k27, "_AUDITED", OrderedDict())
    monkeypatch.delenv(verified_heads.FLAG, raising=False)
    read, original = [], k27._read_states
    monkeypatch.setattr(k27, "_read_states", lambda *args: read.append(args[2]) or original(*args))
    lives, healths = careers()

    with closing(L5Store(tmp_path / "history.sqlite", create=True)) as store:
        def run(*, facts=None, weeks=WEEKS, branch="b", replay=False, ahead=None):
            """The result, or the refusal. ``read`` then holds the weeks that were read strictly."""
            read.clear()
            sink = _Sink(store)
            rt = SimpleNamespace(
                store=store, sink=sink, windows={}, closed={}, _native_writer=writer, run_id="r", branch_id=branch,
                _replay=replay,
                payload={"content": {"initial_world": {"fingerprint": lives[0]["source_initial_world_fingerprint"]}}},
                cp=SimpleNamespace(week=SimpleNamespace(ordinal=weeks - 1)))
            for name, states in ((k27.LIFE, lives), (k27.HEALTH, healths)):
                ids = [store.put_blob(text(state)) for state in states[:weeks]]
                seq = rt.closed[name] = ClosedSeq(name)
                for i, digest in enumerate(ids[:-1]):
                    seq.append(sink, [digest], [], start=i)
                rt.windows[name] = SimpleNamespace(acc=acc_fold(GENESIS, ids[:-1]), digests=ids[-1:])
            with store.db:
                store.db.execute("BEGIN")
                sink.flush()
            prefix = Sha256State().update(b"[" + ",".join(text(state) for state in healths[:weeks - 1]).encode())
            births = {str(i): [hashlib.sha256(text(state["birth_event"]).encode()).hexdigest(),
                               {row["player_id"]: row["country_code"] for row in state["birth_event"]["births"]}]
                      for i, state in enumerate(lives[:weeks]) if state.get("birth_event")}
            rt.summary = {"k27": {
                "health": {"kind": STATE_KIND, "closed": weeks - 1,
                           "state": base64.b64encode(prefix.raw()).decode()},
                "first_week": lives[0]["week"], "births": births, **(facts or {})}}
            encoded = writer.stats.get("models", 0) if writer is not None else 0
            with ahead(rt) if ahead else nullcontext():
                result = k27.audit_history(rt)
            if writer is not None and ahead is None:
                assert writer.stats["models"] - encoded == 2 * len(read) and not writer.stats.get("fallback")
            return result

        yield SimpleNamespace(run=run, lives=lives, healths=healths, read=read, store=store)


def test_complete_history_is_replayed(audited):
    assert audited.run() == {"weeks": WEEKS, "birth_events": 1}


@pytest.mark.parametrize("known", [False, True, "children"])
@pytest.mark.parametrize("attack, reason", [
    ("health_of_carried_player", "natural Health replay"),
    ("health_link", "invalid owner or predecessor"),
    ("lifecycle_link", "invalid owner or predecessor"),
    ("foreign_branch", "invalid owner or predecessor"),
    ("health_of_another_lifecycle", "another lifecycle"),
    ("stored_text_not_canonical", "differs from its canonical bytes"),
    ("first_week", "opening week"),
    ("births", "summary differs"),
    ("prefix", "summary differs"),
])
def test_forged_history_is_rejected(audited, ahead, attack, reason, known, monkeypatch):
    lives, healths, facts = audited.lives, audited.healths, {}
    monkeypatch.delenv(verified_heads.FLAG)
    if known:  # this process has already audited the honest history
        monkeypatch.setenv(verified_heads.FLAG, "process")
        audited.run()
    if attack == "health_of_carried_player":
        from beta_engine.domain.players.calendar_health import CalendarHealthRecord

        healths[3]["players"][1]["records"] = [CalendarHealthRecord(
            record_id="fake", kind="Injury", condition_key="arm", lifecycle="Active", severity=10,
            affected_domains=("arm",), started_before_run=True, provenance="forged").model_dump(mode="json")]
        rechain(healths, 4)
    elif attack == "health_link":
        healths[3]["predecessor_fingerprint"] = "0" * 64
        rechain(healths, 4)
    elif attack == "lifecycle_link":
        lives[3]["predecessor_fingerprint"] = "0" * 64
        rechain(lives, 4)
    elif attack == "foreign_branch":
        lives[3]["branch_id"] = "other"
        rechain(lives, 4)
    elif attack == "health_of_another_lifecycle":
        healths[3]["source_lifecycle_fingerprint"] = "0" * 64
        rechain(healths, 4)
    elif attack == "stored_text_not_canonical":
        # Valid and correctly addressed text whose model has other canonical bytes.
        del healths[3]["stage_provenance"]
        rechain(healths, 4)
    elif attack == "first_week":
        facts["first_week"] = lives[1]["week"]
    elif attack == "births":
        facts["births"] = {}
    elif attack == "prefix":
        facts["health"] = {"kind": STATE_KIND, "closed": WEEKS - 1, "state": base64.b64encode(
            Sha256State().update(b"[" + b"x" * 40).raw()).decode()}
    if known == "children":
        k27._AUDITED.clear()
    with pytest.raises(G2IntegrityError, match=reason):
        audited.run(facts=facts, ahead=ahead() if known == "children" else None)


@pytest.mark.parametrize("mode", [mode for mode in ("process", "background") if mode in verified_heads.MODES])
def test_known_weeks_are_not_read_strictly_again(audited, monkeypatch, mode):
    monkeypatch.setenv(verified_heads.FLAG, mode)
    third = audited.run(weeks=3)
    assert audited.read == [0, 1, 2]
    whole = audited.run()
    assert audited.read == [2, 3, 4]  # from the last known week, whose states the next one continues
    assert audited.run() == whole and audited.read == [4]
    assert audited.run(weeks=3) == third and audited.read == [2]  # an ancestor
    monkeypatch.delenv(verified_heads.FLAG)
    assert audited.run() == whole and audited.read == [0, 1, 2, 3, 4]
    assert audited.run(weeks=3) == third


@pytest.mark.parametrize("mode, replay", [(None, False), ("stored", False), ("verify", False), ("process", True)])
def test_every_other_audit_reads_everything(audited, monkeypatch, mode, replay):
    monkeypatch.setenv(verified_heads.FLAG, "process")
    audited.run()
    if mode is None:
        monkeypatch.delenv(verified_heads.FLAG)
    else:
        monkeypatch.setenv(verified_heads.FLAG, mode)
    for _ in range(2):
        audited.run(replay=replay)
        assert audited.read == [0, 1, 2, 3, 4]


def test_known_weeks_belong_to_one_branch(audited, monkeypatch):
    monkeypatch.setenv(verified_heads.FLAG, "process")
    audited.run()
    with pytest.raises(G2IntegrityError, match="invalid owner"):
        audited.run(branch="other")


@pytest.mark.parametrize("damage", ["changed", "foreign", "missing"])
@pytest.mark.parametrize("week_index", [0, 2, WEEKS - 1])
@pytest.mark.parametrize("name", ["lives", "healths"])
def test_damage_in_a_known_week_is_reported_as_before(audited, monkeypatch, damage, week_index, name):
    monkeypatch.setenv(verified_heads.FLAG, "process")
    audited.run()
    audited.run()
    digests = [hashlib.sha256(text(state).encode()).hexdigest() for state in getattr(audited, name)]
    db, digest = audited.store.db, digests[week_index]
    body = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]
    other = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digests[week_index - 1],)).fetchone()[0]
    changed = {"changed": body[:-9] + bytes([body[-9] ^ 1]) + body[-8:], "foreign": other, "missing": b""}[damage]
    with db:
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (changed, digest))
    with pytest.raises(Exception) as known:
        audited.run()
    k27._AUDITED.clear()
    with pytest.raises(Exception) as cold:
        audited.run()
    assert (type(known.value), str(known.value)) == (type(cold.value), str(cold.value))
    with db:
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, digest))
    audited.run()


class NearbyPool:
    """Children in this process. ``busy`` tells which of their tasks have finished before anyone asks."""

    def __init__(self, store, finished=lambda number: True, change=lambda answer: answer):
        self.store, self.finished, self.change, self.tasks = store, finished, change, 0
        self._processes = {}

    def submit(self, task, *arguments):
        future, number = Future(), self.tasks
        self.tasks += 1
        if self.finished(number):
            future.set_result(self.change(task(*arguments)))
        return future

    def shutdown(self, **_):
        pass


@pytest.fixture
def ahead(audited, monkeypatch):
    """``ahead(...)`` starts such children for the weeks a run is about to audit."""
    monkeypatch.setenv(verified_heads.FLAG, "process")
    monkeypatch.setattr(history_readers, "WEEKS", 2)
    monkeypatch.setattr(history_readers, "_writers", {})
    monkeypatch.setattr(load_readers, "_store", audited.store)
    monkeypatch.setattr(audited.store, "assert_same_file", lambda: None, raising=False)

    def prepared(change_pairs=lambda pairs: pairs, opening=None, **pool):
        def start(rt):
            def created(self, source, children):
                self.futures, self.pool = {}, NearbyPool(audited.store, **pool)

            monkeypatch.setattr(load_readers.ReaderPool, "__init__", created)
            key, pairs = k27.stored_pairs(rt)
            readers = history_readers._HistoryReaders(
                None, key, change_pairs(pairs), k27.known_weeks(key, pairs), rt.cp.week.ordinal,
                opening or rt.summary["k27"]["first_week"], 1)
            token = history_readers._active.set(readers)
            prepared.readers = readers

            class Ended:
                def __enter__(self):
                    return readers

                def __exit__(self, *_):
                    history_readers._active.reset(token)
                    readers.stop()
            return Ended()
        return start
    return prepared


@pytest.mark.parametrize("finished", [lambda _: True, lambda _: False, lambda number: number == 0,
                                      lambda number: number == 1], ids=["all", "none", "first", "last"])
def test_children_give_the_same_result(audited, ahead, finished):
    expected = audited.run()
    remembered = k27._AUDITED.copy()
    k27._AUDITED.clear()
    assert audited.run(ahead=ahead(finished=finished)) == expected
    assert k27._AUDITED == remembered
    audited.run()
    assert audited.read == [WEEKS - 1]


def test_answered_weeks_are_not_read_strictly_again(audited, ahead, monkeypatch):
    def answered(rt):
        block = ahead()(rt)
        audited.read.clear()  # what the children have read
        return block

    audited.run(ahead=answered)
    assert audited.read == [WEEKS - 2, WEEKS - 1]


@pytest.mark.parametrize("change", [
    lambda answer: None, lambda answer: answer[:-1], lambda answer: list(answer), lambda answer: (None,) * len(answer),
    lambda answer: answer[::-1], lambda answer: ({"9": ["wrong", {}]},) * len(answer),
], ids=["failed", "short", "list", "other", "swapped", "foreign"])
def test_an_unusable_answer_is_repeated(audited, ahead, change):
    expected, remembered = audited.run(), k27._AUDITED.copy()
    k27._AUDITED.clear()
    assert audited.run(ahead=ahead(change=change)) == expected
    assert k27._AUDITED == remembered


@pytest.mark.parametrize("position, honest", [(0, 0), (2, 1), (3, 1)])
@pytest.mark.parametrize("side", [0, 1])
def test_answers_for_other_weeks_are_not_used(audited, ahead, position, honest, side):
    """Another digest in one week: neither its answer nor any later one counts."""
    expected = audited.run()
    k27._AUDITED.clear()

    def changed(pairs):
        pair = list(pairs[position])
        pair[side] = pairs[position - 1][side]
        return (*pairs[:position], tuple(pair), *pairs[position + 1:])

    answers = []

    def wrong(answer):
        answers.append(answer)
        return answer if len(answers) <= honest else ({"9": ["wrong", {}]},) * 2

    assert audited.run(ahead=ahead(change_pairs=changed, change=wrong)) == expected
    assert len(answers) == 2


def test_answers_for_another_opening_or_owner_are_not_used(audited, ahead):
    expected = audited.run()
    k27._AUDITED.clear()
    wrong = ahead(opening=audited.lives[1]["week"], change=lambda _: ({"9": ["wrong", {}]},) * 2)
    assert audited.run(ahead=wrong) == expected
    with pytest.raises(G2IntegrityError, match="invalid owner"):
        audited.run(branch="other", ahead=ahead())


def test_wrong_births_of_a_child_never_pass(audited, ahead):
    audited.run()
    k27._AUDITED.clear()
    with pytest.raises(G2IntegrityError, match="summary differs"):
        audited.run(ahead=ahead(change=lambda answer: tuple(
            {week: ["wrong", {}] for week in births} for births in answer)))


@pytest.mark.parametrize("known", [0, 1, 3])
@pytest.mark.parametrize("damage", ["changed", "foreign", "missing"])
@pytest.mark.parametrize("week_index", [0, 1, 2, WEEKS - 1])
@pytest.mark.parametrize("name", ["lives", "healths"])
def test_damage_is_reported_as_without_children(audited, ahead, damage, week_index, name, known):
    audited.run()
    k27._AUDITED.clear()
    if known:
        audited.run(weeks=known)
    digests = [hashlib.sha256(text(state).encode()).hexdigest() for state in getattr(audited, name)]
    db, digest = audited.store.db, digests[week_index]
    body = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]
    other = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digests[week_index - 1],)).fetchone()[0]
    changed = {"changed": body[:-9] + bytes([body[-9] ^ 1]) + body[-8:], "foreign": other, "missing": b""}[damage]

    def damaged(content=changed):
        with db:
            db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (content, digest))

    def damaged_after_the_answers(rt):
        damaged(body)
        block = ahead()(rt)
        damaged()
        return block

    damaged()
    remembered, refusals = k27._AUDITED.copy(), []
    for start in (None, ahead(), ahead(finished=lambda _: False), damaged_after_the_answers):
        k27._AUDITED.clear()
        k27._AUDITED.update(remembered)
        with pytest.raises(Exception) as refused:
            audited.run(ahead=start)
        refusals.append((type(refused.value), str(refused.value)))
        assert k27._AUDITED == remembered
    assert len(set(refusals)) == 1
