"""Feeder replay must stay local to the same frozen inputs."""

import pytest

from tests.domain.test_native_canonical_knockout_contracts import _authority
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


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
    first = _slot_match_receipts(authority, record)
    neighbour = _slot_match_receipts(other, record)
    calls = []

    def project(a, ledger, *, owner):
        calls.append((a, ledger, owner))
        return object()

    with monkeypatch.context() as patch, slots.global_replay_projection_scope():
        patch.setattr(slots, "completed_canonical_result", project)
        original = slots._canonical_slot_result(authority, (first,), "owner")
        assert (
            slots._canonical_slot_result(authority, (first, neighbour), "owner")
            is original
        )
        assert slots._canonical_slot_result(authority, (first,), "fork") is not original
        assert (
            slots._canonical_slot_result(authority.model_copy(), (first,), "owner")
            is not original
        )
        changed = _slot_match_receipts(authority, record)
        assert (
            slots._canonical_slot_result(authority, (changed,), "owner") is not original
        )
        assert len(calls) == 4
    with (
        slots.global_replay_projection_scope(),
        pytest.raises(ValueError, match="Duplicate"),
    ):
        slots._canonical_slot_result(authority, (first, neighbour, first), None)


def test_frozen_slot_reuse_binds_every_input_and_saved_head(monkeypatch):
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    fields = ("state", "checkpoint", "world", "lifecycle", "health", "source")
    inputs = {key: (key,) for key in fields}
    inputs["head"] = "saved"
    builds = []

    def build(state, checkpoint, **kwargs):
        result = object()
        builds.append(result)
        return result

    monkeypatch.setattr(slots, "_freeze_slot", build)
    for key in inputs:
        # The cache holds only the last slot. Prime it again before each
        # single change, using equal but distinct objects for identity keys.
        candidate = {**inputs, key: "other-head" if key == "head" else (key,)}
        with slots.global_replay_projection_scope():
            original = slots.freeze_slot(**inputs)
            assert slots.freeze_slot(**inputs) is original
            changed = slots.freeze_slot(**candidate)
            assert changed is not original, key
            assert slots.freeze_slot(**candidate) is changed, key
        assert slots.freeze_slot(**candidate) is not changed, key
    assert len(builds) == 3 * len(inputs)
