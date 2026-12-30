"""Portable must reauthenticate even the events shared by consecutive forks."""

import json
import sqlite3
import zlib
from contextlib import closing

import pytest

from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.l5store import L5Store, digest_text
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_creation import create
from beta_engine.experiment_gen2.portable import (
    PortableArchiveError,
    export_full_archive,
    import_standalone_archive,
    preview_full_export,
)
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from tests.experiment_gen2.test_gen2_portable_full_archive import (
    _resign_manifest_entry,
    _rewrite_zip,
)
from tests.support.gen2_portable_support import ranked_cup_package, run_replay_audit
from tools.bench_gen2_portable_archive import _play_opening_cup, _step

pytestmark = pytest.mark.smoke


@pytest.fixture(scope="module")
def cup(tmp_path_factory):
    """Two copies of the final plus a fork from the immutable semifinal revision."""
    path = tmp_path_factory.mktemp("portable-cup") / "source.sqlite"
    clock = RunCalendar(
        schema_version="run_calendar.v1", weeks_per_year=6, season_start_year_week=2, start_year=2030, season_count=2,
    )
    package = ranked_cup_package(clock.to_metadata(), edition_id="bench-cup")
    generation = RunCalendarInitialPoolPreviewRequest(world_package_id="official_fax_world", seed=802, target_pool_size=24)
    options = {
        "name": "Portable validation", "clock": clock, "generation": generation, "edition_package": package,
        "weekly_rng": "sport-rng.v3",
    }
    with configured_l5_verification_env():
        preview = create(path, **options)
        source = create(path, **options, confirmation=preview["preview_fingerprint"])
        run, primary = source["run_id"], source["branch_id"]
        with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, primary)) as rt:
            _play_opening_cup(rt, package, lambda action: f"rev-{action}")
            semis = next(head for head in rt.ancestors() if head[0] == "rev-slot-2")
            version = store.db.execute("PRAGMA data_version").fetchone()[0]
            rt.fork("fork-semis", "rev-semis", target_saved=semis, reviewed_version=version)
            window = rt.windows["cp.events"]
            shared = next(digest for digest, event in zip(window.digests, window.objs, strict=True)
                          if getattr(event, "accepted", ()))

    preview = preview_full_export(path)
    assert [b["branch_id"] for b in preview["branches"]] == [primary, "fork-alt-a", "fork-semis"]
    _, raw = export_full_archive(
        path, expected_branch_heads=preview["expected_branch_heads"], expected_archive_digest=preview["archive_digest"],
    )
    return raw, shared, preview


@pytest.fixture(autouse=True)
def fast_profile(monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_PROFILE", "fast")


@pytest.mark.parametrize(("after", "damage", "reason"), [
    (1, "digest", "does not match its digest"),
    (1, "body", "does not inflate"),
    (2, "missing", "is missing"),
    (2, "ancestor", "rev-slot-2 header does not match its bound root"),
    (2, "head", "fork-semis has no HEAD with its own bound root"),
])
def test_damage_between_branch_checks_aborts_import(cup, tmp_path, after, damage, reason):
    raw, shared, preview = cup
    completed = []

    def change_stage(stage, current, total):
        if stage != "verifying_runtime":
            return
        assert total == 3
        completed.append(current)
        if current != after:
            return

        # A separate writer changes only this disposable import, after initial
        # ZIP, blob and health checks and the previous branch's complete audit.
        staged, = tmp_path.glob(".gen2-import-*/staged.sqlite")
        with closing(sqlite3.connect(staged, isolation_level=None)) as db:
            if damage == "ancestor":
                changed = db.execute("UPDATE l5_revisions SET header='{}' WHERE revision_id='rev-slot-2'")
            elif damage == "head":
                rid, root = preview["expected_branch_heads"]["fork-alt-a"]
                changed = db.execute(
                    "UPDATE l5_branches SET head_revision_id=?, head_root=? WHERE branch_id='fork-semis'", (rid, root),
                )
            elif damage == "missing":
                changed = db.execute("DELETE FROM l5_blobs WHERE digest=?", (shared,))
            else:
                body = zlib.compress(b"{}") if damage == "digest" else b"invalid"
                changed = db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, shared))
            assert changed.rowcount == 1

    with pytest.raises(PortableArchiveError, match=reason) as error:
        import_standalone_archive(raw, tmp_path / "import.sqlite", progress=change_stage)
    assert error.value.code == "corrupt_archive"
    assert completed == list(range(1, after + 1))
    assert not list(tmp_path.iterdir())


def test_forged_fork_origin_rejected_after_two_valid_branches(cup, tmp_path):
    raw, _, _ = cup

    def change_fork(members):
        manifest = json.loads(members["manifest.json"][0])
        last = manifest["branches"][-1]
        assert last["from_revision_id"] == "rev-slot-2"
        last["from_revision_id"] = "rev-slot-3"
        members["manifest.json"] = json.dumps(manifest).encode(), members["manifest.json"][1]
        members["branches.json"] = json.dumps(manifest["branches"]).encode(), members["branches.json"][1]
        _resign_manifest_entry(members, "branches.json")

    progress = []
    with pytest.raises(PortableArchiveError, match="fork-semis metadata differs") as error:
        import_standalone_archive(
            _rewrite_zip(raw, change_fork), tmp_path / "import.sqlite",
            progress=lambda stage, i, n: progress.append((stage, i, n)),
        )
    assert error.value.code == "invalid_manifest"
    assert [i for stage, i, _ in progress if stage == "verifying_runtime"] == [1, 2]
    assert not list(tmp_path.iterdir())


def test_older_fork_replays_only_its_history_and_detects_a_damaged_step(cup, tmp_path):
    raw, _, preview = cup
    target = tmp_path / "import.sqlite"
    receipt = import_standalone_archive(raw, target, expected_archive_digest=preview["archive_digest"])
    run = receipt["run_id"]
    with closing(L5Store(target, run_id=run)) as store:
        for branch, head in preview["expected_branch_heads"].items():
            assert store.branch_head(run, branch) == tuple(head)
        chain = store.authenticated_lineage(run, "fork-semis")
        assert [rid for rid, _, _ in chain[:2]] == ["rev-semis", "rev-slot-2"]
        audit = run_replay_audit(store, run, "fork-semis")
        assert audit["anchor"] == "not-used"
        assert audit["head"] == "rev-semis" and audit["started_at"] == chain[-1][0]
        assert audit["steps"] == 8

        # Damage a saved semifinal command in the temporary imported copy only.
        command, = chain[1][2]["steps"]
        store.db.execute("UPDATE l5_blobs SET body=x'00' WHERE digest=?", (command,))
        with pytest.raises(G2IntegrityError, match=command[:12]):
            run_replay_audit(store, run, "fork-semis")


def test_changed_numerics_neither_borrows_nor_survives_origin_verification(cup, tmp_path, monkeypatch):
    raw, _, preview = cup
    db = tmp_path / "synthetic.sqlite"
    receipt = import_standalone_archive(raw, db, expected_archive_digest=preview["archive_digest"])
    run = receipt["run_id"]
    pointer = "fork-alt-a"
    with configured_l5_verification_env(), closing(L5Store(db, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, receipt["primary_branch_id"], pointer=pointer)) as rt:
            _step(rt, "transition", "advance-other-fork")
            rt.save("rev-next")
            header = store.read_header(run, rt.head_id, rt.head_root)

        # A synthetic Save with valid blob hash, revision root and parent links
        # but a different arithmetic contract from its actual creation revision.
        summary = store.get_json(header["summary"])
        command = summary["facts"]["native_creation"]["command"]
        assert command["weekly_rng"] == "sport-rng.v3" and "numerics" not in command
        command["numerics"] = "sport-math.v3.candidate.1"
        header["summary"] = store.put_blob(u_text(summary))
        text = u_text(header)
        root = digest_text(text)
        expected = store.branch_head(run, pointer)
        store.db.execute("UPDATE l5_revisions SET root=?, header=? WHERE revision_id='rev-next'", (root, text.encode()))
        store.move_branch(run, pointer, "rev-next", root, expected=expected)

    modified = preview_full_export(db)
    _, other = export_full_archive(
        db, expected_branch_heads=modified["expected_branch_heads"], expected_archive_digest=modified["archive_digest"],
    )
    opened = []
    original = L5Runtime._load_head

    def observe(rt, **kwargs):
        opened.append((rt.pointer_id, rt.decoded_before is not None))
        return original(rt, **kwargs)

    monkeypatch.setattr(L5Runtime, "_load_head", observe)
    target = tmp_path / "target.sqlite"
    with pytest.raises(PortableArchiveError, match="Native opening differs from its authenticated root") as error:
        import_standalone_archive(other, target)
    assert error.value.code == "corrupt_archive"
    assert opened == [(receipt["primary_branch_id"], False), (pointer, False)]
    assert not target.exists()
