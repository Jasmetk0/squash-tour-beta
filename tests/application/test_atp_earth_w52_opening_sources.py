"""Private validation of the 2000 opening study against the two-season reference only."""
from copy import deepcopy
import json
import os

import pytest

from scripts import atp_earth_w52_opening_sources as opening
from scripts import atp_earth_w52_pinned_review as pinned
from scripts import check_atp_earth_w52_acceptance as check

pytestmark = pytest.mark.smoke
needs_git = pytest.mark.skipif(
    os.environ.get("SQUASH_W52_LOCAL_GIT") != "1", reason="Requires original local Git evidence and Node",
)


def test_opening_research_cannot_be_requested_against_an_arbitrary_calendar():
    with pytest.raises(SystemExit) as exc:
        check.main(["--slam-calendar", "calendar.json", "--check-atp-opening-sources"])
    assert exc.value.code == 2


def test_research_identity_checks_precede_any_local_profile_reads(tmp_path):
    with pytest.raises(ValueError, match="Incomplete"):
        opening._profiles([])
    with pytest.raises(ValueError, match="Invalid"):
        opening._profiles([{"year": 2000, "category": "ordinary", "id": "atp_2000_../other"}])
    rows = [{"year": 2000, "category": "ordinary", "id": "atp_2000_one"}] * 64
    with pytest.raises(ValueError, match="Incomplete"):
        opening._profiles(rows)
    with pytest.raises(ValueError, match="blocked"):
        opening.verify(tmp_path, {"roster_sha256": check.ROSTER_SHA}, [], {}, {})
    (tmp_path / "sport_template_review.mjs").write_bytes(b"const [mode, ...args] = process.argv.slice(2);")
    with pytest.raises(ValueError, match="Unexpected opening review module"):
        opening._adapter(tmp_path)


@needs_git
def test_reproduce_study_and_source_audit_without_publishing_or_installing_rows(tmp_path, capsys, monkeypatch):
    snapshot = {}
    original = opening._summary

    def inspect(result):
        snapshot.update(result)
        return original(result)

    monkeypatch.setattr(opening, "_summary", inspect)
    private = tmp_path / "review"
    args = ["--local-git", "--check-atp-opening-sources", "--require-ready", "--private-bundle", str(private)]
    assert check.main(args) == 1
    text = capsys.readouterr().out
    report = json.loads(text)
    assert report["status"] == "BLOCKED" and not report["sporting_schedule_installed"]
    assert report["runtime_result"] == "not-executed" and report["historical_edition_credit"] == 0
    assert report["independent_review"]["plan_sha256"] == pinned.PLAN_SHA
    assert report["slam_source_check"]["report_sha256"] == opening.slam.REPORT_SHA
    study = report["atp_opening_source_check"]
    assert study["status"] == "REVIEW_ONLY" and study["artifact_digests"] == opening.COMPONENTS
    assert (study["scope_sha256"], study["study_sha256"], study["source_evidence_sha256"]) == (
        opening.SCOPE, opening.STUDY, opening.EVIDENCE,
    )
    counts = study["summary"]
    assert counts["members"] == counts["main_join_match"] == 14
    assert counts["q_range_fragments"] == counts["q_hypothetical_fragments"] == 4
    assert [counts["main_entry_markers"][key]["count-wording"] for key in ("Q", "WC", "LL", "DA")] == [12, 11, 4, 0]
    assert [c["state"] for c in study["queue"]] == ["partial-research"] * 2 + ["blocked"] * 5
    assert all(study[k] == 0 for k in (
        "planned_qualification_credit", "nominal_admission_credit", "complete_award_tables",
        "complete_ranking_policies", "historical_edition_credit", "complete_template_components",
    ))
    assert all(key not in text for key in ("edition_id", "atp_2000_", "atp_2001_", "profile_path", "canonical_json"))
    files = {path.name for path in (private / "artifacts").iterdir()}
    assert len(files) == 138 and files.isdisjoint(opening.COMPONENTS.values())
    assert sorted(p.name for p in private.iterdir()) == ["artifacts", "reference.json", "slam-w52.json"]

    # Every private packet, including the independent source rows, is
    # authenticated. Counts alone would accept these substitutions.
    for defect in ("index", "scope", "component", "queue", "source", "authority"):
        changed = deepcopy(snapshot)
        if defect == "index":
            changed["index"] = "0" * 64
        elif defect == "scope":
            changed["study"]["scope"]["payload"]["members"].reverse()
        elif defect == "component":
            changed["study"]["artifacts"][0]["payload"]["observations"]["qualification_sections"] = [7, 9, 8, 8]
        elif defect == "queue":
            changed["study"]["queue"][-1]["state"] = "approved"
        elif defect == "source":
            changed["sources"]["rows"].reverse()
        else:
            changed["sources"]["historical_edition_credit"] = 14
        with pytest.raises(ValueError, match="differs"):
            original(changed)


@needs_git
@pytest.mark.parametrize("defect", ["one-byte", "swapped"])
def test_failed_study_leaves_no_outputs(tmp_path, capsys, monkeypatch, defect):
    original = opening._profiles

    def tamper(roster):
        profiles = original(roster)
        first, second = sorted(profiles)[:2]
        if defect == "one-byte":
            profiles[first] += "\n"
        else:
            profiles[first], profiles[second] = profiles[second], profiles[first]
        return profiles

    monkeypatch.setattr(opening, "_profiles", tamper)
    dest = tmp_path / "invalid"
    with pytest.raises(SystemExit) as error:
        check.main(["--local-git", "--check-atp-opening-sources", "--private-bundle", str(dest)])
    capture = capsys.readouterr()
    assert error.value.code == 2 and not dest.exists() and not capture.out
    assert "opening study failed" in capture.err and "atp_2000_" not in capture.err


@pytest.mark.parametrize("kind", ["profiles/private_edition.md", "open/private_edition.json"])
def test_failed_research_lookup_does_not_repeat_the_private_member_name(kind):
    missing = "0" * 40
    with pytest.raises(ValueError, match="unavailable") as exc:
        pinned._git_blob(missing, f"docs/data/tennis_research/seasons/2000/{kind}")
    assert missing in str(exc.value) and "private_edition" not in str(exc.value)
    assert "/profiles/" not in str(exc.value) and "/open/" not in str(exc.value)
