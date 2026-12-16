"""Read-only publication views over authenticated actual Saved fork sources."""

from beta_engine.application.calendar_tour_viewer_projection import (
    native_fork_career_world, native_fork_publication_state,
)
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
    state = native_fork_publication_state(runtime, sources)
    world, _ = _publication_world(runtime, sources, revision.payload)
    return state, world


def _publication_world(runtime, sources, payload):
    from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source
    prospects = load_saved_run_prospect_source(payload, run_id=runtime.run_id) or sources.prospects
    return native_fork_career_world(runtime, sources, prospects), prospects
