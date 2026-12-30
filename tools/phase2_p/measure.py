"""Linux Portable #2483. Run this script from each pinned checkout with PYTHONPATH=src:."""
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

ROOT = Path(sys.argv[2]).resolve()
CLOCK = time.perf_counter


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


def medium():
    """Fork a disposable copy of a real FAX run (ordinal 65), never the fixture itself."""
    import sqlite3

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2 import portable as api
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    source = ROOT / "two.sqlite"
    with (
        closing(sqlite3.connect((ROOT / "fax.sqlite").as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(source)) as dst,
    ):
        src.backup(dst)
    plan = api.preview_full_export(source)
    run = plan["run_id"]
    with closing(L5Store(source, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, plan["primary_branch_id"])) as rt:
            rt.fork("alternate", "review-fork", display_name="Alternate")
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        store.db.execute("PRAGMA journal_mode=DELETE")
    before = identity(source)
    plan = api.preview_full_export(source)
    target = ROOT / "medium.zip"
    receipt, _ = api.export_full_archive(source, target, expected_branch_heads=plan["expected_branch_heads"],
                                         expected_archive_digest=plan["archive_digest"])
    assert receipt == plan and sha(target) == plan["archive_digest"] and identity(source) == before
    (ROOT / "medium.json").write_text(json.dumps(plan))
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
    if task in ("export", "audit"):
        source = ROOT / {"medium": "two.sqlite", "full": "w52/10.sqlite"}[name]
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
    else:
        receipt = standalone.import_standalone_archive(archive, target, expected_archive_digest=before[-1])
        assert receipt["archive_digest"] == before[-1]
    wall, cpu = CLOCK() - start, (ns() - cpu) / 1e9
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
    if task == "import":
        check = _probe(target, preview["run_id"], preview["primary_branch_id"])
        assert [check["head"], check["head_root"]] == preview["expected_branch_heads"][preview["primary_branch_id"]]
        result["open_s"] = check["cold_open_ms"] / 1000
        result["open_cpu_s"] = check["cold_open_cpu_ms"] / 1000
        result["proof"] = proof(target, preview)
        if name in ("full", "medium"):
            source = ROOT / ("two.sqlite" if name == "medium" else "w52/10.sqlite")
            original = identity(source)
            assert result["proof"] == proof(source, preview)
            assert identity(source) == original
    assert identity(archive) == before
    assert not list(target.parent.glob("*gen2-*"))
    print(json.dumps(result))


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


def sample(pid):
    todo, seen = [pid], set()
    rss = pss = read = write = 0
    while todo:
        current = todo.pop()
        if current in seen:
            continue
        seen.add(current)
        base = Path("/proc") / str(current)
        try:
            for task in (base / "task").iterdir():
                todo.extend((task / "children").read_text().split())
            rollup = (base / "smaps_rollup").read_text().splitlines()
            if not rollup:
                continue
            memory = dict(line.split(":", 1) for line in rollup[1:])
            rss += int(memory["Rss"].split()[0])
            pss += int(memory["Pss"].split()[0])
            io = dict(line.split(":") for line in (base / "io").read_text().splitlines())
            read += int(io["read_bytes"])
            write += int(io["write_bytes"])
        except (ProcessLookupError, FileNotFoundError):
            continue
    return rss, pss, read, write, len(seen)


def run(arm, name, task):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=arm, text=True).strip()
    with TemporaryDirectory(dir=ROOT) as temp:
        command = [sys.executable, str(Path(__file__).resolve()), task, str(ROOT), name]
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True, cwd=arm,
                              env={**os.environ, "TMPDIR": temp}) as child:
            peak = [0] * 6
            while child.poll() is None:
                values = sample(str(child.pid))
                try:
                    disk = sum(p.stat().st_size for p in Path(temp).rglob("*") if p.is_file())
                except FileNotFoundError:
                    disk = 0
                peak = list(map(max, peak, (*values, disk)))
                time.sleep(0.025)
            output, _ = child.communicate()
            if child.returncode:
                raise RuntimeError((arm, name, task, child.returncode))
        result = json.loads(output)
        result.update(zip(("rss_kib", "pss_kib", "read_bytes", "write_bytes", "processes", "disk_bytes"), peak, strict=True))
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
    elif action == "medium":
        medium()
    elif action == "compare":
        compare(sys.argv[5:], sys.argv[3], sys.argv[4])
    elif action in ("verify", "import", "audit", "export"):
        measure(sys.argv[3], action)
