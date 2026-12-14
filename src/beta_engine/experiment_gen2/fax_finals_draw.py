"""Exercise the production Finals stores in isolation. Keep all authority rows in the signed receipt."""

from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_finals_notice import PLAN
from beta_engine.infrastructure.db.engine import DatabaseSettings, create_session_factory, create_sqlite_engine
from beta_engine.infrastructure.db.models import Base, RunBranchModel, RunContainerModel
from beta_engine.infrastructure.db.finals_participant_selection import WorldTourFinalsParticipantSelectionStore
from beta_engine.infrastructure.db.finals_race_authority import WorldTourFinalsRaceAuthorityStore
from beta_engine.infrastructure.db.simulation_slot_state import COMPONENT_KEY, capture_saved_simulation_slots
from beta_engine.infrastructure.db.tournament_draw_authority import TournamentDrawAuthorityStore
from beta_engine.infrastructure.db.tournament_draw_input_authority import TournamentDrawInputAuthorityStore
from beta_engine.infrastructure.db.tournament_entry_field import TournamentEntryFieldStore
from beta_engine.infrastructure.db.tournament_format_authority import TournamentFormatAuthorityStore
from beta_engine.infrastructure.db.tournament_topology_authority import TournamentTopologyAuthorityStore


# Same V1 format, distinct approved edition and direct-entry identities.
_SECOND_PLAN = "4d19be5977cdc639853a9648b78470db2a95a130d6a0499ab1db8f8492f8ae3e"


def _check_scope(qualification, plan):
    config, race, field_config, selected = qualification
    season = plan.planned_announcement().season_index
    pinned = {0: PLAN, 1: _SECOND_PLAN}
    if canonical_hash(plan.model_dump(mode="json")) != pinned.get(season):
        raise ValueError("Unreviewed FAX Finals plan")
    expected = config.run_id, config.branch_id, season
    if any((row.run_id, row.branch_id, row.target_season_index) != expected for row in qualification):
        raise ValueError("Foreign FAX Finals season, Run or Branch")
    if any(row.finals_event_id != plan.finals_event_id for row in (config, field_config, selected)):
        raise ValueError("Foreign FAX Finals Edition")
    if (config.cutoff_week.week != plan.cutoff_week or config.best_n != plan.race_best_n
            or config.eligible_categories != tuple(plan.eligible_categories)
            or config.calendar_content_fingerprint != field_config.calendar_content_fingerprint
            or field_config.participant_capacity != plan.capacity
            or field_config.direct_entry_event_ids != tuple(plan.direct_entry_event_ids)
            or field_config.race_snapshot_fingerprint != race.fingerprint):
        raise ValueError("FAX Finals authorities differ from the reviewed plan")


def _stage(factory, qualification, seed, plan):
    config, race, field_config, selected = qualification
    eid = plan.finals_event_id
    owner = dict(run_id=config.run_id, branch_id=config.branch_id)
    scope = dict(**owner, event_id=plan.finals_event_id)
    with factory.begin() as session:
        session.add(RunContainerModel(run_id=config.run_id, timeline_start_season=2000, timeline_end_season=2049))
        session.add(RunBranchModel(**owner, display_name="Timeline 1"))
    with factory.begin() as session:
        race_store = WorldTourFinalsRaceAuthorityStore(session)
        race_store.put_configuration(config)
        race_store.put_snapshot(race)
        participants = WorldTourFinalsParticipantSelectionStore(session)
        participants.put_configuration(field_config)
        participants.put_snapshot(selected)
        field = TournamentEntryFieldStore(session).stage_initial_from_finals_participant_selection(
            **scope, target_season_index=config.target_season_index, command_id="fax-field-" + eid,
        )
    with factory.begin() as session:
        TournamentFormatAuthorityStore(session).configure(
            **scope, command_id="fax-format-" + eid, format_kind=plan.format,
        )
        inputs = TournamentDrawInputAuthorityStore(session).commit(
            **scope, command_id="fax-input-" + eid, draw_seed=seed,
        )
        entrants = tuple(p.player_id for p in selected.participants)
        if (inputs.direct_main_player_ids != entrants or inputs.main_seed_player_ids != entrants[:2]
                or inputs.entry_field_fingerprint != field.fingerprint
                or inputs.finals_participant_selection_fingerprint != selected.fingerprint
                or inputs.finals_race_snapshot_fingerprint != race.fingerprint
                or inputs.tournament_ranking_authority_fingerprint or inputs.ranking_snapshot_fingerprint
                or inputs.withdrawn_player_ids or inputs.qualification_seed_count or inputs.main_seed_count != 2):
            raise ValueError("Finals field, Race or seed mismatch")
        draw = TournamentDrawAuthorityStore(session).generate(**scope, command_id="fax-draw-" + eid)
        topology = TournamentTopologyAuthorityStore(session).generate(**scope, command_id="fax-topology-" + eid)
        if topology.knockout_draw_fingerprint != draw.fingerprint:
            raise ValueError("Finals topology differs from the checked Draw")
    payload = {"content": {}}
    with factory.begin() as session:
        capture_saved_simulation_slots(session, payload, **owner)
    return payload["content"][COMPONENT_KEY]


def capture(qualification, bootstrap_seed, plan):
    _check_scope(qualification, plan)
    # Same input recipe as the preceding FAX Draws. Only the event ID changes.
    seed = int(canonical_hash([bootstrap_seed, plan.finals_event_id, "draw"])[:12], 16)
    engine = create_sqlite_engine(DatabaseSettings(url="sqlite:///:memory:"))
    try:
        Base.metadata.create_all(engine)
        return _stage(create_session_factory(engine), qualification, seed, plan)
    finally:
        engine.dispose()


def parse(rt, component, plan):
    root = rt.saved.competition_root
    payload = {"content": {
        "run_package_state": rt.payload["content"]["run_package_state"],
        "calendar_player_sporting_checkpoint": {"state": root.model_dump(mode="json")},
        COMPONENT_KEY: component,
    }}
    return read_saved_fax_draw(
        payload, run_id=rt.run_id, branch_id=rt.branch_id, season=plan.season, event_id=FINALS_ID,
    )
