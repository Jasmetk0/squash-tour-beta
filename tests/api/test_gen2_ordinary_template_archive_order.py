"""One completed ordinary edition under two existing native archive orders."""
import pytest

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package

from tests.api.test_gen2_ordinary_template_best_n import _assert_best_fifteen, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_finals import MIXED, _spec
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _audit_saved_evidence, _create, _request, _selection, _source,
)

EARLY = "synthetic-z-played-first"
LATE = "synthetic-a-played-later"


def _award_content(awards):
    return [{key: value for key, value in award.items() if key != "source_fingerprint"} for award in awards]


def _check_ranking_content(repeated, original):
    def sporting_rows(snapshot):
        return [{**row, "counted_results": _award_content(row["counted_results"])}
                for row in snapshot["rows"]]

    assert (repeated["week"], repeated["policy"]) == (original["week"], original["policy"])
    assert sporting_rows(repeated) == sporting_rows(original)


def _restore_and_repeat_archived_edition(career, request, before, played, original):
    branch = "chronological-archive-control"
    career.fork(branch=branch, revision="chronological-archive-root")
    with career.serve(branch=branch) as tour:
        receipt = tour.restore(before["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == before["tour_fingerprint"]
        assert not restored["edition_evidence"]

    restored_id = receipt["saved_revision"]["revision_id"]
    repeated = _play_segment(career, request, 8, 11, restored_id, branch=branch)
    assert repeated["matches"] == played["matches"]
    with career.serve(branch=branch) as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == repeated["saved_head_revision_id"]
        assert cold["edition_evidence"].keys() == original["edition_evidence"].keys() == {EARLY}
        new, old = cold["edition_evidence"][EARLY], original["edition_evidence"][EARLY]
        assert new["matches"] == old["matches"]
        assert _award_content(new["results"]) == _award_content(old["results"])
        # The fork played from a different Saved Draw revision. Its awards
        # authenticate that new terminal proof, even with identical results.
        assert all(a["source_fingerprint"] != b["source_fingerprint"]
                   for a, b in zip(new["results"], old["results"], strict=True))
        early = next(item for item in request.editions if item.source.edition_id == EARLY)
        _assert_best_fifteen(cold, {10: early}, set(repeated["matches"]), target=10)
        _check_ranking_content(cold["state"]["rankings"][-1], original["state"]["rankings"][-1])
    _audit_saved_evidence(career, branch, {
        "selection": request.model_dump_json(), "revision": repeated["saved_head_revision_id"],
        "archive_expectation": (EARLY, True), "bindings": [], "matches": {},
    })
    _replay_from_root(career, repeated, branch=branch)
    with career.serve() as tour:
        source = tour.view()
        assert source["saved_head_revision_id"] == played["saved_head_revision_id"]
        assert source["edition_evidence"] == original["edition_evidence"]
        assert source["state"]["rankings"][-1] == original["state"]["rankings"][-1]


ORDERED = "synthetic_ordinary_chronological_package.v1"


def test_reject_partial_or_mixed_archive_order():
    early = _selection(_source(CLOCK, SMALL, event=EARLY, week=9))
    late = _selection(_source(CLOCK, SMALL, event=LATE, week=15))
    request = _request(late, early)

    def decode(selected):
        doc = compile_native_template_package(selected)
        return _read_edition_document(doc.entities, CLOCK, doc.explicit_scope)

    original = decode(request)
    ordered = decode(request.model_copy(update={"schema_version": ORDERED}))
    assert original.fingerprint != ordered.fingerprint
    assert [s.edition_id for s in original.schedule_sources()] == [LATE, EARLY]
    assert [s.edition_id for s in ordered.schedule_sources()] == [EARLY, LATE]
    with pytest.raises(ValueError, match="cannot mix ordinary archive orders"):
        EntryPortfolio(editions=(original.editions[0], ordered.editions[1]))
    with pytest.raises(ValueError, match="cannot override"):
        EntryPortfolio(editions=ordered.editions, finals=_spec(EARLY, 0, 20))


@pytest.mark.smoke
@pytest.mark.parametrize("ordinary_only", [False, True], ids=["mixed", "ordinary"])
def test_existing_chronological_portfolio_closes_a_completed_ordinary_edition_earlier(tmp_path, ordinary_only):
    early = _selection(_source(CLOCK, SMALL, event=EARLY, week=9))
    late = _selection(_source(CLOCK, SMALL, event=LATE, week=15))
    legacy = _request(late, early)
    chronological = legacy.model_copy(update={
        "schema_version": MIXED, "finals": (_spec(EARLY, 0, 20),),
    })

    cases = (("id", legacy, False), ("chronological", chronological, True))
    if ordinary_only:
        cases = (("ordinary", legacy.model_copy(update={"schema_version": ORDERED}), True),)
    for order, request, archived in cases:
        folder = tmp_path / order
        folder.mkdir()
        career = _create(folder, request)
        if archived:
            before = _play_segment(career, request, 1, 8, career.root)
            assert not before["matches"]
            played = _play_segment(career, request, 8, 11, before["saved_head_revision_id"])
        else:
            played = _play_segment(career, request, 1, 11, career.root)
        assert len(set(played["matches"])) == 11
        with career.serve() as tour:
            view = tour.view()
            assert view["saved_head_revision_id"] == played["saved_head_revision_id"]
            assert view["edition_evidence"].keys() == {EARLY}
            _assert_best_fifteen(view, {10: early}, set(played["matches"]), target=10)
        _audit_saved_evidence(career, career.source, {
            "selection": request.model_dump_json(),
            "revision": played["saved_head_revision_id"],
            "archive_expectation": (EARLY, archived),
            "bindings": [],
            "matches": {},
        })
        _replay_from_root(career, played)
        if archived:
            _restore_and_repeat_archived_edition(career, request, before, played, view)
    print(f"W52 chronological closure ordinary_only={ordinary_only} matches=11 per Run "
          f"restore_fork=1 root_replays={len(cases)+1}", flush=True)
