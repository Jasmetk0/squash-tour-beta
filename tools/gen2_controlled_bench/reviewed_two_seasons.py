"""Generated two-season acceptance using reviewed Q/Main windows, no product changes."""
import argparse
import hashlib
import json
import resource
import subprocess
import tempfile
import time
from contextlib import closing
from pathlib import Path

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_http import invoke
from tests.support.gen2_native_qmain import same_sporting_state
from tests.support.gen2_reviewed_campaign import WINDOWS, ReviewedCampaign, Window


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def retain(career):
    db = career.database
    with closing(career.sqlite()) as conn:
        assert conn.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert conn.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 0
        revisions = conn.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
        blobs = conn.execute("SELECT COUNT(*), SUM(length(body)) FROM l5_blobs").fetchone()
    return {
        "sqlite_bytes": db.stat().st_size, "sqlite_sha256": hash_file(db),
        "revisions": revisions, "blobs": blobs[0], "compressed_blob_bytes": blobs[1],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", default=64, type=int, choices=(64, 128))
    parser.add_argument("--progress", required=True, type=Path)
    args = parser.parse_args()
    started = time.monotonic()
    report = []
    output = args.progress.open("x", encoding="utf-8")
    def progress(label, **fields):
        row = dict(stage=label, elapsed_s=round(time.monotonic()-started, 3), **fields)
        print(json.dumps(row), file=output, flush=True)
        report.append(row)

    root = Path(tempfile.mkdtemp(prefix="generated-two-seasons-"))
    progress("workspace_retained", generated_only=True)
    print(root, flush=True)
    case = ReviewedCampaign(population=args.players, seasons=3, windows=(
        *WINDOWS, *(Window(1, w.week, w.template) for w in WINDOWS)
    ))
    career = case.create(root, confirm_changed_source=True)
    progress("created", population=args.players, run=career.run, **retain(career))
    by_edition, seen, ids, completed_years = {}, set(), set(), []
    for window in case.windows:
        with career.serve() as tour:
            _advance_to(tour, window.season, window.week - 2)
            fields = window.approve(tour, tuple(sorted(seen)))
            if seen:
                assert seen.intersection(pid for field in fields.values() for pid in field)
            seen.update(pid for f in fields.values() for pid in f)
            assert not set.intersection(*(set(f) for f in fields.values()))
            by_edition.update(fields)
            played = window.play(tour)
            assert set(fields) == set(played)
            for matches in played.values():
                assert not ids.intersection(m["match_id"] for m in matches)
                ids.update(m["match_id"] for m in matches)
        progress("window_saved", season=window.season + 1, week=window.week, match_count=len(ids), **retain(career))
        if window.week == 52:
            with career.serve() as tour:
                boundary = _advance_to(tour, window.season + 1, 1)
                assert boundary["saved_completed_seasons"] == list(range(window.season + 1))
                publication = _points(boundary)
                for eid, field in fields.items():
                    assert {pid for (pid,key) in publication if key == eid} == set(field)
                    assert all(r["first_publication_week"]["season_index"] == window.season + 1
                               for (_, key), r in publication.items() if key == eid)
                assert len(ids) == 79 * (window.season + 1)
                if window.season == 1:
                    assert not any(key.startswith("synthetic-reviewed-s1-") for _,key in publication)
            with career.serve() as tour:
                reopened = tour.view()
                assert reopened["saved_head_revision_id"] == boundary["saved_head_revision_id"]
                same_sporting_state(reopened, boundary)
            completed_years.append(boundary["saved_head_revision_id"])
            progress("season_cold_verified", completed=window.season + 1, head=completed_years[-1],
                     published_rows=len(publication), match_count=len(ids), **retain(career))
    before = retain(career)
    result = subprocess.run(invoke("audit", career.database, *career.owner()), capture_output=True,
                            text=True, timeout=600, check=False)
    assert result.returncode == 0, (result.returncode, result.stderr[-2000:])
    audit = json.loads(result.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == completed_years[-1] and audit["revisions"] == before["revisions"] - 1
    assert retain(career) == before
    hwm = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    progress("independent_audit", audit=audit, max_reaped_child_rss_kib=hwm,
             reaped_child_cpu_s=round(cpu.ru_stime + cpu.ru_utime, 3))
    print(json.dumps(report, indent=2))
    output.close()

if __name__ == "__main__":
    main()
