"""Move a completed synthetic ATP template workload to a disposable Managed installation."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.portable import standalone
from tests.api.test_gen2_managed_w52_portable import SNAPSHOT, _compact_rejected, _import
from tests.support.atp_portable_progress import _audit, _serve
from tests.support.atp_template_seasons import SOURCE, _check_season, _record, selection
from tests.support.gen2_http import save_request
from tests.support.gen2_managed import call, played_evidence, route
from tests.support.gen2_native import NativeCareer
from tests.support.managed_w52_acceptance import _rows, _tour, _viewer
from tools.gen2_managed_auto_runner import command_for, position

BINDING = {
    "profile_id": "synthetic-w52-atp-two-seasons-finals-v1", "status": "ready",
    "source_fingerprint": SOURCE, "schema_version": "managed_w52_template_binding.v1",
}


def _read(path):
    return json.loads(path.read_bytes())


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _source(directory):
    summary = _read(directory / "summary.json")
    assert summary["source"] == SOURCE and summary["historical_edition_credit"] == 0
    early, late = summary["seasons"]
    assert [(r["ordinal"], r["matches"]) for r in (early, late)] == [(52, 971), (104, 1942)]
    root = NativeCareer(directory / "after-104" / "career.sqlite", _read(directory / "opening.json"))
    assert root.database.is_file() and root.database.resolve() == root.database
    proof = summary["root_replay"]
    assert proof["started_at"] == root.root and proof["head"] == late["head"]
    assert proof["steps"] == proof["revisions"] > 104 and proof["anchor"] == "not-used"
    assert root.opening["edition_package"]["source_fingerprint"] == SOURCE
    return root, (early, late), proof


def _export(root, late, proof, archive):
    preview = standalone.preview_full_export(root.database)
    assert preview["run_id"] == root.run and preview["primary_branch_id"] == root.source
    assert preview["revision_count"] == proof["revisions"] + 1 and not preview["omitted_branch_ids"]
    assert set(preview["expected_branch_heads"]) == {root.source}
    assert preview["expected_branch_heads"][root.source][0] == late["head"]
    confirmed, output = standalone.export_full_archive(
        root.database, destination=archive, expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert output is None and confirmed == preview
    assert _digest(archive) == preview["archive_digest"]
    assert archive.stat().st_size == preview["archive_size_bytes"]
    return {k: preview[k] for k in ("archive_digest", "archive_size_bytes", "revision_count")}


def _inspect(client, source, copy, checkpoints, saved):
    # The original S2 W1 head becomes a new child revision after Restore.
    restored = len(checkpoints) == 1
    current = checkpoints[-1]
    assert saved["saved"] and saved["imported_w52"] == BINDING
    assert saved["tour_fingerprint"] == current["tour"] and position(saved)[0] == current["ordinal"]
    assert (saved["saved_head_revision_id"] != current["head"]) == restored
    report = _read(source / "week-53.json" if restored else source / "after-52" / "week-105.json")
    assert report["saved_head_revision_id"] == current["head"]
    report["saved_head_revision_id"] = saved["saved_head_revision_id"]
    request = selection()[0]
    url = route(copy, "calendar-tour")
    items = {}
    for i, checkpoint in enumerate(checkpoints):
        ids = [row.source.edition_id for row in request.editions[4*i:4*i+4]] + [request.finals[i].edition_id]
        closed = {eid: played_evidence(client, url, saved, eid) for eid in ids}
        assert canonical_hash(closed) == checkpoint["season_digest"]
        items.update(closed)
    verified = _check_season({**saved, "edition_evidence": items}, request, report, len(checkpoints) - 1)
    for k in ("tour", "ranking_rows", "ranking_digest", "ordinal", "matches"):
        assert verified[k] == current[k], k
    path, first = _viewer(client, saved)
    print("Imported season checks", verified["ordinal"], verified["matches"], first["total_rows"], flush=True)
    return path.split("?")[0], first


def _restore(client, copy, early, late):
    assert _tour(client, copy)["saved_head_revision_id"] == late["head"]
    url = route(copy, "calendar-tour") + "/saved-revisions/" + early["head"] + "/restore"
    reviewed = call(client, "GET", url + "-preflight", 200)
    data = {**reviewed.json()["review"], "explicit_confirmation": True}
    receipt = call(client, "POST", url, 201, data=data, snapshot=reviewed.headers[SNAPSHOT]).json()
    view = _tour(client, copy)
    assert view["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"] != early["head"]
    call(client, "POST", url, 409, data=data, snapshot=reviewed.headers[SNAPSHOT])
    assert _tour(client, copy) == view
    return view["saved_head_revision_id"]


def _archived(client, copy, path, late, previous):
    call(client, "GET", path + "?revision_id=" + late["head"], 404)
    base = route(copy, "calendar-tour") + "/saved-revisions/" + late["head"] + "/ranking"
    rows = []
    for offset in range(0, late["ranking_rows"], 30):
        page = call(client, "GET", base + f"?offset={offset}", 200).json()
        assert page["total_rows"] == late["ranking_rows"] and page["offset"] == offset
        assert page["ranking_week"] == {"season_index": 2, "week": 1}
        if not offset:
            assert page["rows"] == previous["first"]["rows"]
            root = page["root"], page["ranking_fingerprint"]
        assert (page["root"], page["ranking_fingerprint"]) == root
        rows.extend(page["rows"])
    assert _rows(rows) == previous["rows"]


def _advance(client, url, reviewed):
    view = reviewed.json()
    assert not view.get("pending_auto_entry") and not (view.get("next_slot") or {}).get("remaining")
    command = command_for(view, ("transition", None, {}, "continued-after-s2-restore"), 231, 52)
    preview = call(client, "POST", url + "/preview", 200, data=command, snapshot=reviewed.headers[SNAPSHOT])
    execute = {"command": command, "expected_preview_fingerprint": preview.json()["preview_fingerprint"],
               "explicit_confirmation": True}
    call(client, "POST", url + "/execute", 201, data=execute, snapshot=preview.headers[SNAPSHOT])
    draft = call(client, "GET", url, 200)
    assert not draft.json()["saved"]
    call(client, "POST", url + "/save", 201, data=save_request(draft.json()), snapshot=draft.headers[SNAPSHOT])


def verify(source, target):
    source, target = source.resolve(), target.resolve()
    checkout = Path(__file__).resolve().parents[2]
    if source.is_relative_to(checkout) or target.is_relative_to(checkout) or target.is_relative_to(source):
        raise ValueError("Use separate private directories outside the checkout")
    root, checks, proof = _source(source)
    early, late = checks
    original = _digest(root.database)
    target.mkdir(mode=0o700, exist_ok=False)
    archive, managed = target / "two-seasons-played.sqg2", target / "managed"
    exported = _export(root, late, proof, archive)
    _record(target / "export.json", exported)
    with _serve(managed) as (client, _):
        copy = _import(client, archive.read_bytes(), mode="independent_copy", target_display_name="Played two ATP seasons")
        assert copy["run_id"] != root.run and copy["branch_id"] == root.source
        _compact_rejected(client, copy, copy["branch_id"])
    with _serve(managed) as (client, _):
        current = _tour(client, copy)
        path, first = _inspect(client, source, copy, checks, current)
        previous = {"first": first, "rows": _rows(current["state"]["rankings"][-1]["rows"])}
        shared = path + "?revision_id=" + early["head"]
        pinned = call(client, "GET", shared, 200).json()
        assert pinned["revision_id"] == early["head"] and pinned["total_rows"] == early["ranking_rows"]
    with _serve(managed) as (client, _):
        restored = _restore(client, copy, early, late)
    with _serve(managed) as (client, _):
        url = route(copy, "calendar-tour")
        reviewed = call(client, "GET", url, 200)
        assert reviewed.json()["saved_head_revision_id"] == restored
        viewer, active = _inspect(client, source, copy, checks[:1], reviewed.json())
        assert viewer == path and active == {**pinned, "revision_id": restored}
        assert call(client, "GET", shared, 200).json() == pinned
        _archived(client, copy, path, late, previous)
        _advance(client, url, reviewed)
        fresh = _tour(client, copy)
        head = fresh["saved_head_revision_id"]
        assert position(fresh)[0] == 53 and head != restored and fresh["imported_w52"] == BINDING
    with _serve(managed) as (client, _):
        reopened = _tour(client, copy)
        # A new Admin process starts its working Draft counter at zero.
        # Compare the remaining response, including all Saved material.
        assert fresh["draft_version"] > 0
        assert reopened == {**fresh, "draft_version": 0}
        _, ranking = _viewer(client, reopened)
        assert ranking["ranking_week"] == {"season_index": 1, "week": 2}
    audit = _audit(managed, {"run_id": root.run}, copy, root.root, head, proof["steps"] + 1)
    assert original == _digest(root.database)
    summary = {"historical_edition_credit": 0, "source": SOURCE, "export": exported,
               "restored": restored, "continued": head, "root_replay": audit}
    _record(target / "transfer.json", summary)
    print("Verified transferred career", summary, flush=True)
    return summary


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for Portable acceptance")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completed-run", type=Path, required=True, help="Stopped output of atp_template_seasons")
    parser.add_argument("--private-copy", type=Path, required=True, help="New directory for an isolated copy")
    args = parser.parse_args()
    verify(args.completed_run, args.private_copy)
