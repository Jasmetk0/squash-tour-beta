"""Generated multi-season acceptance using reviewed Q/Main windows, no product changes."""
import argparse
import hashlib
import json
import resource
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_http import invoke
from tests.support.gen2_native_qmain import players_in, same_sporting_state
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
        head = conn.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (career.source,),
        ).fetchone()
        assert conn.execute(
            "SELECT root FROM l5_revisions WHERE revision_id=?", (head[0],),
        ).fetchone() == (head[1],)
        blobs = conn.execute("SELECT COUNT(*), SUM(length(body)) FROM l5_blobs").fetchone()
    return {
        "sqlite_bytes": db.stat().st_size, "sqlite_sha256": hash_file(db),
        "saved_revision": head[0], "saved_root_sha256": head[1],
        "revisions": revisions, "blobs": blobs[0], "compressed_blob_bytes": blobs[1],
    }



def schedule(years, dense, review_eight=False, stagger_two=False):
    if dense:
        # Keep the W52 padded pair. Other geometries use windows at least four
        # weeks apart, so a cross-week Main finishes before the next review.
        choices = tuple(window.template for window in WINDOWS[:-1])
        return tuple(Window(0, week, choices[index % len(choices)])
                     for index, week in enumerate(range(4, 45, 4))) + (WINDOWS[-1],)
    if review_eight:
        choices = tuple(window.template for window in WINDOWS[:-1])
        return tuple(Window(0, week, choices[index % len(choices)])
                     for index, week in enumerate((4, 10, 16, 22, 28, 34, 40))) + (WINDOWS[-1],)
    if stagger_two:
        if years != 2:
            raise ValueError("The staggered witness requires exactly two played seasons")
        dates = ((4, 12, 28, 52), (6, 18, 35, 52))
        return tuple(Window(y, week, fixture.template)
                     for y, row in enumerate(dates)
                     for week, fixture in zip(row, WINDOWS, strict=True))
    return tuple(Window(y, w.week, w.template) for y in range(years) for w in WINDOWS)


def phase_matches(matches, q_week, q_slots, main_week, main_slots, default_week):
    def position(match):
        return match.get("week", {"week": default_week})["week"], match["slot"]

    by_stage = {}
    for stage, week, slots in (
        ("qualification", q_week, q_slots), ("main", main_week, main_slots),
    ):
        for slot in slots:
            if (week, slot) in by_stage:
                raise ValueError("Reviewed phase positions overlap")
            by_stage[week, slot] = stage
    q_rows, main_rows = [], []
    for match in matches:
        target = by_stage[position(match)]
        (q_rows if target == "qualification" else main_rows).append(match)
    return q_rows, main_rows


def qualifier_witness(window, played):
    qualifiers = {}
    for member, entity in window.members():
        config = entity["payload"]
        main_week = config["week"]["week"]
        q_week = config.get("qualification_week", config["week"])["week"]
        q_slots, main_slots = config["qualification_slots"], config["main_slots"]
        q_rows, main_rows = phase_matches(played[member.edition_id], q_week, q_slots,
                                         main_week, main_slots, main_week)
        q_rounds, main_rounds = member.rounds
        assert len(q_rows) == sum(q_rounds) and len(main_rows) == sum(main_rounds)
        assert all(row["rally_count"] > 0 for row in q_rows + main_rows)
        q_final = {row["winner_player_id"] for row in q_rows if row["slot"] == q_slots[-1]}
        assert len(q_final) == member.qualifier_spots and q_final <= players_in(main_rows)
        qualifiers[member.edition_id] = (q_final, len(q_rows), len(main_rows))
    return qualifiers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", default=64, type=int, choices=(64, 128, 256, 512, 1000))
    parser.add_argument("--played-seasons", type=int, choices=(1, 2, 3), default=3)
    fixtures = parser.add_mutually_exclusive_group()
    fixtures.add_argument("--dense", action="store_true", help="use 12 windows in one W52 season")
    fixtures.add_argument("--review-eight", action="store_true", help="use 8 windows in one W52 season")
    fixtures.add_argument("--stagger-two", action="store_true", help="use two distinct W52 calendars and exact points expiry")
    parser.add_argument("--progress", required=True, type=Path)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("Use Linux with assertions enabled")
    if (args.dense or args.review_eight) and args.played_seasons != 1:
        parser.error("Use --played-seasons 1 with a wider calendar")
    if args.stagger_two and args.played_seasons != 2:
        parser.error("Use --played-seasons 2 with --stagger-two")
    started = time.monotonic()
    report = []
    output = args.progress.open("x", encoding="utf-8")

    def progress(label, **fields):
        row = dict(stage=label, elapsed_s=round(time.monotonic()-started, 3), **fields)
        print(json.dumps(row), file=output, flush=True)
        report.append(row)

    root = Path(tempfile.mkdtemp(prefix="generated-multi-seasons-"))
    progress("workspace_retained", generated_only=True, directory=str(root),
             source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
             harness_sha256=hash_file(Path(__file__)))
    print(root, flush=True)
    case = ReviewedCampaign(
        population=args.players, seasons=args.played_seasons + 1,
        windows=schedule(args.played_seasons, args.dense, args.review_eight, args.stagger_two),
    )
    career = case.create(root)
    progress("created", population=args.players, run=career.run, **retain(career))
    by_edition, seen, ids, completed_years = {}, set(), set(), []
    expected_matches = 0
    early_ids = {member.edition_id for member, _ in case.windows[0].members()}
    last_boundary_players = None
    for window in case.windows:
        expected_matches += sum(sum(map(sum, member.rounds)) for member, _ in window.members())
        with career.serve() as tour:
            review = _advance_to(tour, window.season, window.week - 2)
            expiry = args.stagger_two and (window.season, window.week) == (1, 6)
            if expiry:
                before_expiry = {key: value for key, value in _points(review).items() if key[1] in early_ids}
                # W4 is week 51 after the first season's W5 publication: points still count.
                assert len(before_expiry) == 14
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
            if expiry:
                current = tour.view()
                earlier = {(pid, item["edition_id"]) for pid, contributions in current["contributions"].items()
                           for item in contributions if item["edition_id"] in early_ids and item["status"] == "expired"}
                assert set(before_expiry) == earlier
                assert not any(key[1] in early_ids for key in _points(current))
                progress("annual_expiry_verified", season=2, before_week=4, after_week=6,
                         original_awards=len(earlier), current_counted=0)
        qualifier_count = (sum(len(value[0]) for value in qualifier_witness(window, played).values())
                           if args.stagger_two else None)
        progress("window_saved", season=window.season + 1, week=window.week, match_count=len(ids),
                 **({"actual_qualifiers_in_main": qualifier_count} if qualifier_count is not None else {}),
                 **retain(career))
        if window.week == 52:
            with career.serve() as tour:
                boundary = _advance_to(tour, window.season + 1, 1)
                assert boundary["saved_completed_seasons"] == list(range(window.season + 1))
                publication = _points(boundary)
                for eid, field in fields.items():
                    assert {pid for (pid,key) in publication if key == eid} == set(field)
                    assert all(r["first_publication_week"]["season_index"] == window.season + 1
                               for (_, key), r in publication.items() if key == eid)
                assert len(ids) == expected_matches
                for expired in range(1, window.season + 1):
                    assert not any(key.startswith(f"synthetic-reviewed-s{expired}-")
                                   for _, key in publication)
            with career.serve() as tour:
                reopened = tour.view()
                assert reopened["saved_head_revision_id"] == boundary["saved_head_revision_id"]
                same_sporting_state(reopened, boundary)
            if args.stagger_two:
                players = {p["player_id"]: tuple(p[k] for k in ("age", "status", "form", "sharpness", "fatigue"))
                           for p in boundary["players"]}
                report_players = {"count": len(players), "projection_sha256": hashlib.sha256(
                    json.dumps(players, sort_keys=True, separators=(",", ":")).encode(),
                ).hexdigest()}
                if last_boundary_players is not None:
                    shared = players.keys() & last_boundary_players.keys()
                    report_players["aged_one_year"] = sum(players[p][0] == last_boundary_players[p][0] + 1 for p in shared)
                    report_players["changed_form"] = sum(players[p][2] != last_boundary_players[p][2] for p in shared)
                    assert report_players["aged_one_year"] and report_players["changed_form"]
                progress("player_lifecycle_projection", after_seasons=window.season + 1, **report_players)
                last_boundary_players = players
            completed_years.append(boundary["saved_head_revision_id"])
            progress("season_cold_verified", completed=window.season + 1, head=completed_years[-1],
                     published_rows=len(publication), edition_count=len(by_edition), match_count=len(ids), **retain(career))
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
