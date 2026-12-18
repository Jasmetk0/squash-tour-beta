"""Exercise the production Finals stores in isolation. Keep all authority rows in the signed receipt."""

from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.experiment_gen2.fax_finals_draw_models import (
    _check_scope,
    check_draw_inputs,
    draw_seed,
)
from beta_engine.infrastructure.db.engine import (
    DatabaseSettings,
    create_session_factory,
    create_sqlite_engine,
)
from beta_engine.infrastructure.db.finals_participant_selection import (
    WorldTourFinalsParticipantSelectionStore,
)
from beta_engine.infrastructure.db.finals_race_authority import (
    WorldTourFinalsRaceAuthorityStore,
)
from beta_engine.infrastructure.db.models import Base, RunBranchModel, RunContainerModel
from beta_engine.infrastructure.db.simulation_slot_state import (
    COMPONENT_KEY,
    capture_saved_simulation_slots,
)
from beta_engine.infrastructure.db.tournament_draw_authority import (
    TournamentDrawAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_draw_input_authority import (
    TournamentDrawInputAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_entry_field import (
    TournamentEntryFieldStore,
)
from beta_engine.infrastructure.db.tournament_format_authority import (
    TournamentFormatAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_topology_authority import (
    TournamentTopologyAuthorityStore,
)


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
        check_draw_inputs(selected, race, field, inputs)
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
    seed = draw_seed(bootstrap_seed, plan)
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
