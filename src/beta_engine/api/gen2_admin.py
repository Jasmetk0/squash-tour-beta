"""Dedicated, opt-in Admin API for a single Gen II Run/Branch."""

from contextlib import asynccontextmanager, closing, nullcontext
from pathlib import Path
import os
import re
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from beta_engine.api.tour_contract import TourSaveRequest, conflict
from beta_engine.experiment_gen2.internal import check_store
from beta_engine.experiment_gen2.l5store import NATIVE_CREATION, NATIVE_SCHEMA
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.application.calendar_tour_evidence import LiveEvidence
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourCommit,
    CalendarTourService,
)


class Gen2RestoreRequest(BaseModel):
    """Scoped L5 pilot contract, not the stock Viewer/Recovery wire contract."""

    model_config = ConfigDict(extra="forbid")
    expected_head_revision_id: str = Field(pattern=r"^[A-Za-z0-9._-]{1,128}$")
    expected_head_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_draft_version: int = Field(ge=0, strict=True)
    expected_target_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_review_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    explicit_confirmation: StrictBool


def _with_pending_entry(runtime, view):
    """Expose the closed opening receipt to Admin only after its explicit Save."""
    if not view["saved"] or "pending_opening_entry" in view:
        return view
    if runtime.state.week.ordinal < 1:
        return view
    from beta_engine.experiment_gen2.saved_draw import pending_entry, required_draws

    entry = pending_entry(runtime)
    if entry:
        view.update(entry)
        for key in ("transition_blockers", "season_transition_blockers"):
            view[key] = list(dict.fromkeys([f"opening_entry_required:W{runtime.state.week.week}", *view[key]]))
    elif draws := _due_draws(runtime, required_draws):
        for key in ("transition_blockers", "season_transition_blockers"):
            view[key] = list(dict.fromkeys([*view[key], *("saved_draw_required:" + eid for eid in draws)]))
    return view


def _due_draws(runtime, required_draws):
    if runtime.state.week.ordinal != 1:
        return required_draws(runtime)
    if getattr(runtime.state, "opening_finals_race", None) is None or runtime.state.slot_cursor:
        return ()
    from beta_engine.domain.tournaments.opening_main import second_week_receipt
    from beta_engine.experiment_gen2.saved_draw import adoption_inputs

    if second_week_receipt(runtime.signed) is None:
        return ()
    return tuple(item["event_id"] for item in adoption_inputs(runtime))


def _inspection_version(runtime):
    """Treat the Working Draft as part of the read position even before Save."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    runtime._check_head()
    db = runtime.store.db
    version = db.execute("PRAGMA data_version").fetchone()[0]
    tail = db.execute(
        "SELECT seq, base_root, link FROM l5_drafts WHERE branch_id=? ORDER BY seq DESC LIMIT 1",
        (runtime.pointer_id,),
    ).fetchone()
    expected = (len(runtime.pending), runtime.head_root, runtime.draft_link) if runtime.pending else None
    if tail != expected:
        raise G2ConflictError("Draft journal changed. Restart on the current draft")
    return version


def _saved_lineage(runtime):
    return runtime.store.authenticated_lineage(
        runtime.run_id, runtime.pointer_id, expected_head=(runtime.head_id, runtime.head_root))


def _history_entry(runtime, item):
    rid, root, header = item
    return {
        "revision_id": rid, "root": root, "revision_branch_id": header["branch_id"],
        "sporting_branch_id": header.get("sporting_branch_id", header["branch_id"]),
        "sequence": header["sequence"], "kind": header["kind"],
        "parent_revision_id": header["parent_revision_id"], "parent_root": header["parent_root"],
        "checkpoint_fingerprint": header["checkpoint_fingerprint"],
        "tour_fingerprint": header["tour_fingerprint"],
        "is_shared_revision": header["branch_id"] != runtime.pointer_id,
        "is_branch_head": rid == runtime.head_id,
    }


def _consistent_history(runtime, inspect):
    """Saved headers only, even when Working Draft is dirty."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    version = _inspection_version(runtime)
    chain = _saved_lineage(runtime)
    result = inspect(chain)
    if _inspection_version(runtime) != version:
        raise G2ConflictError("Saved source changed during history inspection")
    return result


def _restore_review(runtime, target_id, *, active_version=None):
    """Read-only authenticated ancestor review; full target validation is at commit."""
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from beta_engine.experiment_gen2.l2 import TOUR_KEY

    if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", target_id):
        raise ValueError("Invalid Saved revision identity")
    version = _inspection_version(runtime)
    db = runtime.store.db
    if db.in_transaction or runtime.pending or runtime.sink.pending:
        raise G2ConflictError("Restore requires a clean Working Draft")
    if active_version is not None and version != active_version:
        raise G2ConflictError("Reopen the Admin after an external write")
    if target_id == runtime.head_id:
        raise ValueError("Restore target is already the current Saved revision")
    target = next((item for item in _saved_lineage(runtime) if item[0] == target_id), None)
    if target is None:
        raise ValueError("Restore target is not an authenticated ancestor of this Branch HEAD")
    header = target[2]
    if header.get("sporting_branch_id", header["branch_id"]) != runtime.branch_id:
        raise ValueError("Restore target does not own this sporting Branch")
    tour = runtime.store.get_json(header["components"][TOUR_KEY])
    if _inspection_version(runtime) != version:
        raise G2ConflictError("Saved source changed during Restore review")

    fields = {
        "expected_head_revision_id": runtime.head_id,
        "expected_head_root": runtime.head_root,
        "expected_draft_version": runtime.draft_version,
        "expected_target_root": target[1],
    }
    # Bind this review to the scoped target, physical database read position
    # and clean journal. The authenticated root/HEAD are checked again by
    # L5Runtime.restore and its writer-locked compare-and-swap.
    fields["expected_review_fingerprint"] = canonical_hash([
        runtime.run_id, runtime.pointer_id, runtime.branch_id, target_id,
        fields, runtime.draft_link, version, db.total_changes,
    ])
    return {
        "schema_version": "gen2_saved_restore_preflight.v1",
        "run_id": runtime.run_id,
        "branch_id": runtime.pointer_id,
        "target_saved_revision": {
            "revision_id": target_id, "root": target[1], "sequence": header["sequence"],
            "week": tour["frame"]["week"],
            "checkpoint_fingerprint": header["checkpoint_fingerprint"],
            "tour_fingerprint": header["tour_fingerprint"],
        },
        "review": fields,
        "can_restore": True,
    }, version


def _consistent_inspection(runtime, reader, inspect):
    """Cover both the live projection and closed evidence, including an empty prefix."""
    return _consistent_read(runtime, lambda current: reader.attach(current, inspect(current)))


def _consistent_read(runtime, read):
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    version = _inspection_version(runtime)
    result = read(runtime)
    if _inspection_version(runtime) != version:
        raise G2ConflictError("Saved source changed during inspection")
    return result


def _inspection_response(view):
    """The native inspection DTO is normally already JSON-ready.

    Return the same strict Starlette JSON response without recursively copying
    the large view through FastAPI's encoder. Keep that encoder as the fallback
    for unsupported values and its default omission of private ``_sa`` keys.
    Checking the serialized bytes is conservative: a value starting with that
    prefix can also cause fallback, never a private key to be exposed.
    """
    try:
        response = JSONResponse(view)
    except (TypeError, ValueError):
        return view
    return view if b'"_sa' in response.body else response


def _mount_ranking_routes(app, prefix, inspection, inspection_lock, check_position, *, ranking_web):
    from beta_engine.experiment_gen2.ranking_change_review import RankingChangeReview, review_change

    if ranking_web:
        from beta_engine.experiment_gen2.ranking_window import ranking_window

        @app.get(prefix + "/ranking-policy/window")
        async def ranking_position():
            try:
                return ranking_window(app.state.gen2, app.state.ranking_version,
                                      lambda rt: _consistent_inspection(rt, app.state.edition_history, inspection))
            except (KeyError, ValueError, TypeError) as exc:
                raise conflict(exc) from exc

    @app.post(prefix + "/ranking-policy/impact")
    async def ranking_impact(request: Request, payload: RankingChangeReview):
        try:
            async with inspection_lock():
                check_position(request)
                return _consistent_read(app.state.gen2, lambda rt: review_change(rt, payload))
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc


def _open_admin_readers(app, runtime, *, ranking_web, experimental):
    if ranking_web:
        from beta_engine.experiment_gen2.ranking_window import open_window

        app.state.ranking_version = open_window(runtime)
    if experimental:
        if getattr(getattr(runtime, "native_qmain", None), "cross_week", False):
            raise ValueError("Cross-week Q/Main requires normal Admin reads; disable SQUASH_GEN2_READ_V2")
        from beta_engine.experiment_gen2.active_read import ActiveRead
        app.state.active_read = ActiveRead(runtime)


def create_gen2_admin_app(database, run_id, branch_id, *, fax_w3_review=None, ranking_web=False):
    from beta_engine.experiment_gen2 import closed_seasons, head_check
    from beta_engine.experiment_gen2.edition_inspection import EditionInspection
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    if not all(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", value or "") for value in (run_id, branch_id)):
        raise ValueError("Gen II Admin needs an explicit Run and Branch identity")
    experimental = os.environ.get('SQUASH_GEN2_READ_V2') == '1'
    on_demand = closed_seasons.enabled()
    if ranking_web and (experimental or fax_w3_review is not None):
        raise ValueError("The ranking panel requires normal native Admin inspection")
    if on_demand and experimental:
        raise ValueError(f"{closed_seasons.FLAG} belongs to normal Admin reads; disable SQUASH_GEN2_READ_V2")
    edition_history = closed_seasons.ClosedSeasons if on_demand else EditionInspection

    def live_evidence():
        return LiveEvidence((lambda *closed: app.state.edition_history.offer(*closed)) if on_demand else None)
    path = Path(database).resolve(strict=True)
    selected_header = check_store(path, run_id, branch_id)
    from beta_engine.experiment_gen2.l5store import (
        EMPTY_SCHEMA, FAX_SETUP_CREATION, FAX_SETUP_SCHEMA,
    )

    if fax_w3_review is not None:
        from beta_engine.experiment_gen2.fax_admin_review import FaxW3AdminReview

        if (not isinstance(fax_w3_review, FaxW3AdminReview)
                or (run_id, branch_id) != (fax_w3_review.run_id, fax_w3_review.branch_id)
                or experimental
                or selected_header.get("payload_schema_version") != FAX_SETUP_SCHEMA):
            raise ValueError("Reviewed W3 Admin requires its exact pilot owner and ordinary routes")
        fax_w3_review.inspect(path)
    elif selected_header.get("payload_schema_version") == FAX_SETUP_SCHEMA:
        raise ValueError(
            "Experimental native FAX setup is not a Managed Admin career; "
            "use the pinned offline FAX replay audit until sporting activation is supported"
        )
    if selected_header.get("payload_schema_version") == EMPTY_SCHEMA:
        if experimental:
            raise ValueError("Native manual exhibition uses its scoped Admin surface, not Active Tour reads")
        from beta_engine.api.gen2_manual_admin import create_manual_admin_app

        return create_manual_admin_app(path, run_id, branch_id)

    @asynccontextmanager
    async def lifespan(app):
        # Events another Branch of this career has just left behind, see strict_events.py.
        decoded, app.state.decoded = getattr(app.state, "decoded", None), None
        with closing(L5Store(path, run_id=run_id)) as store:
            head = store.branch_head(run_id, branch_id)
            header = store.read_header(run_id, *head)
            sporting = header.get("sporting_branch_id", header["branch_id"])
            # Forks move a different Saved pointer but retain the authenticated
            # sporting owner. Verify their actual source chain before exposing it.
            if sporting != branch_id:
                store.authenticated_lineage(run_id, branch_id, expected_head=head)
            runtime_source = (
                L5Runtime.open(store, run_id, sporting, pointer=branch_id, semantic=True, background=True,
                               decoded=decoded, may_hold_weeks=True)
                if fax_w3_review is None
                else fax_w3_review.open(store, expected_head=head)
            )
            del decoded
            with closing(runtime_source) as runtime:
                if (runtime.head_id, runtime.head_root) != head:
                    raise ValueError("Saved Branch HEAD changed during Admin startup")
                try:
                    app.state.gen2 = runtime
                    app.state.edition_history = edition_history()
                    app.state.live_evidence = live_evidence()
                    _open_admin_readers(app, runtime, ranking_web=ranking_web, experimental=experimental)
                    yield
                finally:
                    # FastAPI keeps the routes of a closed app in caches of the
                    # process. Without this they would keep the whole career.
                    app.state.gen2 = app.state.edition_history = app.state.live_evidence = None
                    if experimental:
                        app.state.active_read = None

    # The runtime and its SQLite connection belong to the event-loop thread.
    # This process has no stock engine routes sharing Gen II's scoped patches.
    app = FastAPI(title="Squash Engine Gen II Admin Pilot", lifespan=lifespan)
    branch_path = f"/admin/runs/{run_id}/branches/{branch_id}"
    prefix = branch_path + "/calendar-tour"

    def inspection(runtime):
        runtime._check_head()
        with runtime.inspection_scope():
            view = CalendarTourService(None)._inspection_from_context(
                runtime.mirror.session, run_id, runtime.branch_id, runtime._ctx(), runtime.state,
                runtime.signed, {id(runtime.cp): (runtime.cp, runtime.cp_fp)},
                state_exclude=closed_seasons.deferred_state(runtime.state) if on_demand else None,
                live_evidence=app.state.live_evidence,
            )

        if runtime.pointer_id != runtime.branch_id:
            view["sporting_branch_id"] = runtime.branch_id
            view["branch_id"] = runtime.pointer_id
        view = _with_pending_entry(runtime, view)
        if getattr(runtime, "native_fax_reference", None) is not None:
            from beta_engine.experiment_gen2.native_fax_v03_publication import can_advance, publication_read
            from beta_engine.experiment_gen2.native_fax_v03_reference import BLOCKER

            reference = runtime.native_fax_reference
            view["fax_reference_source"] = reference.evidence()
            if reference.publication_enabled:
                # The ordinary Admin state may include a reviewed Working
                # Draft; this separate field exposes only the Saved notice.
                view["fax_reference_publication"], view["fax_reference_catalog"] = publication_read(runtime, reference)
            if reference.entry_enabled:
                from beta_engine.experiment_gen2.native_fax_v03_first_entry import signed_entry

                view["fax_reference_first_main"] = signed_entry(runtime, reference)
            if reference.second_entry_enabled:
                from beta_engine.experiment_gen2.native_fax_v03_second_entry import FIRST_SLOT_BLOCKER, first_slot_blocks_advance, signed_second

                view["fax_reference_second_main"] = signed_second(runtime, reference)
                if first_slot_blocks_advance(runtime, reference):
                    view["transition_blockers"] = list(dict.fromkeys([*view["transition_blockers"], FIRST_SLOT_BLOCKER]))
            if not can_advance(reference, runtime.state.week):
                view["transition_blockers"] = list(dict.fromkeys([*view["transition_blockers"], BLOCKER]))
        # The shared Tour read model doesn't know the sealed pair-review lane.
        # Publish exactly the guard used by native Preview; it is not a generic
        # Draft blocker and cannot affect unrelated calendar operations.
        from beta_engine.experiment_gen2 import native_auto_entry, native_entry_portfolio
        from beta_engine.experiment_gen2.native_qmain import pair_review_blocker

        def saved_entries(name, build):
            if not isinstance(getattr(runtime, "native_qmain", None), native_entry_portfolio.EntryPortfolio):
                return None
            return closed_seasons.saved_part(runtime, name, build, native_entry_portfolio.saved_source)

        if blocker := pair_review_blocker(runtime):
            view["transition_blockers"] = list(dict.fromkeys([*view["transition_blockers"], blocker]))
        if blocker := native_entry_portfolio.finals_admission_blocker(runtime):
            for key in ("transition_blockers", "season_transition_blockers"):
                view[key] = list(dict.fromkeys([*view[key], blocker]))
        if entry := native_entry_portfolio.pending(runtime) or native_auto_entry.pending(runtime):
            view["pending_auto_entry"] = entry
            view["transition_blockers"] = list(dict.fromkeys([
                *view["transition_blockers"], f"native_auto_entry:{entry['stage']}",
            ]))
        if portfolio := saved_entries("entries", native_entry_portfolio.public_inspection):
            view["entry_portfolio"] = portfolio
        if attention := saved_entries("attention", native_entry_portfolio.admin_commitment_attention):
            view["entry_commitment_attention"] = attention
        # Only the owned Admin branch read exposes eligible withdrawal candidates.
        if withdrawal := native_auto_entry.withdrawal_options(runtime):
            view["pre_draw_withdrawal_options"] = withdrawal
        if entry_result := native_auto_entry.draw_outcome(runtime):
            view["auto_entry_result"] = entry_result
        # The shared inspector only compares sporting projections. An
        # authenticated private Draft command may still be awaiting Save.
        if any(request.get("schema_version") == "native_edition_draft_commit.v1"
               for request, _ in runtime.pending):
            view["sporting_saved"] = view["saved"]
            view["saved"] = False
        if "native_edition_drafts" in runtime.comp_texts:
            from beta_engine.experiment_gen2.edition_promotion import tour_inspection

            if promotion := tour_inspection(runtime):
                view["draft_promotion"] = promotion
        from beta_engine.experiment_gen2.native_draft_recovery_status import admin_draft_recovery_status

        if recovered := admin_draft_recovery_status(runtime, view):
            view["draft_recovery"] = recovered
        return view

    def check_position(request):
        token = request.headers.get("X-Gen2-Snapshot")
        if token is None:
            return  # Legacy clients retain their original command/receipt checks.
        if not experimental and not ranking_web:
            raise ValueError("Active Admin reads are disabled")
        from beta_engine.experiment_gen2.active_read import _require_same

        version = app.state.ranking_version if ranking_web else app.state.active_read.version
        _require_same(app.state.gen2, version, token)

    if experimental:
        from beta_engine.experiment_gen2.active_read import mount
        mount(app, prefix, inspection, conflict)
    elif selected_header.get("payload_schema_version") == NATIVE_SCHEMA:
        from beta_engine.api.gen2_edition_drafts import mount

        mount(app, prefix, _inspection_version, check_position)

    @app.get("/health")
    async def health():
        return {"status": "ok", "engine": "gen2"}

    @app.get(branch_path + "/packages/fax-opening/adoptions")
    async def opening_adoptions(expected_revision_id: str):
        from beta_engine.experiment_gen2.saved_draw import adoption_inputs

        try:
            runtime = app.state.gen2
            runtime._check_head()
            if expected_revision_id != runtime.head_id:
                raise ValueError("Saved Draw review requires the current Saved revision")
            return adoption_inputs(runtime)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    from beta_engine.experiment_gen2 import next_preview

    ahead = next_preview.NextPreview(lambda: getattr(app.state, "gen2", None),
                                     lambda: getattr(app.state, "live_evidence", None))

    def inspection_lock():
        # A legacy reader and v2/verified share the same bounded worker budget.
        return app.state.active_read.lock if experimental else nullcontext()

    from beta_engine.api.gen2_entry_lists import mount as mount_entry_lists

    mount_entry_lists(app, prefix, run_id, branch_id, _inspection_version, inspection_lock)

    _mount_ranking_routes(app, prefix, inspection, inspection_lock, check_position, ranking_web=ranking_web)
    if ranking_web:
        from beta_engine.experiment_gen2.ranking_window import require_ranking_action

    @app.get(prefix)
    async def inspect():
        ahead.cancel()
        try:
            runtime = app.state.gen2
            async with inspection_lock():
                view = _consistent_inspection(runtime, app.state.edition_history, inspection)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc
        response = _inspection_response(view)
        if next_preview.enabled():
            ahead.after(runtime, view)  # counts its delay from here, the page goes first
        return response

    if on_demand:
        @app.get(prefix + "/closed-history")
        async def closed_history(
            edition_id: str | None = Query(None, min_length=1, max_length=256),
            season_index: int | None = Query(None, ge=0),
        ):
            if (edition_id is None) == (season_index is None):
                raise HTTPException(422, "Select one closed Edition or one season")
            try:
                view = _consistent_read(app.state.gen2, lambda runtime: app.state.edition_history.detail(
                    runtime, edition_id=edition_id, season_index=season_index))
            except (KeyError, ValueError, TypeError) as exc:
                raise conflict(exc) from exc
            if view is None:
                raise HTTPException(404, "Outside closed history")
            return _inspection_response(view)

    @app.post(prefix + "/preview")
    async def preview(request: Request, payload: CalendarTourCommand):
        try:
            runtime = app.state.gen2
            runtime._check_head()
            check_position(request)
            if ranking_web:
                require_ranking_action(payload)
            ahead.heard(payload)
            reviewed = (runtime.retained_preview(payload) if next_preview.enabled() else None)
            if reviewed is None:
                reviewed = runtime.preview_payload(payload)
            if next_preview.enabled() and payload.action == "next-slot":
                ahead.collect(runtime, payload)
            if reviewed.get("run_id") != run_id or reviewed.get("branch_id") not in (branch_id, runtime.branch_id):
                raise ValueError("Preview does not belong to the selected Run/Branch")
            if reviewed["branch_id"] != branch_id:
                # The signed sporting Preview has the inherited competition
                # owner. Label only the response with the selected pointer;
                # retain the exact internal fingerprint for Execute/replay.
                reviewed = {**reviewed, "branch_id": branch_id, "sporting_branch_id": reviewed["branch_id"]}
            return closed_seasons.brief_command(reviewed)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/execute", status_code=201)
    async def execute(request: Request, payload: CalendarTourCommit, include_inspection: bool = Query(False)):
        try:
            ahead.cancel()
            runtime = app.state.gen2
            def commit():
                check_position(request)
                if ranking_web:
                    require_ranking_action(payload.command)
                with app.state.edition_history.append_scope(runtime):
                    return runtime.execute(payload.model_dump(mode="json"))

            if not include_inspection:
                return closed_seasons.brief_command(commit())
            async with inspection_lock():
                result = commit()
                return {
                    "schema_version": "calendar_tour_execution_inspection.v1",
                    "result": closed_seasons.brief_command(result),
                    "inspection": _consistent_inspection(runtime, app.state.edition_history, inspection),
                }
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(prefix + "/save", status_code=201)
    async def save(request: Request, payload: TourSaveRequest):
        try:
            ahead.saving()
            runtime = app.state.gen2
            await head_check.answered(runtime)
            runtime._check_head()
            check_position(request)
            if (
                payload.expected_draft_version != runtime.draft_version
                or payload.expected_calendar_tour_fingerprint != runtime.tour_fingerprint
            ):
                raise ValueError("The Working Draft changed; inspect it again")
            revision = "gen2-saved-" + uuid4().hex
            with app.state.edition_history.append_scope(runtime):
                runtime.save(revision)
            header = runtime.header
            return {
                "schema_version": "calendar_tour_save_receipt.v1",
                "run_id": run_id,
                "branch_id": branch_id,
                "saved_revision": {
                    "revision_id": revision, "run_id": run_id, "branch_id": branch_id,
                    "parent_revision_id": header["parent_revision_id"], "sequence": header["sequence"],
                    "kind": header["kind"], "content_hash": runtime.head_root,
                    "content_hash_algorithm": "g2.l5",
                },
                "working_draft": {
                    "status": "clean", "change_count": 0, "draft_version": runtime.draft_version,
                    "base_saved_revision_id": revision,
                },
                "saved_projection": None,
            }
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc


    # A separate, explicitly scoped pilot API: the old HEAD remains an
    # authenticated parent, not a fabricated stock Viewer recovery checkpoint.
    restore_path = prefix + "/saved-revisions/{target_id}"

    def reviewed_restore(runtime, target_id):
        if fax_w3_review is not None:
            from beta_engine.experiment_gen2.fax_four_w3_restore import restore_target

            restore_target(runtime, target_id)
        version = app.state.active_read.version if experimental else None
        return _restore_review(runtime, target_id, active_version=version)

    @app.get(prefix + "/saved-revisions")
    async def saved_history(limit: int = Query(50, ge=1, le=200),
                            before_revision_id: str | None = Query(None, min_length=1, max_length=128)):
        try:
            async with inspection_lock():
                runtime = app.state.gen2

                def page(chain):
                    start = 0
                    if before_revision_id is not None:
                        cursor = next((i for i, item in enumerate(chain)
                                       if item[0] == before_revision_id), None)
                        if cursor is None:
                            raise ValueError("History cursor is outside this Saved lineage")
                        start = cursor + 1
                    selected = chain[start:start + limit]
                    more = start + len(selected) < len(chain)
                    return {
                        "schema_version": "gen2_saved_history.v1",
                        "run_id": run_id, "branch_id": branch_id,
                        "sporting_branch_id": runtime.branch_id,
                        "saved_head_revision_id": runtime.head_id, "head_root": runtime.head_root,
                        **({"native_root_revision_id": chain[-1][0]}
                           if chain[-1][2]["kind"] == NATIVE_CREATION or (
                               fax_w3_review is not None and chain[-1][2]["kind"] == FAX_SETUP_CREATION
                           ) else {"migration_base_revision_id": chain[-1][0],
                            "includes_pre_migration_history": False}),
                        "total_count": len(chain),
                        "saved_revisions": [_history_entry(runtime, item) for item in reversed(selected)],
                        "next_before_revision_id": selected[-1][0] if more else None,
                    }

                return _consistent_history(runtime, page)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(restore_path)
    async def saved_history_detail(target_id: str):
        from beta_engine.experiment_gen2.l2 import TOUR_KEY

        try:
            async with inspection_lock():
                runtime = app.state.gen2

                def detail(chain):
                    item = next((item for item in chain if item[0] == target_id), None)
                    if item is None:
                        raise ValueError("Revision is outside this Saved lineage")
                    tour = runtime.store.get_json(item[2]["components"][TOUR_KEY])
                    return {
                        "schema_version": "gen2_saved_history_detail.v1",
                        "run_id": run_id, "branch_id": branch_id,
                        **_history_entry(runtime, item),
                        "week": tour["frame"]["week"],
                    }

                return _consistent_history(runtime, detail)
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.get(restore_path + "/restore-preflight")
    async def restore_preflight(target_id: str):
        try:
            async with inspection_lock():
                return reviewed_restore(app.state.gen2, target_id)[0]
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    @app.post(restore_path + "/restore", status_code=201)
    async def restore_saved(request: Request, target_id: str, payload: Gen2RestoreRequest):
        try:
            await head_check.answered(app.state.gen2)
            async with inspection_lock():
                runtime = app.state.gen2
                check_position(request)
                if not payload.explicit_confirmation:
                    raise ValueError("Restore requires explicit confirmation")
                reviewed, reviewed_version = reviewed_restore(runtime, target_id)
                if payload.model_dump(exclude={"explicit_confirmation"}) != reviewed["review"]:
                    raise ValueError("Saved Restore review changed; inspect it again")
                previous_id, previous_root = runtime.head_id, runtime.head_root
                # Restore is NOT an append of the active evidence prefix. Drop
                # derived caches before the mutation, even if a concurrent
                # writer subsequently wins. Keep the existing reader lock and
                # external data_version guard; never acknowledge external writes.
                app.state.edition_history = edition_history()
                app.state.live_evidence = live_evidence()
                if experimental:
                    session = app.state.active_read
                    session.token = None
                    session.cache.clear()
                    session.saved_rows = None
                revision_id = "gen2-restore-" + uuid4().hex
                result = runtime.restore(target_id, revision_id, expected_data_version=reviewed_version)
                header = runtime.header
                return {
                    "schema_version": "gen2_saved_restore_receipt.v1",
                    "run_id": run_id, "branch_id": branch_id,
                    "target_saved_revision": reviewed["target_saved_revision"],
                    "recovery_authority": {
                        "kind": "authenticated_saved_parent",
                        "revision_id": previous_id, "root": previous_root,
                    },
                    "saved_revision": {
                        "revision_id": result["revision_id"], "run_id": run_id,
                        "branch_id": branch_id, "sequence": header["sequence"],
                        "kind": header["kind"],
                        "parent_revision_id": header["parent_revision_id"],
                        "parent_root": header["parent_root"],
                        "content_hash": result["root"], "content_hash_algorithm": "g2.l5",
                    },
                    "working_draft": {
                        "status": "clean", "change_count": 0,
                        "draft_version": runtime.draft_version,
                        "base_saved_revision_id": result["revision_id"],
                    },
                }
        except (KeyError, ValueError, TypeError) as exc:
            raise conflict(exc) from exc

    return app
