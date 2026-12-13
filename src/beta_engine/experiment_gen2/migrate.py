"""EXPERIMENT — DO NOT MERGE. One-time import of a production Saved v2 Run.

Reads a production SQLite file READ-ONLY, materializes every Saved Revision
through the production v2 authenticator, splits it into the Gen II-L
representation and accepts a revision only if

* the reassembled payload text equals the production payload text byte for byte;
* the streamed compat hash equals the stored production ``content_hash``; and
* the production ``saved_revision_content_hash`` of the decoded payload agrees.

The production database is never written.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import time

from beta_engine.experiment_gen2.ledger import (
    GENESIS,
    HEADER_FORMAT,
    G2IntegrityError,
    G2Store,
    compat_content_hash,
    decompose_payload,
    payload_pieces,
)


def _production_payload_text(conn, run_id, payload_json):
    from beta_engine.infrastructure.db import saved_v2_store as v2

    envelope = json.loads(payload_json)
    if isinstance(envelope, dict) and set(envelope) == {"saved_v2"}:
        ref = envelope["saved_v2"]
        if ref.get("run_id") != run_id:
            raise G2IntegrityError("Saved v2 envelope names another Run")
        return v2.materialize(
            v2.connection_fetch(conn), run_id=run_id, root=ref["root"], expected_chars=ref["chars"]
        )
    return payload_json


def import_run(source_path, store: G2Store, *, run_id="run", check_production_hash=True):
    from beta_engine.domain.run_revisions import saved_revision_content_hash

    started = time.perf_counter()
    conn = sqlite3.connect(Path(source_path).resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    rows = conn.execute(
        "SELECT revision_id, branch_id, sequence, parent_revision_id, kind, payload_schema_version, "
        "content_hash, payload_json, change_summary_json FROM branch_saved_revisions WHERE run_id=?",
        (run_id,),
    ).fetchall()
    by_id = {r[0]: r for r in rows}
    done, roots, order = set(), {}, []
    while len(order) < len(rows):  # topological: parents first
        progressed = False
        for r in sorted(rows, key=lambda r: (r[2], r[0])):
            if r[0] in done or (r[3] is not None and r[3] not in done):
                continue
            if r[3] is not None and r[3] not in by_id:
                raise G2IntegrityError("Saved Revision parent is not in this Run")
            done.add(r[0])
            order.append(r)
            progressed = True
        if not progressed:
            raise G2IntegrityError("Saved Revision parent graph is cyclic")
    stats = {"revisions": 0, "logical_chars": 0}
    lengths = {}
    store.db.execute("BEGIN IMMEDIATE")
    try:
        heads = {}
        for (rid, branch_id, sequence, parent, kind, schema, content_hash, payload_json, summary_json) in order:
            text = _production_payload_text(conn, run_id, payload_json)
            payload = json.loads(text)
            change_summary = json.loads(summary_json)
            if check_production_hash and saved_revision_content_hash(
                revision_id=rid, run_id=run_id, branch_id=branch_id, sequence=sequence,
                parent_revision_id=parent, kind=kind, payload_schema_version=schema,
                payload=payload, change_summary=change_summary,
            ) != content_hash:
                raise G2IntegrityError(f"Production content hash of {rid} does not authenticate")
            top, content, cp = decompose_payload(payload)
            before = store.db.total_changes
            components = {
                "top": {k: (None if v is None else store.put_blob(run_id, v)) for k, v in top.items()},
                "content": {k: store.put_blob(run_id, v) for k, v in content.items()},
            }
            checkpoint = None
            if cp is not None:
                link = GENESIS
                for seq, body in enumerate(cp["events"], start=1):
                    link = store.put_entry(run_id, link, seq, body)
                checkpoint = {
                    "fingerprint": cp["fingerprint"],
                    "frame": store.put_blob(run_id, cp["frame"]),
                    "ledger": {"length": len(cp["events"]), "link": link},
                }
            header = {
                "format": HEADER_FORMAT, "run_id": run_id, "revision_id": rid, "branch_id": branch_id,
                "sequence": sequence, "parent_revision_id": parent,
                "parent_root": roots[parent] if parent is not None else None,
                "kind": kind, "payload_schema_version": schema, "change_summary": change_summary,
                "components": components, "checkpoint": checkpoint,
            }
            blobs = {**{d: v for d, v in zip(components["content"].values(), content.values())},
                     **{components["top"][k]: v for k, v in top.items() if v is not None}}
            if cp is not None:
                blobs[checkpoint["frame"]] = cp["frame"]
            events = cp["events"] if cp is not None else []
            if "".join(payload_pieces(header, blobs, events)) != text:
                raise G2IntegrityError(f"Reassembled payload of {rid} differs from production bytes")
            if compat_content_hash(header, blobs, events) != content_hash:
                raise G2IntegrityError(f"Compat content hash of {rid} differs")
            roots[rid] = store.put_revision(header)
            stats["revisions"] += 1
            stats["logical_chars"] += len(text)
            lengths[rid] = len(text)
            stats["rows_written"] = stats.get("rows_written", 0) + store.db.total_changes - before
            heads[branch_id] = max(heads.get(branch_id, (0, None)), (sequence, rid))
        for branch_id, (_, rid) in sorted(heads.items()):
            store.move_branch(run_id, branch_id, rid, roots[rid])
        store.db.execute("COMMIT")
    except BaseException:
        store.db.execute("ROLLBACK")
        raise
    finally:
        conn.close()
    stats["seconds"] = round(time.perf_counter() - started, 3)
    stats["heads"] = {b: r for b, (_, r) in heads.items()}
    stats["head_chars"] = {b: lengths[r] for b, (_, r) in heads.items()}
    stats["entries"] = store.db.execute("SELECT count(*), sum(length(body)) FROM g2_entries").fetchone()
    stats["blobs"] = store.db.execute("SELECT count(*), sum(length(body)) FROM g2_blobs").fetchone()
    return stats
