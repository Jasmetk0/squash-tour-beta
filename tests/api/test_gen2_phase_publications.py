"""Opt-in native admission. Independent checks use Saved applications and publications."""
import json

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.phase_rankings import PhaseRankingTemplate
from beta_engine.experiment_gen2.ordinary_template_package import compile_native_template_package
from tests.api.test_gen2_ordinary_template_best_n import _entry_for_week, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_package import CLOCK, _audit_saved_evidence, _create, _request


def phase_request(feeder_week=9, season=0, week=13, clock=CLOCK):
    first = _entry_for_week(clock, 1, 0, feeder_week)
    timing = first.components.timing_template.model_copy(update={
        "revision": 2, "ranking_reference_rule": "separate-reference-proposal.v1",
        "main_ranking_publication_before_play_weeks": 4,
        "qualification_ranking_publication_before_play_weeks": 3,
    })
    policy = PhaseRankingTemplate(
        schema_version="phase_rankings.v1", template_id="synthetic:phase", revision=1,
        timing_template_fingerprint=timing.fingerprint, main_seed_before_play_weeks=2,
        qualification_seed_before_play_weeks=1, promotion_order="qualification-list.v1",
    )
    second = _entry_for_week(clock, 2, season, week, timing_template=timing)
    return _request(first, second.model_copy(update={"phase_policy": policy}), clock=clock)


@pytest.mark.pr_critical
def test_opt_in_and_reviewed_clock_required():
    request = phase_request()
    first, second = request.editions
    document = compile_native_template_package(request)
    assert [row.entity_schema_version for row in document.entities] == [5, 12]
    for changes, error in (
        ({"phase_policy": None}, "SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY"),
        ({"phase_policy": second.phase_policy.model_copy(update={"main_seed_before_play_weeks": 0})},
         "PHASE_RANKING_SEED_DATE"),
        ({"phase_policy": second.phase_policy.model_copy(update={"timing_template_fingerprint": "f"*64})},
         "PHASE_RANKING_TIMING"),
    ):
        altered = second.model_copy(update=changes)
        with pytest.raises(ValueError, match=error):
            compile_native_template_package(_request(first, altered))


def check_saved_phase(runtime, selection, raw):
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2 import native_qmain, native_entry_portfolio as portfolio
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.native_phase_rankings import draw_publications
    from beta_engine.experiment_gen2.phase_draw_review import _applications
    from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
    source = binding.draw_input
    spec = native_qmain.owned_edition(runtime.native_qmain, source.event_id)
    first = spec.first_play.ordinal
    tables = [runtime.ranking_at(first-offset) for offset in (4, 3, 2, 1)]
    policy_hash = canonical_hash(tables[0].policy.model_dump(mode="json"))
    proof = verify_saved_template_draw(runtime, selection, binding, ranking_policy_sha256=policy_hash)
    assert proof.publication.ranking_snapshot == tables[0]
    from beta_engine.experiment_gen2.saved_lucky_loser_ranking import verify_saved_lucky_loser_ranking

    def resolve_ll():
        return verify_saved_lucky_loser_ranking(runtime, selection, binding, ranking_policy_sha256=policy_hash)

    if spec.phase_policy.lucky_loser_reference is None:
        with pytest.raises(ValueError, match="LL_EXPLICIT_RANKING_ROLE_REQUIRED"):
            resolve_ll()
    else:
        checked, chosen = resolve_ll()
        assert checked == proof and chosen.ranking_snapshot == tables[1]
        assert chosen.ranking_snapshot_fingerprint != proof.publication.ranking_snapshot_fingerprint
        print(f"LL frozen at ordinal {chosen.ranking_week.ordinal} before and after Q", flush=True)
    cmd = source.committed_by_command_id
    pubs = draw_publications(runtime, spec, spec.phase_timing, spec.phase_policy, cmd)
    assert [row.ranking_snapshot for row in (pubs.entry.main, pubs.entry.qualification,
                                             pubs.main_seed, pubs.qualification_seed)] == tables
    apps = _applications(runtime, spec)
    field = native_qmain.build_field(spec, pubs.entry, apps)
    assert native_qmain.build_draw_inputs(spec, cmd, pubs, field) == source
    assert source.ranking_snapshot_fingerprint == pubs.ranking_snapshot_fingerprint
    if selection.ranking_timeline:
        from tests.api.test_gen2_publication_timeline import counted
        a, b, _ = [e.source.edition_id for e in selection.editions]
        assert [x.policy.best_n for x in tables] == [4, 1, 2, 2]
        saved = [x.model_dump(mode="json") for x in tables]
        assert counted(saved[0]) == {(a, 3)}
        assert all(len(row.counted_results) <= 1 for row in tables[1].rows)
        assert any(len(row.counted_results) == 2 for row in tables[2].rows)
        assert counted(saved[2]) == {(a, 3), (b, 52)}
        assert counted(saved[3]) == {(b, 52)}
        print("W10 Main Best 4, W11 Q and LL Best 1, W12 Main seeds Best 2, W13 Q seeds expired first result", flush=True)
    else:
        assert not any(row.points for row in tables[0].rows) and any(row.points for row in tables[1].rows)
    wrong = source.model_copy(update={"ranking_snapshot_fingerprint": tables[0].fingerprint})
    with pytest.raises(G2IntegrityError, match="signed owned plan"):
        verify_saved_template_draw(runtime, selection, binding.model_copy(update={"draw_input": wrong}),
                                   ranking_policy_sha256=policy_hash)
    close_id = portfolio.key(first-3, "decide", spec.decision_slots_per_week)
    assert portfolio.receipt(runtime, close_id).result["entry"]["phase_entry_cutoffs"][source.event_id]
    from unittest.mock import patch
    original = portfolio.receipt
    with patch.object(portfolio, "receipt", side_effect=lambda rt, key: None if key == close_id else original(rt, key)):
        with pytest.raises(G2IntegrityError, match="Missing authenticated phase cutoff"):
            verify_saved_template_draw(runtime, selection, binding, ranking_policy_sha256=policy_hash)
    print(f"verified-live-phase={proof.draw.fingerprint} first={first} pointer={runtime.pointer_id}", flush=True)


@pytest.mark.smoke
@pytest.mark.parametrize("feeder,season,week,role", [
    pytest.param(9, 0, 13, None, id="same"),
    pytest.param(52, 1, 4, None, id="rollover"),
    pytest.param(61, 1, 4, None, id="fax-rollover"),
    pytest.param(9, 0, 13, "qualification_entry", id="ll-reference"),
    pytest.param(9, 0, 14, "qualification_entry", id="dated-ll"),
])
def test_live_phase_draw_and_recovery(tmp_path, feeder, season, week, role):
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = RunCalendar.fax_default(start_year=CLOCK.start_year, season_count=2) if feeder == 61 else CLOCK
    request = phase_request(feeder, season, week, clock)
    if role:
        first, item = request.editions
        policy = item.phase_policy.model_copy(update={"revision": 2, "lucky_loser_reference": role})
        request = request.model_copy(update={"editions": (first, item.model_copy(update={"phase_policy": policy}))})
    if week == 14:
        from tests.api.test_gen2_publication_timeline import selection
        template = request.editions[1]
        initial = selection()
        clock = initial.calendar
        item = _entry_for_week(clock, 3, 0, 14, timing_template=template.components.timing_template)
        request = initial.model_copy(update={"editions": (*initial.editions,
            item.model_copy(update={"phase_policy":template.phase_policy}))})
    if week == 14:
        from tests.api.test_gen2_publication_timeline import plan
        a, _, b, c = request.ranking_timeline.changes
        request = request.model_copy(update={"ranking_timeline": plan(a, b, c)})
    career = _create(tmp_path, request)
    if week == 14:
        from tests.support.gen2_http import call
        with career.serve() as tour:
            payload = {"expected_revision": career.root, "season_index": 0, "week": 10, "best_n": 12}
            report = call("POST", tour.url + "/ranking-policy/impact", 200, payload)
            assert report["exclusive_stop_ordinal"] == 11
            assert [(r["publication"], r["role"]) for r in report["entry_references"]] == [(9, "main_entry"), (10, "qualification_entry")]
    play = clock.ordinal(season, week)+1
    if week == 14:
        from tests.api.test_gen2_ordinary_template_package import _play, finish_due
        from tests.api.test_gen2_ranking_amendment import _proposal
        a = _play_segment(career, request, 1, 10, career.root)
        ed = request.editions[1].source
        with career.serve() as tour:
            finish_due(tour, 10)
            matches = _play(tour, (*ed.schedule.qualification, *ed.schedule.main))
            assert sum(map(len, matches)) == 11
            tour.step("confirm-result", "confirm-second", edition_id=ed.edition_id)
            tour.save()
            body = _proposal(tour, 11, 1)
            report = call("POST", tour.url + "/ranking-policy/impact", 200, body["review"])
            ref, = report["entry_references"]
            assert ref["role"] == "qualification_entry" and ref["also_used_for_lucky_losers"]
            print("reviewed changes=", len(report["projection"]["changes"]), ref, flush=True)
            tour.step("policy", "as-of-qualification-entry", data=body)
            tour.save()
            tour.step("transition", "to-11")
            start = tour.save()
        drawn = _play_segment(career, request, 11, play, start["saved_head_revision_id"])
        assert not drawn["matches"] and len(a["matches"]) == 11
        drawn["matches"] = [*a["matches"], *(m for batch in matches for m in batch)]
    else:
        drawn = _play_segment(career, request, 1, play, career.root)
    assert len(drawn["matches"]) == (22 if week == 14 else 11)
    with career.serve() as tour:
        view = tour.view()
        eid = request.editions[-1].source.edition_id
        row, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == eid]
        binding = row["canonical_binding"]
    end = _play_segment(career, request, play, play+1, drawn["saved_head_revision_id"])
    assert len(end["matches"]) == 11 and not set(drawn["matches"]) & set(end["matches"])
    evidence = dict(selection=request.model_dump_json(), bindings=[], matches={}, phase_draw=binding)
    _audit_saved_evidence(career, career.source, dict(evidence, revision=end["saved_head_revision_id"]))
    _replay_from_root(career, end)
    branch = "phase-fork"
    career.fork(branch=branch, revision="phase-fork-root")
    with career.serve(branch=branch) as tour:
        tour.restore(drawn["saved_head_revision_id"])
    with career.serve(branch=branch) as tour:
        restored = tour.view()
        assert restored["tour_fingerprint"] == drawn["tour_fingerprint"]
    _audit_saved_evidence(career, branch, dict(evidence, revision=restored["saved_head_revision_id"]))
    _replay_from_root(career, restored, branch=branch)

    # Rebuild from the pre-Draw Save, with the original authenticated Q cut.
    with career.serve(branch=branch) as tour:
        receipt = tour.restore(binding["saved_revision_id"])
    before = receipt["saved_revision"]["revision_id"]
    repeated = _play_segment(career, request, play-1, play, before, branch=branch)
    assert not repeated["matches"]
    with career.serve(branch=branch) as tour:
        redrawn = tour.view()
        row, = [e for e in redrawn["state"]["editions"] if e["edition"]["edition_id"] == eid]
        assert row["canonical_binding"]["draw_input"] == binding["draw_input"]
        assert row["canonical_binding"]["saved_revision_id"] == before
    print(f"identical regenerated Draw Input after pre-Draw Restore on W{clock.weeks_per_year}", flush=True)


@pytest.mark.pr_critical
def test_phase_policy_is_a_group_rule_and_requires_a_new_review():
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from tests.api.test_gen2_ordinary_template_review import EditionReview, ReviewEdition, ReviewScope, _metadata

    request = phase_request()
    first, second = request.editions
    scope = ReviewScope(
        id="synthetic-phases", first_year=CLOCK.start_year, last_year=CLOCK.start_year,
        expected_editions=tuple(ReviewEdition(id=i.source.edition_id, year=CLOCK.start_year)
                                for i in request.editions),
    )
    reviews = tuple(EditionReview(
        edition_id=i.source.edition_id, template_id=f"synthetic-{n}", template_version="v1",
        evidence=b"synthetic", exceptions=(), ranking=OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15),
    ) for n, i in enumerate(request.editions))
    revised = second.phase_policy.model_copy(update={"main_seed_before_play_weeks": 1, "revision": 2})
    changed = second.model_copy(update={"phase_policy": revised})
    old = _metadata(request, scope, reviews)
    new = _metadata(_request(first, changed), scope, reviews)
    assert old["templates"][0] == new["templates"][0]
    assert old["templates"][1]["template_sha256"] != new["templates"][1]["template_sha256"]
    for component in ("entry", "seeding"):
        assert old["templates"][1]["components"][component] != new["templates"][1]["components"][component]
    assert old["bindings"][1]["binding_sha256"] != new["bindings"][1]["binding_sha256"]
