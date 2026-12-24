"""Read-only Gen II-L5 staging of actual stock native-fork Saved inputs.

A staged bundle deliberately has NO L5 Branch pointer and cannot be served or
continued. The returned root is an external proof anchor. Stock authenticates
all selected records on one disposable snapshot at import; cold reopen verifies
the complete stock Saved hashes and the exact bound inherited/owned evidence.
This is not a full ancestry export, runtime migration, or a new trust source.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from beta_engine.domain.native_fork_runtime import ForkCompetitionView
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.experiment_gen2.l2 import (
    _get, _set, render_text, sentinel, split_value,
)
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.migration_plan import _fork_dependencies, inspect_snapshot

SCHEMA_V1 = "g2.l5.stock_native_fork_inputs.v1"
SCHEMA_V2 = "g2.l5.stock_native_fork_inputs.v2"
SCHEMA = "g2.l5.stock_native_fork_inputs.v3"
# Like L2, break immutable long components into frame and referenced elements.
# Do not duplicate the original full runtime blob on each referenced prefix.
NATIVE_SPLITS = (
    (("state", "baseline"), "sub"),
    (("state", "lifecycle"), "sub"),
    (("state", "health"), "sub"),
    (("state", "players"), "seq"),
    (("state", "tournaments"), "seq"),
    (("state", "advances"), "seq"),
    (("state", "journal"), "seq"),
    (("state", "global_slots"), "seq"),
    *( (("state", "tour", name), "seq")
       for name in ("editions", "rankings", "receipts", "transitions") ),
)
REVISION_FIELDS = ("revision_id", "run_id", "branch_id", "sequence",
                   "parent_revision_id", "kind", "payload_schema_version",
                   "change_summary")


def _split(name, value):
    if name != "native_fork_runtime":
        return split_value(name, value)
    frame, parts = value, []
    for index, (path, kind) in enumerate(NATIVE_SPLITS):
        item, present = _get(value, path)
        if not present:
            parts.append(None)
            continue
        if kind == "seq" and not isinstance(item, list):
            raise G2IntegrityError("Native fork sequence is not an array")
        parts.append((kind, [u_text(e) for e in item] if kind == "seq" else u_text(item)))
        frame = _set(frame, path, sentinel(index))
    return frame, parts


def _put_component(store, name, value):
    frame, parts = _split(name, value)
    refs = []
    for item in parts:
        if item is None:
            refs.append(None)
        elif item[0] == "seq":
            refs.append({"kind": "seq", "elements": [store.put_blob(e) for e in item[1]]})
        else:
            refs.append({"kind": "sub", "digest": store.put_blob(item[1])})
    return {"frame": store.put_blob(u_text(frame)), "parts": refs,
            "stock_component_hash": canonical_hash(value)}


def _get_component(store, ref):
    parts = []
    for item in ref["parts"]:
        if item is None:
            parts.append(None)
        elif item["kind"] == "seq":
            blobs = store.get_blobs(item["elements"])
            parts.append(("seq", [blobs[digest] for digest in item["elements"]]))
        elif item["kind"] == "sub":
            parts.append(("sub", store.get_blob(item["digest"])))
        else:
            raise G2IntegrityError("Unknown native fork component part")
    value = json.loads(render_text(store.get_blob(ref["frame"]), parts))
    if canonical_hash(value) != ref["stock_component_hash"]:
        raise G2IntegrityError("Reconstructed stock component hash differs")
    return value


def _put_record(store, record):
    meta = {key: getattr(record, key) for key in REVISION_FIELDS}
    if saved_revision_content_hash(**meta, payload=record.payload) != record.content_hash:
        raise G2IntegrityError("Stock Saved envelope hash differs before staging")
    return store.put_blob(u_text({
        "meta": meta, "content_hash": record.content_hash,
        "top": {key: store.put_blob(u_text(value)) for key, value in record.payload.items()
                if key != "content"},
        "content": {key: _put_component(store, key, value)
                    for key, value in record.payload["content"].items()},
    }))


def _get_record(store, digest):
    row = store.get_json(digest)
    meta = row["meta"]
    if set(meta) != set(REVISION_FIELDS):
        raise G2IntegrityError("Staged Saved envelope metadata differs")
    payload = {key: store.get_json(value) for key, value in row["top"].items()}
    payload["content"] = {key: _get_component(store, ref) for key, ref in row["content"].items()}
    if saved_revision_content_hash(**meta, payload=payload) != row["content_hash"]:
        raise G2IntegrityError("Reconstructed stock Saved envelope hash differs")
    return SimpleNamespace(**meta, payload=payload, content_hash=row["content_hash"])


def _original_sporting(record):
    from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    # Cold Gen II reads must not use a stock prevalidated-session shortcut.
    # The complete stock Saved envelope and external root are independently bound.
    content = record.payload["content"]
    cp_raw = content["calendar_player_sporting_checkpoint"]
    tour_raw = content["calendar_tour_authority"]
    if any(set(value) != {"state", "fingerprint"} for value in (cp_raw, tour_raw)):
        raise G2IntegrityError("Original sporting component shape differs")
    cp = parse_checkpoint_json(json.dumps(cp_raw["state"]))
    tour = parse_tour_json(json.dumps(tour_raw["state"]))
    if (cp.schema_version, tour.schema_version) != (
            "calendar_sporting_checkpoint.v13", "calendar_tour_authority.v5"):
        raise G2IntegrityError("Unsupported original competition checkpoint or Tour in fork staging")
    if (cp.run_id, cp.branch_id, cp.fingerprint) != (
            record.run_id, record.branch_id, cp_raw["fingerprint"]):
        raise G2IntegrityError("Original competition has a foreign owner or fingerprint")
    if (tour.run_id, tour.branch_id, tour.fingerprint, tour.checkpoint_fingerprint,
            tour.week.ordinal) != (record.run_id, record.branch_id, tour_raw["fingerprint"],
                                   cp.fingerprint, cp.week.ordinal):
        raise G2IntegrityError("Original Tour differs from its owned competition checkpoint")
    if any((m.run_id, m.branch_id) != (record.run_id, record.branch_id)
           for m in cp.played_continuations):
        raise G2IntegrityError("Original competition contains unauthorized match evidence")
    return cp, tour


def _walkover_evidence(view):
    """Accepted non-played slot records, never projected as MatchEngine results."""
    slots = getattr(view, "history_global_slots", getattr(view, "events", ()))
    return tuple(w for slot in slots for w in getattr(slot, "walkovers", ()))


def _withdrawal_evidence(view):
    """Signed administrative evidence, distinct from played and walkover results."""
    slots = getattr(view, "history_global_slots", getattr(view, "events", ()))
    return tuple(w for slot in slots for w in getattr(slot, "group_withdrawals", ()))


def _owned_fork_view(runtime, inherited):
    view = ForkCompetitionView(runtime, inherited)
    matches = view.played_continuations
    count = len(inherited.played_continuations)
    if matches[:count] != inherited.played_continuations:
        raise G2IntegrityError("Native fork inherited match prefix differs")
    if any((m.run_id, m.branch_id) != (runtime.run_id, runtime.branch_id)
           for m in matches[count:]):
        raise G2IntegrityError("Native fork owned suffix has a foreign owner")
    if len({m.match_id for m in matches}) != len(matches):
        raise G2IntegrityError("Native fork match identity is duplicated")
    # An inherited W/O must remain at its original owner. Its ID cannot be
    # reused as a played match or as another non-played result.
    inherited_walkovers = _walkover_evidence(inherited)
    walkovers = _walkover_evidence(view)
    if walkovers[:len(inherited_walkovers)] != inherited_walkovers:
        raise G2IntegrityError("Native fork inherited walkover prefix differs")
    if any((w.run_id, w.branch_id) != (runtime.run_id, runtime.branch_id)
           for w in walkovers[len(inherited_walkovers):]):
        raise G2IntegrityError("Native fork owned walkover has a foreign owner")
    resolved = [m.match_id for m in matches] + [w.match_id for w in walkovers]
    if len(set(resolved)) != len(resolved):
        raise G2IntegrityError("Native fork played/non-played identity is duplicated")
    inherited_withdrawals = _withdrawal_evidence(inherited)
    withdrawals = _withdrawal_evidence(view)
    if withdrawals[:len(inherited_withdrawals)] != inherited_withdrawals:
        raise G2IntegrityError("Native fork inherited withdrawal prefix differs")
    if any((w.run_id, w.branch_id) != (runtime.run_id, runtime.branch_id)
           for w in withdrawals[len(inherited_withdrawals):]):
        raise G2IntegrityError("Native fork owned withdrawal has a foreign owner")
    if len({(w.branch_id, w.command_id) for w in withdrawals}) != len(withdrawals):
        raise G2IntegrityError("Native fork withdrawal identity is duplicated")
    return view


def _competition(record, records):
    from beta_engine.infrastructure.db.native_fork_runtime_state import SAVED_SCHEMA, load_runtime

    if record.payload_schema_version != SAVED_SCHEMA:
        return _original_sporting(record)[0]
    runtime = load_runtime(record.payload)
    source = records[runtime.baseline.source_binding.source.revision_id]
    return _owned_fork_view(runtime, _competition(source, records))


def _source_context(record, records):
    """Build the shared reducer's source inputs solely from anchored Saved envelopes."""
    from beta_engine.infrastructure.db.calendar_standalone_match_state import (
        _parse_saved_calendar_match_evidence,
    )
    from beta_engine.infrastructure.db.initial_world_state import load_saved_initial_world
    from beta_engine.infrastructure.db.native_fork_runtime_state import SAVED_SCHEMA, load_runtime
    from beta_engine.infrastructure.db.player_health_state import load_saved_health
    from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
    from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source

    if record.payload_schema_version == SAVED_SCHEMA:
        runtime = load_runtime(record.payload)
        original = records[runtime.baseline.source_binding.source.revision_id]
        inherited = _source_context(original, records)
        result = SimpleNamespace(**vars(inherited))
        result.history_tours = (*getattr(inherited, "history_tours", ()), inherited.tour)
        result.checkpoint = _owned_fork_view(runtime, inherited.checkpoint)
        result.tour, result.health, result.lifecycle = runtime.tour, runtime.health, runtime.lifecycle
        result.inherited_command_ids = getattr(inherited, "inherited_command_ids", set()) | {
            r.command_id for r in inherited.tour.receipts}
    else:
        cp, tour = _original_sporting(record)
        scope = {"run_id": record.run_id, "branch_id": record.branch_id}
        opening = _parse_saved_calendar_match_evidence(record.payload, **scope)
        lifecycle = load_saved_lifecycle(record.payload, **scope)
        health = load_saved_health(record.payload, **scope)
        if opening is None or not lifecycle or not health:
            raise G2IntegrityError("Original fork source is missing opening, lifecycle or Health")
        result = SimpleNamespace(
            checkpoint=cp, tour=tour, opening=getattr(opening, "knockout", opening),
            world=load_saved_initial_world(record.payload, **scope),
            lifecycle=lifecycle[-1], health=health[-1],
        )
    result.prospects = load_saved_run_prospect_source(record.payload, run_id=record.run_id)
    result.final_closure = record.payload.get("run", {}).get("native_branch_closures", {}).get(
        record.branch_id, getattr(result, "final_closure", None))
    return result


def _match_identities(view):
    return [{"match_id": m.match_id, "branch_id": m.branch_id,
             "content_hash": canonical_hash(m.model_dump(mode="json"))}
            for m in view.played_continuations]


def _require_empty_staging(store):
    if any(store.db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
           for table in ("l5_branches", "l5_revisions", "l5_drafts")):
        raise G2IntegrityError("Fork staging cannot have a playable pointer or draft")


def _read_staged_records(store, *, run_id, branch_id, expected_head, expected_content_hash, expected_root):
    """Read pinned input envelopes in the caller's single SQLite snapshot."""
    manifest = store.get_json(expected_root)
    if manifest["schema_version"] not in (SCHEMA_V1, SCHEMA_V2, SCHEMA) or (
            manifest["run_id"], manifest["branch_id"], manifest["head"],
            manifest["source_content_hash"]) != (run_id, branch_id, expected_head, expected_content_hash):
        raise G2IntegrityError("Fork staging root has a foreign identity")
    if manifest["schema_version"] in (SCHEMA_V2, SCHEMA) and (
            type(manifest.get("clean_draft_version")) is not int or manifest["clean_draft_version"] < 0):
        raise G2IntegrityError("Fork staging has no valid anchored clean draft version")
    records = {rid: _get_record(store, digest) for rid, digest in manifest["records"].items()}
    if any((r.revision_id, r.run_id) != (rid, run_id) for rid, r in records.items()):
        raise G2IntegrityError("Fork staging Saved record identity differs")
    head = records[expected_head]
    if (head.branch_id, head.content_hash) != (branch_id, expected_content_hash):
        raise G2IntegrityError("Staged fork HEAD differs")
    if manifest["schema_version"] == SCHEMA:
        _restore_scope(head, manifest)
    rows = {rid: {k: getattr(r, k) for k in ("revision_id", "branch_id", "content_hash",
                                              "kind", "payload_schema_version", "sequence")}
            for rid, r in records.items()}
    observed, required = _fork_dependencies(head, records.__getitem__, rows, {}, set())
    if observed != manifest["dependencies"] or set(records) != set(required) | {expected_head}:
        raise G2IntegrityError("Staged fork dependency manifest differs")
    return head, records, manifest


def _restore_scope(head, manifest):
    """Only v3 anchors the persistent stock draft identity/unchanged Viewer."""
    if manifest["schema_version"] != SCHEMA:
        raise ValueError("Native Restore requires anchored stock draft identity v3")
    scope = manifest.get("restore_scope")
    if (not isinstance(scope, dict) or set(scope) != {
            "draft_id", "viewer_branch_id", "viewer_writable", "native_task_parents_absent"}
            or not isinstance(scope["draft_id"], str) or not scope["draft_id"]
            or not isinstance(scope["viewer_branch_id"], str) or not scope["viewer_branch_id"]
            or scope["viewer_writable"] is not True or scope["native_task_parents_absent"] is not True
            or head.payload["run"].get("viewer_branch_id") != scope["viewer_branch_id"]):
        raise G2IntegrityError("Native Restore scope differs from anchored clean stock authority")
    return scope


def _open_staged_records(path, **scope):
    """Authenticated physical read of the selected immutable staging envelope."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), scope["run_id"], (stat.st_dev, stat.st_ino))) as store:
        store.db.execute("BEGIN")
        _require_empty_staging(store)
        return _read_staged_records(store, **scope)


def open_staged_fork(path, **scope):
    """Cold read-only reopen of v1/v2/v3 inputs; no stock DB or writes."""
    head, records, _ = _open_staged_records(path, **scope)
    return _competition(head, records)


def _fork_command_inputs(head, records, manifest):
    from beta_engine.application.native_full_simulation_closure import saved_native_closure
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.infrastructure.db.native_fork_runtime_state import load_runtime
    from beta_engine.infrastructure.db.run_prospect_source_state import load_saved_run_prospect_source

    if manifest["schema_version"] not in (SCHEMA_V2, SCHEMA):
        raise ValueError("Next-match preparation requires anchored clean draft version v2 or v3")
    current = load_runtime(head.payload)
    version = manifest["clean_draft_version"]
    original = records[current.baseline.source_binding.source.revision_id]
    sources = _source_context(original, records)
    sources.execution_calendar = RunCalendar.from_metadata(head.payload["run"]["run_calendar"])
    # Actual stock Execute reads from the inherited source, while stock replay
    # selects the command's Saved revision. Do not select one on their behalf
    # when it would introduce an unproved source-epoch semantic difference.
    if sources.prospects != load_saved_run_prospect_source(head.payload, run_id=head.run_id):
        raise ValueError("Native fork prospect sources differ between Execute and Saved replay")
    if saved_native_closure(head.payload, branch_id=head.branch_id, calendar=sources.execution_calendar):
        raise ValueError("This native Branch is completed; extend the Run before new Tour work")
    return current, version, sources


def _prepare_next_match(head, current, version, sources, command, *, is_saved=True):
    from beta_engine.application.native_fork_runtime_reducer import prepare_command

    if command.action != "next-match":
        raise ValueError("Staged fork preparation supports only next-match")
    before = _owned_fork_view(current, sources.checkpoint)
    preview, candidate, result = prepare_command(
        current, command, sources, saved_head=head.revision_id, draft_version=version, is_saved=is_saved)
    if (candidate.run_id, candidate.branch_id, candidate.baseline, candidate.root_saved_revision_id,
            candidate.journal) != (current.run_id, current.branch_id, current.baseline,
                                   current.root_saved_revision_id, current.journal):
        raise G2IntegrityError("Prepared candidate changed immutable fork identity or journal")
    after = _owned_fork_view(candidate, sources.checkpoint)
    old_matches, new_matches = _match_identities(before), _match_identities(after)
    if len(new_matches) != len(old_matches) + 1 or new_matches[:-1] != old_matches:
        raise G2IntegrityError("Prepared next-match must preserve the entire accepted match prefix")
    return preview, candidate, result, new_matches


def prepare_staged_next_match(path, command_json, **scope):
    """Pure next-match preparation only; cannot confirm, persist or serve a fork."""
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    command = CalendarTourCommand.model_validate_json(command_json)
    head, records, manifest = _open_staged_records(path, **scope)
    current, version, sources = _fork_command_inputs(head, records, manifest)
    preview, candidate, result, new_matches = _prepare_next_match(head, current, version, sources, command)
    return {"playable": False, "persisted": False, "clean_draft_version": version,
            "preview": preview, "result": result,
            "candidate_checkpoint_fingerprint": candidate.checkpoint_fingerprint,
            "candidate_runtime_fingerprint": candidate.fingerprint,
            "candidate_tour_fingerprint": candidate.tour.fingerprint,
            "matches": new_matches}


def stage_stock_fork(source, target, *, run_id, branch_id, expected_head, expected_content_hash):
    """Atomically publish a verified unplayable L5 input bundle on a new path."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime, _read_only

    configure_internal_runtime()
    source = Path(source).resolve(strict=True)
    target = Path(target).absolute()
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    with TemporaryDirectory(prefix="squash-gen2-fork-inputs-", dir=target.parent) as temp:
        snapshot, staged = Path(temp) / "source.sqlite", Path(temp) / "staging.sqlite"
        with closing(_read_only(source)) as src, closing(sqlite3.connect(snapshot)) as copy:
            src.backup(copy)
            row = copy.execute(
                "SELECT b.saved_head_revision_id, d.base_revision_id, d.status, d.change_count, "
                "r.content_hash, r.branch_id, d.draft_version FROM run_branches b JOIN branch_working_drafts d "
                "ON b.run_id=d.run_id AND b.branch_id=d.branch_id JOIN branch_saved_revisions r "
                "ON r.run_id=b.run_id AND r.revision_id=b.saved_head_revision_id "
                "WHERE b.run_id=? AND b.branch_id=?", (run_id, branch_id),
            ).fetchone()
        if (row is None or row[:6] != (expected_head, expected_head, "clean", 0, expected_content_hash, branch_id)
                or type(row[6]) is not int or row[6] < 0):
            raise ValueError("Fork staging requires the exact clean owned stock native fork HEAD")

        def capture(report, records):
            entry = next((e for e in report["branches"] if e["branch_id"] == branch_id), None)
            if entry is not None and entry.get("incompatible_calendar_events"):
                raise ValueError("Fork staging found Saved Calendar events outside the Run calendar: "
                                 + ", ".join(sorted(entry["incompatible_calendar_events"])))
            if (entry is None or entry["migration_format"] != "stock_native_fork_overlay"
                    or entry["blockers"] != ["stock_native_fork_adapter_required"]
                    or entry["draft_version"] != row[6]
                    or (entry["saved_head_revision_id"], entry["source_content_hash"]) !=
                       (expected_head, expected_content_hash)):
                raise ValueError("Fork staging requires the exact clean owned stock native fork HEAD")
            restore_scope = report["native_restore_scope"]
            if entry["historical_saved_viewer_branch_id"] != restore_scope["viewer_branch_id"]:
                raise ValueError("Restore staging requires the exact unchanged current Saved Viewer Branch")
            deps = entry["stock_native_fork_dependencies"]
            ids = sorted(set(deps["required_saved_revision_ids"]) | {expected_head})
            with closing(L5Store(staged, create=True, run_id=run_id)) as store:
                store.db.execute("BEGIN")
                roots = {rid: _put_record(store, records(rid)) for rid in ids}
                root = store.put_blob(u_text({
                    "schema_version": SCHEMA, "run_id": run_id, "branch_id": branch_id,
                    "head": expected_head, "source_content_hash": expected_content_hash,
                    "clean_draft_version": row[6], "restore_scope": restore_scope,
                    "dependencies": deps, "records": roots,
                }))
                store.db.commit()
                if store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() != (0, 0, 0):
                    raise G2IntegrityError("Fork staging WAL was not fully checkpointed")
                if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise G2IntegrityError("Fork staging SQLite integrity failed")
            return root

        root = inspect_snapshot(snapshot, run_id, capture=capture, capture_native_restore_branch=branch_id)
        view = open_staged_fork(staged, run_id=run_id, branch_id=branch_id,
                               expected_head=expected_head, expected_content_hash=expected_content_hash,
                               expected_root=root)
        # No stock database dependency may survive in the physical target.
        os.link(staged, target)
        return {"schema_version": SCHEMA, "root": root, "head": expected_head,
                "clean_draft_version": row[6], "match_count": len(view.played_continuations),
                "playable": False}
