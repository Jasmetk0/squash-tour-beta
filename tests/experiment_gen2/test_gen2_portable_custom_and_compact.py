"""Gen II Portable Custom Export & Compact Snapshot: dependencies, pruning, parity & safety."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import COMPACT_SNAPSHOT_BASE, L5Store
from beta_engine.experiment_gen2.manual_history import ManualForkCommand, fork_header
from beta_engine.experiment_gen2.portable.archive_reader import _verify_scope, open_archive
from beta_engine.experiment_gen2.portable.snapshots import _collect_fork_dependencies, _compute_dependency_closure
from beta_engine.experiment_gen2.portable_archive import (
    COMPACT_SNAPSHOT_FORMAT,
    COMPACT_SNAPSHOT_SCOPE,
    CUSTOM_ARCHIVE_FORMAT,
    CUSTOM_ARCHIVE_SCOPE,
    PortableArchiveError,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    import_standalone_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
    validate_archive_file,
)
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario, RankedMain
from tests.support.gen2_native_qmain import published_professionals
from tests.support.gen2_portable_support import make_managed_registry as _make_registry
from tests.support.gen2_portable_support import run_replay_audit

pytestmark = pytest.mark.pr_critical


def _reject_scope(manifest, **changes):
    with pytest.raises(PortableArchiveError) as error:
        _verify_scope(manifest.model_copy(update=changes))
    assert error.value.code == "invalid_manifest"


def _check_custom_selection(path):
    with path.open("rb") as stream, open_archive(stream, include_digest=False) as archive:
        manifest = archive.manifest
    for role in ("dependency", "included"):
        branches = tuple(branch.model_copy(update={"role": role}) for branch in manifest.branches)
        _reject_scope(manifest, branches=branches)


def _check_compact_omissions(path):
    with path.open("rb") as stream, open_archive(stream, include_digest=False) as archive:
        manifest = archive.manifest
    branch, = manifest.branches
    for fields in ({"role": "dependency"}, {"parent_branch_id": "unavailable"}, {"from_revision_id": "past"}):
        _reject_scope(manifest, branches=(branch.model_copy(update=fields),))
    for value in (True, 0, "false"):
        source = {**manifest.compact_source, "includes_prior_saved_revisions": value}
        _reject_scope(manifest, compact_source=source)
    for count in (False, -1, 1.0, manifest.revision_offset + 1):
        source = {**manifest.compact_source, "dropped_revision_count": count}
        _reject_scope(manifest, compact_source=source)


def _rewrite_zip(raw: bytes, mutate) -> bytes:
    members: dict[str, tuple[bytes, int]] = {}
    with zipfile.ZipFile(io.BytesIO(raw), "r") as src:
        for info in src.infolist():
            members[info.filename] = (src.read(info.filename), info.compress_type)
    mutate(members)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as dst:
        for name, (data, ctype) in members.items():
            info = zipfile.ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.compress_type = ctype
            dst.writestr(info, data, compress_type=ctype)
    return buf.getvalue()


def _resign_manifest_entry(members: dict[str, tuple[bytes, int]], path: str) -> None:
    manifest = json.loads(members["manifest.json"][0])
    data = members[path][0]
    sha = hashlib.sha256(data).hexdigest()
    for entry in manifest["entries"]:
        if entry["path"] == path:
            entry["size"] = len(data)
            entry["sha256"] = sha
    members["manifest.json"] = (
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        zipfile.ZIP_DEFLATED,
    )


def _build_four_branch_career(directory: Path) -> tuple[NativeCareer, dict[str, str]]:
    """Build a 4-branch career with nested forks, played matches, and an unrelated sibling."""
    scenario = NativeScenario(
        name="Custom & Compact Career",
        population=16,
        seed=802,
        year=2030,
        width=52,
        offset=1,
        seasons=2,
        main=RankedMain(edition_id="cc-cup", name="CC Cup", announcement_week=2, week=3, size=4),
    )
    career = scenario.create(directory / "source.sqlite")
    package = scenario.main.document(scenario.calendar)

    with career.serve() as tour:
        tour.step("create-edition", "schedule-cc", data=package["entities"][0]["payload"])
        tour.save()
        tour.step("transition", "open-w2")
        w2_rev = tour.save()["saved_head_revision_id"]

    # fork_a splits from primary @ W2
    career.fork(branch="fork-a", revision="fork-a-root")
    with career.serve(branch="fork-a") as tour:
        tour.step("transition", "fa-open-w3")
        current = tour.save()
        entrants = sorted(published_professionals(current))[:4]
        tour.step("submit", "fa-submit", edition_id="cc-cup", data={"player_ids": entrants})
        tour.step("approve", "fa-approve", edition_id="cc-cup")
        tour.step("draw", "fa-draw", edition_id="cc-cup")
        tour.save()
        tour.step("next-slot", "fa-semi")
        fa_semi_rev = tour.save()["saved_head_revision_id"]

    # fork_b splits from fork_a @ fa_semi_rev (nested fork via isolated subprocess with configured L5 runtime!)
    import subprocess
    import sys

    fork_script = (
        "from contextlib import closing\n"
        "from beta_engine.experiment_gen2.internal import configure_internal_runtime\n"
        "configure_internal_runtime()\n"
        "from beta_engine.experiment_gen2.l5store import L5Store\n"
        "from beta_engine.experiment_gen2.runtime_l5 import L5Runtime\n"
        f"with closing(L5Store({str(career.database)!r}, run_id={career.run!r})) as store, "
        f"closing(L5Runtime.open(store, {career.run!r}, {career.source!r}, pointer='fork-a', semantic=True)) as rt:\n"
        "    rt.fork('fork-b', 'fork-b-root', display_name='Fork B')\n"
    )
    subprocess.run([sys.executable, "-c", fork_script], check=True, capture_output=True, text=True, timeout=60)

    # Advance fork_a FURTHER after fork_b branched off (unselected future work on dependency branch!)
    with career.serve(branch="fork-a") as tour:
        tour.step("next-slot", "fa-final-future")
        fa_future_rev = tour.save()["saved_head_revision_id"]

    # Advance primary FURTHER after W2, and create an unrelated sibling fork_sibling!
    with career.serve() as tour:
        tour.step("transition", "prim-open-w3")
        prim_future_rev = tour.save()["saved_head_revision_id"]
    career.fork(branch="fork-sibling", revision="fork-sibling-root")

    return career, {
        "primary": career.source,
        "w2_rev": w2_rev,
        "prim_future_rev": prim_future_rev,
        "fork_a": "fork-a",
        "fa_semi_rev": fa_semi_rev,
        "fa_future_rev": fa_future_rev,
        "fork_b": "fork-b",
        "fork_sibling": "fork-sibling",
    }


def test_custom_export_transitive_dependencies_excludes_sibling_and_future_parent_work(tmp_path):
    """Custom export of nested fork_b includes pinned fork_a + primary ancestors, excludes sibling & unselected future work."""
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    career, ids = _build_four_branch_career(src_dir)

    # Backup uninterrupted reference before export.
    ref_db = tmp_path / "ref.sqlite"
    with closing(sqlite3.connect(career.database.as_uri() + "?mode=ro", uri=True)) as src_c, closing(
        sqlite3.connect(ref_db)
    ) as dst_c:
        src_c.backup(dst_c)
    ref_career = NativeCareer(ref_db, career.opening)

    # Reject invalid / incomplete selections strictly.
    with pytest.raises(PortableArchiveError) as exc_empty:
        preview_custom_export(career.database, selected_branch_ids=[])
    assert exc_empty.value.code == "invalid_branch_selection"

    with pytest.raises(PortableArchiveError) as exc_dup:
        preview_custom_export(career.database, selected_branch_ids=[ids["fork_b"], ids["fork_b"]])
    assert exc_dup.value.code == "invalid_branch_selection"

    with pytest.raises(PortableArchiveError) as exc_unknown:
        preview_custom_export(career.database, selected_branch_ids=["branch-does-not-exist"])
    assert exc_unknown.value.code == "unknown_branch_id"

    full_prev = preview_full_export(career.database)
    custom_prev = preview_custom_export(career.database, selected_branch_ids=[ids["fork_b"]])

    assert custom_prev["format"] == CUSTOM_ARCHIVE_FORMAT
    assert custom_prev["scope"] == CUSTOM_ARCHIVE_SCOPE
    assert custom_prev["omitted_branch_ids"] == [ids["fork_sibling"]]
    assert "unselected_branches" in custom_prev["omitted_areas"]

    by_branch = {b["branch_id"]: b for b in custom_prev["branches"]}
    assert set(by_branch) == {ids["primary"], ids["fork_a"], ids["fork_b"]}
    assert by_branch[ids["fork_b"]]["role"] == "selected"
    assert by_branch[ids["fork_a"]]["role"] == "dependency"
    assert by_branch[ids["primary"]]["role"] == "dependency"
    # Dependency branches are pinned to their highest required ancestor — unselected future work excluded!
    assert by_branch[ids["fork_a"]]["head_revision_id"] == ids["fa_semi_rev"]
    assert by_branch[ids["fork_a"]]["head_revision_id"] != ids["fa_future_rev"]
    assert by_branch[ids["primary"]]["head_revision_id"] == ids["w2_rev"]
    assert by_branch[ids["primary"]]["head_revision_id"] != ids["prim_future_rev"]
    assert custom_prev["revision_count"] < full_prev["revision_count"]
    assert custom_prev["blob_count"] < full_prev["blob_count"]

    # Export atomically and verify CLI custom export matches bit-for-bit.
    custom_path = tmp_path / "custom.sqg2"
    receipt, _ = export_custom_archive(
        career.database,
        custom_path,
        selected_branch_ids=[ids["fork_b"]],
        expected_branch_heads=custom_prev["expected_branch_heads"],
        expected_archive_digest=custom_prev["archive_digest"],
    )
    assert receipt == custom_prev

    cli_custom = tmp_path / "cli-custom.sqg2"
    cli_prev = run_cli("export-archive", career.database, "--mode", "custom_branches", "--branch", ids["fork_b"])
    assert cli_prev["archive_digest"] == custom_prev["archive_digest"]
    run_cli(
        "export-archive",
        career.database,
        cli_custom,
        "--mode",
        "custom_branches",
        "--branch",
        ids["fork_b"],
        "--confirm-digest",
        cli_prev["archive_digest"],
    )
    assert cli_custom.read_bytes() == custom_path.read_bytes()

    # Destroy source completely -> validate -> import into empty target.
    shutil.rmtree(src_dir)
    assert validate_archive_file(custom_path) == custom_prev
    _check_custom_selection(custom_path)

    target_db = tmp_path / "custom-imported.sqlite"
    imp = import_standalone_archive(custom_path, target_db, expected_archive_digest=custom_prev["archive_digest"])
    assert set(imp["restored_branch_ids"]) == {ids["primary"], ids["fork_a"], ids["fork_b"]}

    health = inspect_l5_storage(target_db, integrity="full", verify_blobs=True, run_id=career.run)
    assert health["integrity"]["ok"] is True
    assert health["blobs"]["unreferenced_blobs"] == 0
    assert health["blobs"]["missing_ref_count"] == 0
    assert health["blobs"]["corrupt_count"] == 0

    with closing(L5Store(target_db, run_id=career.run)) as store:
        for bid in (ids["primary"], ids["fork_a"], ids["fork_b"]):
            rep = run_replay_audit(store, career.run, bid, from_anchor=False)
            assert rep["head"] == by_branch[bid]["head_revision_id"]

    # Continue simulation on fork_b and verify exact parity vs uninterrupted reference!
    imported = NativeCareer(target_db, career.opening)
    with imported.serve(branch=ids["fork_b"]) as imp_tour, ref_career.serve(branch=ids["fork_b"]) as ref_tour:
        imp_res = imp_tour.step("next-slot", "custom-cont-final")
        ref_res = ref_tour.step("next-slot", "custom-cont-final")
        assert imp_res == ref_res
        imp_after = imp_tour.save()
        ref_after = ref_tour.save()
        assert imp_after["tour_fingerprint"] == ref_after["tour_fingerprint"]
        assert imp_after["checkpoint_fingerprint"] == ref_after["checkpoint_fingerprint"]
        assert imp_after["players"] == ref_after["players"]


def test_compact_snapshot_of_primary_and_fork_drops_history_and_continues_with_exact_parity(tmp_path):
    """Compact snapshot prunes old Saved revisions & other branches while staying playable with exact continuation parity."""
    src_dir = tmp_path / "compact-src"
    src_dir.mkdir()
    career, ids = _build_four_branch_career(src_dir)

    ref_db = tmp_path / "compact-ref.sqlite"
    with closing(sqlite3.connect(career.database.as_uri() + "?mode=ro", uri=True)) as src_c, closing(
        sqlite3.connect(ref_db)
    ) as dst_c:
        src_c.backup(dst_c)
    ref_career = NativeCareer(ref_db, career.opening)

    # Snapshot original views on BOTH primary and fork_b before export.
    with career.serve() as tour:
        orig_prim_view = tour.view()
    with career.serve(branch=ids["fork_b"]) as tour:
        orig_forkb_view = tour.view()

    full_prev = preview_full_export(career.database)
    full_path = tmp_path / "full.sqg2"
    export_full_archive(
        career.database,
        full_path,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )

    # Compact Snapshot of fork_b (a non-primary nested fork with played matches!).
    compact_prev = preview_compact_snapshot(career.database, branch_id=ids["fork_b"])
    assert compact_prev["format"] == COMPACT_SNAPSHOT_FORMAT
    assert compact_prev["scope"] == COMPACT_SNAPSHOT_SCOPE
    assert compact_prev["revision_count"] == 1
    assert len(compact_prev["branches"]) == 1
    assert compact_prev["branches"][0]["branch_id"] == ids["fork_b"]
    assert compact_prev["capabilities"]["includes_prior_saved_revisions"] is False
    assert compact_prev["capabilities"]["independent_continuation"] is True
    assert compact_prev["compact_source"]["dropped_revision_count"] >= 4
    assert set(compact_prev["omitted_branch_ids"]) == {ids["primary"], ids["fork_a"], ids["fork_sibling"]}
    assert compact_prev["blob_count"] < full_prev["blob_count"]
    assert compact_prev["archive_size_bytes"] < full_prev["archive_size_bytes"]

    compact_path = tmp_path / "compact-forkb.sqg2"
    receipt, _ = export_compact_snapshot(
        career.database,
        compact_path,
        branch_id=ids["fork_b"],
        expected_branch_heads=compact_prev["expected_branch_heads"],
        expected_archive_digest=compact_prev["archive_digest"],
    )
    assert receipt == compact_prev

    # Also test Compact Snapshot of primary branch via CLI.
    prim_compact_path = tmp_path / "compact-primary.sqg2"
    cli_prev = run_cli("export-archive", career.database, "--mode", "compact_snapshot", "--branch", ids["primary"])
    assert cli_prev["format"] == COMPACT_SNAPSHOT_FORMAT
    assert cli_prev["revision_count"] == 1
    run_cli(
        "export-archive",
        career.database,
        prim_compact_path,
        "--mode",
        "compact_snapshot",
        "--branch",
        ids["primary"],
        "--confirm-digest",
        cli_prev["archive_digest"],
    )

    # Reject unknown branch and dirty draft on Compact Snapshot.
    with pytest.raises(PortableArchiveError) as exc_unk:
        preview_compact_snapshot(career.database, branch_id="nope-branch")
    assert exc_unk.value.code == "unknown_branch_id"

    with career.serve(branch=ids["fork_b"]) as tour:
        tour.step("next-slot", "dirty-compact-final")
        with pytest.raises(PortableArchiveError) as exc_dirty:
            preview_compact_snapshot(career.database, branch_id=ids["primary"])
        assert exc_dirty.value.code == "unsaved_changes"

    # Destroy source completely!
    shutil.rmtree(src_dir)
    assert not career.database.exists()

    # Validate & import BOTH compact snapshots independently.
    assert validate_archive_file(compact_path) == compact_prev
    _check_compact_omissions(compact_path)
    forkb_db = tmp_path / "imported-compact-forkb.sqlite"
    imp_forkb = import_standalone_archive(compact_path, forkb_db, expected_archive_digest=compact_prev["archive_digest"])
    assert imp_forkb["revision_count"] == 1
    assert imp_forkb["restored_branch_ids"] == [ids["fork_b"]]

    prim_db = tmp_path / "imported-compact-primary.sqlite"
    import_standalone_archive(prim_compact_path, prim_db, expected_archive_digest=cli_prev["archive_digest"])

    # Full health + checkpoint audit on imported compact fork_b store!
    health = inspect_l5_storage(forkb_db, integrity="full", verify_blobs=True, run_id=career.run)
    assert health["integrity"]["ok"] is True
    assert health["blobs"]["unreferenced_blobs"] == 0
    assert health["revisions"]["total_rows"] == 1
    with closing(L5Store(forkb_db, run_id=career.run)) as store:
        head_rid, head_root = store.branch_head(career.run, ids["fork_b"])
        hdr = store.read_header(career.run, head_rid, head_root)
        assert hdr["kind"] == COMPACT_SNAPSHOT_BASE
        assert hdr["parent_revision_id"] is None
        audit_checkpoint(store, career.run, head_rid, head_root)

    # Cold reopen primary compact snapshot & verify exact sporting state!
    imp_prim_career = NativeCareer(prim_db, career.opening)
    with imp_prim_career.serve() as tour:
        v = tour.view()
        assert v["tour_fingerprint"] == orig_prim_view["tour_fingerprint"]
        assert v["checkpoint_fingerprint"] == orig_prim_view["checkpoint_fingerprint"]
        assert v["players"] == orig_prim_view["players"]
        assert v["state"] == orig_prim_view["state"]
        lin = tour.lineage()
        assert lin["includes_pre_migration_history"] is False
        assert lin["total_count"] == 1

    # Cold reopen fork_b compact snapshot, verify sporting state, CONTINUE simulation, Save & compare parity!
    imp_forkb_career = NativeCareer(forkb_db, career.opening)
    with imp_forkb_career.serve(branch=ids["fork_b"]) as imp_tour, ref_career.serve(branch=ids["fork_b"]) as ref_tour:
        v = imp_tour.view()
        assert v["tour_fingerprint"] == orig_forkb_view["tour_fingerprint"]
        assert v["checkpoint_fingerprint"] == orig_forkb_view["checkpoint_fingerprint"]
        assert v["players"] == orig_forkb_view["players"]
        assert v["edition_evidence"] == orig_forkb_view["edition_evidence"]
        lin = imp_tour.lineage()
        assert lin["includes_pre_migration_history"] is False
        assert lin["total_count"] == 1

        imp_step = imp_tour.step("next-slot", "compact-cont-final")
        ref_step = ref_tour.step("next-slot", "compact-cont-final")
        assert imp_step == ref_step
        imp_saved = imp_tour.save()
        ref_saved = ref_tour.save()
        # Sporting outcomes (players, matches, full rally logs, contributions, week) match identically;
        # receipts honestly bind the compact-base revision ID as source_saved_head.
        assert imp_saved["players"] == ref_saved["players"]
        assert imp_saved["state"]["week"] == ref_saved["state"]["week"]
        assert imp_saved["contributions"] == ref_saved["contributions"]
        assert (
            imp_saved["edition_evidence"]["cc-cup"]["matches"]
            == ref_saved["edition_evidence"]["cc-cup"]["matches"]
        )
        assert len(imp_saved["edition_evidence"]["cc-cup"]["matches"]) == 3
        assert all(m["rally_count"] > 0 for m in imp_saved["edition_evidence"]["cc-cup"]["matches"])

    # Replay audit from compact base forward after post-import Save passes cleanly!
    with closing(L5Store(forkb_db, run_id=career.run)) as store:
        rep = run_replay_audit(store, career.run, ids["fork_b"], from_anchor=False)
        assert rep["head"] == imp_saved["saved_head_revision_id"]
        assert rep["revisions"] == 1

    # Hostile compact archive checks:
    # 1. Mixed format/scope mismatch rejected.
    raw_compact = compact_path.read_bytes()
    mixed_scope = _rewrite_zip(
        raw_compact,
        lambda m: m.__setitem__(
            "manifest.json",
            (
                json.dumps({**json.loads(m["manifest.json"][0]), "scope": "full_saved_run"}, sort_keys=True, separators=(",", ":")).encode("utf-8"),
                zipfile.ZIP_DEFLATED,
            ),
        ),
    )
    with pytest.raises(PortableArchiveError) as exc_mix:
        validate_archive_file(mixed_scope)
    assert exc_mix.value.code == "invalid_manifest"

    # 2. Tampered compact_snapshot_origin inside revisions.jsonl (even with re-signed manifest!) rejected.
    def tamper_compact_origin(m):
        rev_line = json.loads(m["revisions.jsonl"][0].decode("utf-8").strip())
        hdr = json.loads(rev_line["header"])
        hdr["change_summary"]["compact_snapshot_origin"]["source_sequence"] = 99999
        hdr["change_summary"]["compact_snapshot_origin"]["native_creation"]["display_name"] = "Forged"
        new_text = json.dumps(hdr, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        rev_line["header"] = new_text
        rev_line["root"] = hashlib.sha256(new_text.encode("utf-8")).hexdigest()
        m["revisions.jsonl"] = (
            (json.dumps(rev_line, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"),
            zipfile.ZIP_DEFLATED,
        )
        branches = json.loads(m["branches.json"][0])
        branches[0]["head_root"] = rev_line["root"]
        m["branches.json"] = (
            json.dumps(branches, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            zipfile.ZIP_DEFLATED,
        )
        manifest = json.loads(m["manifest.json"][0])
        manifest["branches"][0]["head_root"] = rev_line["root"]
        m["manifest.json"] = (
            json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8"),
            zipfile.ZIP_DEFLATED,
        )
        _resign_manifest_entry(m, "revisions.jsonl")
        _resign_manifest_entry(m, "branches.json")

    with pytest.raises(PortableArchiveError) as exc_tamper:
        validate_archive_file(_rewrite_zip(raw_compact, tamper_compact_origin))
    assert exc_tamper.value.code == "corrupt_archive"


def test_compact_snapshot_honestly_rejects_manual_empty_schema(tmp_path):
    """Manual/exhibition runs (EMPTY_SCHEMA) are honestly refused for Compact Snapshot rather than losing command receipts."""
    reg = _make_registry(tmp_path / "manual-reg")
    created = reg.create(command_id="create-m-compact", name="Manual No Compact", package_key=None)
    opened = reg.open(created.run_id, created.branch_id)
    with pytest.raises(PortableArchiveError) as exc_info:
        preview_compact_snapshot(opened.path, branch_id=created.branch_id)
    assert exc_info.value.code == "compact_snapshot_unsupported_schema"


def test_compact_snapshot_honestly_rejects_qmain_ancestry_editions(tmp_path):
    """Played Q/Main or Entry Portfolio careers with Saved-ancestry proofs refuse compact snapshot instead of emitting an unimportable archive."""
    from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due

    portfolio_dir = tmp_path / "portfolio"
    portfolio_dir.mkdir()
    career = entry_career(portfolio_dir)
    with career.serve() as tour:
        assert finish_due(tour, 1)

    with pytest.raises(PortableArchiveError) as exc_info:
        preview_compact_snapshot(career.database)
    assert exc_info.value.code == "compact_snapshot_requires_saved_ancestry"

    # Full and Custom archives preserve the complete Saved ancestry and import cleanly.
    full_prev = preview_full_export(career.database)
    full_arch = tmp_path / "portfolio-full.sqg2"
    export_full_archive(
        career.database,
        full_arch,
        expected_branch_heads=full_prev["expected_branch_heads"],
        expected_archive_digest=full_prev["archive_digest"],
    )
    imported = import_standalone_archive(full_arch, tmp_path / "portfolio-imported.sqlite")
    assert imported["run_id"] == full_prev["run_id"]


def test_manual_fork_export_pins_reviewed_head_without_later_source_work():
    owner = {"branch_id": "main", "sporting_branch_id": "main", "kind": "saved"}
    target = ("target", "a" * 64, owner)
    reviewed = ("reviewed", "b" * 64, owner)
    future = ("later", "c" * 64, owner)
    command = ManualForkCommand(command_id="fork-1", target_revision_id="target", display_name="Alternative")
    header = fork_header("run", "main", reviewed[:2], target, command)
    fork = header["branch_id"]
    selected = [(header["revision_id"], "d" * 64, header), target]
    chains = {"main": [future, reviewed, target], fork: selected}

    included = _compute_dependency_closure(chains, "main", {fork})
    assert included == {"main": [reviewed, target], fork: selected}
    with pytest.raises(PortableArchiveError) as missing:
        _compute_dependency_closure({"main": [future, target], fork: selected}, "main", {fork})
    assert missing.value.code == "missing_dependency"


def test_managed_fork_export_requires_parent_on_reviewed_branch():
    header = {
        "parent_revision_id": "saved",
        "fork": {"source_pointer": "owner"},
        "change_summary": {"managed_fork_receipt": {"reviewed_pointer": "reviewed"}},
    }
    owner = [("owner", "saved")]
    newer = ("newer", "a" * 64, {})
    parent = ("saved", "b" * 64, {})
    assert _collect_fork_dependencies(header, {}) == owner
    assert _collect_fork_dependencies(header, {"reviewed": [newer]}) == owner
    assert _collect_fork_dependencies(header, {"reviewed": [newer, parent]}) == [*owner, ("reviewed", None)]
