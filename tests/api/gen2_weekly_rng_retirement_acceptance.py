"""Actual native career with a changing active population, not a birth-writer test."""

import json
import subprocess
import sys
import time
from pathlib import Path

from tests.api.test_gen2_admin_restore import _path, _restore
from tests.api.test_gen2_internal import call, serve
from tests.api.test_gen2_native_creation import run_cli
from tests.api.test_gen2_native_sporting import _head
from tests.api.test_gen2_weekly_rng_lineage import _advance, _fork, _sha, _sports


def run(database):
    start = time.monotonic()
    action = [
        sys.executable,
        "-m",
        "tests.api.gen2_weekly_rng_retirement_acceptance",
        "create",
        str(database),
    ]
    made = json.loads(subprocess.check_output(action, text=True, timeout=120))
    run_id, branch = made["run_id"], made["branch_id"]
    alt = "before-retirement"

    def owner(pointer):
        return "--run", run_id, "--branch", pointer

    def route(server, pointer):
        return f"{server}/admin/runs/{run_id}/branches/{pointer}/calendar-tour"

    def retired(view):
        return {p["player_id"] for p in view["players"] if p["status"] == "retired"}

    with serve(database, *owner(branch)) as (base, _):
        url = route(base, branch)
        initial = call("GET", url, 200)
        assert not retired(initial) and len(initial["players"]) == 24
        views = _advance(url, 0, 7, 4)
        retired_ids = retired(views[7])
        assert 0 < len(retired_ids) < 24
        first_retirement = min(index for index, view in views.items() if retired(view))
        assert not retired(views.get(first_retirement - 1, initial))
        # Historic players still exist while official eligible population changes.
        assert len(views[7]["players"]) == 24
        assert retired_ids.isdisjoint(
            [row["player_id"] for row in views[7]["state"]["rankings"][-1]["rows"]]
        )
        target = views.get(first_retirement - 1, initial)["saved_head_revision_id"]

    _fork(database, run_id, branch, target, alt)
    with serve(database, *owner(alt)) as (base, _):
        url = route(base, alt)
        assert not retired(call("GET", url, 200))
        first = _advance(url, first_retirement - 1, 7, 4)
        assert all(_sports(v) == _sports(views[i]) for i, v in first.items())
        preflight = call("GET", _path(url, target) + "/restore-preflight", 200)
        restored = _restore(url, target, preflight)
    with serve(database, *owner(alt)) as (base, _):
        url = route(base, alt)
        past = call("GET", url, 200)
        assert past["saved_head_revision_id"] == restored and not retired(past)
        second = _advance(url, first_retirement - 1, 7, 4)
        assert all(_sports(v) == _sports(views[i]) for i, v in second.items())

    source_bytes = _sha(database)
    a, b = (_head(database, pointer)[0] for pointer in (branch, alt))
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.api.test_gen2_weekly_rng_lineage",
            "compare",
            str(database),
            run_id,
            json.dumps([[branch, a, alt, b]]),
        ],
        check=True,
        timeout=120,
    )
    reports = [run_cli("audit", database, *owner(pointer)) for pointer in (branch, alt)]
    assert [r["head"] for r in reports] == [a, b]
    assert all(
        r["anchor"] == "not-used" and r["started_at"] == made["revision_id"]
        for r in reports
    )
    assert _sha(database) == source_bytes
    return {
        "elapsed_s": round(time.monotonic() - start, 3),
        "retired": len(retired_ids),
        "first_retirement_ordinal": first_retirement,
        "left_active": 24 - len(retired_ids),
        "steps": [r["steps"] for r in reports],
        "bytes": database.stat().st_size,
    }


def create_case(database):
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.experiment_gen2.native_creation import create

    params = {
        "name": "Generated native retirement RNG test",
        "clock": RunCalendar(4, 3, 2030, 2),
        "generation": RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world",
            target_pool_size=24,
            seed=802,
            min_age=40,
            max_age=45,
        ),
        "weekly_rng": "logical-week.v2",
    }
    preview = create(database, **params)
    assert preview["preview_only"] and not database.exists()
    assert preview["command"]["generation"]["min_age"] == 40
    return create(database, **params, confirmation=preview["preview_fingerprint"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "create":
        print(json.dumps(create_case(Path(sys.argv[2]))))
    else:
        print(json.dumps(run(Path(sys.argv[1]).resolve()), sort_keys=True))
