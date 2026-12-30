"""Generated W52 Finals through actual closed week, restart, Restore and continuation."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest


def _fine_reader(runtime, reader):
    """Read the projected closed history again in fine parts with real child processes."""
    from beta_engine.experiment_gen2 import edition_inspection as history
    from beta_engine.experiment_gen2 import inspection_workers as workers

    store = runtime.store
    parts = workers._fine_parts(workers._segments(runtime, reader.events), 3)
    assert len(parts) >= 2
    source = workers._Source(
        store.path, runtime.run_id, runtime.branch_id, store.file_identity,
        history._identities(runtime, reader.editions), runtime.native_qmain,
        stream=history.sporting_stream(runtime),
    )
    return lambda: workers.run_segments(source, parts, 3)


def _single_editions(runtime, reader, expected):
    """Open cross-week Editions and Finals one by one, each without any other history."""
    from beta_engine.experiment_gen2.closed_seasons import ClosedSeasons

    cross = [spec.edition_id for spec in runtime.native_qmain.editions if spec.cross_week]
    finals = [spec.edition_id for spec in runtime.native_qmain.all_finals]
    chosen = [eid for eid in reader.rows if eid in {*cross[:2], *finals}]
    assert chosen and any(eid in finals for eid in chosen)

    def read():
        for eid in chosen:
            lazy = ClosedSeasons()
            detail = lazy.detail(runtime, edition_id=eid)
            assert detail["edition_evidence"] == {eid: expected["edition_evidence"][eid]}
            assert lazy.rows[eid] == reader.rows[eid] and len(lazy.rows) == 1

    read()
    return read


def exercise(source, work):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments import inspection_inputs
    from beta_engine.experiment_gen2.edition_inspection import EditionInspection
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from tests.api.test_calendar_tour_flow import command
    from tests.api.test_gen2_admin_restore import _body, _digest, _restore, _rows
    from tests.api.test_gen2_closed_editions import _commit
    from tests.support.gen2_http import call, serve

    initial = _digest(source)
    db = work / "copy.sqlite"
    shutil.copyfile(source, db)
    with closing(sqlite3.connect(db)) as conn:
        run = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch,)] = conn.execute("SELECT branch_id FROM l5_branches")

    # Compare the optimized path directly to an independent whole-model dump,
    # including standings, bracket, awards, all ordered logs and terminal owner.
    streamed = inspection_inputs.group_tournament_digest
    verified = []

    def oracle(event):
        actual = streamed(event)
        assert actual == canonical_hash(event.model_dump(mode="json"))
        verified.append(event.tournament_id)
        return actual

    with (
        closing(L5Store(db, run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch)) as runtime,
    ):
        confirmed = [
            row
            for spec in runtime.native_qmain.all_finals
            if (row := bench._saved_finals_summary(runtime, spec=spec))["confirmed"]
        ]
        last = confirmed[-1]
        target = last["source_saved_head"]
        owner = runtime.ancestors()[0]
        reader = EditionInspection()
        view = {"edition_evidence": {}, "contributions": {}}
        with (
            patch.dict(os.environ, SQUASH_GEN2_MAX_READERS="1"),
            patch.object(inspection_inputs, "group_tournament_digest", oracle),
        ):
            expected = reader.attach(runtime, view)
            assert len(verified) == len(set(verified)) == len(confirmed)
            assert reader.attach(runtime, view) == expected
            assert len(verified) == len(confirmed)
        fine = _fine_reader(runtime, reader)
        assert fine() == reader.rows
        single = _single_editions(runtime, reader, expected)
        latest = verified[-1]
        matches = expected["edition_evidence"][latest]["matches"]
        assert {m["match_id"] for m in matches} == set(last["played_match_ids"])
        detail = runtime.match_detail(matches[-1]["match_id"])
        assert len(detail.result.rally_log.events) == matches[-1]["rally_count"]
        assert detail.result.winner_player_id == matches[-1]["winner_player_id"]

        # Even with an unchanged branch pointer, neither local nor foreign
        # committed damage may inherit the already projected closed prefix.
        key = next(
            d
            for d in reader.events
            if runtime.sink.get_blob(d).startswith('{"accepted":')
        )
        from beta_engine.experiment_gen2 import edition_inspection as history

        text = runtime.sink.get_blob(key)
        roster = history.ClosedSlotRoster()
        first = history._decode_event(text, roster)
        second = history._decode_event(text, roster)
        ordinary = history.GlobalSlot.model_validate_json(text)
        assert first.players[0] is second.players[0]
        assert first.model_dump_json() == second.model_dump_json() == ordinary.model_dump_json()
        damaged = json.loads(text)
        damaged["players"][0]["attributes"][0][1] = 201
        with pytest.raises(ValueError):
            history._decode_event(json.dumps(damaged, sort_keys=True, separators=(",", ":")), roster)
        del damaged["players"][0]["attributes"]
        with pytest.raises(ValueError):
            history._decode_event(json.dumps(damaged, sort_keys=True, separators=(",", ":")), roster)
        assert history._decode_event(text, roster) == ordinary

        (raw,) = store.db.execute(
            "SELECT body FROM l5_blobs WHERE digest=?", (key,)
        ).fetchone()
        with closing(sqlite3.connect(db, isolation_level=None)) as other:
            for writer in (store.db, other):
                writer.execute(
                    "UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (key,)
                )
                with pytest.raises(G2IntegrityError):
                    reader.attach(runtime, view)
                with pytest.raises(G2IntegrityError):
                    fine()
                assert store.branch_head(run, branch) == owner
                writer.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (raw, key))
                assert reader.attach(runtime, view) == expected
        single()

    @contextmanager
    def server():
        with serve(db, "--run", run, "--branch", branch) as (base, _):
            yield f"{base}/admin/runs/{run}/branches/{branch}/calendar-tour"

    with server() as url:
        before = _rows(db)
        first = call("GET", url, 200)
        assert first["saved_head_revision_id"] == owner[0]
        assert first["edition_evidence"] == expected["edition_evidence"]
        assert first["contributions"] == expected["contributions"]
        assert call("GET", url, 200) == first
        path = url + "/saved-revisions/" + target
        review = call("GET", path + "/restore-preflight", 200)
        assert _rows(db) == before
        head = _restore(url, target, review)
        call("POST", path + "/restore", 409, _body(review))
        restored = call("GET", url, 200)
        assert restored["saved_head_revision_id"] == head
        assert latest not in restored["edition_evidence"]
        assert restored["edition_evidence"].keys() == first[
            "edition_evidence"
        ].keys() - {latest}
        assert not any(
            row["edition_id"] == latest
            for rows in restored["contributions"].values()
            for row in rows
        )
    with server() as url:
        assert call("GET", url, 200) == restored
        due = restored["pending_auto_entry"]
        assert due["stage"] == "finals-admission"
        saved = _commit(
            url,
            command(
                restored, "resolve-live-entry", name=due["command_id"], data=due["data"]
            ),
        )
        assert saved["pending_auto_entry"]["stage"] == "finals-draw"
        assert latest not in saved["edition_evidence"]
    with server() as url:
        reopened = call("GET", url, 200)
        assert reopened == {**saved, "draft_version": reopened["draft_version"]}
        assert call("GET", url, 200) == reopened
    assert _digest(source) == initial


@pytest.mark.smoke
def test_admin_projection_career():
    subprocess.run(
        [sys.executable, "-m", "tests.experiment_gen2.test_admin_projection_career"],
        check=True,
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        if len(sys.argv) > 1:
            source = Path(sys.argv[1])
        else:
            from tools.make_gen2_recovery_depth import generate

            generate(directory / "career", last=10)
            source = directory / "career/10.sqlite"
        exercise(source, directory)
