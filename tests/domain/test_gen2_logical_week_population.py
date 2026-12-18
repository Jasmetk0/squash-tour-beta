"""Generated native birth projections; no Admin or Saved-writer readiness claim."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.players.calendar_native_sporting_intake import (
    project_native_sporting_birth_advance,
)
from beta_engine.domain.players.calendar_prospect_birth import (
    advance_calendar_lifecycle_with_prospects,
    build_calendar_prospect_birth_event,
)
from beta_engine.domain.players.calendar_sporting_week import (
    CalendarAnnualDevelopmentPolicy,
)
from tests.domain.test_calendar_native_sporting_intake import next_week, setup_native


@pytest.mark.pr_critical
@pytest.mark.parametrize("width,offset", [(52, 35), (61, 37), (80, 80)])
def test_v2_tracks_only_logical_inputs_when_synthetic_newborns_join_across_rollover(
    width, offset
):
    def follow(birth_count, fingerprint):
        clock, lifecycle, initial_cp, birth, source = setup_native(
            width,
            offset,
            width,
            number=birth_count,
        )
        initial_cp.fingerprint = fingerprint
        policy = CalendarAnnualDevelopmentPolicy()
        first = project_native_sporting_birth_advance(
            checkpoint=initial_cp,
            predecessor=lifecycle,
            birth_event=birth,
            seed=231,
            policy=policy,
            played_counts=(("existing", 0),),
            weekly_rng="logical-week.v2",
        )
        assert (first.target_week.season_index, first.target_week.week) == (1, 1)
        assert len(first.target_players) == 1 + birth_count
        assert first.target_players[0] == first.recovered_players[0]
        assert first.weekly_rng == "logical-week.v2"
        for new, source_birth in zip(
            first.target_players[1:], birth.births, strict=True
        ):
            assert new.attributes == source_birth.sporting_profile.attributes
        successor_lifecycle = advance_calendar_lifecycle_with_prospects(
            lifecycle, birth
        )
        later_birth = build_calendar_prospect_birth_event(
            predecessor=successor_lifecycle,
            target=next_week(clock, successor_lifecycle.week),
            source=source,
            world_package_id="world",
        )
        assert not later_birth.births
        next_checkpoint = SimpleNamespace(
            **(
                vars(initial_cp)
                | {
                    "week": successor_lifecycle.week,
                    "players": first.target_players,
                    "fingerprint": first.fingerprint,
                }
            )
        )
        following = project_native_sporting_birth_advance(
            checkpoint=next_checkpoint,
            predecessor=successor_lifecycle,
            birth_event=later_birth,
            seed=231,
            policy=policy,
            played_counts=tuple((p.player_id, 0) for p in first.target_players),
            weekly_rng="logical-week.v2",
        )
        return first, following

    # Different physical checkpoint fingerprints, authentic birth projections of
    # different sizes, and identical reviewed sporting inputs for the shared IDs.
    smaller, larger = follow(1, "1" * 64), follow(3, "2" * 64)
    for expected, expanded in zip(smaller, larger, strict=True):
        assert expected.fingerprint != expanded.fingerprint
        assert (
            expected.source_checkpoint_fingerprint
            != expanded.source_checkpoint_fingerprint
        )
        assert (
            expected.developed_players
            == expanded.developed_players[: len(expected.developed_players)]
        )
        assert (
            expected.recovered_players
            == expanded.recovered_players[: len(expected.recovered_players)]
        )
        assert (
            expected.target_players
            == expanded.target_players[: len(expected.target_players)]
        )
