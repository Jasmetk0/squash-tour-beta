"""Synthetic crosswalk to the #2397 metadata contract. No approval authority."""
from hashlib import sha256
import json
from pathlib import Path

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import ordinary_template_package as compiler
from beta_engine.experiment_gen2.ordinary_template_review import (
    EditionReview, ReviewEdition, ReviewException, ReviewScope, native_ordinary_review_coverage,
    native_template_review_input,
)
from tests.api.test_gen2_ordinary_template_package import CLOCK, EVENT, SMALL, _request, _selection, _source
from tests.api.test_gen2_ordinary_template_seasons import _pair
from tests.api.test_gen2_ordinary_template_shared_week import _two_venue_template_request
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN28, _identities, _positions, _reviewed

pytestmark = pytest.mark.pr_critical
COMPILER = Path(compiler.__file__).read_bytes()
EVIDENCE = b"review fixture, not historical data"


def _identity(year, event):
    return f"synthetic-{year}-{event}"


def _fixture(years=2, *, later_week=17, policy_change=None):
    clock = RunCalendar.earth_default(start_year=2030, season_count=years)
    roster = tuple(
        ReviewEdition(id=_identity(year, event), year=year)
        for year in range(2030, 2030+years) for event in ("a", "b")
    )
    scope = ReviewScope(
        id="synthetic-w52", first_year=2030, last_year=2029+years, expected_editions=roster,
    )
    items, reviews = [], []
    for season in range(years):
        v2 = policy_change is not None and season >= policy_change
        ranking = OfficialRankingPolicy(
            policy_id="synthetic-2" if v2 else "synthetic-1", best_n=9 if v2 else 7,
        )
        for event, week in (("a", 9), ("b", later_week if not season else 17)):
            eid = _identity(2030+season, event)
            item = _selection(_source(clock, SMALL, event=eid, season=season, week=week))
            exceptions = ()
            if eid == "synthetic-2030-b":
                profile = item.profile.model_copy(update={"site_id": "synthetic-alt-site"})
                item = item.model_copy(update={"profile": profile})
                exceptions = (ReviewException(
                    id="alternate-site", change=b"synthetic-site -> synthetic-alt-site", evidence=EVIDENCE,
                ),)
            items.append(item)
            reviews.append(EditionReview(
                edition_id=eid, template_id="synthetic-ko", template_version="v2" if v2 else "v1",
                evidence=EVIDENCE, ranking=ranking, exceptions=exceptions,
            ))
    return _request(*items, clock=clock), scope, tuple(reviews)


def _metadata(request, scope, reviews, *, artifact=COMPILER):
    return native_template_review_input(
        request, compiler.compile_native_template_package(request),
        scope=scope, reviews=reviews, compiler=artifact,
    )


def test_metadata_shares_one_definition_without_leaking_inputs():
    request, scope, reviews = _fixture()
    plan = _metadata(request, scope, tuple(reversed(reviews)))
    shared, = plan["templates"]
    assert shared["components"]["compiler"] == sha256(COMPILER).hexdigest()
    assert shared["components"]["format"] == request.editions[0].components.format_template.fingerprint
    assert len({b["binding_sha256"] for b in plan["bindings"]}) == 4
    assert [len(b["exceptions"]) for b in plan["bindings"]] == [0, 1, 0, 0]
    encoded = json.dumps(plan).encode()
    assert EVIDENCE not in encoded and b"synthetic-alt-site" not in encoded


@pytest.mark.parametrize("error", ["roster", "missing", "duplicate", "extra"])
def test_review_does_not_infer_the_independent_edition_list(error):
    request, scope, reviews = _fixture()
    if error == "roster":
        scope = scope.model_copy(update={"expected_editions": scope.expected_editions[:-1]})
    elif error == "missing":
        reviews = reviews[:-1]
    elif error == "duplicate":
        reviews = (*reviews[:-1], reviews[0])
    else:
        reviews = (*reviews, reviews[0].model_copy(update={"edition_id": "synthetic-other"}))
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_ROSTER_MISMATCH"):
        _metadata(request, scope, reviews)


def test_one_version_cannot_claim_two_ranking_policies():
    request, scope, reviews = _fixture(policy_change=1)
    assert len(_metadata(request, scope, reviews)["templates"]) == 2
    aliases = tuple(row.model_copy(update={"template_version": "v1"}) for row in reviews)
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_VERSION_CONFLICT"):
        _metadata(request, scope, aliases)


def test_compiler_and_exact_proposal_are_mandatory():
    request, scope, reviews = _fixture()
    with pytest.raises(ValueError, match="COMPILER_REQUIRED"):
        _metadata(request, scope, reviews, artifact=b"")
    other, *_ = _fixture(later_week=18)
    different = compiler.compile_native_template_package(other)
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        native_template_review_input(request, different, scope=scope, reviews=reviews, compiler=COMPILER)


def test_one_local_schedule_change_rebinds_only_that_edition():
    before = _metadata(*_fixture())
    after = _metadata(*_fixture(later_week=18))
    assert before["templates"] == after["templates"]
    assert [a != b for a, b in zip(before["bindings"], after["bindings"], strict=True)] == [
        False, True, False, False,
    ]


@pytest.mark.parametrize("change", ["slots", "tuning"])
def test_one_version_cannot_hide_entry_policy_changes(change):
    request, scope, reviews = _fixture()
    first, *rest = request.editions
    if change == "slots":
        update = {"decision_slots_per_week": 1}
    else:
        tuning = first.profile.tuning.model_copy(update={"baseline_bias": 17})
        update = {"tuning": tuning}
    variant = first.model_copy(update={"profile": first.profile.model_copy(update=update)})
    changed = request.model_copy(update={"editions": (variant, *rest)})
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_VERSION_CONFLICT"):
        _metadata(changed, scope, reviews)


def test_review_changes_when_only_the_availability_rule_changes():
    request, scope, reviews = _fixture()
    policy = request.model_copy(update={"availability_policy": "concrete-same-venue-slots.v1"})
    before, = _metadata(request, scope, reviews)["templates"]
    after, = _metadata(policy, scope, reviews)["templates"]
    changes = {key for key, value in before["components"].items() if after["components"][key] != value}
    assert changes == {"entry"}


def test_empty_exception_evidence_cannot_be_submitted_even_after_model_copy():
    request, scope, reviews = _fixture()
    first, other, *rest = reviews
    invalid = other.exceptions[0].model_copy(update={"evidence": b""})
    row = other.model_copy(update={"exceptions": (invalid,)})
    with pytest.raises(ValueError, match="evidence"):
        _metadata(request, scope, (first, row, *rest))


def test_roster_cannot_swap_years_of_two_otherwise_correct_editions():
    request, scope, reviews = _fixture()
    a, b, c, d = scope.expected_editions
    rows = (a.model_copy(update={"year": c.year}), b, c.model_copy(update={"year": a.year}), d)
    with pytest.raises(ValueError, match="TEMPLATE_REVIEW_YEAR_MISMATCH"):
        _metadata(request, scope.model_copy(update={"expected_editions": rows}), reviews)


def test_prior_season_entry_uses_main_year_and_keeps_the_proposed_ranking_digest():
    first, second = _pair(explicit=True)
    roster = (ReviewEdition(id=EVENT, year=2030), ReviewEdition(id="synthetic-template-second", year=2031))
    scope = ReviewScope(id="synthetic-rollover", first_year=2030, last_year=2031, expected_editions=roster)
    policy = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    proposals = tuple(EditionReview(
        edition_id=row.id, template_id="synthetic-rollover", template_version=f"v{n}",
        ranking=policy, evidence=EVIDENCE, exceptions=(),
    ) for n, row in enumerate(roster, 1))
    metadata = _metadata(_request(first, second, clock=CLOCK), scope, proposals)
    assert [r["year"] for r in metadata["expected_editions"]] == [2030, 2031]
    a, b = [item["components"] for item in metadata["templates"]]
    assert a["ranking"] == b["ranking"] == canonical_hash(policy.model_dump(mode="json"))
    assert a["entry"] != b["entry"] and a["award"] != b["award"]


def test_nomination_order_changes_binding_but_review_method_changes_the_shared_rule():
    _, _, (review, _) = _fixture(1)
    scope = ReviewScope(
        id="synthetic-wc", first_year=2030, last_year=2030,
        expected_editions=(ReviewEdition(id=EVENT, year=2030),),
    )

    def proposal(main):
        request = _reviewed(OPEN28, main=main, qualification=_positions((15, 16)), count=2)
        return _metadata(request, scope, (review.model_copy(update={"edition_id": EVENT}),))

    positions = proposal(_positions((22, 23, 24)))
    reordered = proposal(_positions((23, 22, 24)))
    named = proposal(_identities())
    assert positions["templates"] == reordered["templates"]
    assert positions["bindings"] != reordered["bindings"]
    original = positions["templates"][0]["components"]
    changed = named["templates"][0]["components"]
    assert {key for key in original if original[key] != changed[key]} == {"entry"}


def test_review_changes_only_the_binding_that_owns_a_directional_transfer():
    request, _ = _two_venue_template_request()
    left, right = request.editions
    ids = ("synthetic-template-transfer-a", "synthetic-template-transfer-b")
    scope = ReviewScope(
        id="synthetic-transfer", first_year=2030, last_year=2030,
        expected_editions=tuple(ReviewEdition(id=eid, year=2030) for eid in ids),
    )
    ranking = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    reviews = tuple(EditionReview(
        edition_id=eid, template_id="synthetic-ko", template_version="v1",
        evidence=EVIDENCE, ranking=ranking, exceptions=(),
    ) for eid in ids)
    without = request.model_copy(update={"editions": (left, right.model_copy(update={"reviewed_transfers": ()}))})
    original = _metadata(without, scope, reviews)
    revised = _metadata(request, scope, reviews)
    assert original["templates"] == revised["templates"]
    assert original["bindings"][0] == revised["bindings"][0]
    assert original["bindings"][1]["binding_sha256"] != revised["bindings"][1]["binding_sha256"]
    assert "venue-b" not in json.dumps(revised)


def test_annual_coverage_distinguishes_compiled_blocked_and_unassigned():
    first = _selection(_source(CLOCK, SMALL, event="synthetic-alpha"))
    next_season = _selection(_source(CLOCK, SMALL, event="synthetic-early", season=1, week=3))
    # This prior-season Entry is representable, so use a separate explicit
    # timing witness for the missing first-ever Run publication.
    prestart = _selection(_source(CLOCK, SMALL, event="synthetic-prestart", week=4))
    scope = ReviewScope(
        id="synthetic-coverage", first_year=2030, last_year=2031,
        expected_editions=(
            ReviewEdition(id=first.source.edition_id, year=2030),
            ReviewEdition(id=next_season.source.edition_id, year=2031),
            ReviewEdition(id=prestart.source.edition_id, year=2030),
            ReviewEdition(id="synthetic-future", year=2031),
        ),
    )
    report = native_ordinary_review_coverage(scope, _request(first, prestart, next_season))
    assert report == (
        {"year": 2030, "expected": 2, "unassigned": 0, "compiled_individually": 1,
         "compiler_blocked": 1, "blocker_counts": {"timing:PRESTART_BINDING_REQUIRED": 1},
         "prestart_position_counts": {
             "announcement": 1, "default_ranking_completed_week": 1, "first_operation": 1,
             "main_close": 1, "main_open": 1, "main_ranking_publication": 1,
             "qualification_ranking_publication": 1,
         }},
        {"year": 2031, "expected": 2, "unassigned": 1, "compiled_individually": 1,
         "compiler_blocked": 0, "blocker_counts": {}, "prestart_position_counts": {}},
    )
    assert all(item.id not in json.dumps(report) for item in scope.expected_editions)
    assert tuple(row["unassigned"] for row in native_ordinary_review_coverage(scope)) == (2, 2)


def test_opening_coverage_preserves_later_candidates_and_blocks_partial_import():
    items = tuple(
        _selection(_source(CLOCK, SMALL, event=f"synthetic-week-{week}", week=week))
        for week in range(1, 10)
    )
    scope = ReviewScope(
        id="synthetic-boundary", first_year=2030, last_year=2030,
        expected_editions=tuple(ReviewEdition(id=x.source.edition_id, year=2030) for x in items),
    )
    request = _request(*items)
    row, = native_ordinary_review_coverage(scope, request, include_opening=True)
    assert row["opening_requirement_counts"] == {
        "historical_publication": 4, "historical_main": 1, "historical_notice": 2, "prior_schedule": 1,
    }
    assert row["compiled_individually"] == 1 and row["compiler_blocked"] == 8
    assert row["blocker_counts"][compiler.OPENING_SCHEDULE_REQUIRED] == 1
    assert row["prestart_position_counts"]["announcement"] == 7
    with pytest.raises(compiler.NativeTemplateUnsupported, match=compiler.OPENING_SCHEDULE_REQUIRED):
        compiler.compile_native_template_package(_request(*items[-2:]))
    later = _selection(_source(CLOCK, SMALL, week=8, season=1))
    result, = compiler.inspect_native_ordinary_editions(_request(later))
    assert result.resolved_kind and not result.blockers


def test_annual_coverage_requires_an_independent_edition_and_main_year():
    request, scope, _ = _fixture()
    first, *rest = scope.expected_editions
    for changes in ({"id": "synthetic-other"}, {"year": 2031}):
        changed = scope.model_copy(update={"expected_editions": (first.model_copy(update=changes), *rest)})
        with pytest.raises(ValueError, match="TEMPLATE_COVERAGE_EDITION_MISMATCH"):
            native_ordinary_review_coverage(changed, request)
    with pytest.raises(ValueError, match="TEMPLATE_COVERAGE_SCOPE_MISMATCH"):
        native_ordinary_review_coverage(scope.model_copy(update={"last_year": 2032}), request)


def test_annual_coverage_preserves_unassigned_slots_across_27_declared_years():
    scope = ReviewScope(
        id="synthetic-coverage-27", first_year=2030, last_year=2056,
        expected_editions=tuple(ReviewEdition(id=f"synthetic-{year}-unassigned", year=year)
                                for year in range(2030, 2057)),
    )
    report = native_ordinary_review_coverage(scope)
    assert len(report) == 27 and sum(row["expected"] for row in report) == 27
    assert all(row["unassigned"] == 1 and not row["compiled_individually"] for row in report)


def test_annual_coverage_leaves_directional_transfer_validation_to_the_portfolio():
    request, transfer = _two_venue_template_request()
    left, right = request.editions
    unsupported = right.model_copy(update={
        "reviewed_transfers": (transfer.model_copy(update={"after_position": (8, 4)}),),
    })
    request = request.model_copy(update={"editions": (left, unsupported)})
    scope = ReviewScope(
        id="synthetic-coverage-transfer", first_year=2030, last_year=2030,
        expected_editions=tuple(ReviewEdition(id=item.source.edition_id, year=2030) for item in request.editions),
    )
    row, = native_ordinary_review_coverage(scope, request)
    assert row["compiled_individually"] == 2 and row["compiler_blocked"] == 0
    with pytest.raises(ValueError, match="Reviewed transfer does not match the owned venues and full schedule interval"):
        compiler.compile_native_template_package(request)


def _opening_review(shape, q_slots, *, revised=False):
    """Two independent synthetic starts grouped by a single version for the planner."""
    from tests.api.test_gen2_ordinary_template_l5_bulletin import _with_notice
    from tests.api.test_gen2_ordinary_template_package import binding
    from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, period, timeline
    from tests.api.test_gen2_ordinary_template_seed_execution import _seeded

    label = f"synthetic-m{shape[0]}-q16-wc{q_slots}"
    scope = ReviewScope(
        id=label, first_year=2030, last_year=2030,
        expected_editions=tuple(ReviewEdition(id=f"{label}-{suffix}", year=2030) for suffix in ("a", "b")),
    )
    request = _seeded(shape, bool(q_slots), q_slots=q_slots)
    base, = request.editions
    rows, reviews = [], []
    for play, target in enumerate(scope.expected_editions, 6):
        source = _source(CLOCK, shape, event=target.id, week=play)
        item = base.model_copy(update={"source": source, "binding": binding(base.components, source.witness)})
        item = _with_notice(item, record_id=f"notice-{play}")
        if revised and play == 7:
            notice = item.opening_notice.model_copy(update={"source_fingerprint": "8"*64})
            item = item.model_copy(update={"opening_notice": notice})
        rows.append(item)
        reviews.append(EditionReview(
            edition_id=target.id, template_id=label, template_version="v1",
            evidence=EVIDENCE, ranking=LIVE, exceptions=(),
        ))
    request = request.model_copy(update={
        "editions": tuple(rows),
        "entry_ranking": timeline(period(CLOCK, 1, 1, LIVE), period(CLOCK, 2, 2, LIVE, "b")),
    })
    return request, scope, tuple(reviews)


@pytest.mark.parametrize("main", [28, 32])
@pytest.mark.parametrize("q_slots", [0, 2])
def test_review_seeded_bulletin_changes_only_its_edition(main, q_slots):
    from tests.api.test_gen2_ordinary_template_wild_cards import OPEN32

    shape = OPEN28 if main == 28 else OPEN32
    request, scope, reviews = _opening_review(shape, q_slots)
    before = _metadata(request, scope, reviews)
    revised = _metadata(*_opening_review(shape, q_slots, revised=True))
    assert len(before["templates"]) == 1 and before["templates"] == revised["templates"]
    assert before["bindings"][0] == revised["bindings"][0]
    assert before["bindings"][1]["binding_sha256"] != revised["bindings"][1]["binding_sha256"]
    assert "Synthetic announcement fixture" not in json.dumps(before)
    assert [request.publication_for(row).week for row in request.editions] == [2, 3]
    row, = native_ordinary_review_coverage(scope, request, include_opening=True)
    assert row["compiled_individually"] == 2 and row["compiler_blocked"] == 0
    assert row["opening_requirement_counts"] == {}
    missing = tuple(item.model_copy(update={"opening_notice": None}) for item in request.editions)
    blocked = request.model_copy(update={"editions": missing})
    row, = native_ordinary_review_coverage(scope, blocked, include_opening=True)
    assert row["compiled_individually"] == 0 and row["opening_requirement_counts"] == {"historical_notice": 2}


@pytest.mark.parametrize("bounds", [{"first_year": 2029}, {"last_year": 2032}, {"first_year": 2031}])
def test_review_declared_interval_must_match_the_complete_roster(bounds):
    request, scope, reviews = _fixture()
    with pytest.raises(ValueError, match="^TEMPLATE_REVIEW_SCOPE_MISMATCH$"):
        _metadata(request, scope.model_copy(update=bounds), reviews)


def test_review_cannot_skip_a_declared_middle_season():
    request, scope, reviews = _fixture(3)
    chosen = (0, 1, 4, 5)
    request = request.model_copy(update={"editions": tuple(request.editions[i] for i in chosen)})
    scope = scope.model_copy(update={"expected_editions": tuple(scope.expected_editions[i] for i in chosen)})
    with pytest.raises(ValueError, match="^TEMPLATE_REVIEW_SCOPE_MISMATCH$"):
        _metadata(request, scope, tuple(reviews[i] for i in chosen))


def test_review_exception_identity_is_local_and_changes_retain_their_own_evidence():
    request, scope, (first, second) = _fixture(1)
    original, = second.exceptions
    changed = original.model_copy(update={"change": b"local correction", "evidence": b"separate evidence"})
    first = first.model_copy(update={"exceptions": (changed,)})
    before = _metadata(request, scope, (first, second))
    left, right = before["bindings"]
    assert left["exceptions"] == [{
        "id": original.id, "change_sha256": sha256(changed.change).hexdigest(),
        "evidence_sha256": sha256(changed.evidence).hexdigest(),
    }]
    assert right["exceptions"] == [original.metadata()]
    for duplicate in (original, changed):
        ambiguous = second.model_copy(update={"exceptions": (original, duplicate)})
        with pytest.raises(ValueError, match="^TEMPLATE_REVIEW_DUPLICATE_EXCEPTION$"):
            _metadata(request, scope, (first, ambiguous))
    assert _metadata(request, scope, (first, second)) == before


def test_review_packet_ids_follow_the_planner_without_trimming_or_aliasing():
    request, scope, (first, second) = _fixture(1)
    exception, = second.exceptions
    invalid = exception.model_copy(update={"id": "local exception"})
    for target, row in (
        (scope.model_copy(update={"id": ""}), second),
        (scope, second.model_copy(update={"template_id": "a" * 161})),
        (scope, second.model_copy(update={"template_version": "v1\n"})),
        (scope, second.model_copy(update={"exceptions": (invalid,)})),
    ):
        with pytest.raises(ValueError, match="^TEMPLATE_REVIEW_INVALID_ID$"):
            _metadata(request, target, (first, row))
    boundary = "a" * 155 + ":b/c."
    result = _metadata(request, scope.model_copy(update={"id": boundary}), (first, second))
    assert result["scope"]["id"] == boundary


def test_both_ranking_references_bind_the_same_exact_publication():
    from beta_engine.domain.rankings.publication_timeline import RankingChange, RankingTimeline
    from tests.api.test_gen2_ordinary_template_ranking_periods import period, timeline

    request, scope, reviews = _fixture(1)
    ranking = reviews[0].ranking
    first = request.publication_for(request.editions[0])
    official = RankingTimeline(
        basis="official-publication.v1", template_id="synthetic-timeline", revision=1,
        changes=(RankingChange(effective_week=first, ranking=ranking),),
    )
    entry = timeline(period(request.calendar, first.ordinal, 51, ranking))
    request = request.model_copy(update={"ranking_timeline": official, "entry_ranking": entry})
    document = compiler.compile_native_template_package(request)
    result = native_template_review_input(request, document, scope=scope, reviews=reviews, compiler=COMPILER)
    for item, entity, row in zip(request.editions, document.entities, result["bindings"], strict=True):
        week = request.publication_for(item)
        assert row["binding_sha256"] == canonical_hash({
            "schema": request.schema_version, "package_id": request.package_id, "revision": request.revision,
            "selection": item.model_dump(mode="json"), "resolved": entity.model_dump(mode="json"),
            "ranking_timeline": canonical_hash(official.model_dump(mode="json")),
            "entry_ranking": {
                "template": canonical_hash(entry.model_dump(mode="json")),
                "publication": week.model_dump(mode="json"), "period": entry.periods[0].model_dump(mode="json"),
            },
        })
    stale = reviews[0].model_copy(update={"ranking": OfficialRankingPolicy(policy_id="other", best_n=5)})
    with pytest.raises(ValueError, match="^ENTRY_RANKING_PUBLICATION_MISMATCH$"):
        _metadata(request, scope, (stale, reviews[1]))
