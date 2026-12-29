"""Prepare private Full archives before Schedule and after two W1 Lucky Loser replacements."""
import argparse
from hashlib import file_digest
from pathlib import Path

from beta_engine.experiment_gen2.portable import standalone
from tests.api.test_gen2_ordinary_template_package import _create
from tests.api.test_gen2_rolling_w52_publications import _offer_window, _repaired_opening
from tests.support.atp_dense_schedule import campaign, preflight
from tests.support.atp_dense_seasons import SOURCE, _DenseCareer
from tests.support.atp_template_seasons import _record


def _export(career, archive, revision, count):
    preview = standalone.preview_full_export(career.database)
    assert preview["run_id"] == career.run and preview["primary_branch_id"] == career.source
    assert preview["revision_count"] == count and not preview["omitted_branch_ids"]
    assert preview["expected_branch_heads"][career.source][0] == revision
    result, output = standalone.export_full_archive(
        career.database, destination=archive, expected_branch_heads=preview["expected_branch_heads"],
        expected_archive_digest=preview["archive_digest"],
    )
    assert result == preview and output is None
    with archive.open("rb") as stream:
        assert file_digest(stream, "sha256").hexdigest() == preview["archive_digest"]
    return {"source": SOURCE, "sha256": preview["archive_digest"], "bytes": archive.stat().st_size,
            "revisions": preview["revision_count"], "historical_edition_credit": 0}


def export_repaired(career, early, request, directory):
    assert career.opening["edition_package"]["source_fingerprint"] == SOURCE
    saved, played, proof = _repaired_opening(career, early, request)
    assert len(played[0]) + len(played[1]) == 36 and not saved.get("pending_auto_entry")
    assert len(proof[0]["main_repair"]["seats"]) == 2 and not proof[1].get("main_repair")
    assert saved["next_slot"]["remaining"] == 4
    _record(directory / "saved.json", saved)
    summary = _export(career, directory / "dense-repaired.sqg2", saved["saved_head_revision_id"], 9)
    _record(directory / "export.json", summary)
    return summary


def build(directory, *, opening_only=False, offers_only=False):
    directory = directory.resolve()
    if directory.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("Keep the synthetic career outside the checkout")
    directory.mkdir(mode=0o700, exist_ok=False)
    early, request, players = campaign()
    assert preflight(request)[0] == SOURCE
    raw = _create(directory, request, players=players, entry_result="entry_portfolio_result.v2")
    _record(directory / "opening.json", raw.opening)
    birth = _export(raw, directory / "dense.sqg2", raw.root, 1)
    _record(directory / "birth.json", birth)
    if opening_only:
        return birth
    career = _DenseCareer(raw.database, raw.opening)
    if offers_only:
        before, played = _offer_window(career, early)
        assert [len(row) for row in played] == [24, 12] and before["next_slot"]["remaining"] == 4
        summary = _export(career, directory / "dense-offers.sqg2", before["saved_head_revision_id"], 8)
        _record(directory / "offers.json", summary)
        return summary
    return export_repaired(career, early, request, directory)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the template export")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-run", type=Path, required=True, help="New directory for an isolated test career")
    stop = parser.add_mutually_exclusive_group()
    stop.add_argument("--opening-only", action="store_true", help="Stop before Schedule")
    stop.add_argument("--offers-only", action="store_true", help="Stop after the first site's Q, before LL offers")
    args = parser.parse_args()
    print(build(args.private_run, opening_only=args.opening_only, offers_only=args.offers_only))
