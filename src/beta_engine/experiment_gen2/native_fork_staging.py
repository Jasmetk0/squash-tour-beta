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

SCHEMA = "g2.l5.stock_native_fork_inputs.v1"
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


def _competition(record, records):
    from beta_engine.domain.tournaments.calendar_tour import parse_tour_json
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json
    from beta_engine.infrastructure.db.native_fork_runtime_state import SAVED_SCHEMA, load_runtime

    if record.payload_schema_version != SAVED_SCHEMA:
        # Cold Gen II reads must not use a stock prevalidated-session shortcut.
        # Full source authentication was done during staging. Here the exact
        # Saved envelope and external root are independently bound, and every
        # original sporting model is strictly decoded and scoped again.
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
        return cp
    runtime = load_runtime(record.payload)
    source = records[runtime.baseline.source_binding.source.revision_id]
    inherited = _competition(source, records)
    view = ForkCompetitionView(runtime, inherited)
    matches = view.played_continuations
    count = len(inherited.played_continuations)
    if matches[:count] != inherited.played_continuations:
        raise G2IntegrityError("Native fork inherited match prefix differs")
    if any((m.run_id, m.branch_id) != (record.run_id, record.branch_id)
           for m in matches[count:]):
        raise G2IntegrityError("Native fork owned suffix has a foreign owner")
    if len({m.match_id for m in matches}) != len(matches):
        raise G2IntegrityError("Native fork match identity is duplicated")
    return view


def open_staged_fork(path, *, run_id, branch_id, expected_head, expected_content_hash, expected_root):
    """Cold, read-only reopen; no stock DB, replay, simulated ownership, or writes."""
    path = Path(path).resolve(strict=True)
    stat = path.stat()
    with closing(L5Store.inspection_reader(str(path), run_id, (stat.st_dev, stat.st_ino))) as store:
        store.db.execute("BEGIN")
        if any(store.db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
               for table in ("l5_branches", "l5_revisions", "l5_drafts")):
            raise G2IntegrityError("Fork staging cannot have a playable pointer or draft")
        manifest = store.get_json(expected_root)
        if (manifest["schema_version"], manifest["run_id"], manifest["branch_id"],
                manifest["head"], manifest["source_content_hash"]) != (
                SCHEMA, run_id, branch_id, expected_head, expected_content_hash):
            raise G2IntegrityError("Fork staging root has a foreign identity")
        records = {rid: _get_record(store, digest) for rid, digest in manifest["records"].items()}
        if any((r.revision_id, r.run_id) != (rid, run_id) for rid, r in records.items()):
            raise G2IntegrityError("Fork staging Saved record identity differs")
        head = records[expected_head]
        if (head.branch_id, head.content_hash) != (branch_id, expected_content_hash):
            raise G2IntegrityError("Staged fork HEAD differs")
        rows = {rid: {k: getattr(r, k) for k in ("revision_id", "branch_id", "content_hash",
                                                  "kind", "payload_schema_version", "sequence")}
                for rid, r in records.items()}
        observed, required = _fork_dependencies(head, records.__getitem__, rows, {}, set())
        if observed != manifest["dependencies"] or set(records) != set(required) | {expected_head}:
            raise G2IntegrityError("Staged fork dependency manifest differs")
        return _competition(head, records)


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
                "r.content_hash, r.branch_id FROM run_branches b JOIN branch_working_drafts d "
                "ON b.run_id=d.run_id AND b.branch_id=d.branch_id JOIN branch_saved_revisions r "
                "ON r.run_id=b.run_id AND r.revision_id=b.saved_head_revision_id "
                "WHERE b.run_id=? AND b.branch_id=?", (run_id, branch_id),
            ).fetchone()
        if row != (expected_head, expected_head, "clean", 0, expected_content_hash, branch_id):
            raise ValueError("Fork staging requires the exact clean owned stock native fork HEAD")

        def capture(report, records):
            entry = next((e for e in report["branches"] if e["branch_id"] == branch_id), None)
            if (entry is None or entry["migration_format"] != "stock_native_fork_overlay"
                    or entry["blockers"] != ["stock_native_fork_adapter_required"]
                    or (entry["saved_head_revision_id"], entry["source_content_hash"]) !=
                       (expected_head, expected_content_hash)):
                raise ValueError("Fork staging requires the exact clean owned stock native fork HEAD")
            deps = entry["stock_native_fork_dependencies"]
            ids = sorted(set(deps["required_saved_revision_ids"]) | {expected_head})
            with closing(L5Store(staged, create=True, run_id=run_id)) as store:
                store.db.execute("BEGIN")
                roots = {rid: _put_record(store, records(rid)) for rid in ids}
                root = store.put_blob(u_text({
                    "schema_version": SCHEMA, "run_id": run_id, "branch_id": branch_id,
                    "head": expected_head, "source_content_hash": expected_content_hash,
                    "dependencies": deps, "records": roots,
                }))
                store.db.commit()
                if store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() != (0, 0, 0):
                    raise G2IntegrityError("Fork staging WAL was not fully checkpointed")
                if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise G2IntegrityError("Fork staging SQLite integrity failed")
            return root

        root = inspect_snapshot(snapshot, run_id, capture=capture)
        view = open_staged_fork(staged, run_id=run_id, branch_id=branch_id,
                               expected_head=expected_head, expected_content_hash=expected_content_hash,
                               expected_root=root)
        # No stock database dependency may survive in the physical target.
        os.link(staged, target)
        return {"schema_version": SCHEMA, "root": root, "head": expected_head,
                "match_count": len(view.played_continuations), "playable": False}
