"""Opt-in local scale witness: generated Tour, two whole years, one late rewind."""

import json
import resource
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

from tests.api.test_gen2_admin_restore import _path, _restore
from tests.api.test_gen2_internal import call, invoke, serve
from tests.api.test_gen2_native_creation import run_cli
from tests.api.test_gen2_native_sporting import EVENT, _head, _package, _save, _step
from tests.api.test_gen2_weekly_rng_lineage import _fork, _sha, _sports

_WIDTH = 52
_GENERATED_COUNT = 256
_STABLE_HEAD = 102
_FINAL = 105


def _advance(url, start, stop, observe):
    for ordinal in range(start, stop):
        action = "season-transition" if (ordinal + 1) % _WIDTH == 0 else "transition"
        _step(url, action, f"w52-development-{ordinal}")
        view = _save(url)
        season, week = divmod(ordinal + 1, _WIDTH)
        actual = view["state"]["week"]
        assert (actual["season_index"], actual["week"]) == (season, week + 1)
        observe(ordinal + 1, view)
    return view


def _run(directory):
    start = time.monotonic()
    directory.mkdir(mode=0o700)
    path, source = directory / "generated-w52.sqlite", directory / "category.json"
    pack = _package()
    edition = pack["entities"][0]["payload"]
    for field in ("week", "announcement_week"):
        edition[field]["calendar"]["season_count"] = 3
    source.write_text(json.dumps(pack), encoding="utf-8")
    args = (
        "create",
        path,
        "--name",
        "Generated W52 longevity RNG witness",
        "--world",
        "official_fax_world",
        "--players",
        str(_GENERATED_COUNT),
        "--seed",
        "802",
        "--weeks",
        str(_WIDTH),
        "--year",
        "2030",
        "--seasons",
        "3",
        "--edition-package",
        source,
        "--experimental-weekly-rng",
        "logical-week.v2",
    )
    preview = run_cli(*args)
    assert preview["command"]["weekly_rng"] == "logical-week.v2"
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    run, main = created["run_id"], created["branch_id"]
    alt = "before-second-rollover"

    def owner(branch):
        return "--run", run, "--branch", branch

    def route(server, branch):
        return f"{server}/admin/runs/{run}/branches/{branch}/calendar-tour"

    timing = {"started": start}
    key_states = {}

    def record(ordinal, view):
        if ordinal % 13 == 0:
            timing[str(ordinal)] = round(time.monotonic() - start, 3)
            print(
                "milestone",
                ordinal,
                view["saved_head_revision_id"],
                path.stat().st_size,
                flush=True,
            )
        if ordinal in (3, 52, 54, 55) or ordinal >= _STABLE_HEAD:
            key_states[ordinal] = view

    with serve(path, *owner(main)) as (base, _):
        url = route(base, main)
        _step(url, "create-edition", "schedule", data=edition)
        _save(url)
        view = _advance(url, 0, 2, record)
        entrants = [
            p["player_id"]
            for p in view["players"]
            if p["status"] == "active" and p["age"] >= 27
        ][:4]
        assert len(entrants) == 4
        _step(
            url, "submit", "cup-submit", edition_id=EVENT, data={"player_ids": entrants}
        )
        _step(url, "approve", "cup-approve", edition_id=EVENT)
        _step(url, "draw", "cup-draw", edition_id=EVENT)
        _save(url)
        matches = _step(url, "next-slot", "cup-semifinals")["match_ids"]
        matches += _step(url, "next-slot", "cup-final")["match_ids"]
        assert len(set(matches)) == 3
        _save(url)
        _step(url, "confirm-result", "cup-confirm", edition_id=EVENT)
        _save(url)
        final = _advance(url, 2, _FINAL, record)
    award, live_before_expiry = (
        key_states[i]["state"]["rankings"][-1]["rows"] for i in (3, 54)
    )
    assert [r["points"] for r in award if r["points"]] == [100, 60, 30, 30]
    assert [r["points"] for r in live_before_expiry if r["points"]] == [100, 60, 30, 30]
    assert not any(r["points"] for r in key_states[55]["state"]["rankings"][-1]["rows"])
    assert final["saved_completed_seasons"] == [0, 1]
    assert final["edition_evidence"] == key_states[3]["edition_evidence"]
    assert (
        sum(m["rally_count"] for m in final["edition_evidence"][EVENT]["matches"]) > 0
    )

    target = key_states[_STABLE_HEAD]["saved_head_revision_id"]
    _fork(path, run, main, target, alt)

    def equivalent(ordinal, view):
        assert _sports(view) == _sports(key_states[ordinal]), ordinal

    with serve(path, *owner(alt)) as (base, _):
        url = route(base, alt)
        first = _advance(url, _STABLE_HEAD, _FINAL, equivalent)
        preflight = call("GET", _path(url, target) + "/restore-preflight", 200)
        restored = _restore(url, target, preflight)
    with serve(path, *owner(alt)) as (base, _):
        url = route(base, alt)
        assert call("GET", url, 200)["saved_head_revision_id"] == restored
        second = _advance(url, _STABLE_HEAD, _FINAL, equivalent)
        assert first["saved_head_revision_id"] != second["saved_head_revision_id"]
        old = call("GET", _path(url, first["saved_head_revision_id"]), 200)
        assert old["revision_id"] == first["saved_head_revision_id"]

    digest = _sha(path)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.api.gen2_weekly_rng_w52_acceptance",
            "compare",
            str(path),
            run,
            main,
            alt,
        ],
        check=True,
        timeout=180,
    )
    reports = [
        json.loads(
            subprocess.check_output(
                invoke("audit", path, *owner(branch)), text=True, timeout=600
            )
        )
        for branch in (main, alt)
    ]
    assert [r["head"] for r in reports] == [
        _head(path, branch)[0] for branch in (main, alt)
    ]
    assert all(
        r["anchor"] == "not-used" and r["started_at"] == created["revision_id"]
        for r in reports
    )
    assert _sha(path) == digest
    timing.pop("started")
    return {
        "elapsed_s": round(time.monotonic() - start, 3),
        "milestone_s": timing,
        "max_child_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "bytes": path.stat().st_size,
        "digest": digest,
        "branches": reports,
        "matches": len(matches),
        "rallies": sum(
            m["rally_count"] for m in final["edition_evidence"][EVENT]["matches"]
        ),
        "active_players": sum(p["status"] == "active" for p in final["players"]),
    }


def _compare(path, run, main, alt):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    stat = path.stat()
    with closing(
        L5Store.inspection_reader(str(path), run, (stat.st_dev, stat.st_ino))
    ) as store:
        store.db.execute("PRAGMA query_only=ON")
        assert store.db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert store.db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 0
        values = []
        for pointer in main, alt:
            with closing(L5Runtime.open(store, run, main, pointer=pointer)) as opened:
                assert opened.world.weekly_rng == "logical-week.v2"
                assert opened.state.week.ordinal == _FINAL
                current = opened.cp.players
                assert len(current) == _GENERATED_COUNT and all(
                    len(p.attributes) == 57 for p in current
                )
                values.append(
                    (current, opened.lifecycle[opened.cp.week.ordinal].players)
                )
        assert values[0] == values[1]


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "compare":
        _compare(Path(sys.argv[2]).resolve(), *sys.argv[3:])
    else:
        print(json.dumps(_run(Path(sys.argv[1]).resolve()), sort_keys=True))
