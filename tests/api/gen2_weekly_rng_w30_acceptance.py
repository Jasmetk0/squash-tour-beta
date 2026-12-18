"""Opt-in local W30 sporting witness, not collected by normal CI.

PYTHONPATH=src:. python -m tests.api.gen2_weekly_rng_w30_acceptance NEW_DIRECTORY
"""

import json
import resource
import subprocess
import sys
import time
from pathlib import Path

from tests.api.test_gen2_admin_restore import _path, _restore
from tests.api.test_gen2_internal import call, serve
from tests.api.test_gen2_native_creation import run_cli
from tests.api.test_gen2_native_sporting import EVENT, _head, _package, _save, _step
from tests.api.test_gen2_weekly_rng_lineage import _advance, _fork, _sha, _sports


def main(directory):
    start = time.monotonic()
    directory.mkdir(mode=0o700)
    path, source = directory / "generated-w30.sqlite", directory / "category.json"
    pack = _package()
    edition = pack["entities"][0]["payload"]
    for field in ("week", "announcement_week"):
        edition[field]["calendar"]["weeks_per_year"] = 30
    edition["validity_weeks"] = 30
    source.write_text(json.dumps(pack), encoding="utf-8")
    args = (
        "create",
        path,
        "--name",
        "Generated W30 rated cup RNG witness",
        "--world",
        "official_fax_world",
        "--players",
        "24",
        "--seed",
        "802",
        "--weeks",
        "30",
        "--year",
        "2030",
        "--seasons",
        "2",
        "--edition-package",
        source,
        "--experimental-weekly-rng",
        "logical-week.v2",
    )
    preview = run_cli(*args)
    assert preview["command"]["weekly_rng"] == "logical-week.v2"
    created = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    run, main_branch = created["run_id"], created["branch_id"]
    alternate = "w30-before-expiry"

    def owner(branch):
        return "--run", run, "--branch", branch

    def route(server, branch):
        return f"{server}/admin/runs/{run}/branches/{branch}/calendar-tour"

    with serve(path, *owner(main_branch)) as (base, _):
        url = route(base, main_branch)
        _step(url, "create-edition", "schedule", data=edition)
        _save(url)
        _advance(url, 0, 2, 30)
        current = call("GET", url, 200)
        # Exact deterministic bootstrap ranks from the signed World are not
        # required: known active Generated Tour player IDs come from Admin
        # and the stock Entry reducer still verifies their membership.
        entrants = [
            p["player_id"]
            for p in current["players"]
            if p["status"] == "active" and p["age"] >= 23
        ][:4]
        assert len(entrants) == 4
        _step(
            url, "submit", "cup-submit", edition_id=EVENT, data={"player_ids": entrants}
        )
        _step(url, "approve", "cup-approve", edition_id=EVENT)
        _step(url, "draw", "cup-draw", edition_id=EVENT)
        _save(url)
        played = _step(url, "next-slot", "cup-semifinals")["match_ids"]
        played += _step(url, "next-slot", "cup-final")["match_ids"]
        assert len(set(played)) == 3
        _save(url)
        _step(url, "confirm-result", "cup-confirm", edition_id=EVENT)
        _save(url)
        published = _advance(url, 2, 3, 30)[3]
        assert [
            row["points"]
            for row in published["state"]["rankings"][-1]["rows"]
            if row["points"]
        ] == [100, 60, 30, 30]
        assert (
            sum(
                m["rally_count"]
                for m in published["edition_evidence"][EVENT]["matches"]
            )
            > 0
        )
        reference = _advance(url, 3, 34, 30)
        assert reference[30]["saved_completed_seasons"] == [0]
        assert [
            row["points"]
            for row in reference[32]["state"]["rankings"][-1]["rows"]
            if row["points"]
        ] == [100, 60, 30, 30]
        assert not any(
            row["points"] for row in reference[33]["state"]["rankings"][-1]["rows"]
        )
        assert reference[34]["edition_evidence"] == published["edition_evidence"]

    fork_target = reference[28]["saved_head_revision_id"]
    _fork(path, run, main_branch, fork_target, alternate)
    with serve(path, *owner(alternate)) as (base, _):
        url = route(base, alternate)
        forked = _advance(url, 28, 34, 30)
        assert all(_sports(v) == _sports(reference[i]) for i, v in forked.items())
        review = call("GET", _path(url, fork_target) + "/restore-preflight", 200)
        restored = _restore(url, fork_target, review)
    with serve(path, *owner(alternate)) as (base, _):
        url = route(base, alternate)
        assert call("GET", url, 200)["saved_head_revision_id"] == restored
        continued = _advance(url, 28, 34, 30)
        assert all(_sports(v) == _sports(reference[i]) for i, v in continued.items())

    source_bytes = _sha(path)
    reports = [
        run_cli("audit", path, *owner(branch)) for branch in (main_branch, alternate)
    ]
    main_tip, fork_tip = (_head(path, branch) for branch in (main_branch, alternate))
    assert _sha(path) == source_bytes
    assert [r["head"] for r in reports] == [main_tip[0], fork_tip[0]]
    assert all(
        r["anchor"] == "not-used" and r["started_at"] == created["revision_id"]
        for r in reports
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tests.api.test_gen2_weekly_rng_lineage",
            "compare",
            str(path),
            run,
            json.dumps([[main_branch, main_tip[0], alternate, fork_tip[0]]]),
        ],
        check=True,
        timeout=120,
    )
    print(
        json.dumps(
            {
                "wall_s": round(time.monotonic() - start, 2),
                "max_test_controller_rss_kib": resource.getrusage(
                    resource.RUSAGE_SELF
                ).ru_maxrss,
                "max_child_rss_kib": resource.getrusage(
                    resource.RUSAGE_CHILDREN
                ).ru_maxrss,
                "bytes": path.stat().st_size,
                "digest": source_bytes,
                "position": reference[34]["state"]["week"],
                "matches": len(played),
                "rallies": sum(
                    m["rally_count"]
                    for m in published["edition_evidence"][EVENT]["matches"]
                ),
                "branches": reports,
            },
            sort_keys=True,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
