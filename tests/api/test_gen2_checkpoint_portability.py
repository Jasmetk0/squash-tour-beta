"""One real configured parentless L5 career through the existing checkpoint CLI."""

import json
import subprocess
import sys
from contextlib import closing
from dataclasses import replace
from hashlib import file_digest
from pathlib import Path

import pytest

from tests.support.gen2_native_qmain import (
    ADOPTION,
    CompositionCase,
    complete_match_hashes,
    players_in,
    published_professionals,
    same_sporting_state,
)


def checkpoint(*args, error=None):
    command = [sys.executable, "-m", "tools.phase6_checkpoint", *map(str, args)]
    result = subprocess.run(command, cwd=Path(__file__).resolve().parents[2],
                            capture_output=True, text=True, timeout=120, check=False)
    if error is not None:
        assert result.returncode != 0 and error in result.stderr, result
        return None
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def saved_root(career, view):
    actual_head = view["saved_head_revision_id"]
    with closing(career.sqlite()) as db:
        head, root = db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (career.source,),
        ).fetchone()
        assert actual_head == head
    return head, root


def archive_scope(career, view):
    head, root = saved_root(career, view)
    return (*career.owner(), "--saved-head", head, "--root", root)


@pytest.mark.smoke
def test_configured_native_qmain_checkpoint_recovers_exact_saved_play(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    case = CompositionCase(
        "synthetic-portable-qmain", main=4, qualification=4, qualifier_spots=1, main_seed_count=1,
    )
    career = case.create(source_dir)
    archive = tmp_path / "checkpoint"
    target = tmp_path / "recovered.sqlite"

    qualification_ids, main_ids = [], []
    with career.serve() as tour:
        tour.step("transition", "portable-open-w2")
        before_edition = tour.save()
        entrants = published_professionals(before_edition)[:case.entrants]
        assert len(entrants) == case.entrants == 7
        tour.step("create-edition", "portable-accept-field", data={
            "schema_version": ADOPTION,
            "edition_id": case.edition_id,
            "player_ids": entrants,
        })
        tour.save()
        tour.step("transition", "portable-announce-w3")
        tour.save()
        tour.step("transition", "portable-open-w4")
        tour.save()

        for slot, count in enumerate(case.rounds[0], 1):
            played = tour.step("next-slot", f"portable-q-{slot}")
            assert played["slot"] == slot
            assert len(played["match_ids"]) == count
            qualification_ids.extend(played["match_ids"])

        # Pending play must not leak via the transport: it requires a clean
        # whole SQLite checkpoint, and a failed capture publishes nothing.
        dirty = tour.view()
        assert not dirty["saved"]
        checkpoint("create", career.database, archive, *archive_scope(career, dirty),
                   error="Save the Working Draft before capture")
        assert not archive.exists()
        tour.save()
        main_field = players_in(tour.view()["next_slot"]["matches"])
        assert len(main_field) == case.main

        for slot, count in enumerate(case.rounds[1], 1 + len(case.rounds[0])):
            played = tour.step("next-slot", f"portable-main-{slot}")
            assert played["slot"] == slot
            assert len(played["match_ids"]) == count
            main_ids.extend(played["match_ids"])
        tour.save()
        tour.step("confirm-result", "portable-confirm-result", edition_id=case.edition_id)
        tour.save()
        tour.step("transition", "portable-publish-w5")
        published = tour.save()
        history = tour.lineage()

    head, root = saved_root(career, published)
    ids = qualification_ids + main_ids
    assert len(set(ids)) == len(ids) == 6 and len(qualification_ids) == len(main_ids) == 3
    assert published["state"]["week"]["week"] == 5
    edition = published["edition_evidence"][case.edition_id]
    recorded = {m["match_id"]: m for m in edition["matches"]}
    assert set(recorded) == set(ids)
    assert all(m["rally_count"] > 0 for m in recorded.values())
    qualifier = recorded[qualification_ids[-1]]["winner_player_id"]
    assert qualifier in main_field
    main_winner = recorded[main_ids[-1]]["winner_player_id"]
    points = {p["player_id"]: p for p in edition["results"]}
    assert points[qualifier]["qualification_points"] == 7
    assert points[main_winner]["main_points"] == 100
    ranking = {row["player_id"]: row["points"] for row in published["state"]["rankings"][-1]["rows"]}
    assert points.keys() <= ranking.keys()
    assert all(ranking[player] == award["qualification_points"] + award["main_points"]
               for player, award in points.items())
    matches = complete_match_hashes(career, head, ids)
    before = digest(career.database)

    captured = checkpoint("create", career.database, archive, *archive_scope(career, published))
    manifest_path = archive / "manifest.json"
    assert captured == {"manifest_sha256": digest(manifest_path), "saved_head": head, "root": root}
    assert sorted(p.name for p in archive.iterdir()) == ["career.sqlite", "manifest.json"]
    manifest = json.loads(manifest_path.read_bytes())
    assert manifest["verification"]["sqlite"]["integrity_check"] == "ok"
    assert manifest["verification"]["sqlite"]["working_draft"] == "clean"
    assert manifest["verification"]["saved"]["commands"] == 10
    assert digest(career.database) == before

    # A distinct destination needs an independently retained receipt.
    checkpoint("restore", archive, target, "--manifest-sha256", "0" * 64, "--replay",
               error="Manifest does not match the independent receipt")
    assert not target.exists()
    # Hide the original database and package during both import and restart.
    source_dir.rename(tmp_path / "sealed-source")
    assert not career.database.exists()
    restored = checkpoint("restore", archive, target, "--manifest-sha256", captured["manifest_sha256"], "--replay")
    assert {k: restored[k] for k in captured} == captured
    assert restored["replay"] == {
        "anchor": "not-used",
        "started_at": career.root,
        "head": head,
        "revisions": len(history["saved_revisions"]) - 1,
        "steps": 10,
    }
    restored_before = digest(target)
    assert restored_before == manifest["database"]["sha256"] == digest(archive / "career.sqlite")
    checkpoint("restore", archive, target, "--manifest-sha256", captured["manifest_sha256"], "--replay",
               error="FileExistsError")
    assert digest(target) == restored_before

    recovered = replace(career, database=target)
    with recovered.serve() as restarted:
        view = restarted.view()
        assert view["saved"] and saved_root(recovered, view) == (head, root)
        same_sporting_state(view, published)
        assert restarted.lineage() == history
    assert complete_match_hashes(recovered, head, ids) == matches
    assert recovered.audit() == restored["replay"]
    assert digest(tmp_path / "sealed-source" / career.database.name) == before
    assert digest(archive / "career.sqlite") == restored_before
