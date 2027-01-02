"""Small independent L5 creation, actual loopback Admin processes and CLI replay."""

import json
import sqlite3
import subprocess
from contextlib import closing

import pytest

from tests.api.test_calendar_tour_flow import command
from tests.api.test_gen2_admin_restore import _restore
from tests.support.gen2_http import call, gen2_save, serve
from tests.support.gen2_native import NativeScenario, run_cli as run_cli


def _create(path, seed=802):
    return NativeScenario(name="Native Eight", seed=seed).create(path).opening


def _saved(path, opening):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables and all(name.startswith("l5_") for name in tables)
        assert not db.execute("SELECT 1 FROM l5_drafts").fetchone()
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        rows = db.execute("SELECT root, header FROM l5_revisions ORDER BY sequence").fetchall()
        assert rows[0][0] == opening["root"]
        header = json.loads(rows[0][1])
        assert header["revision_id"] == opening["revision_id"]
        assert header["kind"] == "g2_l5_creation" and header["sequence"] == 1
        assert header["parent_revision_id"] is None and header["parent_root"] is None
        assert header["steps"] == [] and "migrated_from" not in header["change_summary"]
        return rows


@pytest.mark.smoke
def test_native_creation_through_restore_and_replay(tmp_path, monkeypatch):
    # This witness compares the complete Tour state, including receipts and
    # ranking history. The overview intentionally omits those in on-demand mode.
    # Keep every other optimization selected by the caller's profile.
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
    path = tmp_path / "career.sqlite"
    opening = _create(path)
    owner = ("--run", opening["run_id"], "--branch", opening["branch_id"])
    root = opening["revision_id"]
    initial = _saved(path, opening)
    assert len(initial) == 1
    route = f"/admin/runs/{owner[1]}/branches/{owner[3]}/calendar-tour"
    with serve(path, *owner) as (base, health):
        assert health["engine"] == "gen2"
        url = base + route
        history = call("GET", url + "/saved-revisions", 200)
        assert history["native_root_revision_id"] == root
        assert "migration_base_revision_id" not in history
        first = call("GET", url, 200)
        assert first["saved"] and first["sporting_saved"] and first["draft_version"] == 0
        assert first["saved_head_revision_id"] == root
        assert first["state"]["week"]["week"] == 1 and not first["state"]["receipts"]
        assert len(first["players"]) == 8
        cmd = command(first, "transition", name="first-week")
        review = call("POST", url + "/preview", 200, cmd)
        assert call("GET", url, 200) == first
        body = {
            "command": cmd,
            "expected_preview_fingerprint": review["preview_fingerprint"],
            "explicit_confirmation": True,
        }
        result = call("POST", url + "/execute", 201, body)
        assert call("POST", url + "/execute", 201, body) == result
        draft = call("GET", url, 200)
        assert not draft["saved"] and draft["state"]["week"]["week"] == 2
        assert draft["saved_head_revision_id"] == root
        saved_id = gen2_save(url, draft)
    with serve(path, *owner) as (base, _):
        url = base + route
        warm = call("GET", url, 200)
        assert warm["saved_head_revision_id"] == saved_id and warm["saved"]
        assert warm["checkpoint_fingerprint"] == draft["checkpoint_fingerprint"]
        assert warm["state"] == draft["state"]
        preflight = call("GET", url + "/saved-revisions/" + root + "/restore-preflight", 200)
        restored_id = _restore(url, root, preflight)
    with serve(path, *owner) as (base, _):
        url = base + route
        restored = call("GET", url, 200)
        assert restored["saved_head_revision_id"] == restored_id and restored["saved"]
        for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "players"):
            assert restored[key] == first[key]
        history = call("GET", url + "/saved-revisions", 200)
        assert [x["revision_id"] for x in history["saved_revisions"]] == [root, saved_id, restored_id]
    report = run_cli("audit", path, *owner)
    assert report == {
        "started_at": root,
        "head": restored_id,
        "anchor": "not-used",
        "steps": 1,
        "revisions": 2,
    }
    assert _saved(path, opening)[:1] == initial


def _damage_root(db, damage):
    """Simulate a replaced header with a matching hash and pointer."""
    from beta_engine.experiment_gen2.l5store import digest_text
    from beta_engine.experiment_gen2.ledger import u_text

    with closing(sqlite3.connect(db)) as conn:
        (old,) = conn.execute("SELECT header FROM l5_revisions").fetchone()
        header = json.loads(old)
        header.update(damage)
        raw = u_text(header)
        digest = digest_text(raw)
        conn.execute("UPDATE l5_revisions SET header=?, root=?", (raw.encode(), digest))
        conn.execute("UPDATE l5_branches SET head_root=?", (digest,))
        conn.commit()


@pytest.mark.pr_critical
def test_native_creation_repeatable_and_authenticated(tmp_path):
    import sys

    # L5's execution profile is process-local and selected before runtime imports.
    subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_native_creation", str(tmp_path)], check=True, timeout=120
    )


_ABORT_REVISION = (
    "CREATE TEMP TRIGGER abort_revision BEFORE INSERT ON main.l5_revisions "
    "BEGIN SELECT RAISE(ROLLBACK, 'forced revision rollback'); END"
)


def _check_initial_rollback(path, options, fingerprint, monkeypatch):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.native_creation import create

    original = L5Store.put_revision

    def abort_initial(store, header):
        store.db.execute(_ABORT_REVISION)
        return original(store, header)

    with monkeypatch.context() as patch:
        patch.setattr(L5Store, "put_revision", abort_initial)
        with pytest.raises(sqlite3.IntegrityError, match="forced revision rollback"):
            create(path, **options, confirmation=fingerprint)
    assert not path.exists()


def _check_save_retry(path, saved, monkeypatch):
    from tests.support.gen2_legacy_rng import L5Runtime, L5Store, audit, step

    run, branch = saved["run_id"], saved["branch_id"]
    with monkeypatch.context() as patch:
        patch.delenv("G2_K27", raising=False)
        with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
            assert not rt.k27_enabled
            step(rt, "transition", "first")
            rt.save("saved-first")
            step(rt, "transition", "second")
            rows = tuple(rt.summary["_index"])
            blobs = rt.sink.pending
            assert rows and blobs

            store.db.execute("PRAGMA busy_timeout=0")
            with closing(sqlite3.connect(path, isolation_level=None)) as other:
                other.execute("BEGIN IMMEDIATE")
                with pytest.raises(sqlite3.OperationalError, match="locked"):
                    rt.save("saved-second")
                other.execute("ROLLBACK")
            assert tuple(rt.summary["_index"]) == rows

            store.db.execute(_ABORT_REVISION)
            with pytest.raises(sqlite3.IntegrityError, match="forced revision rollback"):
                rt.save("saved-second")
            assert not store.db.in_transaction
            assert rt.sink.pending is blobs and tuple(rt.summary["_index"]) == rows
            assert store.branch_head(run, branch)[0] == "saved-first"
            store.db.execute("DROP TRIGGER abort_revision")
            rt.save("saved-second")
            assert set(rows) <= set(store.db.execute("SELECT kind, key, segment, position FROM l5_index"))
        assert audit(path, run, branch, 2)["audit"]["head"] == "saved-second"


def _check_repeatability(tmp_path, monkeypatch):
    """Build independently. Neither bootstrap may create a stock store or call an import."""
    import shutil
    import sys
    from pathlib import Path

    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2 import internal, l2
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.native_creation import (
        RunCalendarInitialPoolPreviewRequest,
        create,
    )

    def unexpected(*args, **kwargs):
        pytest.fail("Native creation must not construct or import a stock database")

    monkeypatch.setattr(internal, "migrate", unexpected)
    monkeypatch.setattr(l2, "import_run_l2", unexpected)
    monkeypatch.setattr(l2, "L2Store", unexpected)
    from beta_engine.infrastructure.db.models import Base

    monkeypatch.setattr(Base.metadata, "create_all", unexpected)
    databases = []

    def observe(event, args):
        if event == "sqlite3.connect":
            databases.append(str(args[0]))

    sys.addaudithook(observe)
    options = dict(
        name="Native repeat",
        clock=RunCalendar(61, 37, 2000, 2),
        generation=RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world", target_pool_size=8, seed=802
        ),
    )
    first, second = tmp_path / "left.sqlite", tmp_path / "right.sqlite"
    review = create(first, **options)
    assert review["command"]["weekly_rng"] == "logical-week.v2"
    assert not first.exists() and not databases
    for suffix in ("-wal", "-shm", "-journal"):
        target = tmp_path / (suffix + ".sqlite")
        sidecar = target.with_name(target.name + suffix)
        sidecar.write_bytes(b"belongs to another career")
        with pytest.raises(FileExistsError):
            create(target, **options, confirmation=review["preview_fingerprint"])
        assert sidecar.read_bytes() == b"belongs to another career" and not target.exists()
    with pytest.raises(ValueError, match="Creation inputs"):
        create(first, **options, confirmation="0" * 64)
    assert not first.exists()
    _check_initial_rollback(first, options, review["preview_fingerprint"], monkeypatch)
    saved = create(first, **options, confirmation=review["preview_fingerprint"])
    assert create(second, **options, confirmation=review["preview_fingerprint"]) == saved
    assert databases and all(name == ":memory:" or Path(name).name == "new.sqlite" for name in databases)
    assert _saved(first, saved) == _saved(second, saved)
    with pytest.raises(FileExistsError):
        create(first, **options, confirmation=review["preview_fingerprint"])
    assert _saved(first, saved) == _saved(second, saved)
    retry = tmp_path / "retry.sqlite"
    shutil.copyfile(first, retry)
    _check_save_retry(retry, saved, monkeypatch)
    changed = options["generation"].model_copy(update={"seed": 803})
    different = create(tmp_path / "other.sqlite", **{**options, "generation": changed})
    assert different["population_fingerprint"] != saved["population_fingerprint"]
    assert different["checkpoint_fingerprint"] != saved["checkpoint_fingerprint"]
    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    outcomes = []
    for path in (first, second):
        with (
            closing(L5Store(path, run_id=saved["run_id"])) as store,
            closing(L5Runtime.open(store, saved["run_id"], saved["branch_id"])) as runtime,
        ):
            assert runtime.world.lifecycle_policy.requires_turn_pro
            assert runtime.cp.week.calendar == options["clock"]
            assert runtime.payload["run"]["viewer_branch_id"] == saved["branch_id"]
            assert runtime.payload["branch"]["display_name"] == "Timeline 1"
            assert not runtime.cp.events and not runtime.cp.played_continuations
            cmd = CalendarTourCommand.model_validate(command(runtime.tour_view(), "transition"))
            preview = runtime.preview(cmd)[0]
            result = runtime.execute(
                {
                    "command": cmd.model_dump(mode="json"),
                    "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True,
                }
            )
            outcomes.append((preview, result, runtime.cp_fp, runtime.tour_fingerprint))
    assert outcomes[0] == outcomes[1]
    with monkeypatch.context() as publish:
        import os

        target = tmp_path / "raced.sqlite"
        link = os.link

        def competing_writer(src, dst):
            target.write_bytes(b"competing writer")
            link(src, dst)

        publish.setattr(os, "link", competing_writer)
        with pytest.raises(FileExistsError):
            create(target, **options, confirmation=review["preview_fingerprint"])
        assert target.read_bytes() == b"competing writer"

    for index, damage in enumerate(
        (
            {"parent_revision_id": "missing"},
            {"kind": "g2_l5_migration"},
            {"change_summary": {"kind": "g2_l5_creation"}},
            {"steps": ["0" * 64]},
        )
    ):
        bad = tmp_path / f"bad-{index}.sqlite"
        shutil.copyfile(first, bad)
        _damage_root(bad, damage)
        with closing(L5Store(bad, run_id=saved["run_id"])) as store:
            with pytest.raises(G2IntegrityError):
                store.authenticated_lineage(saved["run_id"], saved["branch_id"])


if __name__ == "__main__":
    import sys
    from pathlib import Path

    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    with pytest.MonkeyPatch.context() as patch:
        _check_repeatability(Path(sys.argv[1]), patch)
