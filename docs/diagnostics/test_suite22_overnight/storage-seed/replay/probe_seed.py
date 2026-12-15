"""Re-use a verified run_contracts forward image only through new disposable file copies."""

import hashlib
import json
import re
import resource
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from probe_context import (
    HERE,
    connect,
    cost,
    describe,
    digest,
    finish,
    git,
    parser,
    rss,
    save,
    start,
    timestamp,
    usage,
)

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.saved_v2_hooks import resolve_new_run_storage
from tests.api import test_storage_fault_resilience_http as faults
from tests.support.sqlite_seed import SQLiteSeed
from tests.support.storage_faults import compact_copy, integrity, logical_dump


def check_events(actual):
    phases = [(node, phase) for node, _, _ in actual["selected"] for phase in ("setup", "call", "teardown")]
    assert [(r["node"], r["phase"]) for r in actual["phases"]] == phases
    assert not actual["nonpass"]
    assert all(row["status"] == "passed" and not row["xfail"] for row in actual["phases"])


def check_donor(actual, pin, current):
    assert re.fullmatch("[0-9a-f]{40}", pin) and actual["source"] == pin
    assert actual["tree"] == git("rev-parse", "--verify", pin + "^{tree}")
    for key in ("scripts", "lock", "python", "sqlite", "pytest", "settings"):
        assert actual[key] == current[key], key
    plan = json.loads((HERE / "selection.json").read_text(encoding="utf-8"))
    assert actual["selected"] == [plan["rows"][i] for i in plan["modes"]["forward"]]
    check_events(actual)
    assert len(actual["copies"]) == 31
    users = {r["node"] for r in actual["copies"] if r["shared"]}
    assert users == {node for node, _, _ in actual["selected"]}
    assert actual["input"]["revisions"] == 13


def verified_image(folder, pin, current):
    raw, template = folder / "result.json", folder / "input.db"
    assert all(p.is_file() and not p.is_symlink() for p in (raw, template))
    actual = json.loads(raw.read_text(encoding="utf-8"))
    assert actual["verified"] and actual["mode"] == "forward" and actual["status"] == 0
    assert len(actual["selected"]) == 18 and sum(row["shared"] for row in actual["copies"]) == 24
    check_donor(actual, pin, current)
    reference = actual["input"]
    assert digest(template) == reference["sha256"]
    assert RunCalendar.from_metadata(reference["calendar"]) == RunCalendar(6, 1, 2030, 2)
    assert reference["formats"] == [] and resolve_new_run_storage(None) is None
    return actual, template


def acquire(path, expected, sealed):
    if sealed:
        value = SQLiteSeed.capture(path, expected_head=expected)
        return faults.prepared.__wrapped__(value), value.digest.hex()
    return faults.prepared.__wrapped__(path), digest(path)


def measure(stage, samples, operation, *args):
    before = resource.getrusage(resource.RUSAGE_SELF)
    started = time.monotonic()
    value = operation(*args)
    elapsed = time.monotonic() - started
    after = resource.getrusage(resource.RUSAGE_SELF)
    samples.append(dict(stage=stage, wall_s=elapsed, **cost(before, after)))
    return value


def teardown(value, identity):
    if isinstance(value, Path):
        assert digest(value) == identity
    else:
        value.verify()
        assert value.digest.hex() == identity


def copies(path, reference, sealed):
    samples, outputs = [], []
    initial_rss = rss()
    value, identity = measure("acquire", samples, acquire, path, reference["head"], sealed)
    acquired_rss = rss()
    for i in range(24):
        with TemporaryDirectory(dir=path.parent) as destination:
            target = Path(destination) / "private.db"
            measure("copy", samples, compact_copy, value, target)
            outputs.append(digest(target))
            if i in (0, 23):
                assert describe(target) == {**reference, "sha256": outputs[-1]}
    measure("teardown", samples, teardown, value, identity)
    assert digest(path) == reference["sha256"] and len(set(outputs)) == 1
    return {
        "seed_sha256": identity,
        "output_sha256": outputs[0],
        "equal_outputs": len(outputs),
        "observations": samples,
        "before_kib": initial_rss,
        "acquired_kib": acquired_rss,
        "totals": {
            key: sum(event[key] for event in samples)
            for key in ("wall_s", "user_s", "system_s", "inblock", "oublock")
        },
        "maxrss_kib": max(event["maxrss_kib"] for event in samples),
    }


def read(path):
    with connect(path) as db:
        return {
            "version": db.execute("PRAGMA user_version").fetchone()[0],
            "free": db.execute("PRAGMA freelist_count").fetchone()[0],
            "mode": db.execute("PRAGMA journal_mode").fetchone()[0],
            "check": db.execute("PRAGMA quick_check").fetchone()[0],
            "head": db.execute(
                "SELECT saved_head_revision_id FROM run_branches WHERE run_id='run' AND branch_id='branch'"
            ).fetchone()[0],
            "rows": db.execute("SELECT COUNT(*) FROM branch_saved_revisions").fetchone()[0],
        }


def rows(path):
    data = json.dumps(logical_dump(path), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def previous_revision(writer, head):
    previous = writer.execute(
        "SELECT parent_revision_id FROM branch_saved_revisions WHERE revision_id=?", (head,)
    ).fetchone()[0]
    assert previous and previous != head
    count = writer.execute(
        "UPDATE run_branches SET saved_head_revision_id=? WHERE run_id='run' AND branch_id='branch'", (previous,)
    ).rowcount
    assert count == 1
    writer.commit()
    return previous


def reject_stale_source(source, head):
    try:
        SQLiteSeed.capture(source, expected_head=head)
    except AssertionError as exc:
        assert "Saved HEAD" in str(exc)
        return "rejected"
    raise AssertionError("The stale head was accepted")


def check_later(prepared, later, head, version):
    compact_copy(prepared, later)
    observed = read(later)
    assert observed["version"] == version
    assert observed["head"] == head
    assert observed["free"] == 0 and integrity(later) == [("ok",)]
    return observed


def injected_copies(source, profile, prepared, sealed):
    # The caller created source exclusively in a fresh temporary directory.
    identity = digest(source)
    marker = Path(str(source) + "-wal")
    later = source.parent / "later.db"
    with closing(sqlite3.connect(source)) as writer:
        writer.execute("PRAGMA foreign_keys=ON")
        assert writer.execute("PRAGMA foreign_keys").fetchone() == (1,)
        writer.execute("PRAGMA user_version=122")
        assert digest(source) == identity and read(source)["version"] == 122
        marker_size = marker.stat().st_size
        assert marker_size > 0
        faults.test_storage_health_endpoint_is_read_only_and_reports_integrity(prepared, source.parent)
        health = read(source.parent / "health.db")
        version = 0 if sealed else 122
        assert health["check"] == "ok" and health["version"] == version
        assert digest(source) == identity
        previous = previous_revision(writer, profile["head"])
        assert digest(source) == identity and read(source)["head"] == previous
        bad_size = marker.stat().st_size
        assert bad_size > marker_size
        observed = check_later(prepared, later, profile["head"] if sealed else previous, version)
        recheck = reject_stale_source(source, profile["head"]) if sealed else None
        later_rows = rows(later)
        assert digest(source) == identity
        active_source = read(source)
    return {
        "health_after_metadata": health,
        "writer_still_open_after_both": active_source,
        "later_copy": observed,
        "later_logical_sha256": later_rows,
        "expected_head_check": recheck,
        "wal_marker_bytes": marker_size,
        "wal_after_both_bytes": bad_size,
        "main_sha256_while_open": identity,
        "health_body_passed": True,
        "integrity_later": "ok",
    }


def wal(path, reference, sealed):
    profile = read(path)
    assert integrity(path) == [("ok",)]
    assert profile["version"] == 0 and profile["mode"] == "wal"
    initial = rows(path)
    prepared, fingerprint = acquire(path, reference["head"], sealed)
    old = path.parent / "first.db"
    compact_copy(prepared, old)
    assert read(old) == profile and rows(old) == initial
    data = injected_copies(path, profile, prepared, sealed)
    assert (initial == data["later_logical_sha256"]) is sealed
    if sealed:
        teardown(prepared, fingerprint)
    assert read(old) == profile and rows(old) == initial
    return dict(initial=profile, initial_logical_sha256=initial, old_copy_after_both_writes=read(old), **data)


def main():
    cli = parser(("wal-control", "wal-sealed", "copies-control", "copies-sealed"))
    cli.add_argument("--donor", required=True, type=Path, help="Verified forward run directory")
    cli.add_argument("--donor-pin", required=True, help="Expected full SHA of the forward run")
    args = cli.parse_args()
    assert not args.output.resolve().is_relative_to(args.donor.resolve())
    info = start(args)
    actual, template = verified_image(args.donor, args.donor_pin, info)
    reference = actual["input"]
    sealed = args.mode.endswith("-sealed")
    operation = wal if args.mode.startswith("wal-") else copies
    with TemporaryDirectory(dir=args.output) as sandbox:
        path = Path(sandbox) / "input.db"
        with template.open("rb") as source, path.open("xb") as target:
            shutil.copyfileobj(source, target)
        assert digest(path) == reference["sha256"] and describe(path) == reference
        initial = usage()
        begin = time.monotonic()
        result = operation(path, reference, sealed)
        elapsed = time.monotonic() - begin
        final = usage()
    assert digest(template) == reference["sha256"]
    finish(info)
    info.update(
        donor=actual["label"],
        donor_sha=actual["source"],
        input_sha256=reference["sha256"],
        wall_s=elapsed,
        process=cost(initial[0], final[0]),
        children=cost(initial[1], final[1]),
        finished_utc=timestamp(),
        **result,
    )
    save(args.output / "result.json", info)
    print(args.mode, "OK", elapsed)


if __name__ == "__main__":
    main()
