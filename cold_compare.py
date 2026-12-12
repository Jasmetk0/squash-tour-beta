"""Current buuk reproduction of the first cold ATP Earth Inspect in W01 1991."""

import faulthandler
from time import perf_counter

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.world_packages import ATP_EARTH_ID
from tests.api.test_calendar_initial_world_adoption import (
    _generation,
    _world,
    confirm,
    request,
    review,
    root,
)
from tests.api.test_calendar_tour_flow import (
    command,
    create_edition,
    edition,
    execute,
    inspect,
    save_tour,
    setup,
    tour_url,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def _prepare_atp_population(server, clock, count):
    repository, _ = _world(server, clock, world_id=ATP_EARTH_ID)
    payload = request(
        server,
        generation=_generation(world_package_id=ATP_EARTH_ID, target_pool_size=count),
    )
    reviewed = review(server, payload)
    assert reviewed["pool_preview"]["run_calendar"] == clock.to_metadata()
    code, adopted = confirm(server, payload, reviewed)
    assert code == 201, adopted
    assert adopted["state"]["world_package_id"] == ATP_EARTH_ID
    assert len(adopted["state"]["players"]) == count
    code, saved = _request(
        "POST",
        root(server) + "/save",
        {
            "expected_draft_version": payload["expected_draft_version"],
            "expected_initial_world_fingerprint": adopted["fingerprint"],
        },
    )
    assert code == 201, saved
    return repository, saved["saved_revision"]["revision_id"]



import sys, sqlite3, json, os, hashlib, shutil, time
from pathlib import Path
from statistics import median
from beta_engine.infrastructure.db import repositories as db
from tests.api import test_calendar_tour_flow as flow

work = Path(os.environ["RUNNER_TEMP"])
snapshot = work / "saved.sqlite"
which = sys.argv[1]
if which == "check":
    rows = [json.loads((work / f"result-{n}.json").read_text()) for n in range(4)]
    print(rows)
    assert len({r["sha256"] for r in rows}) == 1
    assert len({r["head"] for r in rows}) == 1
    for name in ("wall_s", "cpu_s", "loader_s", "validations", "calls"):
        a, b = [median(r[name] for r in rows if r["side"] == side) for side in "AB"]
        print(name, "A", a, "B", b, "delta%", 100*(b-a)/a if a else "-")
    assert rows[1]["validations"] < rows[0]["validations"]
    sys.exit()

print("Loaded", db.__file__, flush=True)
assert Path(db.__file__).is_relative_to(Path.cwd()/"src")
if which == "prepare":
    flow.prepare = _prepare_atp_population
    clock = RunCalendar.earth_default(start_year=1990, season_count=3)
    source = work / "source.sqlite"
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        setup(server, clock, count=4, initialize=False)
        execute(server, command(inspect(server), "initialize", data={"best_n": 14}))
        save_tour(server)
        print("Saved Best14 W2", flush=True)
        for week in range(2, 5):
            view = inspect(server)
            assert view["state"]["week"]["week"] == week
            execute(server, command(view, "transition", name=f"close-1990-w{week:02d}"))
            save_tour(server)
            print("Saved W", week + 1, flush=True)
    with sqlite3.connect(source) as src, sqlite3.connect(snapshot) as dst:
        src.backup(dst)
    print("Source bytes", snapshot.stat().st_size)
    sys.exit()

target = work / f"clone-{which}.sqlite"
shutil.copyfile(snapshot, target)
calls = validations = 0
loader_s = 0.0
original = db.load_saved_run_package_state

def observed(*args, **kwargs):
    global calls, validations, loader_s
    t = perf_counter()
    result = original(*args, **kwargs)
    loader_s += perf_counter() - t
    calls += 1
    validations += int(result is not None)
    return result

with ApiServer(database_url=f"sqlite:///{target}") as server:
    db.load_saved_run_package_state = observed
    start, cpu = perf_counter(), time.process_time()
    view = inspect(server)
    wall_s, cpu_s = perf_counter()-start, time.process_time()-cpu
    assert view["saved"] and view["state"]["week"]["week"] == 5
    output = dict(side=sys.argv[2], wall_s=wall_s, cpu_s=cpu_s, calls=calls,
                  validations=validations, loader_s=loader_s, head=view["saved_head_revision_id"],
                  sha256=hashlib.sha256(json.dumps(view,sort_keys=True,separators=(",",":")).encode()).hexdigest())
    print(output, flush=True)
    (work / f"result-{which}.json").write_text(json.dumps(output))
