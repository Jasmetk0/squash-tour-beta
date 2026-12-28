"""End-to-end multi-season, multi-branch acceptance for Gen II Portable Careers (Full, Custom & Compact)."""

from __future__ import annotations

import shutil
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable import (
    COMPACT_SNAPSHOT_FORMAT,
    COMPACT_SNAPSHOT_SCOPE,
    CUSTOM_ARCHIVE_FORMAT,
    CUSTOM_ARCHIVE_SCOPE,
    FULL_ARCHIVE_FORMAT,
    FULL_ARCHIVE_SCOPE,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    import_standalone_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
    validate_archive_file,
)
from tests.support.gen2_portable_support import (
    backup_sqlite,
    cold_reopen_inspect_and_continue,
    file_sha256,
    run_replay_audit,
)
from tools import bench_gen2_portable_archive as benchmark
from tools.bench_gen2_portable_archive import build_benchmark_career

pytestmark = pytest.mark.pr_critical


def _export_all_three_scopes(src_db: Path, primary: str, out_dir: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    full_prev = preview_full_export(src_db)
    assert full_prev["format"] == FULL_ARCHIVE_FORMAT and len(full_prev["branches"]) == 4
    full_path = out_dir / "career-full.sqg2"
    export_full_archive(
        src_db,
        full_path,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )

    custom_prev = preview_custom_export(src_db, selected_branch_ids=["fork-alt-a2"])
    assert custom_prev["format"] == CUSTOM_ARCHIVE_FORMAT and custom_prev["omitted_branch_ids"] == ["fork-alt-b"]
    custom_path = out_dir / "career-custom.sqg2"
    export_custom_archive(
        src_db,
        custom_path,
        selected_branch_ids=["fork-alt-a2"],
        expected_branch_heads=custom_prev["expected_branch_heads"],
        expected_archive_digest=custom_prev["archive_digest"],
    )

    compact_prev = preview_compact_snapshot(src_db, branch_id=primary)
    assert compact_prev["format"] == COMPACT_SNAPSHOT_FORMAT and compact_prev["revision_count"] == 1
    assert compact_prev["compact_source"]["dropped_revision_count"] >= 10
    assert compact_prev["archive_size_bytes"] < full_prev["archive_size_bytes"]
    compact_path = out_dir / "career-compact.sqg2"
    export_compact_snapshot(
        src_db,
        compact_path,
        branch_id=primary,
        expected_branch_heads=compact_prev["expected_branch_heads"],
        expected_archive_digest=compact_prev["archive_digest"],
    )
    return {"full": (full_path, full_prev), "custom": (custom_path, custom_prev), "compact": (compact_path, compact_prev)}


def _assert_clean_storage_health(db_path: Path, run_id: str) -> None:
    health = inspect_l5_storage(db_path, integrity="full", verify_blobs=True, run_id=run_id)
    assert health["integrity"]["ok"] is True
    assert health["blobs"]["corrupt_count"] == 0
    assert health["blobs"]["missing_ref_count"] == 0
    assert health["blobs"]["unreferenced_blobs"] == 0


def _assert_bit_for_bit_parity(actual: dict[str, Any], reference: dict[str, Any], *, expected_season: int) -> None:
    assert actual["before_season_index"] == expected_season
    for key in (
        "before_sealed_transitions",
        "before_sealed_rankings",
        "before_tour_fp",
        "before_cp_fp",
        "saved_root",
        "after_tour_fp",
        "after_cp_fp",
        "after_ranking_rows",
        "after_players",
    ):
        assert actual[key] == reference[key]


def _check_independent_continuation(directory, export, branch, reference, *, compact=False):
    """Compare the same archive and command with and without a new local Run identity."""
    path, preview = export
    target = directory / f"copy-{path.stem}.sqlite"
    receipt = import_standalone_archive(
        path, target, mode="independent_copy", expected_archive_digest=preview["archive_digest"],
    )
    assert receipt["run_id"] != preview["run_id"]
    assert receipt["sporting_run_id"] == preview["run_id"]
    provenance = receipt["independent_copy_provenance"]
    assert provenance["source_archive_digest"] == preview["archive_digest"]
    assert provenance["source_branch_heads"] == preview["expected_branch_heads"]
    report = cold_reopen_inspect_and_continue(
        target, receipt["sporting_run_id"], branch,
        continue_rev_id=reference["saved_head"], expect_compact=compact,
    )
    # Compare every deterministic field, including the Saved root and both replay reports.
    # Compact is compared only with the same compact base, never the Full parent.
    assert report == reference
    after = preview_full_export(target)
    assert after["run_id"] == receipt["run_id"]
    assert after["sporting_run_id"] == receipt["sporting_run_id"]
    assert after["independent_copy_provenance"] == provenance
    expected = dict(preview["expected_branch_heads"])
    expected[branch] = [report["saved_head"], report["saved_root"]]
    assert after["expected_branch_heads"] == expected


def _check_rejected_journal(path, run_id, branch, expected_head):
    import sqlite3
    import subprocess

    # Only the disposable SQLite backup carries this interrupted journal.
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "INSERT INTO l5_drafts(branch_id, seq, base_root, parent_link, link, body) VALUES (?, ?, ?, ?, ?, ?)",
            (branch, 1, "wrong-base", "parent", "link", b"{}"),
        )
    with pytest.raises(subprocess.CalledProcessError) as failure:
        benchmark._cold_open_subprocess(path, run_id, branch)
    assert "Cold read found a Working Draft journal" in failure.value.stderr
    info = path.stat()
    with closing(L5Store.inspection_reader(str(path), run_id, (info.st_dev, info.st_ino))) as store:
        assert list(store.branch_head(run_id, branch)) == expected_head
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 1


def _check_cold_totals(cold):
    phases = cold["cold_open_phases"]
    assert set(phases) == {"configure_and_import", "store_and_header", "semantic_open", "checkpoint_audit"}
    for clock, total in (("wall_ns", "cold_open_ms"), ("cpu_ns", "cold_open_cpu_ms")):
        durations = [phase[clock] for phase in phases.values()]
        assert all(type(value) is int and value >= 0 for value in durations)
        assert round(sum(durations) / 1_000_000, 2) == cold[total]


def test_benchmark_cold_phases_do_not_overlap_or_assume_single_thread_cpu():
    from tools.gen2_portable_cold_probe import _ColdReadTimeline

    phases = _ColdReadTimeline(
        start=(100, 8), configured=(120, 10), located=(124, 10), opened=(127, 24), audited=(143, 25),
    ).breakdown()
    assert phases == {
        "configure_and_import": {"wall_ns": 20, "cpu_ns": 2},
        "store_and_header": {"wall_ns": 4, "cpu_ns": 0},
        "semantic_open": {"wall_ns": 3, "cpu_ns": 14},
        "checkpoint_audit": {"wall_ns": 16, "cpu_ns": 1},
    }


def test_benchmark_timing_excludes_collection_and_propagates_failures(monkeypatch):
    from types import SimpleNamespace

    stamps = iter([(11, 3), (30, 7), (100, 24)])
    events = []

    def clock():
        events.append("sample")
        return next(stamps)

    def operation(*, value):
        events.append("call")
        if value is None:
            raise OSError("interrupted")
        return value

    monkeypatch.setattr(benchmark, "gc", SimpleNamespace(collect=lambda: events.append("gc")))
    monkeypatch.setattr(benchmark, "sample", clock)
    assert benchmark._timed(operation, value=9) == (9, {"wall_ns": 19, "cpu_ns": 4})
    assert events == ["gc", "sample", "call", "sample"]
    with pytest.raises(OSError, match="interrupted"):
        benchmark._timed(operation, value=None)
    assert events[-3:] == ["gc", "sample", "call"]


def test_multi_season_multi_branch_8_step_e2e_acceptance_for_all_three_scopes(tmp_path):
    """Real multi-season, multi-branch 8-step E2E acceptance across Full, Custom & Compact archives."""
    src_dir = tmp_path / "original-install"
    src_dir.mkdir()
    meta = build_benchmark_career(src_dir, seasons=2, weeks_per_season=4, population=16)
    src_db, run_id, primary = meta["db_path"], meta["run_id"], meta["primary_branch_id"]
    assert meta["source_branches"] == 4 and meta["source_revisions"] >= 20
    assert meta["seasons_completed"] == 2

    ref_primary_db = backup_sqlite(src_db, tmp_path / "reference-primary.sqlite")
    ref_fork_db = backup_sqlite(src_db, tmp_path / "reference-fork.sqlite")

    archives_dir = tmp_path / "archives"
    archives_dir.mkdir()
    exported = _export_all_three_scopes(src_db, primary, archives_dir)
    benchmark._require_preview_scope(meta, "full_run", primary, exported["full"][1])
    benchmark._require_preview_scope(meta, "custom_branches", "fork-alt-a2", exported["custom"][1])
    benchmark._require_preview_scope(meta, "compact_snapshot", primary, exported["compact"][1])

    # Destroy source directory to prove 100% independence.
    shutil.rmtree(src_dir)
    assert not src_db.exists()

    targets: dict[str, Path] = {}
    for scope, (arch_path, prev) in exported.items():
        assert validate_archive_file(arch_path) == prev
        dst = tmp_path / f"target-{scope}" / "imported.sqlite"
        receipt = import_standalone_archive(arch_path, dst, expected_archive_digest=prev["archive_digest"])
        target = "fork-alt-a2" if scope == "custom" else primary
        info = dst.stat()
        with closing(L5Store.inspection_reader(str(dst), run_id, (info.st_dev, info.st_ino))) as store:
            revision, root = store.branch_head(run_id, target)
            benchmark._require_restored_scope(prev, receipt, target, {"head": revision, "head_root": root})
        _assert_clean_storage_health(dst, run_id)
        targets[scope] = dst

    # The nested fork has a different pointer from its inherited sporting owner.
    cold = benchmark._cold_open_subprocess(targets["custom"], run_id, "fork-alt-a2")
    assert [cold["head"], cold["head_root"]] == exported["custom"][1]["expected_branch_heads"]["fork-alt-a2"]
    _check_cold_totals(cold)
    _check_rejected_journal(
        backup_sqlite(targets["custom"], tmp_path / "rejected-journal.sqlite"),
        run_id, "fork-alt-a2", exported["custom"][1]["expected_branch_heads"]["fork-alt-a2"],
    )

    ref_prim = cold_reopen_inspect_and_continue(ref_primary_db, run_id, primary, continue_rev_id="e2e-cont-p1")
    full_prim = cold_reopen_inspect_and_continue(targets["full"], run_id, primary, continue_rev_id="e2e-cont-p1")
    compact_prim = cold_reopen_inspect_and_continue(
        targets["compact"], run_id, primary, continue_rev_id="e2e-cont-p1", expect_compact=True
    )

    assert full_prim["before_sealed_transitions"] > 0 and full_prim["before_sealed_rankings"] > 0
    _assert_bit_for_bit_parity(full_prim, ref_prim, expected_season=2)
    assert full_prim["cp_audit_events"] == ref_prim["cp_audit_events"]

    with closing(L5Store(targets["full"], run_id=run_id)) as store:
        for bid in ("fork-alt-a", "fork-alt-a2", "fork-alt-b"):
            rep = run_replay_audit(store, run_id, bid, from_anchor=False)
            head = store.branch_head(run_id, bid)
            assert rep["anchor"] == "not-used" and rep["head"] == head[0]
            audit_checkpoint(store, run_id, *head)

    for key in (
        "before_season_index",
        "before_sealed_transitions",
        "before_sealed_rankings",
        "before_hot_rollovers",
        "before_tour_fp",
        "before_cp_fp",
        "cp_audit_events",
        "after_week",
        "after_ranking_rows",
        "after_players",
    ):
        assert compact_prim[key] == ref_prim[key]

    ref_fork = cold_reopen_inspect_and_continue(ref_fork_db, run_id, "fork-alt-a2", continue_rev_id="e2e-cont-f1")
    custom_fork = cold_reopen_inspect_and_continue(targets["custom"], run_id, "fork-alt-a2", continue_rev_id="e2e-cont-f1")
    _assert_bit_for_bit_parity(custom_fork, ref_fork, expected_season=1)

    _check_independent_continuation(tmp_path, exported["full"], primary, full_prim)
    _check_independent_continuation(tmp_path, exported["custom"], "fork-alt-a2", custom_fork)
    _check_independent_continuation(tmp_path, exported["compact"], primary, compact_prim, compact=True)


@pytest.mark.parametrize("receipt_change, cold_change, reason", [
    ({"run_id": "unrelated"}, {}, "run_id"),
    ({"archive_digest": "b" * 64}, {}, "archive_digest"),
    ({"archive_size_bytes": 4}, {}, "archive_size_bytes"),
    ({"primary_branch_id": "child"}, {}, "primary_branch_id"),
    ({"viewer_branch_id": "primary"}, {}, "viewer_branch_id"),
    ({"sporting_run_id": "foreign"}, {}, "sporting_run_id"),
    ({"mode": "independent_copy"}, {}, "import mode"),
    ({"archive_size_bytes": 4096.0}, {}, "archive_size_bytes"),
    ({"revision_count": 3.0}, {}, "revision_count"),
    ({"blob_count": 5.0}, {}, "blob_count"),
    ({"revision_count": 1}, {}, "revision_count"),
    ({"blob_count": 0}, {}, "blob_count"),
    ({"restored_branch_ids": ["primary", "primary"]}, {}, "branch set"),
    ({}, {"head": "other"}, "branch HEAD"),
    ({}, {"head_root": "b" * 64}, "branch HEAD"),
])
def test_benchmark_rejects_unrelated_import_or_cold_reopen(receipt_change, cold_change, reason):
    common = {
        "run_id": "run", "archive_digest": "a" * 64, "archive_size_bytes": 4096,
        "primary_branch_id": "primary", "viewer_branch_id": "child", "revision_count": 3, "blob_count": 5,
    }
    heads = {"primary": ["one", "b" * 64], "child": ["two", "c" * 64]}
    preview = {**common, "expected_branch_heads": heads}
    receipt = {**common, "restored_branch_ids": ["child", "primary"], "mode": "new", "sporting_run_id": "run"}
    cold = {"head": "two", "head_root": "c" * 64}
    benchmark._require_restored_scope(preview, receipt, "child", cold)
    with pytest.raises(RuntimeError, match=reason):
        benchmark._require_restored_scope(preview, receipt | receipt_change, "child", cold | cold_change)


def test_benchmark_heap_probe_does_not_consume_a_foreign_trace_or_leak_after_failure(monkeypatch):
    from types import SimpleNamespace

    events = []
    probe = SimpleNamespace(
        is_tracing=lambda: True, start=lambda: events.append("start"), stop=lambda: events.append("stop"),
        get_traced_memory=lambda: (3, 10),
    )
    monkeypatch.setattr(benchmark, "tracemalloc", probe)
    with pytest.raises(RuntimeError, match="exclusive ownership"):
        benchmark._heap_peak(lambda: events.append("unexpected"))

    def unexpected_setup(*args, **kwargs):
        pytest.fail("benchmark started a career before checking external instrumentation")

    monkeypatch.setattr(benchmark, "build_benchmark_career", unexpected_setup)
    with pytest.raises(RuntimeError, match="uninstrumented"):
        benchmark.run_benchmark()
    assert events == []

    def interrupted():
        raise OSError("interrupted import")

    probe.is_tracing = lambda: False
    with pytest.raises(OSError, match="interrupted import"):
        benchmark._heap_peak(interrupted)
    assert events == ["start", "stop"]
    assert benchmark._heap_peak(lambda: events.append("retry")) == 10
    assert events == ["start", "stop", "start", "retry", "stop"]


@pytest.mark.parametrize("seasons, weeks", [(0, 4), (1, 2)])
def test_benchmark_rejects_impossible_workload_before_creation(tmp_path, seasons, weeks):
    with pytest.raises(ValueError, match="Benchmark requires"):
        build_benchmark_career(tmp_path, seasons=seasons, weeks_per_season=weeks)
    assert not list(tmp_path.iterdir())


def _fixture_preview(seasons=2):
    parents = {"primary": None, "fork-alt-a": "primary", "fork-alt-a2": "fork-alt-a"}
    if seasons >= 2:
        parents["fork-alt-b"] = "primary"
    heads = {bid: [f"rev-{bid}", "c" * 64] for bid in parents}
    meta = dict(run_id="run", primary_branch_id="primary", seasons_completed=seasons, source_heads=heads)
    branches = [
        dict(branch_id=bid, parent_branch_id=parent, role="included", head_revision_id=heads[bid][0],
             head_root=heads[bid][1]) for bid, parent in parents.items()
    ]
    preview = dict(run_id="run", primary_branch_id="primary", archive_size_bytes=4, archive_digest="a" * 64,
                   blob_count=1, revision_count=12, format=FULL_ARCHIVE_FORMAT, scope=FULL_ARCHIVE_SCOPE,
                   branches=branches,
                   expected_branch_heads={k: list(v) for k, v in heads.items()}, omitted_branch_ids=[])
    return meta, preview


@pytest.mark.parametrize("scope,target", [("custom_branches", "fork-alt-a2"), ("compact_snapshot", "primary")])
def test_benchmark_cannot_report_full_archive_as_narrower_scope(tmp_path, scope, target):
    meta, full = _fixture_preview()
    with pytest.raises(RuntimeError, match="format or scope"):
        benchmark._measure_scope(
            tmp_path, meta, scope_name=scope, target_branch=target, preview_fn=lambda: full,
            export_fn=lambda *_: pytest.fail("unrelated preview reached export"),
        )
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("seasons", [1, 2])
def test_benchmark_custom_requires_selected_tip_but_allows_truncated_ancestors(seasons):
    meta, preview = _fixture_preview(seasons)
    benchmark._require_preview_scope(meta, "full_run", "primary", preview)
    selected = "fork-alt-a2"
    branches = [row for row in preview["branches"] if row["branch_id"] != "fork-alt-b"]
    for row in branches:
        row["role"] = "selected" if row["branch_id"] == selected else "dependency"
    branches[0]["head_revision_id"] = "earlier"
    heads = {row["branch_id"]: [row["head_revision_id"], row["head_root"]] for row in branches}
    preview.update(format=CUSTOM_ARCHIVE_FORMAT, scope=CUSTOM_ARCHIVE_SCOPE, branches=branches,
                   omitted_branch_ids=["fork-alt-b"] if seasons >= 2 else [], expected_branch_heads=heads)
    benchmark._require_preview_scope(meta, "custom_branches", selected, preview)
    branches[-1]["head_root"] = "d" * 64
    heads[selected][1] = "d" * 64
    with pytest.raises(RuntimeError, match="selected branch"):
        benchmark._require_preview_scope(meta, "custom_branches", selected, preview)


def test_benchmark_compact_checks_origin_instead_of_synthetic_head():
    meta, preview = _fixture_preview()
    branch = dict(preview["branches"][0], role="selected", head_revision_id="compact-base", head_root="d" * 64)
    origin = dict(source_branch_id="primary", source_revision_id="rev-primary", source_root="c" * 64)
    preview.update(format=COMPACT_SNAPSHOT_FORMAT, scope=COMPACT_SNAPSHOT_SCOPE, branches=[branch],
                   compact_source=origin, revision_count=1,
                   omitted_branch_ids=["fork-alt-a", "fork-alt-a2", "fork-alt-b"],
                   expected_branch_heads={"primary": ["compact-base", "d" * 64]})
    benchmark._require_preview_scope(meta, "compact_snapshot", "primary", preview)
    origin["source_root"] = "e" * 64
    with pytest.raises(RuntimeError, match="compact origin"):
        benchmark._require_preview_scope(meta, "compact_snapshot", "primary", preview)


@pytest.mark.parametrize("failure,reason", [
    ("scope", "format or scope"), ("parent", "topology"), ("role", "topology"),
    ("omitted", "omitted branches"), ("duplicate", "topology"), ("source", "source HEADs"),
    ("heads", "inconsistent branch HEADs"),
])
def test_benchmark_rejects_mislabeled_or_incomplete_full_preview(failure, reason):
    meta, preview = _fixture_preview()
    branches = preview["branches"]
    if failure == "scope":
        preview["scope"] = CUSTOM_ARCHIVE_SCOPE
    elif failure == "parent":
        branches[2]["parent_branch_id"] = "primary"
    elif failure == "role":
        branches[2]["role"] = "dependency"
    elif failure == "omitted":
        preview["omitted_branch_ids"] = ["fork-alt-b"]
    elif failure == "duplicate":
        branches.append(branches[0])
    elif failure == "heads":
        preview["expected_branch_heads"]["fork-alt-a"][0] = "wrong"
    else:
        meta["source_heads"]["fork-alt-a"][1] = "e" * 64
    with pytest.raises(RuntimeError, match=reason):
        benchmark._require_preview_scope(meta, "full_run", "primary", preview)


@pytest.mark.parametrize("failure", ["export", "size", "validation"])
def test_benchmark_stops_before_import_on_inconsistent_export(tmp_path, monkeypatch, failure):
    meta, preview = _fixture_preview()
    unrelated = dict(preview, blob_count=2)

    def write(path, reviewed):
        path.write_bytes(b"abc" if failure == "size" else b"abcd")
        return (unrelated if failure == "export" else reviewed), None

    def unexpected_import(*args, **kwargs):
        pytest.fail("benchmark imported an unverified archive")

    monkeypatch.setattr(benchmark, "validate_archive_file", lambda path: unrelated)
    monkeypatch.setattr(benchmark, "import_standalone_archive", unexpected_import)
    with pytest.raises(RuntimeError, match="validation differs" if failure == "validation" else "export differs"):
        benchmark._measure_scope(
            tmp_path, meta, scope_name="full_run", preview_fn=lambda: preview,
            export_fn=write, target_branch="primary",
        )


def test_portable_hash_reads_archive_as_stream(tmp_path, monkeypatch):
    import hashlib

    path = tmp_path / "source.sqg2"
    payload = bytes(range(256)) * 2049
    path.write_bytes(payload)

    def unexpected_materialization(self):
        pytest.fail(f"Loaded the entire archive into memory: {self}")

    monkeypatch.setattr(Path, "read_bytes", unexpected_materialization)
    assert file_sha256(path) == hashlib.sha256(payload).hexdigest()


@pytest.mark.parametrize("change,reason", [
    ({"pointer_id": "ancestor"}, "branch HEAD"),
    ({"head_id": "another"}, "branch HEAD"),
    ({"head_root": "different"}, "branch HEAD"),
    ({"pending": ["transition"]}, "Working Draft"),
    ({"recovery": {"status": "rejected", "entries": 1}}, "Working Draft"),
    ({"recovery": {"status": "recovered", "entries": 1}}, "Working Draft"),
    ({"cp_fp": "different"}, "audited checkpoint"),
])
def test_cold_continuation_requires_clean_audited_fork(change, reason):
    from types import SimpleNamespace

    from tools.gen2_portable_cold_probe import require_clean_checkpoint

    rt = SimpleNamespace(
        branch_id="ancestor", pointer_id="fork", head_id="one", head_root="root",
        pending=[], recovery=None, cp_fp="fp",
    )
    checkpoint = {"revision_id": "one", "fingerprint": "fp"}
    require_clean_checkpoint(rt, "fork", ("one", "root"), checkpoint)
    with pytest.raises(RuntimeError, match=reason):
        require_clean_checkpoint(SimpleNamespace(**(vars(rt) | change)), "fork", ("one", "root"), checkpoint)


@pytest.mark.parametrize("anchor,revision,root,reason", [
    ("used", "one", "root", "Independent replay"),
    ("not-used", "two", "root", "Independent replay"),
    ("not-used", "one", "changed", "Branch HEAD"),
])
def test_continuation_refuses_unrelated_replay(monkeypatch, anchor, revision, root, reason):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2 import l5audit
    from tests.support.gen2_portable_continuation import _replay

    store = SimpleNamespace(branch_head=lambda run, pointer: ("one", root))

    def replay(source, run_id, branch_id, *, from_anchor):
        assert (source, run_id, branch_id, from_anchor) == (store, "run", "fork", False)
        return {"anchor": anchor, "head": revision}

    monkeypatch.setattr(l5audit, "replay_audit", replay)
    with pytest.raises(RuntimeError, match=reason):
        _replay(store, "run", "fork", ("one", "root"))


@pytest.mark.parametrize("change,reason", [("draft", "Working Draft"), ("restore", "Branch HEAD")])
def test_cold_check_sees_committed_fork_changes_beyond_the_open_snapshot(tmp_path, change, reason):
    from beta_engine.experiment_gen2.l5store import HEADER_L5, NATIVE_FORK_RESTORE
    from tools.gen2_portable_cold_probe import require_current_saved_head

    path = tmp_path / "cold-fork.sqlite"
    # Minimal SQLite branch metadata only. The E2E case above exercises full semantic verification.
    header = {
        "format": HEADER_L5, "run_id": "run", "branch_id": "fork", "sporting_branch_id": "owner",
        "revision_id": "first", "sequence": 1,
    }
    insert = "INSERT INTO l5_drafts VALUES (?, 1, 'base', 'parent', 'link', ?)"
    with closing(L5Store(path, create=True, run_id="run")) as writer:
        head = ("first", writer.put_revision(header))
        writer.move_branch("run", "fork", *head)
        writer.db.execute(insert, ("owner", b"{}"))
        with closing(writer.fresh_reader()) as reader:
            reader.db.execute("BEGIN")
            assert reader.branch_head("run", "fork") == head
            require_current_saved_head(reader, "run", "fork", head)
            if change == "draft":
                writer.db.execute(insert, ("fork", b"{}"))
            else:
                restored = dict(header, revision_id="restored", sequence=2, kind=NATIVE_FORK_RESTORE)
                writer.move_branch("run", "fork", "restored", writer.put_revision(restored), expected=head)
            # The original snapshot still agrees with the runtime even after the second connection commits.
            assert reader.branch_head("run", "fork") == head
            before = writer.branch_head("run", "fork")
            with pytest.raises(RuntimeError, match=reason):
                require_current_saved_head(reader, "run", "fork", head)
            assert reader.db.in_transaction and reader.db.total_changes == 0
            assert writer.branch_head("run", "fork") == before
            expected_drafts = 2 if change == "draft" else 1
            assert writer.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == expected_drafts


def test_benchmark_compact_import_uses_the_sporting_identity_and_exact_integer_counts():
    common = {
        "run_id": "local", "sporting_run_id": "original", "primary_branch_id": "primary",
        "viewer_branch_id": "primary", "archive_digest": "a" * 64, "archive_size_bytes": 512,
        "revision_count": 1, "blob_count": 1,
    }
    preview = {**common, "expected_branch_heads": {"primary": ["snapshot", "b" * 64]}}
    receipt = {**common, "restored_branch_ids": ["primary"], "mode": "new"}
    cold = {"head": "snapshot", "head_root": "b" * 64}
    benchmark._require_restored_scope(preview, receipt, "primary", cold)
    with pytest.raises(RuntimeError, match="sporting_run_id"):
        benchmark._require_restored_scope(preview, dict(receipt, sporting_run_id="local"), "primary", cold)
    for key in ("revision_count", "blob_count"):
        with pytest.raises(RuntimeError, match=key):
            benchmark._require_restored_scope(preview, receipt | {key: True}, "primary", cold)
        with pytest.raises(RuntimeError, match=key):
            benchmark._require_restored_scope(preview | {key: True}, receipt, "primary", cold)


@pytest.mark.parametrize("stage", ["preview", "export", "validation"])
def test_benchmark_rejects_numeric_aliases_before_import(tmp_path, monkeypatch, stage):
    meta, preview = _fixture_preview()
    malformed = dict(preview, blob_count=True)

    def write(path, reviewed):
        if stage == "preview":
            pytest.fail("invalid preview reached export")
        path.write_bytes(b"abcd")
        return (malformed if stage == "export" else reviewed), None

    def unexpected_import(*args, **kwargs):
        pytest.fail("invalid counts reached import")

    monkeypatch.setattr(benchmark, "validate_archive_file", lambda path: malformed)
    monkeypatch.setattr(benchmark, "import_standalone_archive", unexpected_import)
    with pytest.raises(RuntimeError, match="blob_count"):
        benchmark._measure_scope(
            tmp_path, meta, scope_name="full_run", target_branch="primary",
            preview_fn=lambda: malformed if stage == "preview" else preview, export_fn=write,
        )
