"""Opt-in Managed W52 Full transfer, Restore of a played Draw, continuation and Replay."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_managed_w52_portable import BINDING, SNAPSHOT, _compact_rejected, _export, _import
from tests.support.gen2_http import invoke
from tests.support.gen2_managed import call, played_evidence, route, serve_managed
from tests.support.gen2_portable_support import make_managed_registry
from tests.support.managed_w52_acceptance import (
    KEY, _LongRead, _check_seats, _completed, _hidden_future, _leg, _record, _rows, _tour, _viewer, exercise,
)
from tools.gen2_managed_auto_runner import position

FIRST = "synthetic-large-0-1"


@contextmanager
def _serve(root):
    with serve_managed(root) as (client, base, _):
        client.opener = _LongRead(client.opener)
        yield client, base


def _campaign_run(client):
    career, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
    assert career["profile_id"] == KEY
    return career


def _sporting(client, career, view):
    assert position(view)[0] == 10
    count, rallies = _completed(client, career, view, 10, False)
    assert (count, rallies) == (239, 12421)
    proof = played_evidence(client, route(career, "calendar-tour"), view, FIRST)
    assert len(proof["results"]) == 240
    ranking = view["state"]["rankings"][-1]
    assert len(ranking["rows"]) == 521
    _hidden_future(client, view)
    return {
        "matches": count, "rallies": rallies, "players": len(proof["results"]),
        "match_digest": canonical_hash(proof["matches"]), "award_digest": canonical_hash(proof["results"]),
        "standing_digest": canonical_hash(_rows(ranking["rows"])),
    }


def _restore(client, copy, target):
    url = route(copy, "calendar-tour")
    suffix = "/saved-revisions/" + target["head"] + "/restore"
    review = call(client, "GET", url + suffix + "-preflight", 200)
    payload = {**review.json()["review"], "explicit_confirmation": True}
    receipt = call(client, "POST", url + suffix, 201, data=payload, snapshot=review.headers[SNAPSHOT]).json()
    restored = _tour(client, copy)
    assert restored["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"] != target["head"]
    assert restored["tour_fingerprint"] == target["tour"] and position(restored)[0] == 8
    assert restored["imported_w52"] == BINDING
    edition, = [e for e in restored["state"]["editions"] if e["edition"]["edition_id"] == FIRST]
    inputs = edition["canonical_binding"]["draw_input"]
    _check_seats(edition["draw"], inputs)
    assert edition["draw"]["draw_input_fingerprint"] == target["draw"]
    assert _completed(client, copy, restored, 8, False) == (0, 0)
    # A cached consent cannot restore a second time.
    call(client, "POST", url + suffix, 409, data=payload, snapshot=review.headers[SNAPSHOT])
    assert _tour(client, copy) == restored
    return restored


def _audit(root, source, copy, birth, head, steps):
    db = make_managed_registry(root).open(copy["run_id"], copy["branch_id"]).path
    output = subprocess.run(
        invoke("audit", db, "--run", source["run_id"], "--branch", copy["branch_id"]),
        check=True, stdout=subprocess.PIPE, text=True, timeout=14400,
    )
    audit = json.loads(output.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == birth and audit["head"] == head
    assert audit["steps"] == steps and audit["revisions"] == steps + 1
    return {k: audit[k] for k in ("head", "started_at", "anchor", "steps", "revisions")}


def _check_lineage(client, copy, old, draw, active, expected):
    """The superseded W11 stays in Admin. Viewer follows the restored timeline only."""
    path, page, authority = old
    call(client, "GET", path, 404)
    for shared, first in (draw, active):
        assert call(client, "GET", shared, 200).json() == first
    assert active[1]["revision_id"] != page["revision_id"]
    assert active[1] == {**page, "revision_id": active[1]["revision_id"]}
    base = route(copy, "calendar-tour") + "/saved-revisions/" + page["revision_id"]
    rows = []
    for offset in range(0, page["total_rows"], 30):
        admin = call(client, "GET", base + f"/ranking?offset={offset}", 200).json()
        assert (admin["root"], admin["ranking_fingerprint"]) == (authority["root"], authority["ranking_fingerprint"])
        assert admin["ranking_week"] == page["ranking_week"] and admin["offset"] == offset
        assert admin["total_rows"] == page["total_rows"]
        if offset == 0:
            assert admin == authority and admin["rows"] == page["rows"]
        rows.extend(admin["rows"])
    assert len(rows) == 521 and canonical_hash(_rows(rows)) == expected["standing_digest"]
    archived = call(client, "GET", base + f"/sport-history?kind=matches&edition_id={FIRST}", 200).json()
    assert archived["total_rows"] == expected["matches"]
    print("All 521 earlier ranking rows retained in Admin, discarded future hidden from Viewer", flush=True)


def _transfer(directory, source, draw, played, birth):
    receipts = directory / "continued"
    receipts.mkdir(mode=0o700, exist_ok=False)
    with _serve(source) as (client, _):
        original = _campaign_run(client)
        saved = _tour(client, original)
        assert saved["saved_head_revision_id"] == played["head"]
        expected = _sporting(client, original, saved)
        assert expected["standing_digest"] == played["standing_digest"]
        archive = _export(client, original)
        print("Full export after first publication", len(archive), expected, flush=True)
    target = directory / "target"
    with _serve(target) as (client, _):
        copy = _import(client, archive, mode="independent_copy", target_display_name="Played ATP transfer")
        assert copy["run_id"] != original["run_id"]
        transferred = _tour(client, copy)
        assert transferred["imported_w52"] == BINDING
        assert transferred["saved_head_revision_id"] == played["head"]
        assert _sporting(client, copy, transferred) == expected
        _compact_rejected(client, copy, copy["branch_id"])
        path, page = _viewer(client, transferred)
        base = route(copy, "calendar-tour") + "/saved-revisions/" + played["head"]
        old = path, page, call(client, "GET", base + "/ranking", 200).json()
        shared = path.split("?")[0] + "?revision_id=" + draw["head"]
        pinned_draw = shared, call(client, "GET", shared, 200).json()
        assert pinned_draw[1]["ranking_week"] == {"season_index": 0, "week": 9}
        print("All 521 Viewer rows after Full transfer", flush=True)
    with _serve(target) as (client, base):
        assert _tour(client, copy) == transferred
        restored = _restore(client, copy, draw)
        print("Restored W9 Draw", draw["draw"], flush=True)
        replayed = _leg(base, copy, restored, 10, {}, receipts)
        assert len(replayed["steps"]) == 15
        fresh = _tour(client, copy)
        assert fresh["saved_head_revision_id"] == replayed["saved_head"] != played["head"]
        assert _sporting(client, copy, fresh) == expected
        active = _viewer(client, fresh)
        _check_lineage(client, copy, old, pinned_draw, active, expected)
        second = _export(client, copy)
        print("Full export after re-playing all 239 matches", len(second), flush=True)
    cold = directory / "cold"
    with _serve(cold) as (client, _):
        again = _import(client, second)
        assert again["run_id"] == copy["run_id"]
        reopened = _tour(client, again)
        assert reopened == {**fresh, "draft_version": 0}
        assert _sporting(client, again, reopened) == expected
        _check_lineage(client, again, old, pinned_draw, active, expected)
    with _serve(source) as (client, _):
        assert _tour(client, original) == saved
    audit = _audit(cold, original, again, birth, replayed["saved_head"], 31 + len(replayed["steps"]))
    summary = {"historical_edition_credit": 0, "source_profile": KEY, "sporting": expected,
               "full_export_bytes": [len(archive), len(second)], "restored_draw": draw["draw"],
               "restored_head": restored["saved_head_revision_id"], "root_replay": audit}
    _record(directory, "transfer.json", summary)
    print("Transfer Replay", audit, flush=True)
    return summary


def verify(directory):
    directory = directory.resolve()
    if directory.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Keep the generated test career outside the checkout")
    directory.mkdir(mode=0o700, exist_ok=False)
    before = exercise(directory, "atp-first")
    draw, played = before["checks"]
    return _transfer(directory, directory / "after-10", draw, played, before["root_replay"]["started_at"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for Portable acceptance")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True, help="New directory for an isolated test career")
    verify(parser.parse_args().private_run)
