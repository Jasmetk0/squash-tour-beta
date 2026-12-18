"""Generated no-edition native career: repeated branching and weekly RNG parity.

A small Run calendar makes two genuine season boundaries economical. No historic
package, FAX results, prospect creation, or default-mode change is involved.
"""

import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from hashlib import file_digest

import pytest

from tests.api.test_gen2_admin_restore import _body, _path, _restore
from tests.api.test_gen2_internal import call, serve
from tests.api.test_gen2_native_creation import run_cli
from tests.api.test_gen2_native_sporting import _head, _save, _step


def _position(view):
    week = view["state"]["week"]
    return week["season_index"], week["week"]


def _advance(url, start, stop, width):
    views = {}
    view = call("GET", url, 200)
    assert _position(view) == _divmod_week(start, width)
    for ordinal in range(start, stop):
        action = "season-transition" if (ordinal + 1) % width == 0 else "transition"
        _step(url, action, f"lineage-week-{ordinal}")
        view = _save(url)
        assert _position(view) == _divmod_week(ordinal + 1, width)
        views[ordinal + 1] = view
    return views


def _divmod_week(ordinal, width):
    season, zero_based_week = divmod(ordinal, width)
    return season, zero_based_week + 1


def _sports(view):
    # Compare complete user-facing players, archived seasons and every ranking
    # row. These latter reads include real ordering and eligibility transitions.
    return (
        view["players"],
        view["contributions"],
        view["edition_evidence"],
        view["state"]["rankings"],
        view["saved_completed_seasons"],
    )


def _fork(path, run, pointer, target, child):
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.api.test_gen2_weekly_rng_lineage",
            "fork",
            str(path),
            run,
            pointer,
            target,
            child,
        ],
        check=True,
        timeout=120,
    )


def _sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@pytest.mark.smoke
def test_opt_in_weekly_rng_retains_sport_across_two_rollovers_and_nested_forks(
    tmp_path,
):
    path = tmp_path / "generated.sqlite"
    width = 4
    args = (
        "create",
        path,
        "--name",
        "Generated RNG branch lineage",
        "--world",
        "official_fax_world",
        "--players",
        "24",
        "--seed",
        "802",
        "--weeks",
        str(width),
        "--offset",
        "3",
        "--year",
        "2030",
        "--seasons",
        "3",
        "--experimental-weekly-rng",
        "logical-week.v2",
    )
    preview = run_cli(*args)
    assert preview["command"]["weekly_rng"] == "logical-week.v2"
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    run, main = created["run_id"], created["branch_id"]
    fork, nested = "rng-fork-1", "rng-fork-2"

    def owner(branch):
        return "--run", run, "--branch", branch

    def route(server, branch):
        return f"{server}/admin/runs/{run}/branches/{branch}/calendar-tour"

    with serve(path, *owner(main)) as (base, _):
        url = route(base, main)
        initial = call("GET", url, 200)
        assert len(initial["players"]) == 24
        reference = _advance(url, 0, 9, width)
    main_before = _head(path, main)

    _fork(path, run, main, reference[3]["saved_head_revision_id"], fork)
    with serve(path, *owner(fork)) as (base, _):
        url = route(base, fork)
        assert _sports(call("GET", url, 200)) == _sports(reference[3])
        first = _advance(url, 3, 6, width)
        assert all(_sports(v) == _sports(reference[i]) for i, v in first.items())
    fork_before = _head(path, fork)

    _fork(path, run, fork, first[5]["saved_head_revision_id"], nested)
    with serve(path, *owner(nested)) as (base, _):
        url = route(base, nested)
        assert _sports(call("GET", url, 200)) == _sports(reference[5])
        second = _advance(url, 5, 9, width)
        for i, view in second.items():
            assert _sports(view) == _sports(reference[i]), i
            assert (
                view["saved_head_revision_id"] != reference[i]["saved_head_revision_id"]
            )
        old_target = first[5]["saved_head_revision_id"]
        review = call("GET", _path(url, old_target) + "/restore-preflight", 200)
        assert review["can_restore"]
        restored = _restore(url, old_target, review)
        call("POST", _path(url, old_target) + "/restore", 409, _body(review))
        # Unreachable original future is not made reachable by sharing a season.
        call("GET", _path(url, main_before[0]) + "/restore-preflight", 409)

    with serve(path, *owner(nested)) as (base, _):
        url = route(base, nested)
        past = call("GET", url, 200)
        assert past["saved_head_revision_id"] == restored and past["saved"]
        assert _sports(past) == _sports(reference[5])
        third = _advance(url, 5, 9, width)
        for i, view in third.items():
            assert _sports(view) == _sports(reference[i]), i
            assert view["saved_head_revision_id"] != second[i]["saved_head_revision_id"]
        history = call("GET", url + "/saved-revisions", 200)["saved_revisions"]
        assert {second[9]["saved_head_revision_id"], restored} <= {
            item["revision_id"] for item in history
        }

    assert _head(path, main) == main_before
    assert _head(path, fork) == fork_before
    before = _sha(path)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.api.test_gen2_weekly_rng_lineage",
            "compare",
            str(path),
            run,
            json.dumps(
                [
                    [main, main_before[0], nested, second[9]["saved_head_revision_id"]],
                    [main, main_before[0], nested, third[9]["saved_head_revision_id"]],
                    [
                        main,
                        reference[6]["saved_head_revision_id"],
                        fork,
                        fork_before[0],
                    ],
                ]
            ),
        ],
        check=True,
        timeout=120,
    )
    for branch, count in ((main, 9), (fork, 6), (nested, 13)):
        report = run_cli("audit", path, *owner(branch))
        assert report["started_at"] == created["revision_id"]
        assert report["head"] == _head(path, branch)[0]
        assert report["anchor"] == "not-used"
        assert report["steps"] == count
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    assert _sha(path) == before


if __name__ == "__main__":
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    _, operation, database, run, *args = sys.argv
    if operation == "compare":
        from pathlib import Path

        path = Path(database).resolve()
        stat = path.stat()
        reader = L5Store.inspection_reader(str(path), run, (stat.st_dev, stat.st_ino))
        with closing(reader) as store:

            def at(pointer, revision):
                chain = store.authenticated_lineage(run, pointer)
                origin = chain[-1][2]["sporting_branch_id"]
                pair = next((rid, root) for rid, root, _ in chain if rid == revision)
                with closing(L5Runtime(store, run, origin, pointer=pointer)) as opened:
                    opened._load_head(semantic=True, head=pair)
                    assert opened.world.weekly_rng == "logical-week.v2"
                    advance = next(
                        event.advance
                        for event in reversed(opened.cp.events)
                        if hasattr(event, "advance")
                    )
                    assert advance.weekly_rng == "logical-week.v2"
                    assert len(advance.target_players) == 24
                    assert all(
                        len(player.attributes) == 57
                        for player in advance.target_players
                    )
                    return (
                        advance,
                        opened.lifecycle[opened.cp.week.ordinal].players,
                        pair[1],
                    )

            for a_pointer, a_revision, b_pointer, b_revision in json.loads(args[0]):
                a, a_lifecycle, a_root = at(a_pointer, a_revision)
                b, b_lifecycle, b_root = at(b_pointer, b_revision)
                assert a_root != b_root
                assert a_lifecycle == b_lifecycle
                for field in (
                    "completed_players",
                    "developed_players",
                    "recovered_players",
                    "target_players",
                ):
                    assert getattr(a, field) == getattr(b, field), field
        sys.exit(0)

    assert operation == "fork"
    pointer, target, child = args
    with closing(L5Store(database, run_id=run)) as store:
        origin = store.read_header(run, *store.branch_head(run, pointer))[
            "sporting_branch_id"
        ]
        with closing(L5Runtime.open(store, run, origin, pointer=pointer)) as opened:
            found = next(item for item in opened.ancestors() if item[0] == target)
            opened.fork(
                child,
                child + "-genesis",
                target_saved=found,
                reviewed_version=store.db.execute("PRAGMA data_version").fetchone()[0],
            )
