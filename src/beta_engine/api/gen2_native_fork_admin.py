"""Explicit local adapter for one authenticated typed native fork.

Not the ordinary Gen II Admin or a stock inspection DTO. A trusted operator
pins the migration input and current HEAD/root/tail at process startup. A
request cannot supply a database, branch, migration authority or revision ID.
Every operation replays/validates the typed chain; no cached proof grants a
write. Run only on a trusted local directory with one loopback worker.
"""
from hmac import compare_digest
from pathlib import Path
import re
import sqlite3
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from beta_engine.api.tour_contract import conflict
from beta_engine.application.calendar_tour_player_career import CareerIdentityNotFound
from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.ledger import GENESIS
from beta_engine.experiment_gen2.native_fork_chain import (
    inspect_native_chain, read_native_chain_projection, prepare_native_chain_next_match, prepare_native_chain_next_slot,
    prepare_native_chain_week_command, execute_native_chain_next_match,
    execute_native_chain_next_slot, execute_native_chain_week_command,
    prepare_native_chain_withdrawal, execute_native_chain_withdrawal,
    save_native_chain_draft, preview_native_chain_save_intent, preview_native_chain_restore,
    preview_native_chain_restore_intent, restore_native_chain,
)

_ID = r"^[A-Za-z0-9._-]{1,128}$"
_HASH = r"^[0-9a-f]{64}$"
_PREPARE = {
    "next-match": prepare_native_chain_next_match,
    "next-slot": prepare_native_chain_next_slot,
    "withdraw-group": prepare_native_chain_withdrawal,
    "confirm-result": prepare_native_chain_week_command,
    "transition": prepare_native_chain_week_command,
    "season-transition": prepare_native_chain_week_command,
}
_EXECUTE = {
    "next-match": execute_native_chain_next_match,
    "next-slot": execute_native_chain_next_slot,
    "withdraw-group": execute_native_chain_withdrawal,
    "confirm-result": execute_native_chain_week_command,
    "transition": execute_native_chain_week_command,
    "season-transition": execute_native_chain_week_command,
}


class NativeForkCommit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: CalendarTourCommand
    expected_preview_fingerprint: str = Field(pattern=_HASH)
    explicit_confirmation: StrictBool


class NativeForkSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_draft_version: int = Field(ge=0, strict=True)
    expected_calendar_tour_fingerprint: str = Field(pattern=_HASH)


class NativeForkSaveIntent(NativeForkSave):
    nonce: str = Field(pattern=_HASH)


class NativeForkSaveIntentCommit(NativeForkSaveIntent):
    expected_new_head: str = Field(pattern=_ID)
    expected_new_root: str = Field(pattern=_HASH)
    expected_intent_fingerprint: str = Field(pattern=_HASH)
    explicit_confirmation: StrictBool


class NativeForkRestoreReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_head_revision_id: str = Field(pattern=_ID)
    expected_head_root: str = Field(pattern=_HASH)
    expected_target_root: str = Field(pattern=_HASH)
    expected_draft_version: int = Field(ge=0, strict=True)
    expected_current_viewer_branch_id: str = Field(pattern=_ID)
    expected_review_fingerprint: str = Field(pattern=_HASH)


class NativeForkRestore(NativeForkRestoreReview):
    explicit_confirmation: StrictBool


class NativeForkRestoreIntent(NativeForkRestoreReview):
    nonce: str = Field(pattern=_HASH)


class NativeForkRestoreIntentCommit(NativeForkRestoreIntent):
    expected_new_head: str = Field(pattern=_ID)
    expected_new_root: str = Field(pattern=_HASH)
    expected_intent_fingerprint: str = Field(pattern=_HASH)
    explicit_confirmation: StrictBool


def _identity(value):
    return bool(re.fullmatch(_ID, value or "")) and value not in (".", "..")


def _safe_call(operation, *args, **kwargs):
    try:
        return operation(*args, **kwargs)
    except CareerIdentityNotFound as exc:
        # Only the pure career selector's explicit missing-identity error
        # receives 404. Integrity/physical proof errors remain conflicts.
        raise HTTPException(status_code=404, detail=str(exc.args[0])) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise conflict(exc) from exc
    except (sqlite3.DatabaseError, OSError) as exc:
        # Never return a local database path or raw SQLite diagnostics.
        raise conflict(ValueError("Native fork store is unavailable or changed; reopen")) from exc


_WEB_PAGE = "/internal-gen2/native-fork"
_WEB_ASSET = re.compile(r"^/assets/[A-Za-z0-9_-][A-Za-z0-9._-]*\.(?:js|css|svg|png|jpg|webp|woff2?)$")


def _native_web_build():
    # Only the trusted build alongside this checkout. No caller-supplied path.
    dist = Path(__file__).resolve().parents[3] / "web" / "dist"
    index, assets = dist / "index.html", dist / "assets"
    if any(p.is_symlink() for p in (dist, index, assets)) or not index.is_file() or not assets.is_dir():
        raise ValueError("Build the trusted local web client before starting --web")
    return index, assets


def create_native_fork_admin_app(database, *, run_id, branch_id, expected_head,
                                 expected_content_hash, expected_root, expected_current_head,
                                 expected_current_root, expected_tail, port, capability, web=False):
    if not all(_identity(value) for value in (run_id, branch_id, expected_head, expected_current_head)):
        raise ValueError("Explicit scoped native Run/Branch/HEAD identities are required")
    if not all(re.fullmatch(_HASH, value or "") for value in (
            expected_content_hash, expected_root, expected_current_root, expected_tail)):
        raise ValueError("Explicit native migration and current root/tail pins are required")
    if not 1024 <= port <= 65535:
        raise ValueError("Use an explicit local port")
    if not isinstance(capability, str) or not re.fullmatch(_HASH, capability):
        raise ValueError("A local 32-byte random hexadecimal Admin capability is required")
    if Path(database).is_symlink():
        raise ValueError("Use the actual dedicated database file, not a symlink")
    web_build = _native_web_build() if web else None
    path = Path(database).resolve(strict=True)
    stat = path.stat()
    scope = {
        "run_id": run_id, "branch_id": branch_id, "expected_head": expected_head,
        "expected_content_hash": expected_content_hash, "expected_root": expected_root,
        "expected_file_identity": (stat.st_dev, stat.st_ino),
    }
    # Startup is a cold independently authenticated read, including dirty
    # position. Never infer the external pins from this database itself.
    current = inspect_native_chain(
        path, expected_current_head=expected_current_head, expected_current_root=expected_current_root,
        expected_tail=expected_tail, **scope)
    app = FastAPI(title="Squash Engine scoped native fork Admin pilot",
                  docs_url=None, redoc_url=None, openapi_url=None)
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"
    prefix = f"/admin/runs/{run_id}/branches/{branch_id}/calendar-tour/native-fork"

    @app.middleware("http")
    async def restrict_local(request: Request, call_next):
        headers = request.headers
        # The capability-in-memory browser must first load a data-free shell.
        # This exception is limited to fixed GET/HEAD static paths in opt-in
        # mode. It never authenticates an API or a mutating request.
        static = bool(web_build and request.method in ("GET", "HEAD") and (
            request.url.path == _WEB_PAGE or _WEB_ASSET.fullmatch(request.url.path)))
        if (headers.getlist("host") != [host]
                or headers.getlist("origin") not in ([], [origin])
                or headers.getlist("sec-fetch-site") not in ([], ["none"], ["same-origin"])
                or (request.method not in ("GET", "POST") and not static)):
            response = JSONResponse(status_code=403, content={"detail": "Local scoped Admin only"})
        elif static:
            response = await call_next(request)
        else:
            auth = headers.getlist("authorization")
            if (len(auth) != 1 or not auth[0].isascii()
                    or not compare_digest(auth[0], "Bearer " + capability)):
                response = JSONResponse(status_code=401, content={"detail": "Admin capability required"},
                                        headers={"WWW-Authenticate": "Bearer"})
            elif request.method == "POST" and headers.getlist("content-type") != ["application/json"]:
                response = JSONResponse(status_code=415, content={"detail": "JSON required"})
            else:
                response = await call_next(request)
        response.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                                 "Referrer-Policy": "no-referrer"})
        if web_build:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; connect-src 'self'; style-src 'self' 'unsafe-inline'; "
                "frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        return response

    if web_build:
        index, assets = web_build

        @app.api_route(_WEB_PAGE, methods=["GET", "HEAD"], include_in_schema=False)
        async def native_fork_page(request: Request):
            if (request.query_params.getlist("run") != [run_id]
                    or request.query_params.getlist("branch") != [branch_id]
                    or set(request.query_params.keys()) != {"run", "branch"}):
                raise HTTPException(404)
            return FileResponse(index)

        app.mount("/assets", StaticFiles(directory=assets), name="native-fork-assets")

    def anchor():
        return {**scope, "expected_current_head": current["saved_head"],
                "expected_current_root": current["saved_root"]}

    def snapshot(*, before_execute=False):
        return canonical_hash([
            "gen2_native_fork_snapshot.v1", run_id, branch_id, expected_head, expected_content_hash,
            expected_root, current["saved_head"], current["saved_root"],
            current.get("previous_draft_link", GENESIS) if before_execute else current["draft_link"],
            current["draft_version"] - int(before_execute),
        ])

    def check_position(request, *, execute_retry=False):
        tokens = request.headers.getlist("x-gen2-snapshot")
        if tokens == [snapshot()]:
            return False
        # A lost Execute response can be retried only against the exact
        # currently pinned dirty row. The writer compares the full request.
        if (execute_retry and current["draft_link"] != GENESIS
                and tokens == [snapshot(before_execute=True)]):
            return True
        raise conflict(ValueError("Native fork snapshot changed; inspect it again"))

    def read_report():
        report = _safe_call(inspect_native_chain, path, expected_tail=current["draft_link"], **anchor())
        if report != current:
            raise conflict(ValueError("Native fork verified report changed; reopen"))
        return report

    def envelope(version):
        return {"schema_version": version, "run_id": run_id, "branch_id": branch_id,
                "snapshot": snapshot(), "report": current}

    def choose(mapping, action):
        if action not in mapping:
            raise conflict(ValueError("Action outside reviewed native fork scope"))
        return mapping[action]

    @app.get("/health")
    async def health():
        # Authenticate the scoped data position, not merely process liveness.
        read_report()
        return {"status": "ok", "engine": "gen2-native-fork", "run_id": run_id, "branch_id": branch_id}

    @app.get(prefix)
    async def inspect():
        read_report()
        return {**envelope("gen2_native_fork_snapshot.v1"), "supported_actions": list(_PREPARE)}

    def project(kind, identity=None):
        # The route cannot select an authority, arbitrary file, or other
        # Run/Branch. The read itself cold-authenticates the exact current pin.
        return _safe_call(read_native_chain_projection, path, expected_tail=current["draft_link"],
                          projection=kind, identity=identity, **anchor())

    @app.get(prefix + "/inspection")
    async def inspection():
        return project("inspection")

    @app.get(prefix + "/browser-inspection")
    async def browser_inspection():
        # One verified chain projection, not two cold reads and not an active
        # window shortcut. Bind the native snapshot to the actual stock-shaped
        # inspection before the client may use either for a Preview.
        view = project("inspection")
        if (view["run_id"], view["branch_id"]) != (run_id, branch_id):
            raise conflict(ValueError("Native fork inspection has foreign scope"))
        for field, key in (("saved_head_revision_id", "saved_head"),
                           ("draft_version", "draft_version"), ("saved", "saved"),
                           ("checkpoint_fingerprint", "checkpoint_fingerprint"),
                           ("tour_fingerprint", "tour_fingerprint")):
            if view[field] != current[key]:
                raise conflict(ValueError("Native fork inspection differs from pinned position"))
        return {"schema_version": "gen2_native_fork_browser_inspection.v1",
                "run_id": run_id, "branch_id": branch_id, "snapshot": snapshot(),
                "saved_root": current["saved_root"], "draft_link": current["draft_link"],
                "supported_actions": list(_PREPARE), "inspection": view}

    @app.get(prefix + "/save-status")
    async def save_status(expected_draft_version: Annotated[int, Query(ge=1)],
                          expected_calendar_tour_fingerprint: Annotated[str, Query(pattern=_HASH)]):
        from beta_engine.application.calendar_tour_save_status import SaveExpectation

        return project("save-status", SaveExpectation(expected_draft_version, expected_calendar_tour_fingerprint))

    @app.get(prefix + "/players/{player_id}")
    async def player(player_id: str):
        return project("player", player_id)

    @app.get(prefix + "/players/{player_id}/career")
    async def player_career(player_id: str, as_of_ordinal: int | None = Query(default=None, ge=0)):
        return project("admin-career", (player_id, as_of_ordinal))

    @app.get(prefix + "/prospect-intake/transition-readiness")
    async def transition_readiness():
        return project("readiness")

    @app.get(prefix + "/matches/{match_id}/replay")
    async def historical_replay(match_id: str):
        return project("replay", match_id)

    @app.get(f"/viewer/runs/{run_id}/calendar-tour")
    async def viewer_calendar_tour(week_ordinal: int | None = Query(default=None, ge=0)):
        return project("viewer", week_ordinal)

    @app.get(f"/viewer/runs/{run_id}/calendar-tour/records")
    async def viewer_records(
        as_of_season_index: int | None = Query(default=None, ge=0),
        from_season_index: int = Query(default=0, ge=0),
        country_code: str | None = Query(default=None),
        leaderboard_limit: int = Query(default=20, ge=1, le=100),
    ):
        return project("viewer-records", (as_of_season_index, from_season_index,
                                          country_code, leaderboard_limit))

    @app.get(f"/viewer/runs/{run_id}/calendar-tour/seasons/{{season_index}}")
    async def viewer_season(season_index: int, compare_to: int | None = Query(default=None, ge=0)):
        return project("viewer-season", (season_index, compare_to))

    @app.post(prefix + "/preview")
    async def preview(request: Request, payload: CalendarTourCommand):
        check_position(request)
        operation = choose(_PREPARE, payload.action)
        prepared = _safe_call(operation, path, payload.model_dump_json(), expected_tail=current["draft_link"], **anchor())
        return prepared["preview"]

    @app.post(prefix + "/execute", status_code=201)
    async def execute(request: Request, payload: NativeForkCommit):
        nonlocal current
        retry_only = check_position(request, execute_retry=True)
        if not payload.explicit_confirmation:
            raise conflict(ValueError("Execute requires explicit confirmation"))
        operation = choose(_EXECUTE, payload.command.action)
        # Unlike a CLI retry with only GENESIS, this process may not silently
        # acknowledge a draft created by another writer since startup.
        current = _safe_call(operation, path, payload.model_dump_json(), expected_tail=current["draft_link"],
                             permit_genesis_retry=False, allow_append=not retry_only, **anchor())
        return current["result"]

    @app.post(prefix + "/save", status_code=201)
    async def save(request: Request, payload: NativeForkSave):
        nonlocal current
        check_position(request)
        if current["draft_link"] == GENESIS:
            raise conflict(ValueError("Save requires a confirmed Working Draft"))
        current = _safe_call(
            save_native_chain_draft, path, expected_tail=current["draft_link"],
            expected_draft_version=payload.expected_draft_version,
            expected_tour_fingerprint=payload.expected_calendar_tour_fingerprint,
            expected_viewer_branch_id=current["viewer_branch_id"],
            revision_id="gen2-native-saved-" + uuid4().hex,
            audit_event_id="gen2-native-audit-" + uuid4().hex, **anchor())
        return envelope("gen2_native_fork_save_receipt.v1")

    def save_intent_ids(nonce):
        # The caller retains the random nonce externally; the server computes
        # distinct scoped identities, never accepts raw caller revision IDs.
        binding = ["gen2_native_fork_save_intent.v1", snapshot(), nonce]
        return ("gen2-native-saved-" + canonical_hash([binding, "revision"]),
                "gen2-native-audit-" + canonical_hash([binding, "audit"]))

    def reviewed_save_intent(payload):
        if current["draft_link"] == GENESIS:
            raise conflict(ValueError("Save intent requires a confirmed Working Draft"))
        revision_id, audit_event_id = save_intent_ids(payload.nonce)
        plan = _safe_call(
            preview_native_chain_save_intent, path, expected_tail=current["draft_link"],
            expected_draft_version=payload.expected_draft_version,
            expected_tour_fingerprint=payload.expected_calendar_tour_fingerprint,
            expected_viewer_branch_id=current["viewer_branch_id"], revision_id=revision_id,
            audit_event_id=audit_event_id, **anchor())
        intent = {"nonce": payload.nonce, "expected_draft_version": payload.expected_draft_version,
                  "expected_calendar_tour_fingerprint": payload.expected_calendar_tour_fingerprint,
                  "expected_new_head": plan["saved_head"], "expected_new_root": plan["saved_root"]}
        intent["expected_intent_fingerprint"] = canonical_hash([snapshot(), intent])
        return {"schema_version": "gen2_native_fork_save_intent.v1", "snapshot": snapshot(), "intent": intent,
                "expected_new_draft_version": plan["draft_version"], "expected_stock_content_hash": plan["stock_content_hash"]}

    @app.post(prefix + "/save-intent")
    async def save_intent(request: Request, payload: NativeForkSaveIntent):
        check_position(request)
        return reviewed_save_intent(payload)

    @app.post(prefix + "/save-intent/commit", status_code=201)
    async def commit_save_intent(request: Request, payload: NativeForkSaveIntentCommit):
        nonlocal current
        check_position(request)
        if not payload.explicit_confirmation:
            raise conflict(ValueError("Save intent requires explicit confirmation"))
        review = reviewed_save_intent(payload)
        if payload.model_dump(exclude={"explicit_confirmation"}) != review["intent"]:
            raise conflict(ValueError("Native Save intent differs from the reviewed future root"))
        revision_id, audit_event_id = save_intent_ids(payload.nonce)
        current = _safe_call(
            save_native_chain_draft, path, expected_tail=current["draft_link"],
            expected_draft_version=payload.expected_draft_version,
            expected_tour_fingerprint=payload.expected_calendar_tour_fingerprint,
            expected_viewer_branch_id=current["viewer_branch_id"], revision_id=revision_id,
            audit_event_id=audit_event_id, expected_new_root=payload.expected_new_root, **anchor())
        return envelope("gen2_native_fork_save_receipt.v1")

    def reviewed_restore(target):
        if not _identity(target):
            raise conflict(ValueError("Invalid Saved target identity"))
        if current["draft_link"] != GENESIS:
            raise conflict(ValueError("Restore requires a clean Working Draft"))
        review = _safe_call(preview_native_chain_restore, path, target_saved_head=target, **anchor())
        fields = {
            "expected_head_revision_id": review["saved_head_revision_id"],
            "expected_head_root": review["current_root"], "expected_target_root": review["target_root"],
            "expected_draft_version": review["draft_version"],
            "expected_current_viewer_branch_id": review["current_viewer_branch_id"],
        }
        fields["expected_review_fingerprint"] = canonical_hash([snapshot(), target, fields])
        return {"schema_version": "gen2_native_fork_restore_preflight.v1", **review, "review": fields}

    restore_path = prefix + "/saved-revisions/{target_id}"

    @app.get(restore_path + "/restore-preflight")
    async def restore_preflight(request: Request, target_id: str):
        check_position(request)
        return reviewed_restore(target_id)

    def restore_intent_ids(target, nonce):
        binding = ["gen2_native_fork_restore_intent.v1", snapshot(), target, nonce]
        return ("gen2-native-restore-" + canonical_hash([binding, "revision"]),
                "gen2-native-checkpoint-" + canonical_hash([binding, "checkpoint"]),
                "gen2-native-audit-" + canonical_hash([binding, "audit"]))

    def reviewed_restore_intent(target, payload):
        reviewed = reviewed_restore(target)
        if payload.model_dump(include=set(NativeForkRestoreReview.model_fields)) != reviewed["review"]:
            raise conflict(ValueError("Native Restore intent does not match the reviewed target"))
        rid, checkpoint, audit = restore_intent_ids(target, payload.nonce)
        plan = _safe_call(
            preview_native_chain_restore_intent, path, target_saved_head=target,
            expected_target_root=payload.expected_target_root, expected_draft_version=payload.expected_draft_version,
            expected_current_viewer_branch_id=payload.expected_current_viewer_branch_id,
            restore_revision_id=rid, checkpoint_id=checkpoint, audit_event_id=audit, **anchor())
        intent = {**reviewed["review"], "nonce": payload.nonce, "expected_new_head": plan["saved_head"],
                  "expected_new_root": plan["saved_root"]}
        intent["expected_intent_fingerprint"] = canonical_hash([snapshot(), target, intent])
        return {"schema_version": "gen2_native_fork_restore_intent.v1", "snapshot": snapshot(), "intent": intent,
                "expected_new_draft_version": plan["draft_version"], "expected_stock_content_hash": plan["stock_content_hash"],
                "expected_safety_checkpoint_hash": plan["safety_checkpoint_hash"]}

    @app.post(restore_path + "/restore-intent")
    async def restore_intent(request: Request, target_id: str, payload: NativeForkRestoreIntent):
        check_position(request)
        return reviewed_restore_intent(target_id, payload)

    @app.post(restore_path + "/restore-intent/commit", status_code=201)
    async def commit_restore_intent(request: Request, target_id: str, payload: NativeForkRestoreIntentCommit):
        nonlocal current
        check_position(request)
        if not payload.explicit_confirmation:
            raise conflict(ValueError("Restore intent requires explicit confirmation"))
        review = reviewed_restore_intent(target_id, payload)
        if payload.model_dump(exclude={"explicit_confirmation"}) != review["intent"]:
            raise conflict(ValueError("Native Restore intent differs from the reviewed future root"))
        rid, checkpoint, audit = restore_intent_ids(target_id, payload.nonce)
        current = _safe_call(
            restore_native_chain, path, target_saved_head=target_id,
            expected_draft_version=payload.expected_draft_version,
            expected_current_viewer_branch_id=payload.expected_current_viewer_branch_id,
            explicit_confirmation=True, restore_revision_id=rid, checkpoint_id=checkpoint, audit_event_id=audit,
            expected_new_root=payload.expected_new_root, **anchor())
        return envelope("gen2_native_fork_restore_receipt.v1")

    @app.post(restore_path + "/restore", status_code=201)
    async def restore(request: Request, target_id: str, payload: NativeForkRestore):
        nonlocal current
        check_position(request)
        if not payload.explicit_confirmation:
            raise conflict(ValueError("Restore requires explicit confirmation"))
        reviewed = reviewed_restore(target_id)
        if payload.model_dump(exclude={"explicit_confirmation"}) != reviewed["review"]:
            raise conflict(ValueError("Native Restore review changed; inspect it again"))
        current = _safe_call(
            restore_native_chain, path, target_saved_head=target_id,
            expected_draft_version=payload.expected_draft_version,
            expected_current_viewer_branch_id=payload.expected_current_viewer_branch_id,
            explicit_confirmation=True, restore_revision_id="gen2-native-restore-" + uuid4().hex,
            checkpoint_id="gen2-native-checkpoint-" + uuid4().hex,
            audit_event_id="gen2-native-audit-" + uuid4().hex, **anchor())
        return envelope("gen2_native_fork_restore_receipt.v1")

    return app
