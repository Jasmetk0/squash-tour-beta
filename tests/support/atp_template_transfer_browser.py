"""Exercise a completed, synthetic full archive through the built Admin and real loopback API."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from tests.support.atp_template_seasons import _record, selection
from tests.support.atp_template_transfer import _digest, _read, _source
from tests.support.gen2_managed import call, serve_managed
from tests.support.managed_w52_acceptance import _LongRead

CHECKOUT = Path(__file__).resolve().parents[2]
SCRIPT = CHECKOUT / "web/scripts/atp-played-transfer.mjs"


def _scope(source, directory):
    root, checks, replay = _source(source)
    previous, late = checks
    exported = _read(directory / "export.json")
    archive = directory / "two-seasons-played.sqg2"
    assert archive.resolve() == archive and archive.is_file()
    assert _digest(archive) == exported["archive_digest"]
    assert archive.stat().st_size == exported["archive_size_bytes"]
    assert 0 < archive.stat().st_size < 512 * 1024**2
    assert exported["revision_count"] == replay["revisions"] + 1
    request, _ = selection()
    rows = []
    for season in range(2):
        for item in request.editions[season*4:season*4+4]:
            finish = item.source.schedule.main[-1].week
            assert finish.season_index == season
            rows.append(dict(id=item.source.edition_id, season=season, week=finish.week,
                             matches=239, results=240, kind="ordinary"))
        spec = request.finals[season]
        assert spec.week.season_index == season
        rows.append(dict(id=spec.edition_id, season=season, week=spec.week.week,
                         matches=15, results=8, kind="finals"))
    assert sum(r["matches"] for r in rows) == late["matches"] == 2 * previous["matches"]
    expected = dict(editions=rows, ranking=late["ranking_rows"], head=late["head"],
                    rallies=[c["season_rallies"] for c in checks],
                    bytes=archive.stat().st_size, revisions=exported["revision_count"])
    return root, expected, archive, exported


def _jobs(client, browser, exported):
    assert len(set(browser["jobs"])) == len(browser["jobs"]) == 3
    jobs = {}
    for path in browser["jobs"]:
        assert path.startswith("/admin/gen2/archives/jobs/archjob-") and path.rsplit("-", 1)[1].isalnum()
        item = call(client, "GET", path, 200).json()
        assert path.endswith("/" + item["job_id"])
        if path == browser["cancelled"]:
            assert item["kind"] == "import_preview" and item["status"] == "cancelled"
            assert item["result"] is None and not item["commit_entered"]
        else:
            assert item["status"] == "completed" and not item["error"]
            jobs[item["kind"]] = item["result"]
    assert jobs.keys() == {"import_preview", "import_confirm"}
    review, receipt = jobs["import_preview"], jobs["import_confirm"]
    assert review["can_import"] and review["mode"] == receipt["mode"] == "new"
    assert all(review[k] == v for k, v in exported.items())
    assert review["archive_digest"] == receipt["archive_digest"]
    assert review["preview_fingerprint"] == receipt["preview_fingerprint"]
    assert review["run_id"] == receipt["run_id"] == browser["run"]
    assert review["primary_branch_id"] == receipt["branch_id"] == browser["branch"]
    assert receipt["revision_count"] == exported["revision_count"]


def _phase(directory, phase, archive, root, expected, exported):
    with serve_managed(directory / "managed", web=True) as (client, base, _):
        client.opener = _LongRead(client.opener)
        process = subprocess.run(
            ["node", str(SCRIPT), base, phase, str(archive), str(directory / "scope.json")],
            check=True, stdout=subprocess.PIPE, text=True, timeout=5400,
        )
        browser = json.loads(process.stdout)
        assert browser["phase"] == phase and browser["head"] == expected["head"]
        assert browser["ranking"] == expected["ranking"]
        run, = call(client, "GET", "/admin/gen2/runs", 200).json()["runs"]
        assert run["run_id"] == browser["run"] == root.run
        assert run["branch_id"] == browser["branch"] == root.source
        if phase == "import":
            assert browser["posts"] == 4
            _jobs(client, browser, exported)
        else:
            assert browser["posts"] == 0 and not browser["jobs"] and browser["cancelled"] is None
        print("Completed transfer browser", phase, browser["ranking"], len(expected["editions"]), flush=True)
        return browser


def exercise(source, transfer, directory):
    source, transfer, directory = source.resolve(), transfer.resolve(), directory.resolve()
    if any(p.is_relative_to(CHECKOUT) for p in (source, transfer, directory)):
        raise ValueError("Keep the completed run and both transfers outside the checkout")
    if directory.is_relative_to(source) or directory.is_relative_to(transfer):
        raise ValueError("Choose a new private installation outside both original directories")
    if os.environ.get("SQUASH_GEN2_HISTORY_ON_DEMAND") != "1":
        raise ValueError("Set SQUASH_GEN2_HISTORY_ON_DEMAND=1 to exercise opening the closed Editions")
    root, expected, archive, exported = _scope(source, transfer)
    directory.mkdir(mode=0o700, exist_ok=False)
    _record(directory / "scope.json", expected)
    for phase in ("import", "cold"):
        result = _phase(directory, phase, archive, root, expected, exported)
        _record(directory / (phase + ".json"), result)
    assert _digest(archive) == exported["archive_digest"]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the template transfer")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--completed-run", type=Path, required=True)
    parser.add_argument("--private-copy", type=Path, required=True)
    parser.add_argument("--private-browser", type=Path, required=True)
    args = parser.parse_args()
    exercise(args.completed_run, args.private_copy, args.private_browser)
