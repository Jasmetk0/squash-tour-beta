"""Reproduce the *blocked* 2000–01 reference milestone and its private planner input.

The source handoff at 178ea2b41 fixes the roster and its nine prerequisites.
This tool has no authority to approve a proposal, install a package or run a career.
Use python -m scripts.check_atp_earth_w52_acceptance with PYTHONPATH=.:src.
"""
import argparse
import json
import os
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.application.atp_earth_w52_reference import ATP_WINDOWS, projection_digest, verify_atp_windows
from beta_engine.application.atp_earth_week_mapping import map_one
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.run_packages import canonical_hash
from scripts.atp_earth_w52_source_dates import compare_source_days
from scripts.audit_atp_sporting_coverage import OCCURRENCE, ROOT, audit

YEARS = (2000, 2001)
CLOCK = RunCalendar.earth_default(start_year=2000, season_count=3)
ATP_SHA = "c4783a2196a9c63a7ccf071cfe09c7d8c04b85baef3f34a168a86cdff2fc2fe5"
PROFILES_SHA = "a1a237ddb97290e0c448113c34a6849a1ea523a410ba8c05428f97b7b9de0d5f"
SLAM_SHA = "712c161ef34c335c4a2b58fafed2491b2e24ba7042610305f689c6efa25a2707"
ROSTER_SHA = "45fd7e85d5fe8124eeb19d9c65fa8a3fa615b2833682582e4b701fe2dd74595d"
SLAM_WINDOWS_SHA = "1cef3fdd1915ecbae71618fcd44b46255a2db8bfa90b691ee99252953518b982"
ALL_WINDOWS_SHA = "c8f300aa43ba28c52d9b9f0532d3aab60339b55b54cdf19a598aede4b1149526"
PRIVATE_REVIEW_SHA = "6fd82eb86091d4d315f7e9cc26e4fef2539f3239f324428d9be9dfac93f3eb45"
GATES = (
    "source-rights", "exact-template-version-and-edition-list-approval",
    "historical-format-and-match-adaptation", "explicit-main-and-qualification-slot-plan",
    "entry-seeding-reservation-and-replacement", "dated-awards-ranking-and-race",
    "immutable-package-compiler-and-admin-import", "actual-edition-play-and-history",
    "save-reopen-replay-and-ranking-publication",
)


def _read(path, digest):
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError(f"Expected a local reference file for {path.name}")
    with path.open("rb") as stream:
        raw = stream.read().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected reference digest for {path.name}")
    return json.loads(raw)


def _mapped_weeks(identity, year, series, start, end, status, originals):
    mapped = map_one(
        season_year=year, series_id=series, start_date=start, end_date=end,
        year_source_status=status,
    )
    if mapped["source_identity"] != identity or mapped["sporting_schedule_installed"]:
        raise ValueError("Reference identity or authority mismatch")
    weeks = []
    for origin in mapped["mapped_year_weeks"]:
        pos = CLOCK.calendar_to_season(origin["calendar_year"], origin["year_week"])
        if pos is None or pos.season_index != year - YEARS[0]:
            raise ValueError("Unexpected reference year or offset")
        weeks.append(pos.season_week)
    if originals is not None:
        originals.append({"id": identity, "start": start, "end": end, "flags": mapped["review_flags"]})
    return weeks


def _atp_rows(calendar, *, originals=None):
    for event in calendar["entities"]:
        data = event["payload"]
        year = data["atp_season_year"]
        if event["entity_kind"] != OCCURRENCE or year not in YEARS:
            continue
        if data["not_squash_rules"] is not True or data["no_match_or_result_claim"] is not True:
            raise ValueError("Unexpected sporting claim in calendar")
        eid = event["source_entity_id"]
        weeks = _mapped_weeks(eid, year, data["series_id"], data["start_date"], data["end_date"],
                              data["year_source_state"], originals)
        yield _row(eid, year, data["category_id"], weeks, ATP_SHA)


def _slam_rows(source, *, originals=None):
    if source["schema_version"] != "grand_slam_source_evidence.v1":
        raise ValueError("Unexpected Grand Slam source")
    for event in source["inventory"]:
        year = event["year"]
        if year not in YEARS:
            continue
        weeks = event["main"]["run_offsets"]["1"]
        if (event["status"] != "played" or len(weeks) != 2
                or any(pos["season_start_year"] != year for pos in weeks)):
            raise ValueError("Unexpected Grand Slam Main window")
        row = _row(event["occurrence_id"], year, "grand_slam", [p["season_week"] for p in weeks], SLAM_SHA)
        main = event["main"]
        if row["weeks"] != _mapped_weeks(
            row["id"], year, event["series_id"], main["start"], main["end"], "archive_main_window", originals,
        ):
            raise ValueError("Grand Slam archive dates and W52 windows disagree")
        yield row


def _row(identity, year, category, weeks, source):
    if not weeks or any(type(w) is not int or not 1 <= w <= 52 for w in weeks):
        raise ValueError("Reference week outside W52")
    if weeks != list(range(weeks[0], weeks[0] + len(weeks))):
        raise ValueError("Discontinuous reference window")
    return {"id": identity, "year": year, "category": category, "source_sha256": source, "weeks": weeks}


def _roster(rows):
    members = [{k: row[k] for k in ("id", "year", "category")} for row in rows]
    if len({r["id"] for r in members}) != 138 or canonical_hash(members) != ROSTER_SHA:
        raise ValueError("Historical reference roster differs from the independent handoff")
    return [{"id": row["id"], "year": row["year"]} for row in members]


def _review(rows):
    # Private input for sport_template_review.mjs plan. The evidence digest
    # identifies source labels. None of the seven sporting components is supplied.
    members = _roster(rows)
    verify_atp_windows(row for row in rows if row["category"] != "grand_slam")
    if canonical_hash(_slam_windows(rows)) != SLAM_WINDOWS_SHA:
        raise ValueError("Grand Slam Main projections differ from the pinned W52 reference")
    if projection_digest(rows) != ALL_WINDOWS_SHA:
        raise ValueError("Combined ATP and Grand Slam projections differ from the pinned W52 reference")
    document = {
        "scope": {"id": "diagnostic:atp-w52:" + ROSTER_SHA, "first_year": 2000, "last_year": 2001},
        "expected_editions": members,
        "templates": [],
        "bindings": [
            {"edition_id": row["id"], "state": "blocked", "evidence_sha256": canonical_hash(row),
             "reason_codes": ["research-only", "no-reviewed-resolved-binding"]}
            for row in rows
        ],
    }
    if canonical_hash(document) != PRIVATE_REVIEW_SHA:
        raise ValueError("W52 evidence differs from the pinned private planner input")
    return document


def _season(rows, coverage):
    season = [row for row in rows if row["year"] == coverage["year"]]
    atp = [row for row in season if row["category"] != "grand_slam"]
    if {r["id"] for r in atp} != {e["occurrence_id"] for e in coverage["occurrences"]}:
        raise ValueError("ATP profile scope differs from calendar")
    occupancy = Counter(w for r in season for w in r["weeks"])
    return {
        "year": coverage["year"], "reference_editions": len(season),
        "ordinary_atp": sum(r["category"] != "atp_finals" for r in atp),
        "finals": sum(r["category"] == "atp_finals" for r in atp),
        "slams": len(season) - len(atp),
        "atp_sporting_profiles": coverage["profiled"], "missing_atp_profiles": coverage["missing"],
        "source_weeks_by_parallel_events": dict(sorted(Counter(occupancy.values()).items())),
        "source_weeks_occupied": len(occupancy),
    }


def _reference(slam_calendar):
    calendar = _read(ROOT / "calendar.json", ATP_SHA)
    sporting = _read(ROOT / "squash_sporting_profiles_v1.json", PROFILES_SHA)
    slams = _read(slam_calendar, SLAM_SHA)
    coverage = audit(calendar, sporting, list(YEARS))
    originals = []
    selected = (*_atp_rows(calendar, originals=originals), *_slam_rows(slams, originals=originals))
    rows = sorted(selected, key=lambda row: (row["year"], row["id"]))
    review = _review(rows)
    report = {
        "schema": "atp-earth-w52-preflight.v1", "status": "BLOCKED",
        "roster_sha256": ROSTER_SHA, "private_review_sha256": canonical_hash(review),
        "atp_windows_sha256": ATP_WINDOWS, "combined_windows_sha256": ALL_WINDOWS_SHA,
        "sources": {"atp_calendar": ATP_SHA, "slam_calendar": SLAM_SHA, "sporting_profiles": PROFILES_SHA},
        "proposed_clock": CLOCK.to_metadata(),
        "required_saved_ordinals": [CLOCK.ordinal(season, 1) for season in range(3)],
        "years": [_season(rows, item) for item in coverage["years"]],
        "source_interval_review": compare_source_days(rows, originals),
        "approved_bindings_supplied": 0, "historical_edition_credit": 0,
        "sporting_schedule_installed": False, "runtime_result": "not-executed",
        "unproven_prerequisites": list(GATES),
    }
    return report, review, rows


def preflight(slam_calendar, *, private_bundle=None):
    report, review, rows = _reference(slam_calendar)
    if private_bundle is not None:
        _write_bundle(private_bundle, review, rows)
    return report, review


def _from_local_git(private_bundle, *, check_slam_sources=False, check_atp_opening_sources=False):
    from scripts import atp_earth_w52_pinned_review as pinned

    with TemporaryDirectory(prefix="atp-w52-check-") as work:
        directory = Path(work)
        _outside_checkout(directory)
        slam_path = pinned.local_slam(directory, SLAM_SHA)
        report, review, rows = _reference(slam_path)
        _write_bundle(directory / "review", review, rows)
        report["independent_review"] = pinned.verify(directory)
        if check_slam_sources or check_atp_opening_sources:
            from scripts import atp_earth_w52_slam_sources

            report["slam_source_check"] = atp_earth_w52_slam_sources.verify(directory, report, rows)
        if check_atp_opening_sources:
            from scripts import atp_earth_w52_opening_sources

            report["atp_opening_source_check"] = atp_earth_w52_opening_sources.verify(
                directory, report, rows, _read(ROOT / "calendar.json", ATP_SHA), _read(slam_path, SLAM_SHA),
            )
    if private_bundle is not None:
        _write_bundle(private_bundle, review, rows)
    return report, review


def _outside_checkout(path):
    if path.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Use a private review path outside the checkout")


def _write_private(path, review):
    # Keep research out of tracked paths and never replace a local proposal.
    _outside_checkout(path)
    data = json.dumps(review, sort_keys=True, indent=2) + "\n"
    with open(path, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(data)


def _slam_windows(rows):
    return sorted((row for row in rows if row["category"] == "grand_slam"), key=lambda row: row["id"])


def _write_bundle(directory, review, rows):
    """Provide exactly the bytes referenced by the blocked planner input."""
    _outside_checkout(directory)
    content = {canonical_hash(row): canonical_bytes(row) for row in rows}
    expected = {binding["evidence_sha256"] for binding in review["bindings"]}
    if len(content) != len(rows) or content.keys() != expected or len(expected) != len(review["bindings"]):
        raise ValueError("Private evidence must match the blocked references exactly")
    directory.mkdir(mode=0o700, exist_ok=False)
    artifacts = directory / "artifacts"
    artifacts.mkdir(mode=0o700)
    for digest, data in content.items():
        with open(artifacts / digest, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            stream.write(data)
    # The Admin comparison reads only the eight projected Main windows. The
    # underlying calendar evidence and the full planner stay outside the UI.
    with open(directory / "slam-w52.json", "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(canonical_bytes(_slam_windows(rows)))
    # Write the referencing document last. A partial write cannot masquerade
    # as a complete input for the independent artifact checker.
    _write_private(directory / "reference.json", review)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--slam-calendar", type=Path, help="Pinned grand_slam_source_evidence.v1 JSON")
    source.add_argument("--local-git", action="store_true",
                        help="Use pinned local Git objects and verify the private plan with Node")
    parser.add_argument("--check-slam-sources", action="store_true",
                        help="Also verify the eight pinned Slam research pairs and five partial components")
    parser.add_argument("--check-atp-opening-sources", action="store_true",
                        help="Also verify the 2000 paired M32/Q32 study, including its Slam index dependency")
    private = parser.add_mutually_exclusive_group()
    private.add_argument("--private-review", type=Path, help="New private planner input outside this checkout")
    private.add_argument("--private-bundle", type=Path, help="New private directory with planner input and evidence bytes")
    parser.add_argument("--require-ready", action="store_true", help="Exit 1 when the historical milestone is blocked")
    args = parser.parse_args(argv)
    if args.check_slam_sources and not args.local_git:
        parser.error("--check-slam-sources requires --local-git")
    if args.check_atp_opening_sources and not args.local_git:
        parser.error("--check-atp-opening-sources requires --local-git")
    try:
        if args.local_git:
            report, review = _from_local_git(
                args.private_bundle, check_slam_sources=args.check_slam_sources,
                check_atp_opening_sources=args.check_atp_opening_sources,
            )
        else:
            report, review = preflight(args.slam_calendar, private_bundle=args.private_bundle)
        if args.private_review is not None:
            _write_private(args.private_review, review)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"W52 reference check failed. {error}\n")
    print(json.dumps(report, sort_keys=True, indent=2))
    return int(args.require_ready and report["status"] == "BLOCKED")


if __name__ == "__main__":
    raise SystemExit(main())
