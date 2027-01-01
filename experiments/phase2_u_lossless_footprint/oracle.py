"""Independent comparison of two closed, generated X/I1 fixture databases."""

import argparse
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zlib
from contextlib import closing, contextmanager
from itertools import zip_longest
from pathlib import Path

_TABLES = {
    "l5_meta": "key",
    "l5_branches": "branch_id",
    "l5_revisions": "revision_id",
    "l5_drafts": "branch_id,seq",
    "l5_index": "kind,key,segment",
    "l5_blobs": "digest",
}
_CHILD = "u-check"
_SAVED = "u-saved"
_MAX = 16 * 1024**2  # one uncompressed object for these small zlib-only X fixtures


def _check(condition, reason):
    if not condition:
        raise ValueError(reason)


def _closed(path):
    _check(path.is_file() and not path.is_symlink(), "expected closed regular fixture")
    for suffix in ("-shm", "-wal", "-journal"):
        sidecar = Path(str(path) + suffix)
        _check(not (sidecar.exists() or sidecar.is_symlink()), "database sidecar")


def _hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _schema(db):
    return db.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
    ).fetchall()


@contextmanager
def _reader(path):
    from beta_engine.experiment_gen2.l5store import FORMAT_L5, SCHEMA_L5

    _closed(path)
    uri = path.absolute().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, _MAX)
        with closing(sqlite3.connect(":memory:")) as ref:
            ref.executescript(SCHEMA_L5)
            _check(_schema(db) == _schema(ref), "unexpected schema")
        _check(
            db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
            "SQLite integrity",
        )
        _check(
            dict(db.execute("SELECT * FROM l5_meta")).get("format") == FORMAT_L5,
            "L5 format",
        )
        yield db


def _raw(row):
    # Preflight a bounded frame before the stock reader's much larger limit.
    from beta_engine.experiment_gen2.l5store import _authenticated_bytes

    digest, body = row
    _check(type(digest) is str and type(body) is bytes, "blob types")
    inflater = zlib.decompressobj()
    raw = inflater.decompress(body, _MAX + 1)
    _check(
        len(raw) <= _MAX and inflater.eof and not inflater.unused_data, "invalid frame"
    )
    _check(raw == _authenticated_bytes(digest, body), "stock byte mismatch")
    raw.decode("utf-8")
    return raw


def compare(stock, rebuilt):
    """Compare every typed field in key order. Permit distinct stock zlib envelopes."""
    counts = {}
    raw_bytes = repacked = 0
    with _reader(stock) as a, _reader(rebuilt) as b:
        for table, order in _TABLES.items():
            statement = f"SELECT * FROM {table} ORDER BY {order}"
            counts[table] = 0
            for x, y in zip_longest(a.execute(statement), b.execute(statement)):
                _check(x is not None and y is not None, f"{table} length")
                _check(tuple(map(type, x)) == tuple(map(type, y)), f"{table} type")
                if table == "l5_blobs":
                    raw = _raw(x)
                    _check(x[0] == y[0] and raw == _raw(y), "blob content")
                    raw_bytes += len(raw)
                    repacked += x[1] != y[1]
                else:
                    _check(x == y, f"{table} mismatch")
                counts[table] += 1
        _check(not counts["l5_drafts"], "draft in saved fixture")
    return {"rows": counts, "canonical_bytes": raw_bytes, "repacked": repacked}


def _line(out, value):
    out.write(
        json.dumps(value, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    )


def _view(out, rt):
    """Preserve runtime order in the disposable trace, including complete live events."""
    _check(not rt.pending and not rt.recovery, "unexpected draft")
    _line(out, [rt.head_id, rt.head_root, rt.cp_fp, rt.tour_fingerprint])
    for model in (rt.cp, rt.state):
        out.write(model.model_dump_json().encode() + b"\n")


def _play(out, rt):
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand

    cmd = CalendarTourCommand(
        action="next-slot",
        command_id="u-slot",
        edition_id=None,
        expected_saved_head=rt.head_id,
        expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint,
        seed=772,
        data={},
        operator_label="Admin",
        audit_reason="Synthetic history round trip",
    )
    preview = rt.preview_payload(cmd)
    _line(out, preview)
    result = rt.execute(
        {
            "command": cmd.model_dump(mode="json"),
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
    )
    _line(out, result)
    _check(not result["remaining"], "partial slot")
    saved = rt.save(_SAVED)
    _line(out, saved)
    _view(out, rt)
    return list(result["match_ids"]), saved["root"]


def _replay(out, store, run, pointer):
    from beta_engine.experiment_gen2.l5audit import replay_audit

    report = replay_audit(store, run, pointer, from_anchor=False)
    _check(report["anchor"] == "not-used" and report["steps"] > 0, "incomplete replay")
    _check(report["head"] == store.branch_head(run, pointer)[0], "wrong replay head")
    _line(out, report)
    return report


def _exercise(path, trace):
    """Child process only, against a fresh private copy owned by verify()."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with _reader(path) as db:
        run = dict(db.execute("SELECT * FROM l5_meta"))["run_id"]
        heads = dict(db.execute("SELECT branch_id,head_revision_id FROM l5_branches"))
        (source,) = [p for p, head in heads.items() if head == "x-published"]
        revisions = dict(db.execute("SELECT revision_id,root FROM l5_revisions"))
    paired = "x-nested" in heads
    target = "x-qualification" if paired else "x-draw"
    longest = "x-nested" if paired else source

    def opened(pointer):
        return closing(
            L5Runtime.open(store, run, source, pointer=pointer, semantic=True)
        )

    with trace.open("xb") as out, closing(L5Store(path, run_id=run)) as store:
        pre = _replay(out, store, run, longest)
        _check(pre["revisions"] + 1 == len(revisions), "uncovered X revisions")
        for rid, root in sorted(revisions.items()):
            _line(out, audit_checkpoint(store, run, rid, root))
        with opened(source) as rt:
            _view(out, rt)
            _line(out, rt.fork(_CHILD, "u-fork"))
        with opened(_CHILD) as rt:
            _view(out, rt)
            _line(out, rt.restore(target, "u-restored"))
            _view(out, rt)
        with opened(_CHILD) as rt:
            ids, root = _play(out, rt)
            _check(len(ids) == len(set(ids)) == (10 if paired else 4), "slot coverage")

    with trace.open("ab") as out, closing(L5Store(path, run_id=run)) as store:
        with opened(_CHILD) as rt:
            _check((rt.head_id, rt.head_root) == (_SAVED, root), "wrong save")
            _view(out, rt)
            batch = rt.match_details(ids, saved_revision=(_SAVED, root))
            rallies = 0
            for mid, match in zip(ids, batch, strict=True):
                _check(mid == match.match_id, "match order")
                raw = match.model_dump_json()
                _check(
                    rt.match_detail(mid).model_dump_json() == raw, "individual detail"
                )
                result = match.result
                _check(
                    result.rally_log.events
                    and result.timeline_log
                    and result.stamina_log,
                    "missing match evidence",
                )
                rallies += len(result.rally_log.events)
                out.write(raw.encode() + b"\n")
        _line(out, audit_checkpoint(store, run, _SAVED, root))
        post = _replay(out, store, run, _CHILD)
        _check(
            post["head"] == _SAVED and pre["started_at"] == post["started_at"],
            "lineage",
        )
        for pointer, rid in heads.items():
            _check(
                tuple(store.branch_head(run, pointer)) == (rid, revisions[rid]),
                "sibling head",
            )
    return {
        "pre_steps": pre["steps"],
        "post_steps": post["steps"],
        "new_matches": len(ids),
        "new_rallies": rallies,
        "saved_root": root,
    }


def _leg(path, trace):
    code = (
        "import json,sys; from pathlib import Path; "
        "sys.path.insert(0,sys.argv[1]); from oracle import _exercise; "
        "print(json.dumps(_exercise(Path(sys.argv[2]),Path(sys.argv[3]))))"
    )
    return json.loads(
        subprocess.check_output(
            [
                sys.executable,
                "-B",
                "-c",
                code,
                str(Path(__file__).resolve().parent),
                str(path),
                str(trace),
            ]
        )
    )


def _same_trace(a, b):
    with a.open("rb") as left, b.open("rb") as right:
        for x, y in zip_longest(left, right):
            _check(x == y, "domain trace differs")


def _copy_leg(directory, n, source, digest):
    copy = directory / f"{n}.sqlite"
    trace = copy.with_suffix(".trace")
    shutil.copyfile(source, copy)
    _check(_hash(copy) == digest, "source changed during copy")
    return copy, trace, _leg(copy, trace)


def verify_many(stock, *rebuilt):
    """Run each candidate in a fresh interpreter, sharing only the stock baseline."""
    paths = [Path(stock), *map(Path, rebuilt)]
    _check(rebuilt, "missing candidate")
    for n, path in enumerate(paths):
        _closed(path)
        _check(
            not any(path.samefile(other) for other in paths[:n]),
            "expected independent files",
        )
    original = list(map(_hash, paths))
    reports = []
    try:
        initial = [compare(paths[0], candidate) for candidate in paths[1:]]
        with tempfile.TemporaryDirectory(prefix="u-oracle-") as directory:
            baseline, trace, expected = _copy_leg(
                Path(directory), 0, paths[0], original[0]
            )
            for n, before in enumerate(initial, 1):
                with tempfile.TemporaryDirectory(dir=directory) as work:
                    actual, observed, outcome = _copy_leg(
                        Path(work), n, paths[n], original[n]
                    )
                    _same_trace(trace, observed)
                    _check(expected == outcome, "outcomes")
                    after = compare(baseline, actual)
                new = after["rows"]
                old = before["rows"]
                _check(
                    new["l5_branches"] == old["l5_branches"] + 1
                    and new["l5_revisions"] == old["l5_revisions"] + 3,
                    "missing writes",
                )
                reports.append(
                    {
                        "before": before,
                        "after": after,
                        **outcome,
                        "trace_bytes": trace.stat().st_size,
                        "trace_sha256": _hash(trace),
                    }
                )
            return reports
    finally:
        for path in paths:
            _closed(path)
        _check(list(map(_hash, paths)) == original, "input changed")


def verify(stock, rebuilt):
    return verify_many(stock, rebuilt)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path)
    parser.add_argument("rebuilt", type=Path, nargs="+")
    args = parser.parse_args()
    reports = verify_many(args.stock, *args.rebuilt)
    print(json.dumps(reports if len(reports) > 1 else reports[0], sort_keys=True))
