"""Measure generated signed automatic Entry through normal Gen II HTTP."""

import argparse
import hashlib
import json
import resource
import subprocess
import tempfile
import time
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from tests.api.test_gen2_native_auto_entry import EDITION, auto, create_auto
from tests.support.gen2_http import invoke
from tests.support.gen2_native_qmain import players_in, same_sporting_state
from tests.support.gen2_reviewed_campaign import advance_to

from .auto_entry_resources import observe


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checkpoint(career):
    file = career.database
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        [(head, root)] = db.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?", (career.source,),
        ).fetchall()
        revisions = db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
        [(known_root,)] = db.execute("SELECT root FROM l5_revisions WHERE revision_id=?", (head,)).fetchall()
        assert known_root == root
    return {"head": head, "root": root, "revisions": revisions, "sqlite_sha256": digest(file),
            "sqlite_bytes": file.stat().st_size}


def replay(career, before, *, timeout=600):
    started = time.monotonic()
    report = subprocess.run(invoke("audit", career.database, *career.owner()), text=True,
                            capture_output=True, timeout=timeout, check=True)
    audit = json.loads(report.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == before["head"] and audit["revisions"] == before["revisions"] - 1
    assert checkpoint(career) == before
    return {"audit": audit, "audit_wall_s": round(time.monotonic() - started, 3)}


def run_single(directory, players, emit):
    career = create_auto(directory, players, main_entrants=8)
    emit("created", population=players, **checkpoint(career))
    results = {}
    with career.serve() as tour:
        auto(tour, "main", expected=409)
        auto(tour, "announce", expected=409, player_ids=["not-an-input"])
        announced = auto(tour, "announce")
        receipt = tour.execute(announced)
        assert tour.execute(announced) == receipt
        tour.save()
        public = advance_to(tour, 0, 2)
        assert public["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [EDITION]
        advance_to(tour, 0, 4)
        results["main"] = tour.execute(auto(tour, "main"))["entry"]
        tour.save()
    emit("main_saved", applications=results["main"]["application_count"], **checkpoint(career))
    with career.serve() as tour:
        advance_to(tour, 0, 5)
        results["qualification"] = tour.execute(auto(tour, "qualification"))["entry"]
        assert results["qualification"]["ranking"] == results["main"]["ranking"]
        tour.save()
        advance_to(tour, 0, 6)
        draw = tour.execute(auto(tour, "draw"))
        assert draw["entry"]["outcome"] == "drawn"
        approved = draw["approved_field"]
        applications = {
            row["player_id"] for phase in results.values() for row in phase["resolution"]["validations"]
        }
        assert set(approved["direct_main_player_ids"] + approved["qualification_player_ids"]) <= applications
        tour.save()
        advance_to(tour, 0, 7)
        q_final_ids, main_opening = None, None
        for slot in range(1, 5):
            if slot == 2:
                main_opening = players_in(tour.view()["next_slot"]["matches"])
            played = tour.step("next-slot", f"bench-auto-play-{slot}")
            if slot == 1:
                q_final_ids = played["match_ids"]
            tour.save()
        tour.step("confirm-result", "bench-confirm-auto", edition_id=EDITION)
        tour.save()
        published = advance_to(tour, 0, 8)
        row = published["edition_evidence"][EDITION]
        assert len(row["matches"]) == 9 and all(item["rally_count"] for item in row["matches"])
        assert len(row["results"]) == 10
        final_qualifiers = {m["winner_player_id"] for m in row["matches"] if m["match_id"] in q_final_ids}
        assert len(final_qualifiers) == 2
        assert main_opening == set(approved["direct_main_player_ids"]) | final_qualifiers
        assert sum(len([r for r in p["counted_results"] if r["edition_id"] == EDITION])
                   for p in published["state"]["rankings"][-1]["rows"]) == 10
    started_cold = time.monotonic()
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == published["saved_head_revision_id"]
        same_sporting_state(reopened, published)
    before = checkpoint(career)
    emit("cold_reopened", matches=len(row["matches"]), rallies=sum(r["rally_count"] for r in row["matches"]),
         qualifiers=len(final_qualifiers), ranking_contributions=len(row["results"]),
         qualification_applications=results["qualification"]["application_count"],
         cold_wall_s=round(time.monotonic() - started_cold, 3), **before)
    emit("independent_replay", **replay(career, before))
    return before


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(256, 512, 1000), required=True)
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--portfolio", action="store_true", help="use actual native portfolio authority")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification needs Python assertions")
    started = time.monotonic()
    with args.progress.open("x", encoding="utf-8") as output:
        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3), **fields}),
                  file=output, flush=True)

        directory = Path(tempfile.mkdtemp(prefix="generated-auto-entry-", dir="/tmp"))
        print(directory, flush=True)
        mode = "native_portfolio" if args.portfolio else "baseline_single_edition"
        emit("workspace_generated", population=args.players, mode=mode)
        with observe(directory / "career.sqlite") as peaks:
            if args.portfolio:
                from .auto_entry_portfolio_scale import run_portfolio

                run_portfolio(directory, args.players, emit)
            else:
                run_single(directory, args.players, emit)
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        emit("finished", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
             child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))


if __name__ == "__main__":
    main()
