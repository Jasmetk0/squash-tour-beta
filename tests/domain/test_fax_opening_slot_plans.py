"""Feeder replay must stay local to the same frozen inputs."""

import pytest

from tests.domain.test_native_canonical_knockout_contracts import _authority
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


def test_slot_plan_reuse_checks_decoded_values_and_nested_content(tmp_path_factory):
    from beta_engine.domain.tournaments.inspection_inputs import inspection_inputs

    authority = _authority(fax.fax_source.__wrapped__(tmp_path_factory))
    binding, draw = authority.canonical_binding, authority.draw
    with inspection_inputs(match_guard_budget=0):
        first = binding.plan(draw)
        decoded = type(authority).model_validate_json(authority.model_dump_json())
        assert decoded.canonical_binding.plan(decoded.draw) is first
        first.source.source_event.event_level_overrides["changed"] = True
        repaired = binding.plan(draw)
        assert repaired is not first
        assert repaired.fingerprint == binding.source_plan_fingerprint
        with pytest.raises(ValueError):
            binding.plan(draw.model_copy(update={"generated_by_command_id": "foreign"}))
        with pytest.raises(ValueError):
            binding.model_copy(update={"saved_content_hash": "0" * 64}).plan(draw)
        assert binding.plan(draw) is repaired
    assert binding.plan(draw) is not repaired


def test_slot_plan_reuse_requires_the_same_draw_and_binding_in_one_replay(
    tmp_path_factory,
):
    from beta_engine.domain.tournaments.calendar_global_slots import (
        _slot_feeders,
        global_replay_projection_scope,
        match_seed,
        slot_match_id,
    )

    authority = _authority(fax.fax_source.__wrapped__(tmp_path_factory))
    source = _slot_feeders(authority)
    with global_replay_projection_scope():
        verified = _slot_feeders(authority)
        assert verified is not source and verified == source
        assert _slot_feeders(authority) is verified
        for index, node in enumerate(source.topology.plans):
            assert slot_match_id(authority, index) == node.match_id
            assert match_seed(authority, node.match_id) == source.match_seed(
                node.match_id
            )
        for key in ("draw", "canonical_binding"):
            other = authority.model_copy(
                update={key: getattr(authority, key).model_copy()}
            )
            assert _slot_feeders(other) is not verified
        broken = authority.canonical_binding.model_copy(
            update={"source_plan_fingerprint": "0" * 64}
        )
        with pytest.raises(ValueError, match="exact Saved feeder"):
            _slot_feeders(authority.model_copy(update={"canonical_binding": broken}))
    assert _slot_feeders(authority) is not verified


def test_terminal_reuse_preserves_owner_duplicates_and_changed_slots(
    tmp_path_factory, monkeypatch
):
    from types import SimpleNamespace

    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from tests.domain.test_native_canonical_knockout_contracts import (
        _slot_match_receipts,
    )

    source = fax.fax_source.__wrapped__(tmp_path_factory)
    authority = _authority(source)
    other = _authority(source, event_id_suffix=":parallel")
    plan = authority.canonical_binding.plan(authority.draw)
    record = SimpleNamespace(
        match_id=plan.topology.plans[0].match_id, week=authority.edition.week
    )

    def receipt(a):
        return slots.GlobalSlot.model_construct(
            authorities=(a,), **vars(_slot_match_receipts(a, record))
        )

    first = receipt(authority)
    neighbour = receipt(other)
    selected = {authority.edition.edition_id}
    calls = []

    def project(a, ledger, *, owner):
        calls.append((a, ledger, owner))
        return object()

    with monkeypatch.context() as patch, slots.global_replay_projection_scope():
        patch.setattr(slots, "completed_canonical_result", project)
        # Edition filtering now belongs to the caller of _canonical_slot_result.
        original, = slots.completed_tournaments((first,), owner="owner", edition_ids=selected)
        again, = slots.completed_tournaments(
            (first, neighbour), owner="owner", edition_ids=selected
        )
        assert again is original
        assert calls == [(authority, (first,), "owner")]
        assert slots._canonical_slot_result(authority, (first,), "fork") is not original
        assert (
            slots._canonical_slot_result(authority.model_copy(), (first,), "owner")
            is not original
        )
        changed = receipt(authority)
        assert (
            slots._canonical_slot_result(authority, (changed,), "owner") is not original
        )
        assert len(calls) == 4
    with (
        slots.global_replay_projection_scope(),
        pytest.raises(ValueError, match="Duplicate"),
    ):
        slots.completed_tournaments((first, neighbour, first), edition_ids=selected)


def test_frozen_slot_reuse_binds_every_input_and_saved_head(monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    state, checkpoint, world, lifecycle, health, source = (object() for _ in range(6))
    kwargs = dict(world=world, lifecycle=lifecycle, health=health, source=source, head="saved")
    calls = []

    def build(state, checkpoint, **inputs):
        calls.append((state, checkpoint, inputs))
        return object()

    monkeypatch.setattr(slots, "_freeze_slot", build)
    with slots.global_replay_projection_scope():
        original = slots.freeze_slot(state, checkpoint, **kwargs)
        assert slots.freeze_slot(state, checkpoint, **kwargs) is original
        assert slots.freeze_slot(object(), checkpoint, **kwargs) is not original
        assert slots.freeze_slot(state, object(), **kwargs) is not original
        for key in ("world", "lifecycle", "health", "source", "head"):
            candidate = {**kwargs, key: "other-head" if key == "head" else object()}
            assert slots.freeze_slot(state, checkpoint, **candidate) is not original
    assert len(calls) == 8
    assert slots.freeze_slot(state, checkpoint, **kwargs) is not original
