"""Plan reuse is limited to one JSON validator call with private FAX inputs."""

import cProfile
import json

import pytest

from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.tournaments.calendar_global_slots import (
    REUSE_SLOT_PLANS,
    FrozenCanonicalSlotMatch,
    GlobalSlot,
)
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    canonical_edition_plan,
)
from tests.domain import test_native_canonical_knockout_contracts as native
from tests.domain.test_simulation_slot_health_compatibility import (
    _engine_player,
    _projection,
)

pytestmark = pytest.mark.pr_critical


@pytest.fixture(scope="module")
def slot_json(tmp_path_factory):
    authority = native._authority(native.fax_source.__wrapped__(tmp_path_factory))
    binding = authority.canonical_binding
    plan = binding.plan(authority.draw)
    matches = []
    for index, (mid, number, ids, _) in enumerate(
        canonical_edition_plan(authority, {})
    ):
        if number == 1 and ids:
            matches.append(
                FrozenCanonicalSlotMatch(
                    edition_id=authority.edition.edition_id,
                    index=index,
                    match_id=mid,
                    seed=plan.match_seed(mid),
                    source_saved_head=binding.saved_revision_id,
                    sequence=len(matches) + 1,
                    projections=tuple(_projection(_engine_player(pid)) for pid in ids),
                    health=EffectiveMatchHealthSnapshot.create_healthy(
                        player_a_id=ids[0], player_b_id=ids[1]
                    ),
                )
            )
        if len(matches) == 2:
            break
    assert len(matches) == 2
    slot = GlobalSlot(
        schema_version="calendar_global_slot.v4",
        run_id="run",
        branch_id="branch",
        week=authority.edition.week,
        number=1,
        source_checkpoint_fingerprint="c" * 64,
        source_health_fingerprint="d" * 64,
        players=(),
        authorities=(authority,),
        scheduled=tuple(sorted(matches, key=lambda x: x.match_id)),
    )
    return slot.model_dump_json()


def test_plan_lifetime_and_dispatch(slot_json):
    # One independent validation at the authority boundary in both paths.
    for marker, calls in (
        (None, 7),
        (REUSE_SLOT_PLANS, 2),
        (REUSE_SLOT_PLANS, 2),
        (None, 7),
    ):
        with cProfile.Profile() as profile:
            slot = GlobalSlot.model_validate_json(slot_json, context=marker)
        assert slot.model_dump_json() == slot_json
        assert (
            sum(
                entry.callcount
                for entry in profile.getstats()
                if entry.code is NativeCanonicalDrawBinding.plan.__code__
            )
            == calls
        )
    slot.authorities[0].canonical_binding.source_event.event_level_overrides[
        "changed"
    ] = True
    with pytest.raises(ValueError, match="exact Saved feeder plan"):
        slot.canonical_evidence()


@pytest.mark.parametrize(
    "field,bad",
    [
        ("index", 999),
        ("source_saved_head", "foreign"),
        ("match_id", "foreign"),
        ("seed", -1),
    ],
)
def test_second_node_checked_against_validated_plan(slot_json, field, bad):
    data = json.loads(slot_json)
    data["scheduled"][1][field] = bad
    for marker in (None, REUSE_SLOT_PLANS):
        with pytest.raises(ValueError, match="exact source node/seed/Saved head"):
            GlobalSlot.model_validate_json(json.dumps(data), context=marker)


def test_slot_snapshot_tuples_keep_canonical_hash_and_all_attributes(slot_json):
    from beta_engine.domain.players.sporting import (
        CANONICAL_PLAYER_ATTRIBUTES,
        PlayerSportingRecord,
    )

    player = PlayerSportingRecord(
        player_id="hráč",
        attributes=tuple(
            (name, i) for i, name in enumerate(CANONICAL_PLAYER_ATTRIBUTES)
        ),
        potential_ovr=122,
        potential_identity="id",
        potential_provenance="saved",
        development_timing="Standard",
        current_form=86,
        long_term_form_norm=77,
        match_sharpness=75,
        long_term_fatigue=50,
    )
    slot = GlobalSlot.model_validate_json(slot_json).model_copy(
        update={"players": (player,)}
    )
    assert slot.snapshot_fingerprint == slot._snapshot_fingerprint(compact=True)
    changed = player.model_copy(
        update={
            "attributes": (*player.attributes[:-1], (player.attributes[-1][0], 200))
        }
    )
    revised = slot.model_copy(update={"players": (changed,)})
    assert revised.snapshot_fingerprint == revised._snapshot_fingerprint(compact=True)
    assert revised.snapshot_fingerprint != slot.snapshot_fingerprint
