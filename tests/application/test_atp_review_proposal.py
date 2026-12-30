"""Private proposal snapshots can never grant approval or historical credit."""
import json
import os
from hashlib import sha256
from pathlib import Path

import pytest

from tools.atp_compat import review_proposal as proposal

needs_git = pytest.mark.skipif(
    os.environ.get("SQUASH_W52_LOCAL_GIT") != "1", reason="Needs original Git objects and Node",
)


def _small_bundle(directory):
    directory.mkdir()
    (directory / "artifacts").mkdir()
    (directory / "artifacts" / "evidence").write_bytes(b"\xff\x00")
    (directory / "reference.json").write_bytes(b"reference")
    (directory / "proposal.json").write_bytes(b"proposal")


@pytest.mark.parametrize("change", ["extra", "missing", "content", "proposal", "link", "hardlink", "reference"])
def test_verify_requires_original_exact_set_even_after_a_successful_freeze(tmp_path, change):
    expected, copy = tmp_path / "source", tmp_path / "snapshot"
    _small_bundle(expected)
    proposal._store_or_verify(expected, copy, freeze=True)
    with pytest.raises(FileExistsError):
        proposal._store_or_verify(expected, copy, freeze=True)
    if os.name == "posix":
        assert all(path.stat().st_mode & 0o077 == 0 for path in (copy, *copy.rglob("*")))
    evidence = copy / "artifacts" / "evidence"
    if change == "extra":
        (copy / "artifacts" / "extra").write_bytes(b"extra")
    elif change == "missing":
        evidence.unlink()
    elif change == "link":
        evidence.unlink()
        evidence.symlink_to(expected / "artifacts" / "evidence")
    elif change == "hardlink":
        (tmp_path / "alias").hardlink_to(evidence)
    elif change == "content":
        evidence.write_bytes(b"\xff\x01")
    else:
        (copy / f"{change}.json").write_bytes(b"replacement")
    with pytest.raises(ValueError):
        proposal._store_or_verify(expected, copy, freeze=False)


@pytest.mark.parametrize("linked", [True, False])
def test_keep_private_evidence_out_of_other_checkouts(tmp_path, linked):
    git = tmp_path / ".git"
    if linked:
        git.write_text("gitdir: ../other")
    else:
        git.mkdir()
    target = tmp_path / "private"
    with pytest.raises(ValueError, match="outside Git"):
        proposal._store_or_verify(tmp_path, target, freeze=True)
    assert not target.exists()


def test_refuse_output_in_repository_and_comparison_during_freeze(tmp_path):
    with pytest.raises(ValueError, match="outside"):
        proposal._store_or_verify(tmp_path, Path(__file__).parent / "new", freeze=True)
    with pytest.raises(ValueError, match="Invalid proposal request"):
        proposal.review("mixed", tmp_path / "copy", freeze=True, references=tmp_path / "references")


@needs_git
def test_blocked_reference_keeps_all_138_and_cannot_match_empty_references(tmp_path, capsys):
    target = tmp_path / "blocked"
    for action in ("freeze", "check"):
        assert proposal.main([action, "2000-01", str(target)]) == 1
        report = json.loads(capsys.readouterr().out)
        assert report["status"] == "BLOCKED" and report["historical_edition_credit"] == 0
        assert report["templates"] == report["exceptions"] == 0
        assert [(row["year"], row["blocked"]) for row in report["coverage"]] == [(2000, 69), (2001, 69)]
        assert report["proposal_sha256"] == sha256((target / "proposal.json").read_bytes()).hexdigest()
    references = tmp_path / "empty.json"
    references.write_text("[]")
    with pytest.raises(ValueError, match="No complete"):
        proposal.review("2000-01", target, references=references)
    data = json.loads((target / "proposal.json").read_bytes())
    data["status"] = "APPROVED"
    (target / "proposal.json").write_text(json.dumps(data))
    with pytest.raises(SystemExit) as failure:
        proposal.main(["check", "2000-01", str(target)])
    assert failure.value.code == 2
    assert str(tmp_path) not in capsys.readouterr().err


@needs_git
def test_mixed_review_requires_both_versions_and_every_exception(tmp_path):
    target = tmp_path / "mixed"
    saved = proposal.review("mixed", target, freeze=True)
    assert saved["templates"] == 2 and saved["exceptions"] == 1
    plan = json.loads((target / "proposal.json").read_bytes())["plan"]
    packets = [*plan["template_packets"], *plan["exception_packets"]]
    for packet in packets:
        assert packet["digest"] == sha256(proposal.canonical_bytes(packet["payload"])).hexdigest()
    refs = [{"kind": p["payload"]["kind"], "digest": p["digest"]} for p in packets]
    path = tmp_path / "references.json"
    path.write_text(json.dumps(refs[::-1]))
    checked = proposal.review("mixed", target, references=path)
    assert checked["comparison"] == "REFERENCE_COMPARISON_ONLY"
    assert checked["approval_authority"] is checked["runtime_verified"] is checked["rights_verified"] is False
    assert checked["historical_edition_credit"] == 0
    assert checked["proposal_sha256"] == saved["proposal_sha256"]
    for invalid in [refs[:-1], refs[1:], [*refs, refs[-1]], [*refs[:2], dict(refs[-1], digest="0"*64)]]:
        path.write_text(json.dumps(invalid))
        with pytest.raises(ValueError, match="compare"):
            proposal.review("mixed", target, references=path)


@needs_git
@pytest.mark.parametrize(("source", "years", "templates", "members"), [
    ("ordinary", 27, 1, 54), ("two-seasons", 2, 5, 10),
])
def test_shared_and_split_versions_use_source_rosters(tmp_path, source, years, templates, members):
    target = tmp_path / source
    saved = proposal.review(source, target, freeze=True)
    assert saved["templates"] == templates and len(saved["coverage"]) == years
    assert sum(row["review_candidate"] for row in saved["coverage"]) == members
    assert proposal.review(source, target) == saved
