"""Gen II Portable Full Archive: roundtrip, parity, integrity, conflicts, backup & disk limits."""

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

from beta_engine.experiment_gen2 import managed_profiles as profiles
from beta_engine.experiment_gen2.l5_storage_health import inspect_l5_storage
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable_archive import (
    FULL_ARCHIVE_FORMAT,
    FULL_ARCHIVE_SCOPE,
    ManagedPortableArchiveService,
    PortableArchiveError,
    export_full_archive,
    import_standalone_archive,
    preview_full_export,
    validate_archive_file,
)
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario, RankedMain
from tests.support.gen2_native_qmain import published_professionals
from tests.support.gen2_portable_support import (
    file_sha256 as _file_sha,
)
from tests.support.gen2_portable_support import (
    make_managed_registry as _make_registry,
)
from tests.support.gen2_portable_support import (
    run_replay_audit,
)

pytestmark = pytest.mark.pr_critical


def _rewrite_zip(raw: bytes, mutate) -> bytes:
    """Rebuild a ZIP archive after mutating a dict of {name: (bytes, compress_type)}."""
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
    entry = next((item for item in manifest["entries"] if item["path"] == path), None)
    if entry is not None:
        entry["size"] = len(data)
        entry["sha256"] = sha
    if path.startswith("blobs/"):
        digest = path.removeprefix("blobs/")
        blob = next((item for item in manifest["blobs"] if item["digest"] == digest), None)
        if blob is not None:
            blob["packed_size"] = len(data)
            blob["packed_sha256"] = sha
    members["manifest.json"] = (
        json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        zipfile.ZIP_DEFLATED,
    )


def _build_played_multi_branch_career(directory: Path, name: str = "Gen2 Portable Career") -> tuple[NativeCareer, str]:
    """Create a real Gen II career with played matches, a fork branch, and a restore checkpoint."""
    scenario = NativeScenario(
        name=name,
        population=16,
        seed=802,
        year=2030,
        width=52,
        offset=1,
        seasons=2,
        main=RankedMain(edition_id="portable-cup", name="Portable Cup", announcement_week=2, week=3, size=4),
    )
    career = scenario.create(directory / "source.sqlite")
    package = scenario.main.document(scenario.calendar)
    with career.serve() as tour:
        tour.step("create-edition", "schedule-cup", data=package["entities"][0]["payload"])
        tour.save()
        tour.step("transition", "open-w2")
        tour.save()
        tour.step("transition", "open-w3")
        current = tour.save()

        professionals = published_professionals(current)
        entrants = sorted(professionals)[:4]
        assert len(entrants) == 4
        tour.step("submit", "submit-cup", edition_id="portable-cup", data={"player_ids": entrants})
        tour.step("approve", "approve-cup", edition_id="portable-cup")
        tour.step("draw", "draw-cup", edition_id="portable-cup")
        tour.save()

        # Play semifinal slot 1 (two real rally-by-rally squash matches!) and Save.
        tour.step("next-slot", "play-w3-s1")
        semi_view = tour.save()
        semi_rev = semi_view["saved_head_revision_id"]

    # Create a real Fork right after the semifinals!
    fork_id = "fork-alt-timeline"
    career.fork(branch=fork_id, revision="fork-rev-alt-1")

    # On primary: finish the final, confirm results, advance to W4, then Restore back to semi_rev
    # (recording an append-only safety checkpoint revision in lineage), and play final again.
    with career.serve() as tour:
        tour.step("next-slot", "play-w3-s2")
        tour.save()
        tour.step("confirm-result", "confirm-portable-cup", edition_id="portable-cup")
        tour.save()
        tour.step("transition", "open-w4")
        w4_view = tour.save()
        assert w4_view["state"]["week"]["week"] == 4

        tour.restore(semi_rev)
        tour.step("next-slot", "play-w3-s2-after-restore")
        tour.save()

    return career, fork_id


def test_full_archive_roundtrip_multi_branch_matches_and_continuation_parity(tmp_path):
    """Full export -> destroy source -> cold import -> audit -> continuation parity vs reference."""
    src_dir = tmp_path / "source-env"
    src_dir.mkdir()
    career, fork_id = _build_played_multi_branch_career(src_dir)

    # Keep an uninterrupted reference copy of the exact source DB before export.
    ref_db = tmp_path / "reference.sqlite"
    with closing(sqlite3.connect(career.database.as_uri() + "?mode=ro", uri=True)) as src_conn, closing(
        sqlite3.connect(ref_db)
    ) as dst_conn:
        src_conn.backup(dst_conn)
    ref_career = NativeCareer(ref_db, career.opening)

    # Snapshot original views & histories before export.
    with career.serve() as primary_tour:
        orig_primary_view = primary_tour.view()
        orig_primary_lineage = primary_tour.lineage()
    with career.serve(branch=fork_id) as fork_tour:
        orig_fork_view = fork_tour.view()
        orig_fork_lineage = fork_tour.lineage()

    # Ensure source DB is read-only untouched during preview and export.
    source_sha_before = _file_sha(career.database)
    preview = preview_full_export(career.database)
    assert preview["format"] == FULL_ARCHIVE_FORMAT
    assert preview["scope"] == FULL_ARCHIVE_SCOPE
    assert preview["omitted_branch_ids"] == []
    assert {b["branch_id"] for b in preview["branches"]} == {career.source, fork_id}
    assert preview["package_provenance"]["entity_count"] >= 1
    assert preview["rng_contract"]["bootstrap_seed"] == 802

    archive_path = tmp_path / "exported.sqg2"
    receipt, raw_none = export_full_archive(
        career.database,
        archive_path,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert raw_none is None
    assert receipt == preview
    assert _file_sha(career.database) == source_sha_before

    # Determinism: exporting again yields identical archive bytes & digest.
    archive_path_2 = tmp_path / "exported-2.sqg2"
    receipt_2, _ = export_full_archive(
        career.database,
        archive_path_2,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert receipt_2["archive_digest"] == preview["archive_digest"]
    assert archive_path.read_bytes() == archive_path_2.read_bytes()

    # Also verify CLI export/validate/import path cleanly.
    cli_preview = run_cli("validate-archive", archive_path)
    assert cli_preview["archive_digest"] == preview["archive_digest"]

    # Completely remove original source directory to prove 100% independence!
    shutil.rmtree(src_dir)
    assert not career.database.exists()

    # Standalone validation + atomic import into separate empty installation.
    validated = validate_archive_file(archive_path)
    assert validated == preview

    target_dir = tmp_path / "isolated-target"
    target_dir.mkdir()
    target_db = target_dir / "imported.sqlite"
    imp_receipt = import_standalone_archive(
        archive_path,
        target_db,
        expected_archive_digest=preview["archive_digest"],
    )
    assert imp_receipt["run_id"] == career.run
    assert set(imp_receipt["restored_branch_ids"]) == {career.source, fork_id}

    imported = NativeCareer(target_db, career.opening)

    # Full L5 health + anchor-free replay audit on BOTH branches!
    health = inspect_l5_storage(target_db, integrity="full", verify_blobs=True, run_id=career.run)
    assert health["status"] in ("ok", "warning")
    assert health["integrity"]["ok"] is True
    assert health["blobs"]["corrupt_count"] == 0
    assert health["blobs"]["missing_ref_count"] == 0
    assert health["blobs"]["unreferenced_blobs"] == 0

    for branch in (career.source, fork_id):
        audit = imported.audit(branch=branch)
        assert audit["anchor"] == "not-used"
        with closing(L5Store(target_db, run_id=career.run)) as store:
            rep = run_replay_audit(store, career.run, branch, from_anchor=False)
            assert rep["head"] == audit["head"]

    # Cold reopen in new OS processes: verify views & histories match original.
    with imported.serve() as imp_primary:
        assert imp_primary.view() == orig_primary_view
        assert imp_primary.lineage() == orig_primary_lineage
    with imported.serve(branch=fork_id) as imp_fork:
        assert imp_fork.view() == orig_fork_view
        assert imp_fork.lineage() == orig_fork_lineage

    # Continuation parity: play next slot + Save -> exact tour & checkpoint fingerprint parity!
    with imported.serve(branch=fork_id) as imp_fork, ref_career.serve(branch=fork_id) as ref_fork:
        imp_res = imp_fork.step("next-slot", "cont-play-w3-s2")
        ref_res = ref_fork.step("next-slot", "cont-play-w3-s2")
        assert imp_res == ref_res
        imp_mid = imp_fork.save()
        ref_mid = ref_fork.save()
        assert imp_mid["tour_fingerprint"] == ref_mid["tour_fingerprint"]
        assert imp_mid["checkpoint_fingerprint"] == ref_mid["checkpoint_fingerprint"]
        assert imp_mid["players"] == ref_mid["players"]
        assert imp_mid["state"] == ref_mid["state"]

        # Confirm result + Save (HTTP /save mints a fresh uuid4 revision_id which confirm-result
        # embeds as source_saved_head inside the closure event; verify all sporting results, players,
        # rankings/contributions, and post-continuation audit integrity match identically!)
        imp_conf = imp_fork.step("confirm-result", "cont-confirm-cup", edition_id="portable-cup")
        ref_conf = ref_fork.step("confirm-result", "cont-confirm-cup", edition_id="portable-cup")
        assert imp_conf == ref_conf
        imp_after = imp_fork.save()
        ref_after = ref_fork.save()
        assert imp_after["players"] == ref_after["players"]
        assert imp_after["state"]["week"] == ref_after["state"]["week"]
        assert imp_after["contributions"] == ref_after["contributions"]
        assert imp_after["saved_completed_seasons"] == ref_after["saved_completed_seasons"]
        assert (
            imp_after["edition_evidence"]["portable-cup"]["matches"]
            == ref_after["edition_evidence"]["portable-cup"]["matches"]
        )
        assert len(imp_after["edition_evidence"]["portable-cup"]["matches"]) == 3
        assert all(m["rally_count"] > 0 for m in imp_after["edition_evidence"]["portable-cup"]["matches"])

    # Final cold audit after post-import continuation passes cleanly.
    assert imported.audit(branch=fork_id)["head"] == imp_after["saved_head_revision_id"]


def test_export_rejects_dirty_draft_and_stale_head_between_preview_and_confirm(tmp_path):
    """Export must refuse uncommitted Working Drafts and detect HEAD/branch changes after preview."""
    scenario = NativeScenario(name="Draft Guard Career", population=8, seed=802, year=2030, width=52, offset=1, seasons=2)
    career = scenario.create(tmp_path / "draft-guard.sqlite")

    # Preview while clean.
    clean_preview = preview_full_export(career.database)

    # Create an uncommitted Working Draft step (no Save).
    with career.serve() as tour:
        tour.step("transition", "dirty-open-w2")
        with pytest.raises(PortableArchiveError) as exc_prev:
            preview_full_export(career.database)
        assert exc_prev.value.code == "unsaved_changes"

        with pytest.raises(PortableArchiveError) as exc_exp:
            export_full_archive(
                career.database,
                tmp_path / "should-not-exist.sqg2",
                expected_branch_heads=clean_preview["expected_branch_heads"],
                expected_archive_digest=clean_preview["archive_digest"],
            )
        assert exc_exp.value.code == "unsaved_changes"
        assert not (tmp_path / "should-not-exist.sqg2").exists()

        # Save moves Saved HEAD -> old clean_preview is now stale!
        tour.save()

    with pytest.raises(PortableArchiveError) as exc_stale:
        export_full_archive(
            career.database,
            tmp_path / "stale.sqg2",
            expected_branch_heads=clean_preview["expected_branch_heads"],
            expected_archive_digest=clean_preview["archive_digest"],
        )
    assert exc_stale.value.code == "stale_export_preview"
    assert not (tmp_path / "stale.sqg2").exists()

    # Fresh preview after Save, then add a new branch -> preview becomes stale!
    second_preview = preview_full_export(career.database)
    career.fork(branch="fork-late", revision="fork-late-rev-1")
    with pytest.raises(PortableArchiveError) as exc_new_branch:
        export_full_archive(
            career.database,
            tmp_path / "stale-branch.sqg2",
            expected_branch_heads=second_preview["expected_branch_heads"],
            expected_archive_digest=second_preview["archive_digest"],
        )
    assert exc_new_branch.value.code == "stale_export_preview"


def _assert_full_archive_cannot_omit_a_branch(raw):
    def omit_branch(members):
        data, compression = members["manifest.json"]
        manifest = json.loads(data)
        manifest["omitted_branch_ids"] = ["branch-not-included"]
        members["manifest.json"] = (json.dumps(manifest).encode("utf-8"), compression)

    with pytest.raises(PortableArchiveError) as error:
        validate_archive_file(_rewrite_zip(raw, omit_branch))
    assert error.value.code == "invalid_manifest"


def test_hostile_corrupt_incomplete_and_future_version_archives_rejected(tmp_path):
    """Every damaged, forged, orphan, unsafe-path, or future-version archive fails closed."""
    scenario = NativeScenario(name="Hostile Check Career", population=8, seed=802, year=2030, width=52, offset=1, seasons=2)
    career = scenario.create(tmp_path / "hostile-src.sqlite")
    preview = preview_full_export(career.database)
    _, valid_raw = export_full_archive(
        career.database,
        None,
        expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert valid_raw is not None

    _assert_full_archive_cannot_omit_a_branch(valid_raw)

    def alternate_compression(members):
        name = next(key for key in members if key.startswith("blobs/"))
        members[name] = (members[name][0], zipfile.ZIP_DEFLATED)
        members["meta.json"] = (members["meta.json"][0], zipfile.ZIP_STORED)

    alternate = validate_archive_file(_rewrite_zip(valid_raw, alternate_compression))
    assert alternate["expected_branch_heads"] == preview["expected_branch_heads"]

    # 1. Non-ZIP garbage & truncated ZIP.
    for bad, expected_code in ((b"not a zip archive at all", "corrupt_archive"), (valid_raw[:-40], "corrupt_archive")):
        with pytest.raises(PortableArchiveError) as exc:
            validate_archive_file(bad)
        assert exc.value.code == expected_code

    # 2. Missing manifest.json.
    no_manifest = _rewrite_zip(valid_raw, lambda m: m.pop("manifest.json"))
    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(no_manifest)
    assert exc.value.code == "invalid_manifest"

    # 3. Unsupported future archive version announces minimum required engine.
    def future_ver(m):
        obj = json.loads(m["manifest.json"][0])
        obj["format"] = "gen2_l5_full_archive.v99"
        obj["minimum_engine"] = "gen2+portable-archive.v99"
        m["manifest.json"] = (json.dumps(obj).encode(), zipfile.ZIP_DEFLATED)

    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(_rewrite_zip(valid_raw, future_ver))
    assert exc.value.code == "unsupported_archive_version"
    assert "gen2+portable-archive.v99" in str(exc.value)

    # 4. Unknown extra manifest key.
    def extra_key(m):
        obj = json.loads(m["manifest.json"][0])
        obj["unknown_future_field"] = True
        m["manifest.json"] = (json.dumps(obj).encode(), zipfile.ZIP_DEFLATED)

    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(_rewrite_zip(valid_raw, extra_key))
    assert exc.value.code == "invalid_manifest"

    # 5. Path traversal member.
    traversal = _rewrite_zip(valid_raw, lambda m: m.__setitem__("../escape.txt", (b"x", zipfile.ZIP_STORED)))
    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(traversal)
    assert exc.value.code == "unsafe_archive_path"

    # 6. Extra undeclared file.
    extra_file = _rewrite_zip(valid_raw, lambda m: m.__setitem__("rogue.txt", (b"x", zipfile.ZIP_STORED)))
    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(extra_file)
    assert exc.value.code == "corrupt_archive"

    # 7. Missing declared blob.
    first_blob_path = next(p for p in json.loads(zipfile.ZipFile(io.BytesIO(valid_raw)).read("manifest.json"))["entries"] if p["path"].startswith("blobs/"))["path"]
    missing_blob = _rewrite_zip(valid_raw, lambda m: m.pop(first_blob_path))
    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(missing_blob)
    assert exc.value.code == "missing_dependency"

    # 8. Tampered blob bytes WITH re-signed manifest transport hashes (caught by L5 content SHA-256!).
    def tamper_blob_and_resign(m):
        import zlib

        m[first_blob_path] = (zlib.compress(b'{"tampered":true}'), zipfile.ZIP_STORED)
        _resign_manifest_entry(m, first_blob_path)

    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(_rewrite_zip(valid_raw, tamper_blob_and_resign))
    assert exc.value.code == "hash_mismatch"

    # 9. Tampered revision header WITH re-signed manifest transport hash (caught by header root check!).
    def tamper_revision_and_resign(m):
        lines = m["revisions.jsonl"][0].splitlines()
        row = json.loads(lines[0])
        row["header"] = row["header"].replace("Hostile Check Career", "Forged Career")
        lines[0] = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        m["revisions.jsonl"] = (b"\n".join(lines) + b"\n", zipfile.ZIP_DEFLATED)
        _resign_manifest_entry(m, "revisions.jsonl")

    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(_rewrite_zip(valid_raw, tamper_revision_and_resign))
    assert exc.value.code == "hash_mismatch"

    # 10. Unreferenced orphan blob declared in manifest.
    def add_orphan_blob(m):
        import zlib

        raw_text = b'{"orphan":true}'
        digest = hashlib.sha256(raw_text).hexdigest()
        packed = zlib.compress(raw_text)
        path = f"blobs/{digest}"
        m[path] = (packed, zipfile.ZIP_STORED)
        manifest = json.loads(m["manifest.json"][0])
        manifest["entries"].append({"path": path, "size": len(packed), "sha256": hashlib.sha256(packed).hexdigest()})
        manifest["blobs"].append(
            {"digest": digest, "codec": "zlib", "packed_size": len(packed), "packed_sha256": hashlib.sha256(packed).hexdigest()}
        )
        manifest["blob_count"] += 1
        m["manifest.json"] = (json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode(), zipfile.ZIP_DEFLATED)

    with pytest.raises(PortableArchiveError) as exc:
        validate_archive_file(_rewrite_zip(valid_raw, add_orphan_blob))
    assert exc.value.code == "orphan_content"


def _assert_archive_advance(diff, branch_id, before, after):
    row = next(item for item in diff["branches"] if item["branch_id"] == branch_id)
    assert row["relation"] == "archive_ahead"
    local, archive = row["local"], row["archive"]
    assert [local["head_revision_id"], local["head_root"]] == before["expected_branch_heads"][branch_id]
    assert [archive["head_revision_id"], archive["head_root"]] == after["expected_branch_heads"][branch_id]
    assert archive["revision_count"] == local["revision_count"] + 1
    assert "roots" not in local and "roots" not in archive


def test_managed_import_conflicts_same_run_id_safety_backup_idempotency_and_rollback(tmp_path):
    """Test name conflicts, same-run_id diff + safety backup + replace, idempotency, and rollback."""
    src_root = tmp_path / "src-managed"
    dst_root = tmp_path / "dst-managed"
    src_reg = _make_registry(src_root)
    dst_reg = _make_registry(dst_root)
    src_svc = ManagedPortableArchiveService(src_reg, src_root)
    dst_svc = ManagedPortableArchiveService(dst_reg, dst_root)

    # Create Career 1 in src_root and advance it to W2 + Save.
    run1 = src_reg.create(command_id="create-run-1", name="Alpha Tour", package_key=profiles.TOUR)
    opened1 = src_reg.open(run1.run_id, run1.branch_id)
    with NativeCareer(opened1.path, {"run_id": run1.run_id, "branch_id": run1.branch_id, "revision_id": "unused"}).serve() as tour:
        tour.step("transition", "run1-w2")
        tour.save()

    prev1 = src_svc.export_preview(run1.run_id)
    _, raw1 = src_svc.export_bytes(
        run1.run_id,
        expected_branch_heads=prev1["expected_branch_heads"],
        expected_archive_digest=prev1["archive_digest"],
    )

    # Create a DIFFERENT career with the SAME display_name ("Alpha Tour") in dst_root (different profile -> different run_id!).
    existing_other = dst_reg.create(command_id="create-other", name="Alpha Tour", package_key=profiles.SECOND_DRAW)
    assert existing_other.run_id != run1.run_id

    # 1. Display name conflict -> suggested unique name; colliding confirm fails; renamed confirm succeeds!
    name_conflict = dst_svc.import_preview(raw1, mode="new")
    assert name_conflict["can_import"] is False
    assert any(c["code"] == "display_name_conflict" for c in name_conflict["conflicts"])
    suggested = name_conflict["suggested_display_name"]
    assert suggested and suggested != "Alpha Tour"

    with pytest.raises(PortableArchiveError) as exc_dup_name:
        dst_svc.import_confirm(
            raw1,
            command_id="imp-dup-name",
            expected_preview_fingerprint=name_conflict["preview_fingerprint"],
            explicit_confirmation=True,
            mode="new",
        )
    assert exc_dup_name.value.code == "display_name_conflict"

    renamed_preview = dst_svc.import_preview(raw1, mode="new", target_display_name=suggested)
    assert renamed_preview["can_import"] is True
    receipt_new = dst_svc.import_confirm(
        raw1,
        command_id="imp-renamed-1",
        expected_preview_fingerprint=renamed_preview["preview_fingerprint"],
        explicit_confirmation=True,
        mode="new",
        target_display_name=suggested,
    )
    assert receipt_new["run_id"] == run1.run_id
    assert receipt_new["display_name"] == suggested

    # 2. Idempotency: exact retry returns identical receipt; reused command_id with different input fails!
    assert (
        dst_svc.import_confirm(
            raw1,
            command_id="imp-renamed-1",
            expected_preview_fingerprint=renamed_preview["preview_fingerprint"],
            explicit_confirmation=True,
            mode="new",
            target_display_name=suggested,
        )
        == receipt_new
    )
    with pytest.raises(PortableArchiveError) as exc_cmd:
        dst_svc.import_confirm(
            raw1,
            command_id="imp-renamed-1",
            expected_preview_fingerprint="f" * 64,
            explicit_confirmation=True,
            mode="new",
            target_display_name=suggested,
        )
    assert exc_cmd.value.code == "command_id_conflict"

    # 3. Same run_id conflict: advance source career to W3 + Save, export raw2 (archive_ahead of dst).
    with NativeCareer(opened1.path, {"run_id": run1.run_id, "branch_id": run1.branch_id, "revision_id": "unused"}).serve() as tour:
        tour.step("transition", "run1-w3")
        w3_saved = tour.save()
    prev2 = src_svc.export_preview(run1.run_id)
    _, raw2 = src_svc.export_bytes(
        run1.run_id,
        expected_branch_heads=prev2["expected_branch_heads"],
        expected_archive_digest=prev2["archive_digest"],
    )

    same_preview = dst_svc.import_preview(raw2, mode="new", target_display_name=suggested)
    assert same_preview["can_import"] is False
    assert any(c["code"] == "same_run_id" for c in same_preview["conflicts"])
    diff = same_preview["same_run_diff"]
    assert diff["overall_relation"] == "archive_ahead"
    _assert_archive_advance(diff, run1.branch_id, prev1, prev2)
    assert diff["available_resolutions"]["replace_existing"]["supported"] is True
    assert diff["available_resolutions"]["independent_copy"]["supported"] is True

    # Confirming independent_copy with a stale preview from mode='new' is rejected; reviewed independent_copy succeeds!
    with pytest.raises(PortableArchiveError) as exc_stale_copy:
        dst_svc.import_confirm(
            raw2,
            command_id="imp-copy-stale",
            expected_preview_fingerprint=same_preview["preview_fingerprint"],
            explicit_confirmation=True,
            mode="independent_copy",
            target_display_name="Alpha Tour Copy",
        )
    assert exc_stale_copy.value.code == "stale_import_preview"

    # Replace existing: review -> verify safety backup & atomic swap -> verify cold reopen & backup integrity!
    dst_before_open = dst_reg.open(run1.run_id, run1.branch_id)
    dst_before_sha = _file_sha(dst_before_open.path)
    replace_preview = dst_svc.import_preview(raw2, mode="replace_existing", target_display_name=suggested)
    assert replace_preview["can_import"] is True

    # Simulate interrupted replace failure BEFORE swap -> existing local career must remain 100% untouched!
    with pytest.raises(RuntimeError, match="injected replace failure"):
        dst_svc.import_confirm(
            raw2,
            command_id="imp-replace-abort",
            expected_preview_fingerprint=replace_preview["preview_fingerprint"],
            explicit_confirmation=True,
            mode="replace_existing",
            target_display_name=suggested,
            before_replace=lambda _rid: (_ for _ in ()).throw(RuntimeError("injected replace failure")),
        )
    assert _file_sha(dst_reg.open(run1.run_id, run1.branch_id).path) == dst_before_sha

    # Now perform actual confirmed replace_existing.
    replace_receipt = dst_svc.import_confirm(
        raw2,
        command_id="imp-replace-ok",
        expected_preview_fingerprint=replace_preview["preview_fingerprint"],
        explicit_confirmation=True,
        mode="replace_existing",
        target_display_name=suggested,
    )
    backup = replace_receipt["safety_backup"]
    assert backup is not None
    backup_dir = dst_root / "backups" / backup["backup_id"]
    backup_db = backup_dir / "career.sqlite"
    assert backup_db.is_file()
    assert _file_sha(backup_db) == backup["database_sha256"]
    assert inspect_l5_storage(backup_db, integrity="full", verify_blobs=True, run_id=run1.run_id)["integrity"]["ok"] is True

    # Cold reopen replaced career confirms it is now at W3 HEAD!
    dst_after_open = dst_reg.open(run1.run_id, run1.branch_id)
    with NativeCareer(dst_after_open.path, {"run_id": run1.run_id, "branch_id": run1.branch_id, "revision_id": "unused"}).serve() as tour:
        assert tour.view()["saved_head_revision_id"] == w3_saved["saved_head_revision_id"]
        assert tour.view()["state"]["week"]["week"] == 3



@pytest.mark.parametrize("name", ["meta.json", "branches.json", "revisions.jsonl", "manifest.json", "blobs/" + "a" * 64])
def test_export_enforces_reader_member_limits_before_compression(monkeypatch, name):
    from beta_engine.experiment_gen2.portable import container

    monkeypatch.setattr(container, "MAX_METADATA_MEMBER_BYTES", 128)
    monkeypatch.setattr(container, "MAX_SINGLE_BLOB_BYTES", 256)
    limit = 256 if name.startswith("blobs/") else 128
    with zipfile.ZipFile(io.BytesIO(), "w") as archive:
        with pytest.raises(PortableArchiveError) as error:
            container.write_zip_member(archive, name, b"a" * (limit + 1))
        assert error.value.code == "archive_too_large"
        assert not archive.infolist()
        container.write_zip_member(archive, name, b"a" * limit)
        assert archive.getinfo(name).file_size == limit
        expected = zipfile.ZIP_STORED if name.startswith("blobs/") else zipfile.ZIP_DEFLATED
        assert archive.getinfo(name).compress_type == expected


@pytest.mark.parametrize("directory", [False, True])
def test_export_never_finalizes_after_a_short_write(directory):
    from beta_engine.experiment_gen2.portable.container import _MemberWindowHashStream

    class ShortSink(io.BytesIO):
        def write(self, data):
            return super().write(data[:-1])

    sink = ShortSink()
    stream = _MemberWindowHashStream(sink)
    stream.write(b"payload")
    with pytest.raises(PortableArchiveError) as error:
        if directory:
            stream.finalize()
        else:
            stream.commit_window()
    assert error.value.code == "storage_unavailable"
    with pytest.raises(PortableArchiveError, match="Cannot resume"):
        stream.finalize()
    assert sink.getvalue() == b"payloa"


def test_stream_export_never_truncates_its_source(tmp_path):
    from beta_engine.experiment_gen2.portable.container import write_archive_stream

    source = tmp_path / "career.sqlite"
    source.write_bytes(b"untouched")
    with pytest.raises(FileExistsError):
        write_archive_stream(source, None, source)
    assert source.read_bytes() == b"untouched"


def test_full_export_budget_includes_directory_and_leaves_no_published_file(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.portable import container

    registry = _make_registry(tmp_path / "source")
    created = registry.create(command_id="create-budget-probe", name="Budget Probe", package_key=None)
    source = registry.open(created.run_id, created.branch_id).path
    before = _file_sha(source)
    preview = preview_full_export(source)
    budget = preview["archive_size_bytes"]
    destination = tmp_path / "bounded.sqg2"
    evidence = dict(expected_branch_heads=preview["expected_branch_heads"],
                    expected_archive_digest=preview["archive_digest"])
    monkeypatch.setattr(container, "DEFAULT_MAX_ARCHIVE_BYTES", budget - 1)
    with pytest.raises(PortableArchiveError) as error:
        preview_full_export(source)
    assert error.value.code == "archive_too_large"
    with pytest.raises(PortableArchiveError) as error:
        export_full_archive(source, destination, **evidence)
    assert error.value.code == "archive_too_large"
    assert not destination.exists()
    assert not list(tmp_path.glob(".gen2-export-*"))
    assert _file_sha(source) == before

    monkeypatch.setattr(container, "DEFAULT_MAX_ARCHIVE_BYTES", budget)
    assert preview_full_export(source) == preview
    receipt, raw = export_full_archive(source, destination, **evidence)
    assert raw is None and receipt == preview
    assert destination.stat().st_size == budget
    assert _file_sha(destination) == preview["archive_digest"]
    assert _file_sha(source) == before


def test_revision_budget_includes_the_last_newline(monkeypatch):
    from types import SimpleNamespace
    from beta_engine.experiment_gen2.portable import container

    snapshot = SimpleNamespace(revisions=[("one", "branch", 1, "a" * 64, "{}"),
                                         ("two", "branch", 2, "b" * 64, "{}")])
    data = container._serialize_revisions(snapshot)
    assert data.endswith(b"\n") and data.count(b"\n") == 2
    monkeypatch.setattr(container, "MAX_METADATA_MEMBER_BYTES", len(data))
    assert container._serialize_revisions(snapshot) == data
    monkeypatch.setattr(container, "MAX_METADATA_MEMBER_BYTES", len(data) - 1)
    with pytest.raises(PortableArchiveError) as error:
        container._serialize_revisions(snapshot)
    assert error.value.code == "archive_too_large"


@pytest.mark.parametrize(
    "local_chain, archive_chain, forward, reverse",
    [
        ((), ("a",), "only_in_archive", "only_in_local"),
        (("a", "b"), ("a", "b"), "identical", "identical"),
        (("a", "b"), ("a", "b", "c", "d"), "archive_ahead", "local_ahead"),
        (("a", "b"), ("a", "c"), "diverged", "diverged"),
        (("a", "b"), ("a", "c", "d"), "diverged", "diverged"),
        (("a",), ("b",), "diverged", "diverged"),
    ],
)
def test_same_run_branch_relations_follow_saved_heads_in_both_directions(local_chain, archive_chain, forward, reverse):
    from beta_engine.experiment_gen2.portable.identity import _branch_relation

    def summary(chain):
        if not chain:
            return None
        return {"head_root": chain[-1], "roots": set(chain), "revision_count": len(chain), "week": 2}

    local, archive = summary(local_chain), summary(archive_chain)
    assert _branch_relation(local, archive) == forward
    assert _branch_relation(archive, local) == reverse


@pytest.mark.parametrize(
    "relations, expected",
    [
        ({"identical"}, "identical"),
        ({"identical", "only_in_archive", "archive_ahead"}, "archive_ahead"),
        ({"identical", "only_in_local", "local_ahead"}, "local_ahead"),
        ({"archive_ahead", "local_ahead"}, "diverged"),
        ({"only_in_local", "only_in_archive"}, "diverged"),
        ({"identical", "archive_ahead", "diverged"}, "diverged"),
    ],
)
def test_same_run_comparison_never_privileges_one_branch(relations, expected):
    from beta_engine.experiment_gen2.portable.identity import _overall_relation

    assert _overall_relation(relations) == expected


def _packed_document(store, document):
    return store.put_blob(json.dumps(document, sort_keys=True, separators=(",", ":")))


@pytest.mark.parametrize("kind, field, location", [
    ("g2.l5.page.v1", "segments", "pages"),
    ("g2.l5.segment.v1", "elements", "tail"),
])
def test_closed_history_requires_explicit_child_lists(tmp_path, kind, field, location):
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    with closing(L5Store(tmp_path / "incomplete.sqlite", create=True)) as store:
        node = _packed_document(store, {"kind": kind, "seq": "tour.matches", "start": 0})
        closed = {"tour.matches": {location: [node], "base": 1}}
        summary = _packed_document(store, {"closed": closed})
        with pytest.raises(PortableArchiveError, match=field) as error:
            collect_reachable_blobs(store, [{"summary": summary}])
        assert error.value.code == "invalid_closed_sequence"


@pytest.mark.parametrize("source, code", [
    ("summary", "corrupt_source_blob"),
    ("manifest", "corrupt_source_blob"),
    ("manual", "corrupt_source_blob"),
    ("closed", "invalid_closed_sequence"),
])
def test_graph_rejects_non_object_metadata_with_a_structured_error(tmp_path, source, code):
    from beta_engine.experiment_gen2.l5_storage_health_types import MANIFEST_KEYS
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    with closing(L5Store(tmp_path / "wrong-shape.sqlite", create=True)) as store:
        digest = _packed_document(store, {"closed": []} if source == "closed" else [])
        header = {
            "closed": {"summary": digest},
            "summary": {"summary": digest},
            "manifest": {"components": {MANIFEST_KEYS[0]: digest}},
            "manual": {"components": {"manual_standalone": digest}},
        }[source]
        with pytest.raises(PortableArchiveError) as error:
            collect_reachable_blobs(store, [header])
        assert error.value.code == code


@pytest.mark.parametrize("source", ["manifest", "manual"])
def test_archive_cancel_between_component_reads_preserves_retry(tmp_path, source):
    from beta_engine.experiment_gen2.l5_storage_health_types import MANIFEST_KEYS
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    with closing(L5Store(tmp_path / "components.sqlite", create=True)) as store:
        members = [_packed_document(store, {"match": index}) for index in range(2)]
        if source == "manual":
            key = "manual_standalone"
            documents = [{"match_refs": [{"digest": member}]} for member in members]
        else:
            key = MANIFEST_KEYS[0]
            documents = [{"seqs": {"tour.matches": {"window": [member]}}} for member in members]
        metadata = [_packed_document(store, document) for document in documents]
        headers = [{"components": {key: digest}} for digest in metadata]
        with pytest.raises(PortableArchiveError) as error:
            collect_reachable_blobs(store, headers, cancel_check=lambda: store.counters.blobs_read >= 1)
        assert error.value.code == "operation_cancelled"
        assert store.counters.blobs_read == 1
        reachable, authenticated = collect_reachable_blobs(store, reversed(headers))
        assert reachable == tuple(sorted(members + metadata))
        assert authenticated == set(metadata)


@pytest.mark.parametrize("page_size, reads", [(64, 2), (2, 3)])
def test_archive_cancel_before_next_closed_segment_and_retry(tmp_path, monkeypatch, page_size, reads):
    from beta_engine.experiment_gen2 import l5store
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    monkeypatch.setattr(l5store, "PAGE", page_size)
    with closing(L5Store(tmp_path / "closed.sqlite", create=True)) as store:
        sequence = l5store.ClosedSeq("tour.matches")
        members = [_packed_document(store, {"match": index}) for index in range(2)]
        segments = [sequence.append(store, [digest], [], start=i) for i, digest in enumerate(members)]
        summary = _packed_document(store, {"closed": {sequence.name: sequence.to_json()}})
        headers = [{"summary": summary}]
        with pytest.raises(PortableArchiveError) as error:
            collect_reachable_blobs(store, headers, cancel_check=lambda: store.counters.blobs_read >= reads)
        assert error.value.code == "operation_cancelled"
        assert store.counters.blobs_read == reads  # summary, optional page, first segment
        reachable, authenticated = collect_reachable_blobs(store, headers)
        assert reachable == tuple(sorted([summary, *sequence.pages, *segments, *members]))
        assert authenticated == {summary, *sequence.pages, *segments}
