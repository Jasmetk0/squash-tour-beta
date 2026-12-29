"""Only eight Slam profile pairs are relevant to the first two W52 years."""
import json
import os

import pytest

from scripts import atp_earth_w52_pinned_review as pinned
from scripts import atp_earth_w52_slam_sources as partial
from scripts import check_atp_earth_w52_acceptance as check

pytestmark = pytest.mark.smoke
needs_git = pytest.mark.skipif(
    os.environ.get("SQUASH_W52_LOCAL_GIT") != "1", reason="Requires four original Git objects and Node",
)


def test_partial_review_requires_the_pinned_roster_and_planner():
    with pytest.raises(SystemExit) as exc:
        check.main(["--slam-calendar", "calendar.json", "--check-slam-sources"])
    assert exc.value.code == 2


def test_forged_approval_or_roster_cannot_reach_the_source_reader():
    with pytest.raises(ValueError, match="original handoff"):
        partial._summary(b'{"historical_edition_credit":8}')
    with pytest.raises(ValueError, match="blocked"):
        partial._inputs({"roster_sha256": check.ROSTER_SHA}, [])


@needs_git
def test_eight_pairs_and_five_exact_partial_components_do_not_grant_credit(tmp_path, capsys):
    target = tmp_path / "private"
    args = ["--local-git", "--check-slam-sources", "--require-ready", "--private-bundle", str(target)]
    assert check.main(args) == 1
    text = capsys.readouterr().out
    report = json.loads(text)
    assert report["status"] == "BLOCKED" and report["historical_edition_credit"] == 0
    assert report["approved_bindings_supplied"] == 0 and not report["sporting_schedule_installed"]
    verified = report["slam_source_check"]
    assert verified["status"] == "REVIEW_ONLY" and verified["source_files"] == 16
    assert verified["report_sha256"] == "a428be78b13c11e8a5100e695068c10052585d982c5b6bb977cdc22ea803ae2d"
    assert verified["scope_sha256"] == "e6edb813b002dee2b0e91a7ca9f80c918cc21f7f90c4a16ec0a27238022d1719"
    assert verified["complete_template_component_credit"] == verified["planned_run_slot_credit"] == 0
    assert verified["historical_edition_credit"] == 0
    assert len(verified["complete_components"]) == 7 and set(verified["complete_components"].values()) == {"blocked"}
    assert verified["rights_and_owner_status"] == "unreviewed-no-historical-approval"
    assert [verified["summary"][key] for key in ("members", "main_seed_16", "main_seed_32",
            "q_reconstruction_or_secondary", "open_T_H_E_R_B", "partial_artifacts")] == [8, 6, 2, 3, 8, 5]
    assert len(verified["artifact_digests"]) == len(set(verified["artifact_digests"].values())) == 5
    assert all(s not in text for s in ("canonical_json", "profile_path", "atp_2001_", "atp_2000_"))
    # The private planner has 138 evidence references, never the five incomplete inputs.
    assert sorted(p.name for p in target.iterdir()) == ["artifacts", "reference.json", "slam-w52.json"]
    files = {f.name for f in (target / "artifacts").iterdir()}
    assert len(files) == 138 and files.isdisjoint(verified["artifact_digests"].values())


@needs_git
@pytest.mark.parametrize("suffix", [".md", ".json"])
def test_changed_partial_source_rejects_all_output(tmp_path, monkeypatch, capsys, suffix):
    original = pinned._git_blob

    def change_one(commit, name):
        data = original(commit, name)
        return data + b"\n" if name.endswith("/grand_slam_wimbledon" + suffix) and "/2001/" in name else data

    monkeypatch.setattr(pinned, "_git_blob", change_one)
    out = tmp_path / "rejected"
    with pytest.raises(SystemExit) as exc:
        check.main(["--local-git", "--check-slam-sources", "--private-bundle", str(out)])
    assert exc.value.code == 2 and not out.exists()
    output = capsys.readouterr()
    assert not output.out and "partial source" in output.err


@needs_git
def test_wrong_slam_cohorts_with_the_right_counts_are_refused(tmp_path, monkeypatch, capsys):
    original = partial._inputs

    def swap(report, rows):
        private = original(report, rows)
        reduced, standard = private["context"]["slam_tier_study"]["groups"]
        a, b = reduced["profiles"], standard["profiles"]
        a[-1], b[0] = b[0], a[-1]
        return private

    monkeypatch.setattr(partial, "_inputs", swap)
    target = tmp_path / "forged"
    with pytest.raises(SystemExit) as exc:
        check.main(["--local-git", "--check-slam-sources", "--private-review", str(target)])
    assert exc.value.code == 2 and not target.exists()
    output = capsys.readouterr()
    assert not output.out and "partial source" in output.err
