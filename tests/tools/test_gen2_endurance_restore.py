"""Small staging checks; never opens or runs the large endurance fixture."""

import sqlite3

import pytest

from tools.gen2_controlled_bench import endurance_restore as proof
from tools.gen2_controlled_bench.cold_saved_inspect import digest


def manifest():
    def row(stage, ordinal, number, **attrs):
        return {"stage": stage, "head": f"generated-{ordinal}", "root": str(ordinal) * 64,
                "sqlite_sha256": str(ordinal + 4) * 64, "sqlite_bytes": 1000 * number,
                "revisions": number, **attrs}

    return [
        {"stage": "workspace_generated", "source": proof.PRODUCER},
        row("created", 1, 1, players=1000, installed_editions=24, horizon=3),
        row("next_season_exact_cold", 2, 49, season=2, week=1, closed_seasons=[0]),
        row("next_season_exact_cold", 3, 92, season=3, week=1, closed_seasons=[0, 1]),
        row("retained_clean_checkpoint", 3, 92),
        row("retained_clean_checkpoint", 2, 49),
    ]


def mini_pins():
    return tuple(tuple(row[k] for k in proof.IDENTITY) for row in manifest()[1:4])


def test_bind_exact_s2_and_s3_producer_records():
    initial, bookmark, last = proof.validate_manifest(manifest(), pins=mini_pins())
    assert (initial["head"], bookmark["head"], last["head"]) == ("generated-1", "generated-2", "generated-3")


@pytest.mark.parametrize("mutate", [
    lambda rows: rows.pop(2),
    lambda rows: rows.pop(),
    lambda rows: rows.append(rows[2].copy()),
    lambda rows: rows[4].update(sqlite_sha256="b" * 64),
    lambda rows: rows[1].update(players=128),
    lambda rows: rows[2].update(revisions=True),
    lambda rows: rows[0].update(source="unreviewed"),
    lambda rows: rows[2].update(closed_seasons=[]),
    lambda rows: rows[3].update(head="generated-other"),
])
def test_incomplete_or_conflicting_witness_refused(mutate):
    rows = manifest()
    mutate(rows)
    with pytest.raises(RuntimeError):
        proof.validate_manifest(rows, pins=mini_pins())


def test_validate_small_real_sqlite_never_mutates_source(tmp_path):
    path = tmp_path / "synthetic.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE l5_meta (key TEXT, value TEXT);
        INSERT INTO l5_meta VALUES ('run_id','synthetic-run');
        CREATE TABLE l5_branches (branch_id TEXT, head_revision_id TEXT, head_root TEXT);
        CREATE TABLE l5_revisions (revision_id TEXT, sequence INTEGER, root TEXT);
        CREATE TABLE l5_drafts (branch_id TEXT);
        """)
        db.execute("INSERT INTO l5_branches VALUES ('synthetic-branch','generated-3',?)", ("3" * 64,))
        db.execute("INSERT INTO l5_revisions VALUES ('generated-1',1,?),('generated-3',2,?)", ("1" * 64, "3" * 64))
    path.chmod(0o400)
    before = {"head": "generated-3", "root": "3" * 64, "revisions": 2,
              "sqlite_bytes": path.stat().st_size, "sqlite_sha256": digest(path)}
    genesis = {"head": "generated-1", "root": "1" * 64}
    assert proof.source_owner(path, genesis, before) == {
        "run_id": "synthetic-run", "branch_id": "synthetic-branch", "revision_id": "generated-1"
    }
    assert digest(path) == before["sqlite_sha256"]
    path.with_name("synthetic.sqlite-wal").write_bytes(b"pending")
    with pytest.raises(ValueError, match="WAL/journal"):
        proof.source_owner(path, genesis, before)
