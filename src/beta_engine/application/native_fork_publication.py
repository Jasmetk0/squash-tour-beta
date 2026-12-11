"""Read-only publication views over authenticated actual Saved fork sources."""

from types import SimpleNamespace

from beta_engine.application.native_fork_runtime_reducer import source_inputs
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime


def _publication_sources(repository, session, revision):
    # The complete Saved dependency proof precedes this projection; no draft or
    # mutable Run-wide prospect catalog participates in historical publication.
    runtime = load_runtime(revision.payload)
    original = repository._validated_saved_revision_in_session(
        session=session,
        model=session.get(
            BranchSavedRevisionModel, runtime.baseline.source_binding.source.revision_id
        ),
    )
    return runtime, source_inputs(original, repository, session)


def publication_identity_inputs(repository, session, revision):
    """Reuse the Saved career identity inputs without assembling historical results."""
    runtime, sources = _publication_sources(repository, session, revision)
    world, prospects = _publication_world(runtime, sources, revision.payload)
    return runtime, world, prospects


def publication_inputs(repository, session, revision):
    runtime, sources = _publication_sources(repository, session, revision)
    state = SimpleNamespace(
        **{k: getattr(runtime.tour, k) for k in type(runtime.tour).model_fields}
    )
    history = (*getattr(sources, "history_tours", ()), sources.tour)
    state.fingerprint = runtime.tour.fingerprint
    state.inherited_final_closure = getattr(sources, "final_closure", None)
    state.receipts = (
        tuple(r for t in history for r in t.receipts) + runtime.tour.receipts
    )
    state.rankings = (
        tuple(r for t in history for r in t.rankings) + runtime.tour.rankings
    )
    # Turn Pro evidence recorded before the fork lives on the source Tour(s).
    if getattr(state, "pre_tour_turn_pro", None) is None:
        state.pre_tour_turn_pro = next(
            (t.pre_tour_turn_pro for t in history if getattr(t, "pre_tour_turn_pro", None)),
            None,
        )
    world, _ = _publication_world(runtime, sources, revision.payload)
    return state, world


def current_fork_saved_ranking(tour):
    """The latest authenticated publication on the active clock of a Saved fork."""
    ranking = tour.rankings[-1]
    if (ranking.run_id, ranking.branch_id) != (tour.run_id, tour.branch_id):
        raise ValueError("Saved native ranking belongs to another Run/Branch")
    ordinal = tour.week.calendar.ordinal(ranking.week.season_index, ranking.week.week)
    if ordinal > tour.week.ordinal:
        raise ValueError("Saved native ranking belongs to a future week")
    return ranking, ordinal


def _publication_world(runtime, sources, payload):
    world = SimpleNamespace(
        run_id=runtime.run_id,
        branch_id=runtime.branch_id,
        players=sources.world.players,
        # Career readers need the opening-professional evidence and the world identity.
        initial_turn_pro=getattr(sources.world, "initial_turn_pro", None),
        fingerprint=getattr(sources.world, "fingerprint", None),
    )
    from beta_engine.application.native_career_identity import career_world
    from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source
    prospects = load_saved_run_prospect_source(payload, run_id=runtime.run_id) or sources.prospects
    return career_world(world, runtime.tour, runtime.lifecycle, prospects), prospects
