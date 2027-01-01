"""The slot calculated while its Preview is read: only for that very Preview, and only unchanged."""

import asyncio
import gc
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


def test_the_execute_continues_from_the_calculated_slot_and_saves_the_same(career, tmp_path, calculated):
    ends = []
    for ahead in (False, True):
        with _opened(career, tmp_path, str(ahead)) as rt:
            results = []
            for number in range(2):
                command = _command(rt, f"round-{number}")
                review = rt.preview_payload(command)
                before, position = _stored(rt), (rt.cp_fp, rt.draft_version, rt.store.db.total_changes)
                if ahead:
                    rt.apply_ahead(command)
                    rt.apply_ahead(command)  # opened once more
                    assert calculated == [command.command_id]
                    assert (_stored(rt), (rt.cp_fp, rt.draft_version, rt.store.db.total_changes)) == (before, position)
                results.append(_execute(rt, command, review))
                assert calculated == [command.command_id] and rt._applied is None
                calculated.clear()
            rt.save("both")
            ends.append((results, rt.head_root, rt.cp_fp, rt.tour_fingerprint, rt.draft_version))
    assert ends[0] == ends[1]


def _another_command(rt, command):
    return _command(rt, "another")


def _private_preview(rt, command):
    rt.preview(command)


def _restore(rt, command):
    rt._load_head(semantic=False)


@pytest.mark.parametrize("change", (_another_command, _private_preview, _restore))
def test_another_preview_or_position_calculates_its_own(rt, calculated, change):
    command = _command(rt)
    rt.preview_payload(command)
    rt.apply_ahead(command)
    left = weakref.ref(rt._applied.values[2])
    command = change(rt, command) or command
    review = rt.preview_payload(command)
    assert rt._applied is None and left() is None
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


def _the_cursor(applied):
    object.__setattr__(applied.values[0], "slot_cursor", applied.values[0].slot_cursor + 1)


def _the_edition(applied):
    old = {id(edition) for edition in applied.state.editions}
    edition = next(row for row in applied.values[0].editions if id(row) not in old)
    object.__setattr__(edition, "played_saved_head", "another")


@pytest.mark.parametrize("change", (_the_match, _the_statistics, _the_answer, _the_cursor, _the_edition))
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
    _execute(rt, command, review)


def test_a_closed_career_is_gone_with_its_calculated_slot(career, tmp_path):
    gc.disable()  # the heap of a career is frozen, no collection would find a cycle
    try:
        with _opened(career, tmp_path) as rt:
            command = _command(rt)
            rt.preview_payload(command)
            rt.apply_ahead(command)
            slot = weakref.ref(rt._applied.values[2])
        assert rt._applied is None and slot() is None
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


def test_the_page_waits_for_no_helper_without_a_preview(rt):
    assert match_workers.collect(rt) is None
