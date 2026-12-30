"""Portable #2483 measurements on Linux. Laboratory only.

Use CPython 3.11 with the fast-ci-linux.lock.txt dependencies. In each
checkout build the canonical module with python -I tools/build_gen2_canonical.py
and check it with --check. Run serially. Use absolute paths to the checkouts
B, P, Z, C, CP from results.json and this folder (script). From C run

    export PYTHONPATH=src:. PYTHONHASHSEED=0 SQUASH_COMPILED_CANONICAL=off
    export SQUASH_GEN2_PROFILE=fast
    data=$(mktemp -d)/inputs
    python "$script/measure.py" prepare "$data"
    python -m tools.bench_fax_v03_full_season --target-ordinal 65 --db "$data/fax.sqlite" \\
        --json-out "$data/fax.json"
    python "$script/measure.py" medium "$data"
    python "$script/measure.py" active "$data"
    python "$script/measure.py" compare "$data" active verify "$C" "$CP" "$CP" "$C"
    python "$script/measure.py" compare "$data" active import "$C" "$CP" "$CP" "$C"
    python "$script/measure.py" compare "$data" active audit "$B" "$P" "$P" "$B"
    python "$script/measure.py" compare "$data" active export "$B" "$Z" "$Z" "$B"
    python "$script/measure.py" retain "$data" active "$CP"
    (cd "$CP" && python "$script/stage_trial.py" "$data/full.zip")
    python "$script/measure.py" confirm "$data" active "$CP"

For small transfers replace active/import with custom/import, compact/import
or single/verify. Repeat in reversed order. Never regenerate between arms.
Archive digests identify individual fixtures. A fresh career can have a
different identity. Use normal Python with assertions enabled for every run.
"""
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

if not __debug__:
    raise RuntimeError("The measurement requires Python assertions")

ROOT = Path(sys.argv[2]).resolve()
CLOCK = time.perf_counter
SOURCES = {"medium": "two.sqlite", "active": "active.sqlite", "full": "w52/10.sqlite"}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def identity(path):
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, sha(path)


def prepare():
    from tools.make_gen2_recovery_depth import generate

    ROOT.mkdir()
    generate(ROOT / "w52", players=72, last=10)
    export()


def export():
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import portable as api
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tools.bench_gen2_portable_archive import build_benchmark_career

    source = ROOT / "w52/10.sqlite"
    plan = api.preview_full_export(source)
    primary = plan["primary_branch_id"]
    if len(plan["branches"]) == 1:
        with closing(L5Store(source, run_id=plan["run_id"])) as store:
            with closing(L5Runtime.open(store, plan["run_id"], primary)) as rt:
                rt.fork("alternate", "review-fork", display_name="Alternate")
            store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            store.db.execute("PRAGMA journal_mode=DELETE")
    try:
        api.preview_compact_snapshot(source)
    except api.PortableArchiveError as exc:
        assert exc.code == "compact_snapshot_requires_saved_ancestry"
    else:
        raise AssertionError("Expected unsupported portfolio")
    small = ROOT / "cup"
    small.mkdir()
    cup = build_benchmark_career(small, seasons=1, population=24)
    for name, path, preview, write, kwargs in [
        ("full", source, api.preview_full_export, api.export_full_archive, {}),
        ("custom", source, api.preview_custom_export, api.export_custom_archive,
         {"selected_branch_ids": ["alternate"]}),
        ("single", source, api.preview_custom_export, api.export_custom_archive,
         {"selected_branch_ids": [primary]}),
        ("compact", cup["db_path"], api.preview_compact_snapshot, api.export_compact_snapshot,
         {"branch_id": "fork-alt-a"}),
    ]:
        before = identity(path)
        plan = preview(path, **kwargs)
        out = ROOT / (name + ".zip")
        result, buffer = write(path, out, **kwargs, expected_branch_heads=plan["expected_branch_heads"],
                               expected_archive_digest=plan["archive_digest"])
        assert result == plan and buffer is None and sha(out) == plan["archive_digest"]
        assert before == identity(path)
        if name == "compact":
            assert plan["revision_count"] == 1 and not plan["compact_source"]["includes_prior_saved_revisions"]
        (ROOT / (name + ".json")).write_text(json.dumps(plan))
        print(name, out.stat().st_size, len(plan["branches"]), plan["revision_count"], sha(out), flush=True)


def medium(active):
    """Fork a disposable copy of a real FAX run (ordinal 65), never the fixture itself."""
    import sqlite3

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import portable as api
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    source = ROOT / ("active.sqlite" if active else "two.sqlite")
    name = "active" if active else "medium"
    with (
        closing(sqlite3.connect((ROOT / "fax.sqlite").as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(source)) as dst,
    ):
        src.backup(dst)
    plan = api.preview_full_export(source)
    run = plan["run_id"]
    with closing(L5Store(source, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, plan["primary_branch_id"])) as rt:
            if active:
                assert rt.head_id == "rev-000104"
                rt.restore("rev-000103", "review-restore")
            rt.fork("alternate", "review-fork", display_name="Alternate")
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        store.db.execute("PRAGMA journal_mode=DELETE")
    before = identity(source)
    plan = api.preview_full_export(source)
    target = ROOT / (name + ".zip")
    receipt, _ = api.export_full_archive(source, target, expected_branch_heads=plan["expected_branch_heads"],
                                         expected_archive_digest=plan["archive_digest"])
    assert receipt == plan and sha(target) == plan["archive_digest"] and identity(source) == before
    (ROOT / (name + ".json")).write_text(json.dumps(plan))
    print(target.stat().st_size, sha(target))


def ns():
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time_ns() + int((children.ru_utime + children.ru_stime) * 1e9)


def measure(name, task):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.portable import archive_reader, staging, standalone
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tools.gen2_portable_cold_probe import _probe

    archive = ROOT / (name + ".zip")
    preview = json.loads((ROOT / (name + ".json")).read_text())
    before = identity(archive)
    assert before[-1] == preview["archive_digest"]
    phases, audits, reused = {}, [], []

    def watch(owner, function):
        operation = getattr(owner, function)

        def call(*args, **kwargs):
            if function == "_decode_cp":
                received = getattr(args[0], "decoded_before", None)
                reused.append(len(received[0]) if received else 0)
            start = CLOCK()
            value = operation(*args, **kwargs)
            phases[function] = phases.get(function, 0) + CLOCK() - start
            if function == "audit_checkpoint":
                audits.append(value)
            return value

        setattr(owner, function, call)

    for owner, function in (
        (archive_reader, "digest_archive_stream"), (staging, "_stage_sqlite_from_zip"),
        (staging, "_verify_staged_runtime"), (staging, "audit_checkpoint"),
        (L5Store, "authenticated_lineage"), (L5Runtime, "_decode_cp"),
        (standalone, "_publish_fresh_file"), (standalone, "sync_path"),
    ):
        watch(owner, function)
    target = Path(os.environ["TMPDIR"]) / "installed.sqlite"
    confirmation = task in ("double", "sealed")
    if confirmation:
        import stage_trial

        # Confirmation rehashes the original without reopening the ZIP.
        watch(stage_trial, "digest_archive_stream")

    extra = {}
    if task in ("export", "audit"):
        source = ROOT / SOURCES[name]
        original = identity(source)
    start, cpu = CLOCK(), ns()
    if task == "export":
        out = target.with_suffix(".zip")
        receipt, _ = standalone.export_full_archive(
            source, out, expected_branch_heads=preview["expected_branch_heads"],
            expected_archive_digest=before[-1],
        )
        assert receipt == preview
    elif task == "audit":
        run = preview["run_id"]
        with closing(L5Store.inspection_reader(str(source), run, original[:2])) as store:
            for branch, head in preview["expected_branch_heads"].items():
                store.authenticated_lineage(run, branch, expected_head=head)
                staging.audit_checkpoint(store, run, *head)
    elif task == "verify":
        assert standalone.validate_archive_file(archive) == preview
    elif task == "sealed":
        with stage_trial.preview(archive) as (confirm, fd, digest, manifest):
            assert digest == before[-1]
            assert standalone.preview_dict(manifest, archive_digest=digest, archive_size_bytes=before[2]) == preview
            # Not mapped. The memfd is additional shmem, absent from process PSS.
            extra["sealed_bytes"] = os.fstat(fd.fileno()).st_size
            extra["preview_s"] = CLOCK() - start
            confirm(target, digest)
        assert fd.closed and target.stat().st_size == extra["sealed_bytes"]
    else:
        if task == "double":
            assert standalone.validate_archive_file(archive) == preview
            extra.update(preview_s=CLOCK() - start, sealed_bytes=0)
        receipt = standalone.import_standalone_archive(archive, target, expected_archive_digest=before[-1])
        assert receipt["archive_digest"] == before[-1]
    wall, cpu = CLOCK() - start, (ns() - cpu) / 1e9
    if confirmation:
        extra.update(confirm_s=wall - extra["preview_s"], passes=2 if task == "double" else 1)
        assert list(target.parent.iterdir()) == [target]
        assert audits == audits[:len(preview["branches"])] * extra["passes"]
        audits = audits[:len(preview["branches"])]
    if task in ("export", "audit"):
        assert identity(source) == original
    if task == "export":
        assert sha(out) == before[-1]
    else:
        assert len(audits) == len(preview["branches"])
        assert [a["revision_id"] for a in audits] == [b["head_revision_id"] for b in preview["branches"]]
    result = {
        "wall": wall, "cpu": cpu, "phases": phases.copy(), "borrowed": reused.copy(), "audits": audits,
        "sha": before[-1], "size": before[2], "branches": len(preview["branches"]),
    }
    result.update(extra)
    if task == "import" or confirmation:
        check = _probe(target, preview["run_id"], preview["primary_branch_id"])
        assert [check["head"], check["head_root"]] == preview["expected_branch_heads"][preview["primary_branch_id"]]
        result["open_s"] = check["cold_open_ms"] / 1000
        result["open_cpu_s"] = check["cold_open_cpu_ms"] / 1000
        result["proof"] = proof(target, preview)
        if name in SOURCES:
            source = ROOT / SOURCES[name]
            original = identity(source)
            assert result["proof"] == proof(source, preview)
            assert identity(source) == original
    assert identity(archive) == before
    assert not list(target.parent.glob("*gen2-*"))
    report(result)


def proof(path, preview):
    """Cover ordered Saved chains, every referenced checkpoint event and its complete log."""
    from beta_engine.experiment_gen2.l2 import CP_KEY
    from beta_engine.experiment_gen2.l5store import L5Store

    h = hashlib.sha256()
    run = preview["run_id"]
    info = path.stat()
    with closing(L5Store.inspection_reader(str(path), run, (info.st_dev, info.st_ino))) as store:
        for branch, head in preview["expected_branch_heads"].items():
            chain = store.authenticated_lineage(run, branch, expected_head=head)
            for rid, root, header in chain:
                h.update(json.dumps([rid, root, header], sort_keys=True).encode())
            cp = store.get_json(chain[0][2]["components"][CP_KEY])
            for digest, raw in store.iter_utf8_bytes(cp["seqs"]["cp.events"]["window"]):
                h.update(digest.encode())
                h.update(raw)
        for digest, body in store.db.execute("SELECT digest, body FROM l5_blobs ORDER BY digest"):
            h.update(digest.encode())
            h.update(hashlib.sha256(body).digest())
    return h.hexdigest()


def report(result):
    # This process and its reaped helpers. Never sum child counters twice.
    io = dict(line.split(":") for line in Path("/proc/self/io").read_text().splitlines())
    result.update({k: int(io[k]) for k in ("read_bytes", "write_bytes", "rchar", "wchar")})
    result["worker_peak_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(result))


def sample(pid):
    # Some Linux kernels lack /proc/.../task/.../children. Give the
    # measured process its own session and follow its descendants by SID.
    rss = pss = count = 0
    for base in Path("/proc").glob("[0-9]*"):
        try:
            if (base / "stat").read_text().rsplit(") ", 1)[1].split()[3] != pid:
                continue
            count += 1
            rollup = (base / "smaps_rollup").read_text().splitlines()
            if not rollup:
                continue
            memory = dict(line.split(":", 1) for line in rollup[1:])
            rss += int(memory["Rss"].split()[0])
            pss += int(memory["Pss"].split()[0])
        except (ProcessLookupError, FileNotFoundError, PermissionError):
            # A process can exit between stat and smaps_rollup.
            continue
    return rss, pss, count


def first_open(name, keep):
    """Lab observer only: keep primary models in this process across a real import."""
    import gc

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import strict_events
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.portable import import_standalone_archive
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tools.gen2_portable_cold_probe import (
        require_clean_checkpoint,
        require_current_saved_head,
    )

    archive = ROOT / (name + ".zip")
    preview = json.loads((ROOT / (name + ".json")).read_text())
    target = Path(os.environ["TMPDIR"]) / "installed.sqlite"
    primary, run = preview["primary_branch_id"], preview["run_id"]
    head = tuple(preview["expected_branch_heads"][primary])
    assert preview["branches"][-1]["branch_id"] == primary
    assert sha(archive) == preview["archive_digest"]
    close = L5Runtime.close
    events = None

    def observe(rt):
        nonlocal events
        if keep and rt.pointer_id == primary and (rt.head_id, rt.head_root) == head:
            events = strict_events.events_of(rt)
        return close(rt)

    # No production hook. The observer executes only in an isolated single-use worker.
    L5Runtime.close = observe
    try:
        receipt = import_standalone_archive(archive, target, expected_archive_digest=preview["archive_digest"])
    finally:
        L5Runtime.close = close
    assert receipt["run_id"] == run and bool(events) == keep
    gc.collect()
    held = sample(str(os.getpid()))[1]
    count = len(events[0]) if events else 0
    start, cpu = CLOCK(), ns()
    with closing(L5Store(target, run_id=run)) as store:
        store.authenticated_lineage(run, primary, expected_head=head)
        with closing(L5Runtime.open(store, run, primary, pointer=primary, semantic=True, decoded=events)) as rt:
            events = None
            opened = CLOCK() - start
            checkpoint = audit_checkpoint(store, run, *head)
            require_clean_checkpoint(rt, primary, head, checkpoint)
            require_current_saved_head(store, run, primary, head)
            assert rt.head_root == head[1]
    elapsed, cpu = CLOCK() - start, (ns() - cpu) / 1e9
    return {"wall": elapsed, "cpu": cpu, "open_s": opened, "held_pss_kib": held, "events": count,
            "audits": [checkpoint], "sha": receipt["archive_digest"]}


def run(arm, name, task):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=arm, text=True).strip()
    with TemporaryDirectory(dir=ROOT) as temp:
        command = [sys.executable, str(Path(__file__).resolve()), task, str(ROOT), name]
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True, cwd=arm, start_new_session=True,
                              env={**os.environ, "TMPDIR": temp}) as child:
            peak = [0] * 4
            while child.poll() is None:
                values = sample(str(child.pid))
                try:
                    disk = sum(p.stat().st_size for p in Path(temp).rglob("*") if p.is_file())
                except FileNotFoundError:
                    disk = 0
                peak = list(map(max, peak, (*values, disk)))
                time.sleep(0.075)
            output, _ = child.communicate()
            if child.returncode:
                raise RuntimeError((arm, name, task, child.returncode))
        assert peak[0] >= peak[1] > 0, peak
        result = json.loads(output)
        result.update(zip(("rss_kib", "pss_kib", "processes", "disk_bytes"), peak, strict=True))
        result.update(sha_commit=head, task=task, name=name, profile=os.environ.get("SQUASH_GEN2_PROFILE"))
        print(json.dumps(result), flush=True)
        return result


def compare(arms, name, task):
    rows = [run(arm, name, task) for arm in arms]
    for key in ("sha", "proof", "audits"):
        assert all(row.get(key) == rows[0].get(key) for row in rows), key


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "prepare":
        prepare()
    elif action in ("medium", "active"):
        medium(action == "active")
    elif action == "confirm":
        rows = [run(sys.argv[4], sys.argv[3], op) for op in ("double", "sealed", "sealed", "double")]
        for key in ("sha", "proof", "audits"):
            assert all(row[key] == rows[0][key] for row in rows)
    elif action == "retain":
        rows = [run(sys.argv[4], sys.argv[3], op) for op in ("cold", "lend", "lend", "cold")]
        assert all(row["audits"] == rows[0]["audits"] for row in rows)
    elif action in ("cold", "lend"):
        report(first_open(sys.argv[3], action == "lend"))
    elif action == "compare":
        compare(sys.argv[5:], sys.argv[3], sys.argv[4])
    elif action in ("verify", "import", "audit", "export", "double", "sealed"):
        measure(sys.argv[3], action)
