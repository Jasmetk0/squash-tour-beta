"""Private, read-only validation of a *disposable copy* of a reference career."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    run: str
    branch: str
    saved_head: str
    root: str
    native: bool


def _fingerprint(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _check_native(db, scope):
    if db.execute("SELECT run_id FROM runs").fetchall() != [(scope.run,)]:
        raise ValueError("Use a dedicated native reference database")
    heads = db.execute("SELECT run_id, branch_id, saved_head_revision_id FROM run_branches").fetchall()
    if heads != [(scope.run, scope.branch, scope.saved_head)]:
        raise ValueError("Expected one native Run, Branch and Saved head")
    drafts = db.execute(
        "SELECT run_id, branch_id, base_revision_id, status, change_count, changes_json "
        "FROM branch_working_drafts"
    ).fetchall()
    expected = (scope.run, scope.branch, scope.saved_head, "clean", 0)
    if len(drafts) != 1 or drafts[0][:5] != expected or json.loads(drafts[0][5]) != []:
        raise ValueError("Save the native Working Draft before capture")
    raw, = db.execute(
        "SELECT payload_json FROM branch_saved_revisions WHERE run_id=? AND branch_id=? AND revision_id=?",
        (scope.run, scope.branch, scope.saved_head),
    ).fetchone()
    if hashlib.sha256(raw.encode() if isinstance(raw, str) else raw).hexdigest() != scope.root:
        raise ValueError("Wrong native Saved payload digest")


def _check_l5(db, scope):
    from beta_engine.experiment_gen2.l5store import FORMAT_L5

    meta = dict(db.execute("SELECT key, value FROM l5_meta"))
    if meta.get("format") != FORMAT_L5 or meta.get("run_id") != scope.run:
        raise ValueError("Wrong L5 format or Run")
    heads = db.execute("SELECT branch_id, head_revision_id, head_root FROM l5_branches").fetchall()
    if heads != [(scope.branch, scope.saved_head, scope.root)]:
        raise ValueError("Expected one L5 Branch at the specified Saved head and root")
    if db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
        raise ValueError("Save the Working Draft before capture")


def check_boundary(db, scope):
    if scope.native:
        _check_native(db, scope)
    else:
        _check_l5(db, scope)


def _sqlite(path, scope):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite foreign key violation")
        check_boundary(db, scope)
        ddl = db.execute("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name").fetchall()
        return {
            "schema_sha256": _fingerprint(ddl),
            "user_version": db.execute("PRAGMA user_version").fetchone()[0],
            "journal_mode": db.execute("PRAGMA journal_mode").fetchone()[0],
            "integrity_check": "ok",
            "foreign_key_violations": 0,
            "working_draft": "clean",
        }


def _inputs(payload, world, scope):
    from beta_engine.infrastructure.db.run_package_state import (
        load_saved_run_package_state,
    )

    if world is None:
        raise ValueError("Reference archive requires a saved initial world")
    packages = load_saved_run_package_state(payload, run_id=scope.run, branch_id=scope.branch)
    versions = packages.package_versions if packages is not None else ()
    return {
        "calendar": payload["run"]["run_calendar"],
        "global_seed": payload["run"].get("global_seed"),
        "branch_seed": (payload.get("branch") or {}).get("branch_seed"),
        "configuration": payload["run"].get("config_fingerprint"),
        "world": world.fingerprint,
        "world_schema": world.schema_version,
        "bootstrap_seed": world.bootstrap_seed,
        "lifecycle": world.lifecycle_policy.model_dump(mode="json"),
        "packages": packages.fingerprint if packages is not None else None,
        "sources": [
            {"id": item.package_id, "version": item.source_version, "fingerprint": item.source_fingerprint}
            for item in versions
        ],
    }


def _native(path, scope):
    from beta_engine.api.deps import build_runtime
    from beta_engine.infrastructure.db.initial_world_state import (
        load_saved_initial_world,
    )

    repo = build_runtime(database_url="sqlite:///" + path.as_posix()).repository
    try:
        history = repo.get_branch_saved_revision_history(run_id=scope.run, branch_id=scope.branch)
        rows = history.saved_revisions
        if not rows or rows[-1].revision_id != scope.saved_head:
            raise ValueError("Native lineage does not reach the pinned head")
        payload = rows[-1].payload
        world = load_saved_initial_world(payload, run_id=scope.run, branch_id=scope.branch)
        return {
            "inputs": _inputs(payload, world, scope),
            "payload_schema": rows[-1].payload_schema_version,
            "history_sha256": _fingerprint([[r.revision_id, r.content_hash] for r in rows]),
            "revisions": len(rows),
            "content_hash": rows[-1].content_hash,
            "reopened": True,
        }
    finally:
        repo._engine.dispose()


def _check_windows(store, parts, present):
    from beta_engine.experiment_gen2.l2 import (
        CP_KEY,
        HEALTH_KEY,
        LIFECYCLE_KEY,
        TOUR_KEY,
    )

    for key in (CP_KEY, HEALTH_KEY, LIFECYCLE_KEY, TOUR_KEY):
        manifest = store.get_json(parts[key])
        for seq in manifest["seqs"].values():
            if not present.issuperset(seq["window"]):
                raise ValueError("Missing L5 window element")
        for root in ("root_cp", "root_tour"):
            if root in manifest and manifest[root] not in present:
                raise ValueError("Missing L5 competition root")


def _check_closed(store, summary, present, checked):
    from beta_engine.experiment_gen2.l5store import ClosedSeq

    for name, data in summary["closed"].items():
        seq = ClosedSeq(name, data["base"], data["pages"], data["tail"])
        if seq.root not in checked:
            seq.load(store)
            if not present.issuperset(seq.element_digests(store)):
                raise ValueError("Missing L5 closed element")
            checked.add(seq.root)


def _rehash_blobs(store):
    present = {row[0] for row in store.db.execute("SELECT digest FROM l5_blobs")}
    for digest in present:
        store.get_blob(digest)  # inflate and re-hash one blob at a time
    return present


def _history(store, scope):
    from beta_engine.experiment_gen2.l5audit import lineage

    chain = lineage(store, scope.run, scope.branch)
    if len(chain) != store.revision_count():
        raise ValueError("Reference archive requires a single reachable L5 lineage")
    present = _rehash_blobs(store)
    seeds, checked = [], set()
    for revision, root in chain:
        header = store.read_header(scope.run, revision, root)
        if header["branch_id"] != scope.branch:
            raise ValueError("Foreign revision in reference lineage")
        parts = header["components"]
        required = list(parts.values()) + [v for v in header["top"].values() if v is not None]
        if not present.issuperset(required):
            raise ValueError("Missing L5 Saved component")
        _check_windows(store, parts, present)
        _check_closed(store, store.get_json(header["summary"]), present, checked)
        for digest in header["steps"]:
            command = store.get_json(digest)["command"]
            seeds.append([command["command_id"], command.get("seed")])
    return {
        "migration": list(chain[0]),
        "history_sha256": _fingerprint(chain),
        "revisions": len(chain),
        "blobs_rehashed": len(present),
        "commands": len(seeds),
        "command_seeds_sha256": _fingerprint(seeds),
        "command_seed_values": sorted({seed for _, seed in seeds if seed is not None}),
    }


def _gen2_manual(store, scope, head):
    from beta_engine.experiment_gen2.l5audit import lineage
    from beta_engine.experiment_gen2.l5store import FORMAT_L5
    from beta_engine.experiment_gen2.native_empty import ManualRuntime
    from beta_engine.experiment_gen2.native_roster import ManualRosterState, reference

    chain = lineage(store, scope.run, scope.branch)
    if len(chain) != store.revision_count():
        raise ValueError("Reference archive requires a single reachable L5 lineage")
    blobs = _rehash_blobs(store)
    # This runtime performs an authenticated, anchor-free replay of the actual
    # native manual steps; there is deliberately no Tour/World checkpoint.
    rt = ManualRuntime(store, scope.run, scope.branch)
    if rt.requests or rt.state != rt.signed or rt.head != (scope.saved_head, scope.root):
        raise ValueError("Reopened manual runtime changed the selected Saved state")
    state = rt.signed
    roster = isinstance(state, ManualRosterState)
    refs = state.match_refs if roster else (
        (reference(state.match),) if state.match is not None else ()
    )
    return {
        "format": FORMAT_L5,
        "payload_schema": head["payload_schema_version"],
        "manual_state_schema": state.schema_version if roster else rt.origin["schema_version"],
        "origin": list(chain[0]),
        "history_sha256": _fingerprint(chain),
        "revisions": len(chain),
        "blobs_rehashed": len(blobs),
        "commands": len(rt.receipts),
        "state_sha256": _fingerprint(state.model_dump(mode="json")),
        "matches": len(refs),
        "matches_sha256": _fingerprint([[r.match_id, r.digest] for r in refs]),
        "reopened": True,
    }


def _gen2(path, scope):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.l5store import EMPTY_SCHEMA, FORMAT_L5, L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(L5Store(path, run_id=scope.run)) as store:
        head = store.read_header(scope.run, scope.saved_head, scope.root)
        if head.get("payload_schema_version") == EMPTY_SCHEMA:
            return _gen2_manual(store, scope, head)
        evidence = _history(store, scope)
        checked = audit_checkpoint(store, scope.run, scope.saved_head, scope.root)
        with closing(L5Runtime.open(store, scope.run, scope.branch, semantic=True)) as rt:
            if rt.pending or rt.state != rt.signed or (rt.head_id, rt.head_root) != (scope.saved_head, scope.root):
                raise ValueError("Reopened runtime changed the selected Saved state")
            if not rt.summary["facts"]["root_prefix_verified"]:
                raise ValueError("Migration is missing verified source evidence")
            return {
                **evidence,
                "inputs": _inputs(rt.payload, rt.world, scope),
                "format": FORMAT_L5,
                "payload_schema": rt.header["payload_schema_version"],
                "tour_schema": rt.state.schema_version,
                "checkpoint_schema": rt.cp.schema_version,
                "tour": rt.tour_fingerprint,
                "checkpoint": checked,
                "week": rt.state.week.model_dump(mode="json"),
                "policies": [p.model_dump(mode="json") for p in rt.state.policies],
                "closing_policy": rt.summary["closing_policy"],
                "reopened": True,
            }


def inspect_copy(path, scope):
    sql = _sqlite(path, scope)
    detail = _native(path, scope) if scope.native else _gen2(path, scope)
    return {"sqlite": sql, "saved": detail}


def audit_copy(path, scope, evidence):
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.l5store import EMPTY_SCHEMA, L5Store

    with closing(L5Store(path, run_id=scope.run)) as store:
        report = replay_audit(store, scope.run, scope.branch, from_anchor=False)
    manual = evidence["payload_schema"] == EMPTY_SCHEMA
    expected = {
        "head": scope.saved_head,
        "started_at": evidence["origin" if manual else "migration"][0],
        "revisions": evidence["revisions"] - 1,
        "steps": evidence["commands"],
        "anchor": "not-used",
    }
    if manual:
        expected["root"] = scope.root
    if report != expected:
        raise ValueError("Full replay did not reach the pinned Saved state")
    return report
