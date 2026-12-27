"""Paired W9 continuations in a disposable local probe. No existing career input."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys
from unittest.mock import patch

from beta_engine.experiment_gen2.internal import configure_internal_runtime


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode("utf-8")).hexdigest()


def source_evidence(original):
    # Shared-memory lock bookkeeping is not part of the database contents.
    return {suffix: sha256(path.read_bytes()).hexdigest()
            for suffix in ("", "-wal", "-journal")
            if (path := original.with_name(original.name + suffix)).is_file() and path.stat().st_size}


def copy_source(original, control, opening):
    if control:
        dest = original.parent / "control.sqlite"
        dest.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(original.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(dest)) as db:
                src.backup(db)
                assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        return dest
    from tools.rng_v3.accept_transfer import _transfer

    with patch.dict(os.environ):
        configure_internal_runtime()
        return _transfer(original, opening["run_id"], (opening["branch_id"],))


def sporting_evidence(career, view, evidence):
    with patch.dict(os.environ):
        configure_internal_runtime()
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

        details = {}
        with closing(L5Store(career.database, run_id=career.run)) as store:
            with closing(L5Runtime.open(store, career.run, career.source)) as runtime:
                assert runtime.head_id == view["saved_head_revision_id"]
                for row in evidence["matches"]:
                    mid = row["match_id"]
                    item = runtime.match_detail(mid).model_dump(mode="json")
                    result = item["result"]
                    assert result["winner_player_id"] == row["winner_player_id"]
                    assert len(result["rally_log"]["events"]) == row["rally_count"]
                    details[mid] = digest(result)
    return {
        "matches": details,
        "results": digest(sorted(evidence["results"], key=lambda row: row["player_id"])),
        "ranking": digest(view["state"]["rankings"][-1]),
    }


def play(path, opening, fp, source, proof):
    from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
    from tests.api.test_gen2_initial_qualification_byes import _check_awards, _check_partial_publication, _editions
    from tests.api.test_gen2_live_entry_declines import _next, _confirm, _play, _replay_from_root, finish_due
    from tests.support.gen2_native import NativeCareer

    career = NativeCareer(path, opening)
    item, = NativeTemplatePackage.model_validate_json(source).editions
    eid = item.source.edition_id
    schedule = item.source.schedule
    with career.serve() as tour:
        before = tour.view()
        assert before["tour_fingerprint"] == fp
        assert _editions(before)[eid]["canonical_binding"] == proof
        finish_due(tour, 9)
        q = _play(tour, schedule.qualification)
        between = _next(tour, 10)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == between["tour_fingerprint"]
        finish_due(tour, 10)
        main = _play(tour, schedule.main)
        _confirm(tour, eid)
        view = _next(tour, 11)
    ev = view["edition_evidence"][eid]
    ids = {m["match_id"] for m in ev["matches"]}
    assert len(ids) == len(proof["draw_input"]["qualification_player_ids"]) + 27
    _check_awards(proof, q, main, ev["matches"], ev["results"])
    _check_partial_publication(view, {eid: proof}, ids)
    assert len(ids) == len(ev["matches"]) == 58
    assert sum(m["rally_count"] for m in ev["matches"]) == 3049
    _replay_from_root(career, view)
    return career, view, ev


def compare(expected, actual):
    assert expected.keys() == actual.keys()
    assert expected["matches"].keys() == actual["matches"].keys(), "different match identities"
    for mid, value in expected["matches"].items():
        assert value == actual["matches"][mid], f"different match result or rally log: {mid}"
    for field in ("results", "ranking"):
        assert expected[field] == actual[field], f"different W11 {field}"


def main(mode):
    if mode not in ("--control", "--compare", "--import") or not __debug__:
        raise SystemExit("Use the local run.py driver with assertions enabled")
    root = Path(os.environ["RUNNER_TEMP"]).resolve() / "mixed-entry"
    original = root / "career.sqlite"
    control = mode == "--control"
    opening, fp, source, proof = json.loads((root / "expected.json").read_text())
    reference = root / "control.json"
    before = source_evidence(original)
    assert "" in before
    path = copy_source(original, control, opening)
    assert not path.samefile(original)
    outcome = play(path, opening, fp, source, proof)
    if mode != "--import":
        record = {"source": before, "w9": fp, "w11": sporting_evidence(*outcome)}
        if control:
            with reference.open("x", encoding="utf-8") as output:
                json.dump(record, output, sort_keys=True)
        else:
            expected = json.loads(reference.read_text(encoding="utf-8"))
            assert expected["source"] == before and expected["w9"] == fp
            compare(expected["w11"], record["w11"])
    assert source_evidence(original) == before
    print("Verified", mode, "W9 to W11 and root Replay", 58, 3049, flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "--import")
