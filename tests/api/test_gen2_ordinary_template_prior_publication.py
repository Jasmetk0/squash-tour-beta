"""An original pre-Run publication selects the Main field. No W1 backfill."""
import json

import pytest

from beta_engine.application.run_calendar_initial_pool_preview_service import RunCalendarInitialPoolPreviewRequest
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, PriorPublicationSource
from beta_engine.domain.tournaments.prestart_entry import PrestartBinding, Standing
from beta_engine.domain.tournaments.prestart_template import project_prestart_timing
from beta_engine.experiment_gen2.native_creation import _prepare, _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_carry import _dated_professionals
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_carry import _group, _root_applicants
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _play_template_career, _request, _selection, _source, timing_template,
)
from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, PROPOSAL, period, timeline

pytestmark = pytest.mark.pr_critical


def _at(ordinal):
    return entry_position(CLOCK, ordinal)


def _prior(players=tuple("abcdef")):
    # Invent a table for this test alone, in the opposite order to the allocation.
    rows = tuple(Standing(player_id=pid, rank=i, points=100 - i)
                 for i, pid in enumerate(reversed(players), 1))
    return PriorPublicationSource(
        schema_version="synthetic_prior_publication.v1", record_id="synthetic-prior-table",
        effective=_at(-1), completed_through=_at(-2), policy=PROPOSAL, rows=rows,
        provenance="Synthetic Entry evidence only", source_fingerprint="c" * 64,
    )


def _package(prior, *, event=EVENT):
    template = timing_template(
        revision=5, announcement_before_play_weeks=7, first_operation_before_play_weeks=5,
        main_open_before_play_weeks=5, final_commitment_before_play_weeks=3,
    )
    source = _source(CLOCK, SMALL, week=4, event=event)
    item = _selection(source, timing_template=template)
    timing = project_prestart_timing(
        template=template, edition=item.binding.timing_ref, schedule_fingerprint=source.schedule.fingerprint,
        first_play=source.schedule.qualification[0].week,
    )
    notice = OpeningNoticeSource(
        schema_version="synthetic_opening_notice.v4", record_id=event + "-notice",
        event_id=event, provenance="Synthetic calendar evidence", source_fingerprint="b" * 64,
        selection_fingerprint=item.notice_target, timing=timing, prior=prior,
        archived_main=(_group(-2), _group(-1, 2)),
    )
    return _request(item.model_copy(update={"opening_notice": notice})).model_copy(update={
        "entry_ranking": timeline(period(CLOCK, -1, -1, PROPOSAL), period(CLOCK, 0, 10, LIVE)),
    })


def _pilot(request):
    document = compile_native_template_package(request)
    return _read_edition_document(document.entities, CLOCK, document.explicit_scope)


def test_exact_archived_publication_appears_only_when_effective():
    request = _package(_prior())
    spec, = _pilot(request).editions
    source = spec.opening_notice
    bound = source.bind(run_id="r", branch_id="b", event_id=EVENT, version=spec.fingerprint, play=_at(3))
    assert isinstance(bound, PrestartBinding)
    assert bound.public_at(_at(-5), play=_at(3)) is None
    assert bound.public_at(_at(-2), play=_at(3))["ranking"] is None
    assert bound.public_at(_at(-1), play=_at(3))["ranking"] == bound.publication.model_dump(mode="json")
    assert request.publication_for(request.editions[0]) == _at(-1)
    assert bound.publication.policy == PROPOSAL
    with pytest.raises(ValueError, match="Historical Entry records"):
        bound.verify(run_id="r", branch_id="other", event_id=EVENT, version=spec.fingerprint, play=_at(3))


def test_historical_policy_is_required_and_cannot_be_filled_from_w1():
    request = _package(_prior())
    with pytest.raises(ValueError, match="ENTRY_HISTORICAL_POLICY_REQUIRED"):
        _pilot(request.model_copy(update={"entry_ranking": None}))
    with pytest.raises(ValueError, match="ENTRY_RANKING_PUBLICATION_MISMATCH"):
        _pilot(_package(_prior().model_copy(update={"policy": LIVE})))
    with pytest.raises(ValueError, match="ENTRY_RANKING_PERIOD_MISSING"):
        _pilot(request.model_copy(update={"entry_ranking": timeline(period(CLOCK, 0, 2, LIVE))}))


def test_changed_table_requires_independent_review():
    original = _package(_prior())
    other = _package(_prior(tuple("bacdef")))
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(original, compile_native_template_package(other))
    changed = _package(_prior(tuple("bacdef")), event="synthetic-z")
    with pytest.raises(ValueError, match="OPENING_CONFLICTING_HISTORICAL_PUBLICATIONS"):
        _pilot(original.model_copy(update={"editions": original.editions + changed.editions}))


def test_missing_wrong_or_inconsistent_publication_is_rejected():
    with pytest.raises(ValueError, match="OPENING_HISTORICAL_PUBLICATION_REQUIRED"):
        _package(None)
    with pytest.raises(ValueError, match="OPENING_HISTORICAL_PUBLICATION_SCOPE"):
        _pilot(_package(_prior().model_copy(update={"effective": _at(-2), "completed_through": _at(-3)})))
    with pytest.raises(ValueError, match="preceding completed week"):
        _prior().model_copy(update={"completed_through": _at(-3)}).bind("r", "b")
    with pytest.raises(ValueError, match="Inconsistent historical"):
        _prior(tuple("abcdea")).bind("r", "b")


def _generation():
    return RunCalendarInitialPoolPreviewRequest(world_package_id="official_fax_world", seed=802, target_pool_size=48)


def test_foreign_ranked_id_is_rejected_on_creation_preview():
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    with pytest.raises(ValueError, match="OPENING_HISTORICAL_RANKING_ROSTER"):
        _prepare("Synthetic native W52", CLOCK, _generation(), compile_native_template_package(_package(_prior())))


def test_real_q_and_main_use_the_prior_table_and_publish_live_points(tmp_path):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    # Resolve only the IDs for a deterministic fixture. Never copy ranking rows.
    fixture, _ = _prepare("Synthetic native W52", CLOCK, _generation(), None)
    players = tuple(_dated_professionals(fixture.world, fixture.lifecycle[0], -2, 6))
    prior = _prior(players)
    request = _package(prior)
    live_order = []

    def enter(tour):
        assert _root_applicants(tour) == set(players)
        raw, = tour.view()["state"]["rankings"]
        initial = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(raw))
        assert initial.policy == LIVE
        live_order.extend(r.player_id for r in initial.rows if r.player_id in players)
        schedule, first, last = finish_due(tour, 1)
        binding = PrestartBinding.model_validate_json(json.dumps(schedule["opening_notices"][0]))
        assert binding.publication == prior.bind(binding.run_id, binding.branch_id)
        assert initial.fingerprint != binding.publication.fingerprint
        assert first["rankings"] == last["rankings"] == {EVENT: binding.publication.fingerprint}
        apps = last["portfolio_result"]["applications"]
        earlier = [a for a in apps if a["origin"] == "main" and a["status"] == "confirmed"]
        assert {a["player_id"] for a in earlier} == set(players)
        assert sum(a["origin"] == "qualification" and a["status"] == "confirmed" for a in apps) >= 6
        for week in (2, 3):
            tour.step("transition", f"open-w{week}")
            tour.save()
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw"
        print("W52 pre-Run Best7, six Main, live Q, W1 Best15 unchanged", flush=True)

    def check(field):
        ranked = [r.player_id for r in prior.rows]
        assert ranked != live_order
        assert field["direct_main_player_ids"] == ranked[:4]
        assert field["main_seed_player_ids"] == ranked[:2]
        assert field["qualification_player_ids"][:2] == ranked[4:]
        assert field["qualification_seed_player_ids"] == ranked[4:]
        print("W52 prior ranks 1-4 direct, 1-2 Main seeds, 5-6 Q seeds", flush=True)

    _play_template_career(tmp_path, request, entry=enter, check_draw=check,
                          notice_cuts=[[0, [EVENT]], [2, [EVENT]], [5, [EVENT]]])
