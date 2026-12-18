"""The existing private checkpoint tool carries authentic legacy/manual rosters."""

import json
import shutil

import pytest

from beta_engine.experiment_gen2.ledger import sha, u_text
from tests.api.test_gen2_checkpoint_portability import archive_scope, checkpoint, digest
from tests.api.test_gen2_empty_standalone import _review, _save
from tests.api.test_gen2_manual_roster import (
    LEGACY_MATCH_DIGEST,
    LEGACY_MATCH_ROOT,
    add,
    match_data,
)
from tests.application.test_standalone_match_acceptance import _player
from tests.support.gen2_http import call, run_cli, serve
from tests.support.gen2_native import NativeCareer


def _capture(career, archived, view, expected_schema, steps, matches):
    before = digest(career.database)
    capture = checkpoint("create", career.database, archived, *archive_scope(career, view))
    assert digest(career.database) == before
    manifest = json.loads((archived / "manifest.json").read_bytes())
    proof = manifest["verification"]["saved"]
    assert manifest["format"] == "squash.reference.sqlite.v1"
    assert manifest["verification"]["sqlite"]["integrity_check"] == "ok"
    assert proof["manual_state_schema"] == expected_schema
    assert proof["origin"] == [career.root, career.opening["root"]]
    assert proof["commands"] == steps
    assert proof["matches"] == matches
    assert len(proof["matches_sha256"]) == 64
    assert proof["state_sha256"] == view["draft_fingerprint"]
    assert not ({"inputs", "checkpoint", "tour", "migration"} & set(proof))
    assert capture["root"] == view["saved_head_root"]
    return capture, manifest


@pytest.mark.smoke
def test_existing_checkpoint_restores_exact_legacy_and_v2_no_tour_careers(tmp_path):
    source_dir = tmp_path / "synthetic-source"
    source_dir.mkdir()
    path = source_dir / "career.sqlite"
    cmd = "create-empty", path, "--name", "Synthetic mixed manual compatibility"
    preview = run_cli(*cmd)
    opening = run_cli(*cmd, "--confirm", preview["preview_fingerprint"])
    career = NativeCareer(path, opening)
    route = f"/admin/runs/{career.run}/branches/{career.source}/standalone-match"
    a, b = [
        _player(pid, f"Original {pid}", technique=technique).model_dump(mode="json")
        for pid, technique in (("A", 82), ("B", 75))
    ]
    c = _player("C", "Třetí", technique=81).model_dump(mode="json")
    archived_v1, archived_v2 = tmp_path / "archived-v1", tmp_path / "archived-v2"

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        v = add(url, call("GET", url, 200), "add-player", a, "legacy-add-A")
        v = add(url, v, "add-player", b, "legacy-add-B")
        v, _ = _save(url, v)
        legacy_play = _review(url, v, "simulate", "legacy-A-B", match_data("A", "B"))
        legacy_receipt = call("POST", url + "/execute", 201, legacy_play)
        legacy, _ = _save(url, call("GET", url, 200))
        assert legacy["saved_head_root"] == LEGACY_MATCH_ROOT
    pin_v1 = _capture(career, archived_v1, legacy, "gen2.native_manual_run.v1", 3, 1)
    assert pin_v1[1]["verification"]["saved"]["matches_sha256"] == sha(u_text([
        ["manual-exhibition-1", LEGACY_MATCH_DIGEST],
    ]))

    with serve(path, *career.owner()) as (base, _):
        url = base + route
        assert call("GET", url, 200) == legacy
        draft = add(url, legacy, "add-roster-player", c, "expand-C")
        checkpoint("create", path, archived_v2, *archive_scope(career, draft),
                   error="Save the Working Draft before capture")
        assert not archived_v2.exists()
        roster, _ = _save(url, draft)
        second_play = _review(url, roster, "play-exhibition", "portable-A-C", match_data("A", "C", 137))
        second_receipt = call("POST", url + "/execute", 201, second_play)
        expanded, _ = _save(url, call("GET", url, 200))
        second_id = expanded["saved"]["matches"][-1]["match_id"]
        second_detail = call("GET", f"{url}/matches/{second_id}", 200)
        assert second_detail["saved"] and second_detail["match"]["result"]["rally_log"]["events"]
    pin_v2 = _capture(career, archived_v2, expanded, "gen2.manual_roster_state.v2", 5, 2)
    assert pin_v2[1]["verification"]["saved"]["matches_sha256"] == sha(u_text([
        ["manual-exhibition-1", LEGACY_MATCH_DIGEST],
        [second_id, sha(u_text(second_detail["match"]))],
    ]))

    # A correct independent receipt for a different engine must not authorize
    # manifest-based import, even though its raw SQLite can be compatible.
    different_engine = tmp_path / "different-engine"
    shutil.copytree(archived_v1, different_engine)
    older_manifest = different_engine / "manifest.json"
    changed = json.loads(older_manifest.read_bytes())
    changed["engine"]["commit"] = "de122cdfa91f993b68483069282bea842b0851ea"
    older_manifest.write_text(json.dumps(changed, sort_keys=True) + "\n", encoding="utf-8")
    discarded = tmp_path / "different-engine.sqlite"
    checkpoint("restore", different_engine, discarded, "--manifest-sha256", digest(older_manifest), "--replay",
               error="Wrong archive format, engine revision or dependencies")
    assert not discarded.exists()

    # Prove neither export proof nor reopened product path depends on the
    # original file being accessible by its old name.
    source_before = digest(path)
    hidden = source_dir.rename(tmp_path / "sealed-source")
    assert not path.exists()
    for key, archived, (pin, manifest), expected, reviewed, receipt, detail in (
        ("legacy", archived_v1, pin_v1, legacy, legacy_play, legacy_receipt, None),
        ("expanded", archived_v2, pin_v2, expanded, second_play, second_receipt, second_detail),
    ):
        destination = tmp_path / f"restored-{key}.sqlite"
        checkpoint("restore", archived, destination, "--manifest-sha256", "0" * 64, "--replay",
                   error="Manifest does not match the independent receipt")
        assert not destination.exists()
        restored = checkpoint("restore", archived, destination, "--manifest-sha256",
                              pin["manifest_sha256"], "--replay")
        assert restored["manifest_sha256"] == pin["manifest_sha256"]
        saved = manifest["verification"]["saved"]
        assert restored["replay"] == {
            "head": expected["saved_head_revision_id"], "root": expected["saved_head_root"],
            "started_at": career.root, "steps": saved["commands"], "revisions": saved["revisions"] - 1,
            "anchor": "not-used",
        }
        virgin = digest(destination)
        assert virgin == digest(archived / "career.sqlite") == manifest["database"]["sha256"]
        checkpoint("restore", archived, destination, "--manifest-sha256", pin["manifest_sha256"],
                   error="FileExistsError")
        assert digest(destination) == virgin

        with serve(destination, *career.owner()) as (base, _):
            url = base + route
            assert call("GET", url, 200) == expected
            assert call("POST", url + "/execute", 201, reviewed) == receipt
            if detail is not None:
                assert call("GET", f"{url}/matches/{second_id}", 200) == detail
                third = _review(url, expected, "play-exhibition", "post-recovery-B-C", match_data("B", "C", 301))
                call("POST", url + "/execute", 201, third)
                resumed, _ = _save(url, call("GET", url, 200))

        report = run_cli("audit", destination, *career.owner())
        if detail is None:
            assert report == restored["replay"]
        else:
            assert report["head"] == resumed["saved_head_revision_id"]
            assert report["root"] == resumed["saved_head_root"]
            assert report["steps"] == 6 and report["anchor"] == "not-used"
            with serve(destination, *career.owner()) as (base, _):
                assert call("GET", base + route, 200) == resumed
                assert call("GET", f"{base + route}/matches/{second_id}", 200) == detail
        assert digest(archived / "career.sqlite") == virgin
    assert digest(hidden / path.name) == source_before
