"""Synthetic population, real scheduling, pair projections and slot validation."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.players.calendar_native_competition import native_projections
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.tournaments.calendar_global_slots import freeze_slot
from tests.domain.test_calendar_canonical_match import source
from tests.domain.test_calendar_global_slot_contracts import authority

pytestmark = pytest.mark.pr_critical


class _Population(tuple):
    scans = 0

    def __iter__(self):
        self.scans += 1
        return super().__iter__()


class _Checkpoint(SimpleNamespace):
    reads = 0

    @property
    def played_continuations(self):
        self.reads += 1
        return ("prior-1", "prior-2", "prior-3")


def test_population_and_sequence_are_local_to_one_new_simultaneous_slot():
    a, b = authority("draw-a"), authority("draw-b")
    week = a.edition.week
    state = SimpleNamespace(run_id="r", branch_id="b", week=week, editions=(b, a))
    template = source()
    ids = tuple(f"p{i}" for i in range(8))
    players = tuple(
        template.records[0].model_copy(update={"player_id": pid}) for pid in ids
    )
    cp = _Checkpoint(players=players, fingerprint="f" * 64)
    world = SimpleNamespace(
        players=_Population(
            template.players[0].player.model_copy(update={"player_id": pid})
            for pid in ids[1:]
        )
    )
    lifecycle = SimpleNamespace(
        week=week,
        players=_Population(
            SimpleNamespace(
                player_id=pid,
                age=20,
                status="active",
                source_generation_fingerprint="origin-" + pid,
            )
            for pid in ids
        ),
    )
    junior = {"prospect_id": "p0", "country_code": "CZE", "display_name": "Junior"}
    prospects = SimpleNamespace(records=_Population((junior,)))
    health = SimpleNamespace(
        fingerprint="a" * 64,
        players=tuple(PlayerHealthProfile(player_id=pid) for pid in ids),
    )
    inputs = dict(
        world=world, lifecycle=lifecycle, health=health, source=prospects, head="saved"
    )
    first = freeze_slot(state, cp, **inputs)
    assert cp.reads == world.players.scans == lifecycle.players.scans == 1
    assert prospects.records.scans == 1
    assert [m.sequence for m in first.scheduled] == list(range(4, 12))
    baseline = SimpleNamespace(players=players, fingerprint=first.snapshot_fingerprint)
    for item in first.scheduled:
        draw = (a if item.edition_id == "draw-a" else b).draw.main.slots
        pair = tuple(p.player_id for p in draw[2 * item.index : 2 * item.index + 2])
        assert item.projections == native_projections(
            baseline, world, lifecycle, prospects, pair
        )

    # Simultaneous conflicting entries must still be visible, not deduplicated.
    assert set(first.conflicts) == set(ids)
    state.editions = (a, b)
    assert freeze_slot(state, cp, **inputs).model_dump_json() == first.model_dump_json()
    lifecycle.players[0].status = "retired"
    with pytest.raises(ValueError, match="Retired"):
        freeze_slot(state, cp, **inputs)
    cp.events = (first,)
    assert freeze_slot(state, cp, **inputs) is first
    assert cp.reads == 2
