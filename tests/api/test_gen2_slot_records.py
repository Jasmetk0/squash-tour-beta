"""A frozen slot decodes only new player records and still checks every one of them."""

import pytest

from tests.api.test_gen2_internal import native_slot  # noqa: F401

pytestmark = pytest.mark.smoke


@pytest.fixture
def model_writer_scope():
    from beta_engine.experiment_gen2.model_encoding import ModelEncoder
    from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer

    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    if getattr(native, "MODEL_API", None) != 1:
        pytest.skip("This build has no model encoder")
    with active_writer(LocalWriter(lambda _: None, False, {}, ModelEncoder(native))):
        yield


def _changed_record(slot, index):
    """The slot as a later one would freeze it: one record differs."""
    players = list(slot.players)
    players[index] = players[index].model_copy(update={"current_form": players[index].current_form ^ 1})
    return slot.model_copy(update={"players": tuple(players)})


@pytest.mark.parametrize("verify", (False, True))
def test_a_slot_decodes_only_new_records_and_keeps_every_other(native_slot, model_writer_scope, monkeypatch, verify):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.tournaments.inspection_inputs import DrawPlans, inspection_inputs

    decoded = []
    original = slots.KnownSlotRoster.complete
    monkeypatch.setattr(slots.KnownSlotRoster, "complete", lambda self, players: (
        decoded.append(len(players)), original(self, players))[1])
    reference = slots.GlobalSlot.model_validate_json(native_slot.model_dump_json())
    memo = DrawPlans(verify=verify)
    with inspection_inputs(draw_plans=memo):
        first = slots._validated_slot(native_slot)
        same = slots._validated_slot(native_slot)
        changed = _changed_record(native_slot, 1)
        later = slots._validated_slot(changed)
    assert first == same == reference and first.model_dump_json() == same.model_dump_json()
    assert all(a is b for a, b in zip(first.players, same.players, strict=True))
    assert later == slots.GlobalSlot.model_validate_json(changed.model_dump_json()) != reference
    assert [a is b for a, b in zip(first.players, later.players, strict=True)].count(False) == 1
    assert decoded == [0, 1]
    # Without the memo of a runtime every record is decoded, as before.
    assert slots._validated_slot(native_slot).players[0] is not first.players[0]


def test_a_remembered_record_changed_in_memory_is_never_used(native_slot, model_writer_scope):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.tournaments.inspection_inputs import DrawPlans, inspection_inputs

    memo = DrawPlans()
    with inspection_inputs(draw_plans=memo):
        first = slots._validated_slot(native_slot)
        first.players[0].__dict__["current_form"] ^= 1
        again = slots._validated_slot(native_slot)
        assert again == native_slot != first and again.players[1] is not first.players[1]
        # A memo that answers with foreign records is caught by the texts of the result.
        memo.remember_roster(memo._roster[0], first.players)
        memo.roster = lambda count, write: memo._roster
        with pytest.raises(ValueError, match="differ from their frozen source"):
            slots._validated_slot(native_slot)


def test_a_slot_with_missing_records_or_an_invalid_new_one_is_rejected(native_slot, model_writer_scope):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.tournaments.inspection_inputs import DrawPlans, inspection_inputs

    with pytest.raises(ValueError, match="other records than its known roster needs"):
        slots.GlobalSlot.model_validate_json(
            native_slot.model_dump_json(), context=slots.KnownSlotRoster(native_slot.players, (0,)))
    bad = native_slot.players[1].model_copy(update={"player_id": ""})
    broken = native_slot.model_copy(update={"players": (native_slot.players[0], bad, *native_slot.players[2:])})
    with pytest.raises(ValueError) as expected:
        slots._validated_slot(broken)
    with inspection_inputs(draw_plans=DrawPlans()):
        slots._validated_slot(native_slot)
        with pytest.raises(ValueError) as actual:
            slots._validated_slot(broken)
    assert str(actual.value) == str(expected.value)


def test_player_records_have_the_same_bytes_with_and_without_the_compiled_writer(native_slot, model_writer_scope):
    from beta_engine.domain.canonical_records import records_array_bytes, scoped_writer, written_records
    from beta_engine.experiment_gen2.ledger import u_text

    players = native_slot.players
    expected = u_text([item.model_dump(mode="json") for item in players]).encode()
    assert b"[" + b",".join(written_records(players)) + b"]" == expected == records_array_bytes(players)
    assert written_records(list(players)) is None and written_records((*players, object())) is None
    token = scoped_writer.set(None)
    try:
        assert written_records(players) is None
    finally:
        scoped_writer.reset(token)
