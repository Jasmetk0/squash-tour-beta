"""Source-only checks for the W52 milestone. No external Slam data is bundled."""
import json
import os
from datetime import date
from hashlib import sha256
from pathlib import Path

import pytest

from scripts import check_atp_earth_w52_acceptance as check

pytestmark = pytest.mark.pr_critical


@pytest.fixture(scope="module")
def sources():
    calendar = check._read(check.ROOT / "calendar.json", check.ATP_SHA)
    sporting = check._read(check.ROOT / "squash_sporting_profiles_v1.json", check.PROFILES_SHA)
    rows = list(check._atp_rows(calendar))
    return rows, check.audit(calendar, sporting, list(check.YEARS))["years"]


def test_real_calendar_atp_only_never_fills_the_slam_gap(sources):
    rows, coverage = sources
    assert len(rows) == 130
    seasons = [check._season(rows, year) for year in coverage]
    assert [s["source_weeks_occupied"] for s in seasons] == [37, 35]
    for year in seasons:
        assert year["ordinary_atp"] == 64 and year["finals"] == 1
        assert year["slams"] == year["atp_sporting_profiles"] == 0
        assert year["missing_atp_profiles"] == 65
    with pytest.raises(ValueError, match="roster differs"):
        check._review(rows)


def test_swapping_two_dates_preserves_roster_and_occupancy_but_invalidates_the_projection(sources):
    rows, coverage = sources
    check.verify_atp_windows(reversed(rows))
    changed = [dict(row) for row in rows]
    a, b = [next(row for row in changed if row["year"] == 2000 and row["weeks"] == [week]) for week in (8, 33)]
    a["weeks"], b["weeks"] = b["weeks"], a["weeks"]
    assert check._season(rows, coverage[0]) == check._season(changed, coverage[0])
    with pytest.raises(ValueError, match="ATP.*W52"):
        check.verify_atp_windows(changed)


@pytest.mark.skipif(not os.environ.get("SQUASH_W52_SLAM_CALENDAR"), reason="Private pinned Slam source required")
def test_private_handoff_rejects_changed_projections_or_planner_input(tmp_path):
    slam = Path(os.environ["SQUASH_W52_SLAM_CALENDAR"])
    report, original = check.preflight(slam, private_bundle=tmp_path / "verified")
    assert report["status"] == "BLOCKED" and report["historical_edition_credit"] == 0
    assert report["atp_windows_sha256"] == check.ATP_WINDOWS
    assert report["combined_windows_sha256"] == check.ALL_WINDOWS_SHA
    assert report["private_review_sha256"] == check.PRIVATE_REVIEW_SHA == check.canonical_hash(original)
    diagnostic = report["source_interval_review"]
    assert not diagnostic["qualification_windows_verified"] and not diagnostic["player_conflicts_determined"]
    early, late = diagnostic["years"]
    assert early["pairs_sharing_source_days"] == early["pairs_sharing_projected_weeks"] == 37
    assert late["pairs_sharing_source_days"] == 42 and late["pairs_sharing_projected_weeks"] == 41
    assert (early["pairs_only_in_source_dates"], late["pairs_only_in_source_dates"]) == (0, 1)
    assert (early["compressed_intervals"], late["compressed_intervals"]) == (0, 1)
    assert not any(row["pairs_only_in_projection"] for row in (early, late))
    atp = list(check._atp_rows(check._read(check.ROOT / "calendar.json", check.ATP_SHA)))
    slams = list(check._slam_rows(check._read(slam, check.SLAM_SHA)))
    rows = sorted([*atp, *slams], key=lambda row: (row["year"], row["id"]))
    assert check._review(rows) == original
    with pytest.raises(ValueError, match="private planner input"):
        check._review([{**row, "source_sha256": "f" * 64} if row is atp[0] else row for row in rows])
    slams[0]["weeks"] = [1, 2]
    with pytest.raises(ValueError, match="Grand Slam Main projections"):
        check._review(rows)


def _fictional():
    return {
        "schema_version": "grand_slam_source_evidence.v1",
        "inventory": [
            {"occurrence_id": f"atp_{year}_synthetic{n}", "year": year, "status": "played",
             "series_id": f"synthetic{n}",
             "main": {"start": date.fromisocalendar(year, 3+n*2, 1).isoformat(),
                      "end": date.fromisocalendar(year, 4+n*2, 7).isoformat(),
                      "run_offsets": {"1": [
                 {"season_start_year": year, "season_week": w} for w in (3 + n*2, 4 + n*2)
             ]}}}
            for year in check.YEARS for n in range(4)
        ],
    }


def test_same_years_counts_and_categories_do_not_authenticate_substituted_identities(sources):
    atp, coverage = sources
    rows = sorted([*atp, *check._slam_rows(_fictional())], key=lambda r: (r["year"], r["id"]))
    assert len({r["id"] for r in rows}) == 138
    assert [check._season(rows, year)["slams"] for year in coverage] == [4, 4]
    with pytest.raises(ValueError, match="roster differs"):
        check._review(rows)


@pytest.mark.parametrize("value", [0, 3, 5, 53, True])
def test_reference_windows_stay_inside_the_exact_season(value):
    data = _fictional()
    data["inventory"][0]["main"]["run_offsets"]["1"][1]["season_week"] = value
    with pytest.raises(ValueError, match="W52|Discontinuous"):
        list(check._slam_rows(data))


def test_cancelled_and_unreviewed_slams_cannot_be_substituted():
    for status in ("cancelled", "unreviewed"):
        data = _fictional()
        data["inventory"][2]["status"] = status
        with pytest.raises(ValueError, match="Main window"):
            list(check._slam_rows(data))


def test_source_dates_are_checked_independently_of_the_supplied_offset():
    data = _fictional()
    weeks = data["inventory"][0]["main"]["run_offsets"]["1"]
    for position in weeks:
        position["season_week"] += 1
    with pytest.raises(ValueError, match="archive dates"):
        list(check._slam_rows(data))


def test_self_declared_approval_rejected_before_output(tmp_path, capsys):
    path = tmp_path / "source.json"
    dest = tmp_path / "private.json"
    path.write_text(json.dumps({**_fictional(), "status": "APPROVED"}), encoding="utf-8")
    with pytest.raises(SystemExit) as result:
        check.main(["--slam-calendar", str(path), "--private-review", str(dest), "--require-ready"])
    streams = capsys.readouterr()
    assert result.value.code == 2 and "Unexpected reference digest" in streams.err
    assert not streams.out and not dest.exists()


def test_private_input_is_exclusive_and_never_replaces_a_local_review(tmp_path):
    path = tmp_path / "blocked.json"
    review = {"scope": "synthetic"}
    check._write_private(path, review)
    if os.name == "posix":
        assert path.stat().st_mode & 0o077 == 0
    with pytest.raises(FileExistsError):
        check._write_private(path, {"changed": True})
    assert json.loads(path.read_text(encoding="utf-8")) == review
    with pytest.raises(ValueError, match="outside"):
        check._write_private(check.ROOT / "private.json", review)


def test_only_line_endings_may_differ(tmp_path):
    data = b'{"value":12}\n'
    path = tmp_path / "test.json"
    path.write_bytes(data.replace(b"\n", b"\r\n"))
    assert check._read(path, sha256(data).hexdigest()) == {"value": 12}
    path.write_bytes(data + b" ")
    with pytest.raises(ValueError, match="digest"):
        check._read(path, sha256(data).hexdigest())


def test_private_bundle_is_exclusive_with_exact_evidence_bytes(tmp_path):
    directory = tmp_path / "proposal"
    rows = list(check._slam_rows(_fictional()))
    review = {"bindings": [{"evidence_sha256": check.canonical_hash(row)} for row in rows]}
    check._write_bundle(directory, review, rows)
    assert json.loads((directory / "reference.json").read_bytes()) == review
    expected = check.canonical_bytes(sorted(rows, key=lambda row: row["id"]))
    assert (directory / "slam-w52.json").read_bytes() == expected
    assert check._slam_windows([*reversed(rows), {**rows[0], "category": "ordinary"}]) == json.loads(expected)
    artifacts = directory / "artifacts"
    assert {path.name for path in artifacts.iterdir()} == {check.canonical_hash(row) for row in rows}
    for path in artifacts.iterdir():
        assert sha256(path.read_bytes()).hexdigest() == path.name
        assert json.loads(path.read_bytes()) in rows
    if os.name == "posix":
        assert all(path.stat().st_mode & 0o077 == 0 for path in (directory, *directory.rglob("*")))
    with pytest.raises(FileExistsError):
        check._write_bundle(directory, review, rows)
    for replaced in (rows[:-1], [*rows, rows[0]], [*rows[:-1], {**rows[-1], "weeks": [1]}]):
        with pytest.raises(ValueError, match="evidence"):
            check._write_bundle(tmp_path / "changed", review, replaced)
        assert not (tmp_path / "changed").exists()
    with pytest.raises(ValueError, match="outside"):
        check._write_bundle(check.ROOT / "private", review, rows)
