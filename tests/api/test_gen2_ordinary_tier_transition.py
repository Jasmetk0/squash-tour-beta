"""An eight-edition synthetic selection. Only the opening week is simulated here."""
import pytest

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_large_campaign import FULL128, HORIZON, _large
from tests.api.test_gen2_ordinary_template_package import (
    _audit_saved_evidence, _create, _request, _selection,
)


def _edition(season, number, week, later_revision):
    source = _large(season, number, week, FULL128)
    later = season == 1 and number >= 3
    template = source.components.format_template.model_copy(update={
        "revision": later_revision if later else 2,
        "main_seeds": 32 if later else 16,
        "main_seed_policy": None if later else "template-count.v1",
        "qualification_seed_policy": "template-count.v2",
    })
    item = _selection(source.source, FULL128, format_template=template, award_template=source.components.award_template)
    return item.model_copy(update={"nominations": source.nominations})


def _selection_for_two_seasons(later_revision=3):
    editions = tuple(
        _edition(season, number, week, later_revision)
        for season in range(2)
        for number, week in enumerate((4 if season else 9, 20, 33, 50), 1)
    )
    return _request(*editions, clock=HORIZON).model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})


@pytest.mark.pr_critical
def test_same_season_change_requires_its_own_revision():
    with pytest.raises(ValueError, match="NATIVE_COMPONENT_REVISION_CONFLICT"):
        compile_native_template_package(_selection_for_two_seasons(later_revision=2))
    request = _selection_for_two_seasons()
    doc = compile_native_template_package(request)
    portfolio = _read_edition_document(doc.entities, HORIZON, doc.explicit_scope)
    ordered = sorted(portfolio.editions, key=lambda event: event.first_play.ordinal)
    assert [event.source_event().seeds_count for event in ordered] == [16]*6 + [32]*2
    assert [event.first_play.season_index for event in ordered] == [0]*4 + [1]*4
    assert ordered[4].dates()["ranking_publication_week"].ordinal == 51
    assert ordered[6].first_play.week == 33
    assert all(event.shape.population == 240 for event in ordered)
    assert len({event.qualification_seed_rule.format_fingerprint for event in ordered}) == 2


@pytest.mark.smoke
def test_eight_signed_editions_reopen_at_week_two(tmp_path):
    request = _selection_for_two_seasons()
    career = _create(tmp_path, request, players=480)
    saved = _play_segment(career, request, 1, 2, career.root)
    assert not saved["matches"] and not saved["draw_rankings"]
    with career.serve() as tour:
        view = tour.view()
        assert view["tour_fingerprint"] == saved["tour_fingerprint"]
    _audit_saved_evidence(career, career.source, dict(
        selection=request.model_dump_json(), bindings=[], matches={}, revision=saved["saved_head_revision_id"],
    ))
    _replay_from_root(career, saved)
