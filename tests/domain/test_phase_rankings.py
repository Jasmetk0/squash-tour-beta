"""Four real calendar tables, two cuts, a repair and a reproducible draw."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.phase_rankings import (
    DrawPublications, EntryPublications, PhaseRankingTemplate,
)
from tests.domain.test_entry_timing_template import (
    field_applications, make_template, position, project, ranking_authority, resolve_entry_timing,
)

pytestmark = pytest.mark.pr_critical


def example(factory=RunCalendar.earth_default, season=0, week=20):
    clock = factory(start_year=2090, season_count=2)
    first = position(clock, season, week)
    template = make_template(
        ranking_reference_rule="separate-reference-proposal.v1",
        main_ranking_publication_before_play_weeks=6,
        qualification_ranking_publication_before_play_weeks=5,
    )
    p = project(template, first_play=first)
    policy = PhaseRankingTemplate(
        schema_version="phase_rankings.v1", template_id="synthetic:four", revision=1,
        timing_template_fingerprint=template.fingerprint,
        main_seed_before_play_weeks=3, qualification_seed_before_play_weeks=2,
        promotion_order="qualification-list.v1",
    )

    def table(offset, order):
        year, index = divmod(first.ordinal - offset, clock.weeks_per_year)
        return ranking_authority(p, week=position(clock, year, index+1), order=order)

    entry = EntryPublications(policy=policy, timing=p, main=table(6, "ABCDEFG"),
                              qualification=table(5, "GFEDCBA"))
    return DrawPublications(entry=entry, main_seed=table(3, "DCBAEFG"),
                            qualification_seed=table(2, "FABCDEG"))


def cut(entry):
    # Same application windows as the single-publication reference fixture.
    base = project(first_play=entry.timing.first_play)
    apps = field_applications(base, resolve_entry_timing(base.initial_timing, base.first_play))
    capacity = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=2,
                                            qualifier_spots=1)
    return apps, TournamentEntryFieldResolver.build_initial(
        authority=entry, applications=apps, capacity=capacity,
    )


def commit(d, field):
    return TournamentDrawInputAuthorityBuilder.build(
        authority=d, field=field, field_sequence=1, command_id="commit", draw_seed=44,
        main_seed_count=None, qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v2",
    )


@pytest.mark.parametrize("clock", [RunCalendar.earth_default, RunCalendar.fax_default])
@pytest.mark.parametrize("season,week", [(0, 20), (1, 3)])
def test_two_entry_cuts_seed_tables_and_repair(clock, season, week):
    d = example(clock, season, week)
    entry = EntryPublications.model_validate_json(d.entry.model_dump_json())
    apps, field = cut(entry)
    assert field.direct_main_player_ids == ("A", "C", "D")
    assert field.qualification_player_ids == ("G", "F")
    assert field.below_qualification_cut_player_ids == ("E", "B")
    original = field.model_dump_json()
    committed = commit(d, field)
    assert committed.main_seed_player_ids[0] == "D"
    assert committed.qualification_player_ids == ("F", "G")
    assert committed.tournament_ranking_authority_fingerprint == d.fingerprint
    draw = TournamentDrawAuthorityBuilder.build(draw_input=committed, command_id="draw")
    restored = DrawPublications.model_validate_json(d.model_dump_json())
    repeated = TournamentDrawAuthorityBuilder.build(draw_input=commit(restored, field), command_id="draw")
    assert repeated.fingerprint == draw.fingerprint
    repaired = TournamentEntryFieldResolver.repair_pre_draw(
        authority=entry, applications=apps, previous=field, withdrawn_player_ids=("D",),
    )
    assert repaired.direct_main_player_ids == ("A", "C", "G")
    assert repaired.qualification_player_ids == ("F", "E")
    assert field.model_dump_json() == original


def test_phase_repair_never_splits_a_player_id_across_main_and_qualification():
    ranking = example().entry
    apps, field = cut(ranking)
    before = field.fingerprint
    with pytest.raises(ValueError, match="Pre-draw withdrawal requires a collection"):
        TournamentEntryFieldResolver.repair_pre_draw(
            authority=ranking, applications=apps, previous=field, withdrawn_player_ids="DG",
        )
    assert field.fingerprint == before


def test_revalidate_role_date_scope_and_immutable_policy():
    d = example()
    _, field = cut(d.entry)
    with pytest.raises(ValueError, match="PHASE_RANKING_WEEK"):
        commit(d.model_copy(update={"main_seed": d.qualification_seed}), field)
    other = example(RunCalendar.fax_default)
    with pytest.raises(ValueError, match="PHASE_RANKING_WEEK"):
        cut(d.entry.model_copy(update={"main": other.entry.main}))
    foreign = d.entry.main.model_copy(update={"event_id": "foreign"})
    with pytest.raises(ValueError, match="PHASE_RANKING_SCOPE"):
        cut(d.entry.model_copy(update={"main": foreign}))
    policy = d.entry.policy.model_copy(update={"revision": 2})
    changed = d.entry.model_copy(update={"policy": policy})
    with pytest.raises(ValueError, match="not bound"):
        commit(d.model_copy(update={"entry": changed}), field)


def test_draw_rechecks_nested_entry_snapshot_after_in_memory_copy():
    original = example()
    before = original.fingerprint
    entry = original.entry
    swapped = entry.main.model_copy(update={"ranking_snapshot": entry.qualification.ranking_snapshot})
    with pytest.raises(ValueError, match="Calendar ranking binding scope/time mismatch"):
        DrawPublications(
            entry=entry.model_copy(update={"main": swapped}),
            main_seed=original.main_seed, qualification_seed=original.qualification_seed,
        )
    assert original.fingerprint == before


def test_same_week_requires_same_publication_and_future_seed_fails():
    d = example()
    policy = d.entry.policy.model_copy(update={"main_seed_before_play_weeks": 0})
    with pytest.raises(ValueError, match="PHASE_RANKING_SEED_DATE"):
        cut(d.entry.model_copy(update={"policy": policy}))
    policy = d.entry.policy.model_copy(update={"main_seed_before_play_weeks": 6})
    entry = d.entry.model_copy(update={"policy": policy})
    conflicting = ranking_authority(entry.timing, week=entry.main.ranking_week, order="BACDEFG")
    with pytest.raises(ValueError, match="PHASE_RANKING_PUBLICATION_CONFLICT"):
        DrawPublications(entry=entry, main_seed=conflicting, qualification_seed=d.qualification_seed)
    DrawPublications(entry=entry, main_seed=entry.main, qualification_seed=d.qualification_seed)


@pytest.mark.parametrize("clock", [RunCalendar.earth_default, RunCalendar.fax_default])
def test_ranking_week_must_match_the_authority_version_even_for_the_same_week(clock):
    from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
    from tests.domain.test_tournament_entry_field import authority

    legacy = authority()
    calendar = clock(start_year=2090, season_count=2)
    timing = project(first_play=position(calendar))
    current = ranking_authority(timing, week=position(calendar, week=3), event_id=legacy.event_id)
    assert legacy.ranking_week.ordinal == current.ranking_week.ordinal
    for valid, other in ((legacy, current), (current, legacy)):
        encoded = valid.model_dump_json()
        restored = TournamentRankingSnapshotAuthority.model_validate_json(encoded)
        assert restored.fingerprint == valid.fingerprint
        assert restored.ranking_snapshot_fingerprint == valid.ranking_snapshot_fingerprint
        mixed = valid.model_copy(update={"ranking_week": other.ranking_week})
        with pytest.raises(ValueError, match="Ranking week type differs"):
            TournamentRankingSnapshotAuthority.model_validate_json(mixed.model_dump_json())
        assert valid.model_dump_json() == encoded
