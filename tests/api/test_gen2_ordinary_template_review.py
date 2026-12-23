"""Synthetic crosswalk to the #2397 metadata contract. No approval authority."""
from hashlib import sha256
import json
from pathlib import Path

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.experiment_gen2 import ordinary_template_package as compiler
from beta_engine.experiment_gen2.ordinary_template_review import (
    EditionReview, ReviewEdition, ReviewException, ReviewScope, native_template_review_input,
)
from tests.api.test_gen2_ordinary_template_package import SMALL, _request, _selection, _source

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
