"""Generated Draw and real MatchEngine component harness for scheduled Q/Main tests."""
from hashlib import sha256
from types import SimpleNamespace

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, PackageType, canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import TournamentEntryApplication, TournamentEntryFieldCapacity, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, KnockoutRunSchedule
from beta_engine.domain.tournaments.scheduled_knockout_feeders import ScheduledKnockoutFeederPlan, scheduled_knockout_progress
from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
from beta_engine.domain.players.calendar_canonical_match import CalendarCanonicalPlayerSource
from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.calendar_native_competition import terminal_players
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot, project_player_health
from beta_engine.domain.simulation_slots import CanonicalMatchInputProjectionPolicy, project_player
from tests.domain.test_match_engine import _player
from tests.infrastructure.test_tournament_draw_authority import ranking_snapshot
from beta_engine.application.atp_sporting_package_adapter import (
    KNOCKOUT_KIND, SPORTING_SCOPE, parse_sporting_profile,
)


def synthetic_phase10c_source():
    # An authored test-only profile, including a non-resolving source identity.
    # This exercises the existing schema, not historical data, source rights or
    # qualification date verification. No bytes are fetched or persisted.
    source = "https://example.invalid/synthetic-phase-10c/window"
    fingerprint = sha256(b"Authored test fixture: 8 Main, 4 Q for 2 places").hexdigest()
    occurrence = "atp_2030_synthetic_phase_10c"
    payload = {
        "schema_version": "atp_squash_knockout_profile.v1",
        "occurrence_id": occurrence,
        "category_id": "synthetic_phase_10c",
        "name": "Generated Phase 10C event",
        "source_start_date": "2030-01-21",
        "source_end_date": "2030-01-27",
        "source_urls": [source],
        "source_pdf_sha256": {source: fingerprint},
        "qualification_date_status": "not_verified",
        "entrant_selection": "admin_selected_no_automatic_race_or_age",
        "main_entrants": 8,
        "qualification_entrants": 4,
        "qualifier_spots": 2,
        "wild_cards": 1,
        "seeds_count": 2,
        "byes": 0,
        "match_best_of": 5,
        "ranked": True,
        "main_points": {"champion": 100, "finalist": 60, "semifinal": 30, "quarterfinal": 15},
        "qualification_points": {"qualifier": 7, "round_1_loss": 2},
    }
    return CanonicalPackageDocument(
        package_type=PackageType.CATEGORY, package_id="synthetic_phase_10c_profile", source_version=1,
        provenance={"synthetic_component_only": True}, explicit_scope=(SPORTING_SCOPE,),
        entities=(PackageEntity(
            source_entity_id=occurrence, entity_kind=KNOCKOUT_KIND, scope=SPORTING_SCOPE, payload=payload,
        ),),
    )



def scheduled_plan(entity, *, clock, season, q_week, main_week, seed=555,
                   input_schema="tournament_draw_input_authority.v3"):
    profile = parse_sporting_profile(entity.payload)
    assert entity.source_entity_id == profile.occurrence_id
    event = profile.occurrence_id
    n = profile.main_entrants + profile.qualification_entrants - profile.qualifier_spots
    players = tuple(f"P{i:03d}" for i in range(n))
    snapshot = ranking_snapshot(players)
    ranking = TournamentRankingSnapshotAuthority(run_id="run", branch_id="branch", event_id=event,
        ranking_week=snapshot.week, ranking_snapshot=snapshot, adopted_by_command_id="ranking")
    split = n - profile.wild_cards
    applications = tuple(
        TournamentEntryApplication(application_id=f"app-{pid}", run_id="run", branch_id="branch", event_id=event,
            player_id=pid, entry_window="main", decision_slot_ordinal=10, nr_tie_break_token=pid, eligible=True)
        for pid in players[:split]
    )
    capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=profile.main_entrants, qualification_draw_size=profile.qualification_entrants,
        qualifier_spots=profile.qualifier_spots, wild_card_slots=profile.wild_cards,
    )
    field = TournamentEntryFieldResolver.build_initial(authority=ranking, applications=applications, capacity=capacity)
    wc = TournamentWildCardAuthorityBuilder.build(
        field=field, field_sequence=1, command_id="wc", original_wild_card_player_ids=players[split:],
    )
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id="input", draw_seed=seed,
        main_seed_count=profile.seeds_count, qualification_seed_count=None,
        schema_version=input_schema, wild_card_authority=wc,
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="draw")

    def positions(week, width):
        return tuple(KnockoutRoundPosition(
            week=RunWeekPosition(calendar=clock, season_index=season, week=week), slot=slot,
        ) for slot in range(1, width.bit_length()))

    sections = {section.bracket_size for section in draw.qualification_brackets}
    assert len(sections) == 1, "This fixture helper requires equal-size Qualification sections"
    qualification_size, = sections
    schedule = KnockoutRunSchedule(
        calendar=clock, qualification=positions(q_week, qualification_size),
        main=positions(main_week, draw.main.bracket_size),
    )
    return ScheduledKnockoutFeederPlan(
        source_saved_revision_id="saved", source_saved_content_hash="a" * 64,
        source_profile_fingerprint=entity.fingerprint, profile=profile,
        profile_payload_fingerprint=canonical_hash(profile.model_dump(mode="json")),
        draw_input=inputs, draw=draw, schedule=schedule,
    )


def play_scheduled(p, *, extend_after_qualification_to=None, base_by_player=None):
    players = sorted({
        *p.draw_input.direct_main_player_ids, *p.draw_input.qualification_player_ids,
        *p.draw_input.wild_card_player_ids,
    })
    bases = {} if base_by_player is None else base_by_player
    assert bases.keys() <= set(players)
    profiles={pid:CalendarCanonicalPlayerSource(player=_player(player_id=pid,base=bases.get(pid,55+i%25)),
        source_generation_fingerprint=f'explicit-test-{pid}',potential_ability=90) for i,pid in enumerate(players)}
    roster=tuple(derive_bootstrap_record(v,PlayerSportingBootstrapPolicy()) for v in profiles.values())
    matches=()
    positions={}
    frozen=[]
    runtime=p.calendar
    for source_position in (*p.schedule.qualification,*p.schedule.main):
        if source_position == p.schedule.main[0] and extend_after_qualification_to is not None:
            runtime=p.calendar.extend_to(extend_after_qualification_to)
        current=KnockoutRoundPosition(week=RunWeekPosition(calendar=runtime,
            season_index=source_position.week.season_index,week=source_position.week.week),slot=source_position.slot)
        progress,due=scheduled_knockout_progress(plan=p,matches=matches,positions=positions,current=current)
        assert due
        snapshot=canonical_hash({'plan':p.fingerprint,'position':current.model_dump(mode='json'),
            'players':[r.model_dump(mode='json') for r in roster],'accepted':[m.fingerprint for m in matches]})
        slot=SimpleNamespace(run_id=p.draw.run_id,branch_id=p.draw.branch_id,week=current.week,players=roster,
            snapshot_fingerprint=snapshot,source_health_fingerprint='c'*64)
        records={r.player_id:r for r in roster}
        made=[]
        for ready in due:
            projections=[]
            for pid in ready.player_ids:
                bio=profiles[pid]
                projections.append(project_player(records[pid],source_sporting_fingerprint=snapshot,
                    policy=CanonicalMatchInputProjectionPolicy(),profile_source_fingerprint=bio.source_generation_fingerprint,
                    profile_provenance='Explicit component test population',age=bio.player.age,name=bio.player.name,
                    nationality=bio.player.nationality,play_style=bio.player.play_style,archetype=bio.player.archetype,
                    hidden_career_traits=bio.player.hidden_career_traits))
            item=SimpleNamespace(match_id=ready.match_id,seed=ready.seed,sequence=len(matches)+len(made)+1,
                source_saved_head=p.source_saved_revision_id,projections=tuple(projections),
                health=EffectiveMatchHealthSnapshot(player_profiles=tuple(project_player_health(PlayerHealthProfile(player_id=pid)) for pid in ready.player_ids)))
            made.append(calculate_match(slot,item))
        frozen.append((current,tuple(made)))
        assert terminal_players(roster,made)==terminal_players(roster,tuple(reversed(made)))
        roster=terminal_players(roster,made)
        matches+=tuple(made)
        positions.update({m.match_id:current for m in made})
        if current == p.schedule.qualification[-1]:
            # Reopen the frozen plan and ordinary match DTOs between phases.
            # This is serialization recovery, not a native database Save claim.
            p=ScheduledKnockoutFeederPlan.model_validate_json(p.model_dump_json())
            matches=tuple(CalendarContinuationMatch.model_validate_json(m.model_dump_json()) for m in matches)
    return p,matches,positions,frozen
