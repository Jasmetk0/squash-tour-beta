"""Inventory of authenticated historical native fork inputs, with real sporting commands."""
from contextlib import closing
import sqlite3

import pytest

from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_admin_restore import _digest
from tests.api.test_gen2_stock_migration_plan import _branches, _plan
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke


def test_native_fork_dependency_plan_preserves_exact_historical_sources(tmp_path, monkeypatch):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    path = tmp_path / "source.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as stock:
        repo = ready(stock, 52, population=8)
        execute(stock, command(inspect(stock), "next-match", name="source-partial"))
        source_partial = save_tour(stock)["revision_id"]
        source_record = repo.get_branch_saved_revision(revision_id=source_partial)
        created = fork(stock, source_partial, name="Independent partial slot")
        target_id = created["branch_id"]
        target = Tour(stock, target_id)
        assert target.view()["next_slot"]["remaining"] == 3
        target.execute("next-match", "target-owned-match")
        target_partial = target.save()["revision_id"]
        target_record = repo.get_branch_saved_revision(revision_id=target_partial)

        nested_created = fork(stock, target_partial, branch=target_id, name="Nested independent slot")
        nested_id = nested_created["branch_id"]
        nested = Tour(stock, nested_id)
        assert nested.view()["next_slot"]["remaining"] == 2
        nested.execute("next-match", "nested-owned-match")
        nested_head = nested.save()["revision_id"]

        # Both source branches advance after their historical binding has
        # been captured. A manifest that substitutes current HEAD is wrong.
        target.execute("next-slot", "target-later")
        target_latest = target.save()["revision_id"]
        execute(stock, command(inspect(stock), "next-slot", name="source-later"))
        source_latest = save_tour(stock)["revision_id"]
        assert source_latest != source_partial
        assert target_latest != target_partial

    digest = _digest(path)
    report = _plan(path)
    assert _digest(path) == digest
    entries = _branches(report)
    assert set(entries) == {"branch", target_id, nested_id}
    assert entries["branch"]["saved_head_revision_id"] == source_latest
    assert entries[target_id]["saved_head_revision_id"] == target_latest
    assert entries[nested_id]["saved_head_revision_id"] == nested_head
    assert not report["full_run_migration_supported"]

    target_manifest = entries[target_id]["stock_native_fork_dependencies"]
    nested_manifest = entries[nested_id]["stock_native_fork_dependencies"]
    manifests = {m["revision_id"]: m for m in report["native_fork_dependency_manifests"]}
    assert set(manifests) == {target_partial, target_latest, nested_head}
    assert target_manifest == manifests[target_latest]
    assert nested_manifest == manifests[nested_head]
    for manifest, record in ((target_manifest, source_record),
                             (manifests[target_partial], source_record),
                             (nested_manifest, target_record)):
        assert manifest["source_binding"]["source"] == {
            "branch_id": record.branch_id, "revision_id": record.revision_id,
            "content_hash": record.content_hash,
        }
        assert manifest["root_saved_revision_id"] in manifest["required_saved_revision_ids"]
        assert set(manifest["journal_saved_heads"]) <= set(manifest["required_saved_revision_ids"])
    assert target_manifest["journal_command_count"] == 2
    assert nested_manifest["journal_command_count"] == 1
    assert manifests[target_partial]["journal_command_count"] == 1
    nested_inputs = set(nested_manifest["required_saved_revision_ids"])
    assert {source_partial, target_partial} <= nested_inputs
    assert set(manifests[target_partial]["required_saved_revision_ids"]) <= nested_inputs
    assert source_latest not in nested_inputs and target_latest not in nested_inputs

    rows = report["native_fork_required_saved_rows"]
    row_ids = {row["revision_id"] for row in rows}
    assert len(rows) == len(row_ids)
    assert row_ids == set().union(*(set(m["required_saved_revision_ids"]) for m in manifests.values()))
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for row in rows:
            assert db.execute(
                "SELECT branch_id, content_hash, kind, payload_schema_version, sequence "
                "FROM branch_saved_revisions WHERE revision_id=?", (row["revision_id"],)
            ).fetchone() == tuple(row[k] for k in (
                "branch_id", "content_hash", "kind", "payload_schema_version", "sequence"))
    assert _digest(path) == digest
    print("GEN2_FORK_DEPENDENCY_PLAN_PASS", len(entries), len(manifests), len(rows), flush=True)
