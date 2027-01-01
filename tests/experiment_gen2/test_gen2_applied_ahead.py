"""The slot calculated while its Preview is read: only for that very Preview, and only unchanged."""

import asyncio
import gc
import sqlite3
import time
import weakref
from contextlib import closing, contextmanager

import pytest

from beta_engine.application.calendar_tour_contracts import CalendarTourCommand
from beta_engine.experiment_gen2 import match_workers, next_preview
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


@pytest.fixture(scope="module")
def career(tmp_path_factory):
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _migrate

    return _migrate(tmp_path_factory.mktemp("applied"))


@contextmanager
def _opened(career, folder, name="copy"):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.portable.runtime_env import configured_l5_verification_env
    from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy

    _copy(career, target := folder / f"{name}.sqlite")
    with (configured_l5_verification_env(), closing(L5Store(target, run_id="run")) as store,
          closing(L5Runtime.open(store, "run", "branch")) as rt):
        yield rt


@pytest.fixture
def rt(career, tmp_path):
    with _opened(career, tmp_path) as opened:
        yield opened


def _command(rt, name="round", **changes):
    return CalendarTourCommand(**{
        "action": "next-slot", "command_id": name, "expected_saved_head": rt.head_id,
        "expected_checkpoint_fingerprint": rt.cp_fp, "expected_tour_fingerprint": rt.tour_fingerprint, "seed": 231,
        "operator_label": "Admin", "audit_reason": "Reviewed", **changes})


def _execute(rt, command, review):
    return rt.execute({"command": command.model_dump(mode="json"), "explicit_confirmation": True,
                       "expected_preview_fingerprint": review["preview_fingerprint"]})


@pytest.fixture
def calculated(monkeypatch):
    """The names of the commands whose slot has been calculated."""
    names, original = [], L5Runtime._apply_slot

    def counted(self, command, preview, slot):
        names.append(command.command_id)
        return original(self, command, preview, slot)

    monkeypatch.setattr(L5Runtime, "_apply_slot", counted)
    return names


def _stored(rt):
    return [rt.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("l5_blobs", "l5_drafts", "l5_revisions")]


@pytest.mark.parametrize("single", (False, True))
def test_every_execute_of_a_tournament_continues_and_saves_the_same(career, tmp_path, calculated, single):
    ends = []
    for ahead in (False, True):
        with _opened(career, tmp_path, str(ahead)) as rt:
            results, number = [], 0
            while not any(edition.tournament_fingerprint for edition in rt.state.editions):
                action = "next-match" if single and number == 0 else "next-slot"  # then the rest of that slot
                command = _command(rt, f"round-{number}", action=action)
                review = rt.preview_payload(command)
                before, position = _stored(rt), (rt.cp_fp, rt.draft_version, rt.store.db.total_changes)
                if ahead:
                    rt.apply_ahead(command)
                    rt.apply_ahead(command)  # opened once more
                    assert rt._applied is not None and rt._slot_encoding is None
                    assert calculated == [command.command_id]
                    assert (_stored(rt), (rt.cp_fp, rt.draft_version, rt.store.db.total_changes)) == (before, position)
                results.append(_execute(rt, command, review))
                assert calculated == [command.command_id] and rt._applied is None
                calculated.clear()
                number += 1
            rt.save("all")
            ends.append((results, rt.head_root, rt.cp_fp, rt.tour_fingerprint, rt.draft_version))
    assert ends[0] == ends[1] and len(ends[0][0]) == 2 + single


def _references(rt):
    successor = rt._applied.values[2]
    return [weakref.ref(model) for model in (successor, successor.events[-1], successor.events[-1].accepted[0].result)]


def test_the_execute_of_another_command_or_position_never_continues(rt, calculated):
    command = _command(rt)
    review = rt.preview_payload(command)
    rt.apply_ahead(command)
    left = _references(rt)
    _another_writer(rt, command)  # the retained Preview is no longer for this position
    calculated.clear()
    original = L5Runtime._apply_slot
    with pytest.MonkeyPatch.context() as here:
        here.setattr(L5Runtime, "_apply_slot", lambda self, *args: (
            pytest.fail("held") if any(gone() for gone in left) else original(self, *args)))
        _execute(rt, command, review)
    assert calculated == ["round"]


@pytest.mark.parametrize("change", ("command", "preview", "state", "checkpoint", "state field", "checkpoint field"))
def test_a_calculated_slot_belongs_to_one_preview_of_one_position(rt, change):
    command = _command(rt)
    rt.preview_payload(command)
    if change == "command":
        rt.apply_ahead(_command(rt, "another"))
        assert rt._applied is None
        return
    rt.apply_ahead(command)
    prepared = rt._preview_cache[1]
    if change == "preview":
        prepared = (*prepared,)[:1] + prepared[1:]
    elif change == "state":
        rt.state = rt.state.model_copy()
    elif change == "checkpoint":
        rt.cp = rt.cp.model_copy()
    elif change == "state field":
        object.__setattr__(rt.state, "policies", (*rt.state.policies, *rt.state.policies))
    else:
        object.__setattr__(rt.cp, "competition_root", rt.cp.competition_root.model_copy())
    assert rt._take_applied(prepared) is None and rt._applied is None and rt._slot_encoding is None


def test_a_save_or_another_kind_of_preview_lets_the_slot_go(rt):
    first = _command(rt, "first")
    _execute(rt, first, rt.preview_payload(first))
    command = _command(rt)
    rt.preview_payload(command)
    rt.apply_ahead(command)
    left = _references(rt)
    rt._preview_cache = None  # it holds only the slot before its matches
    rt.save("first")
    assert rt._applied is None and not any(gone() for gone in left)


def _another_command(rt, command):
    return _command(rt, "another")


def _private_preview(rt, command):
    rt.preview(command)


def _restore(rt, command):
    rt._load_head(semantic=False)


def _another_writer(rt, command):
    with closing(sqlite3.connect(rt.store.path)) as other, other:
        other.execute("CREATE TABLE elsewhere (value TEXT)")


@pytest.mark.parametrize("change", (_another_command, _private_preview, _restore, _another_writer))
def test_another_preview_or_position_calculates_its_own(rt, calculated, change):
    command = _command(rt)
    rt.preview_payload(command)
    rt.apply_ahead(command)
    left = _references(rt)
    command = change(rt, command) or command
    review = rt.preview_payload(command)
    assert rt._applied is None and not any(gone() for gone in left)
    calculated.clear()
    _execute(rt, command, review)
    assert calculated == [command.command_id]


def _the_match(applied):
    result = applied.values[2].events[-1].accepted[0].result
    object.__setattr__(result, "winner_player_id", result.loser_player_id)


def _the_statistics(applied):
    match = applied.values[2].events[-1].accepted[-1]
    effect = match.effects[0]
    object.__setattr__(effect, "fatigue_after", getattr(effect, "fatigue_after", 0) + 1)


def _the_answer(applied):
    applied.values[1]["changed"] = True


def _the_edition(applied):
    old = {id(edition) for edition in applied.inputs[0][0].editions}
    edition = next(row for row in applied.values[0].editions if id(row) not in old)
    object.__setattr__(edition, "played_saved_head", "another")


def _field(output, name, value):
    def change(applied):
        model = applied.values[output]
        object.__setattr__(model, name, value(getattr(model, name)))

    change.__name__ = f"{output} {name}"
    return change


_FIELDS = (
    *(_field(0, name, lambda value: value[:-1]) for name in ("receipts", "editions", "policies")),
    _field(0, "week", lambda week: week.model_copy()), _field(0, "slot_cursor", lambda value: value + 1),
    _field(0, "checkpoint_fingerprint", lambda value: value[::-1]), _field(0, "run_id", lambda value: value + "x"),
    _field(0, "lifecycle_fingerprint", lambda value: "0" * 64),
    _field(2, "competition_root", lambda root: root.model_copy()), _field(2, "events", lambda events: events[1:]),
    _field(2, "branch_id", lambda value: value + "x"))


@pytest.mark.parametrize("change", (_the_match, _the_statistics, _the_answer, _the_edition, *_FIELDS))
def test_a_changed_slot_is_never_journaled(rt, calculated, change):
    command = _command(rt)
    review = rt.preview_payload(command)
    rt.apply_ahead(command)
    before = _stored(rt)
    change(rt._applied)
    with pytest.raises(ValueError, match="changed"):
        _execute(rt, command, review)
    assert _stored(rt) == before and rt.draft_version == 0 and rt._applied is None
    calculated.clear()
    _execute(rt, command, rt.preview_payload(command))  # and the career is as before
    assert calculated == ["round"] and rt.draft_version == 1


def test_what_the_slot_has_read_is_authenticated_again(rt):
    command = _command(rt)
    review = rt.preview_payload(command)
    rt.apply_ahead(command)
    digest = rt.store.db.execute("SELECT digest FROM l5_blobs").fetchone()[0]
    rt._applied = rt._applied._replace(reads=(digest,))
    original = rt.store._read_blob_body
    rt.store._read_blob_body = lambda asked: original(asked)[::-1]
    with pytest.raises(G2IntegrityError):
        _execute(rt, command, review)
    del rt.store._read_blob_body
    assert rt.draft_version == 0


def test_a_refused_confirmation_or_failed_journal_leaves_the_slot_to_the_next_execute(rt, calculated, monkeypatch):
    command = _command(rt)
    review = rt.preview_payload(command)
    rt.apply_ahead(command)
    with pytest.raises(ValueError, match="stale"):
        _execute(rt, command, {"preview_fingerprint": "0" * 64})
    rt.preview_payload(command)
    rt.apply_ahead(command)
    with monkeypatch.context() as broken:
        broken.setattr(L5Runtime, "_journal", lambda *_: (_ for _ in ()).throw(OSError("disk")))
        with pytest.raises(OSError, match="disk"):
            _execute(rt, command, review)
    calculated.clear()
    _execute(rt, command, review)
    assert calculated == ["round"] and rt.draft_version == 1


def test_a_failed_calculation_keeps_nothing(rt, monkeypatch):
    command = _command(rt)
    review = rt.preview_payload(command)
    with monkeypatch.context() as broken:
        broken.setattr(L5Runtime, "_apply_slot", lambda *_: (_ for _ in ()).throw(ValueError("unresolved")))
        with pytest.raises(ValueError, match="unresolved"):
            rt.apply_ahead(command)
    assert rt._applied is None and rt._slot_encoding is None
    monkeypatch.setattr(next_preview, "recorded", lambda store, calculate: (calculate(), None))
    rt.apply_ahead(command)  # it is not known what it has read
    assert rt._applied is None and rt._slot_encoding is None and len(rt.cp_hash.chain) <= len(rt.cp.events)
    _execute(rt, command, review)


def test_a_closed_career_is_gone_with_its_calculated_slot(career, tmp_path):
    gc.disable()  # the heap of a career is frozen, no collection would find a cycle
    try:
        with _opened(career, tmp_path) as rt:
            command = _command(rt)
            rt.preview_payload(command)
            rt.apply_ahead(command)
            left = _references(rt)
        assert rt._applied is None and not any(gone() for gone in left)
    finally:
        gc.enable()


class Runtime:
    kept_reader = None

    def __init__(self):
        self.applied = []

    def apply_ahead(self, command):
        self.applied.append(command)


@pytest.mark.parametrize("played, command, applied", (
    ([False, False, True], "reviewed", ["reviewed"]), ([True], None, []), ([False, None, True], "reviewed", [])))
def test_the_slot_waits_for_the_helpers_between_the_requests(monkeypatch, played, command, applied):
    monkeypatch.setattr(next_preview, "PAUSE", 0)
    answers = iter(played)
    monkeypatch.setattr(match_workers, "collect", lambda rt: next(answers))
    runtime = Runtime()

    async def main():
        ahead = next_preview.NextPreview(lambda: runtime)
        ahead.collect(runtime, command)
        await asyncio.sleep(0.02)

    asyncio.run(main())
    assert runtime.applied == applied


def test_a_request_comes_before_the_calculation(monkeypatch):
    monkeypatch.setattr(next_preview, "PAUSE", 0)
    monkeypatch.setattr(match_workers, "collect", lambda rt: True)
    runtime = Runtime()

    async def main():
        ahead = next_preview.NextPreview(lambda: runtime)
        ahead.collect(runtime, "reviewed")
        ahead.cancel()
        await asyncio.sleep(0.02)

    asyncio.run(main())
    assert runtime.applied == []


def _turns(monkeypatch, runtime, evidence, during, unexpected):
    monkeypatch.setattr(next_preview, "PAUSE", 0.01)
    monkeypatch.setattr(match_workers, "collect", lambda rt: True)

    async def main():
        asyncio.get_running_loop().set_exception_handler(lambda loop, context: unexpected.append(context))
        ahead = next_preview.NextPreview(lambda: runtime, lambda: evidence)
        ahead.collect(runtime, "reviewed")
        while not runtime.applied:
            await asyncio.sleep(0)
        during(ahead)
        await asyncio.sleep(0.05)

    asyncio.run(main())


def _left(ahead):
    ahead.current = lambda: None


@pytest.mark.parametrize("applied, during, prepared", (
    (True, lambda ahead: None, 1), (None, lambda ahead: None, 0), (True, lambda ahead: ahead.cancel(), 0),
    (True, _left, 0), (True, "busy", 0), (True, "failure", 0)))
def test_the_finished_editions_are_collected_in_their_own_turn(monkeypatch, applied, during, prepared):
    from types import SimpleNamespace

    runtime, seen = Runtime(), []
    runtime._applied = applied and SimpleNamespace(values=("planned", "result", "successor"))
    scope = SimpleNamespace(open=False)

    @contextmanager
    def inspection_scope():
        scope.open = True
        yield
        scope.open = False

    def prepare(*values):
        assert scope.open
        if during == "failure":
            raise ValueError("The overview will tell it")
        seen.append(values)

    runtime.inspection_scope = inspection_scope
    unexpected = []
    play = during if callable(during) else lambda ahead: (
        monkeypatch.setattr(next_preview, "_free", lambda known: False) if during == "busy" else None)
    _turns(monkeypatch, runtime, SimpleNamespace(prepare=prepare), play, unexpected)
    assert runtime.applied == ["reviewed"] and seen == [("planned", "successor")] * prepared and not unexpected


@pytest.mark.parametrize("changed", (False, True))
def test_the_overview_after_the_last_round_is_the_same_and_not_calculated_again(career, tmp_path, monkeypatch, changed):
    from beta_engine.application import calendar_tour_evidence as tour_evidence

    projected, original = [], tour_evidence.project_edition
    monkeypatch.setattr(tour_evidence, "project_edition",
                        lambda *values: projected.append(values[0].edition.edition_id) or original(*values))

    def overview(rt, live):
        slots = rt.cp.events
        with rt.inspection_scope():
            played = {row.edition.edition_id: row for row in rt.state.editions if row.tournament_fingerprint}
            shown = [live.project(played[event.tournament_id], event, slots)
                     for event in rt.cp.tournaments_for(set(played))]
        live.finish()
        return shown

    with _opened(career, tmp_path) as rt:
        live, number, prepared = tour_evidence.LiveEvidence(), 0, []
        while not any(edition.tournament_fingerprint for edition in rt.state.editions):
            overview(rt, live)
            command = _command(rt, f"round-{number}")
            review = rt.preview_payload(command)
            rt.apply_ahead(command)
            planned, _result, successor = rt._applied.values
            projected.clear()
            with rt.inspection_scope():
                live.prepare(planned, successor)
            prepared = list(projected)
            _execute(rt, command, review)
            number += 1
        projected.clear()
        if changed:  # in memory, after it was projected
            result = rt.cp.events[-1].accepted[0].result
            object.__setattr__(result, "winner_player_id", "nobody")
            with pytest.raises(ValueError):
                overview(rt, live)
            return
        shown = overview(rt, live)
        assert prepared and projected == []
        assert shown == overview(rt, tour_evidence.LiveEvidence()) and len(projected) == len(prepared) == len(shown)


@pytest.mark.parametrize("flag, matches, begun", (("0", 1, False), ("1", 1, True), ("0", 2, True), ("1", 0, False)))
def test_a_single_match_is_played_ahead_only_where_the_admin_collects_it(monkeypatch, flag, matches, begun):
    from types import SimpleNamespace

    started = []
    workers = SimpleNamespace(settings="s", begin=lambda *values, **options: started.append(values[0]))
    monkeypatch.setenv(next_preview.FLAG, flag)
    for name, value in (("_WORKERS", workers), ("_mode", lambda: "1"), ("_settings", lambda: "s"),
                        ("_own", lambda store: None), ("world_stream", lambda world: None)):
        monkeypatch.setattr(match_workers, name, value)
    item = SimpleNamespace(health=SimpleNamespace(player_profiles=()))
    slot = SimpleNamespace(remaining=(item,) * matches)
    match_workers.begin(SimpleNamespace(_replay=False, store=None, world=None), slot)
    assert started == [slot] * begun


def test_a_single_match_comes_from_its_helper_or_is_played_as_ever(monkeypatch, career, tmp_path):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    ends, original, here = [], slots.calculate_match, []
    monkeypatch.setattr(slots, "calculate_match", lambda *values, **options: here.append(1) or original(*values, **options))
    monkeypatch.setenv(next_preview.FLAG, "1")
    monkeypatch.setenv("SQUASH_GEN2_MATCH_WORKERS", "1")
    monkeypatch.setattr(match_workers, "_count", lambda: 1)
    for waits in (False, True):
        with _opened(career, tmp_path, str(waits)) as rt:
            for number, action in enumerate(("next-slot", "next-match", "next-slot")):  # leaves one of two finals
                command = _command(rt, f"round-{number}", action=action)
                review = rt.preview_payload(command)
                single = action == "next-slot" and len(rt._preview_cache[1][1].remaining) == 1
                if single:
                    deadline = time.monotonic() + 60
                    while waits and not match_workers.collect(rt):
                        assert time.monotonic() < deadline
                        time.sleep(0.01)
                    here.clear()
                    if not waits:
                        match_workers._WORKERS._begun = None
                _execute(rt, command, review)
            assert single and here == ([] if waits else [1])
            ends.append((rt.cp_fp, rt.tour_fingerprint))
    assert ends[0] == ends[1]


def test_the_page_waits_for_no_helper_without_a_preview(rt):
    assert match_workers.collect(rt) is None
