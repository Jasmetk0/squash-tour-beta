"""Read-only routes for Entry lists that the career view no longer carries."""

from fastapi import Query

from beta_engine.api.tour_contract import conflict
from beta_engine.experiment_gen2 import entry_lists


def mount(app, prefix, run_id, branch_id, inspection_version, inspection_lock):
    async def read(expected_revision_id, project):
        try:
            async with inspection_lock():
                runtime = app.state.gen2
                version = inspection_version(runtime)
                if expected_revision_id != runtime.head_id:
                    raise ValueError("Entry lists require the current Saved revision")
                result = project(runtime)
                if inspection_version(runtime) != version:
                    raise ValueError("Saved source changed during Entry list inspection")
                return {"run_id": run_id, "branch_id": branch_id,
                        "saved_head_revision_id": runtime.head_id, **result}
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(prefix + "/entry-lists")
    async def past_entry_lists(expected_revision_id: str = Query(min_length=1, max_length=128),
                               season_index: int | None = Query(None, ge=0, le=999),
                               before_edition_id: str | None = Query(None, min_length=1, max_length=128),
                               limit: int = Query(20, ge=1, le=entry_lists.MAX_EDITIONS)):
        return await read(expected_revision_id, lambda runtime: {
            "schema_version": "gen2_entry_lists.v1",
            **entry_lists.past_page(runtime, season=season_index, before=before_edition_id, limit=limit)})

    @app.get(prefix + "/entry-lists/{edition_id}")
    async def edition_entry_list(edition_id: str,
                                 expected_revision_id: str = Query(min_length=1, max_length=128),
                                 offset: int = Query(0, ge=0, le=999_999_999),
                                 limit: int = Query(entry_lists.MAX_APPLICATIONS, ge=1, le=entry_lists.MAX_APPLICATIONS)):
        return await read(expected_revision_id, lambda runtime: {
            "schema_version": "gen2_entry_list.v1",
            **entry_lists.edition_page(runtime, edition_id, offset=offset, limit=limit)})
