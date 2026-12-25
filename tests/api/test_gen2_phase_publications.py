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
    from tests.api.test_gen2_publication_timeline import change, plan
    from tests.api.test_gen2_ordinary_template_ranking_periods import period, timeline, LIVE

    first_q = clock.ordinal(season, week)-3
    changes = [change(clock, first_q+i, best) for i, best in enumerate((3, 5, 2))]
    witness = timeline(period(clock, 0, first_q-1, LIVE),
                       *(period(clock, first_q+i, first_q+i, c.ranking) for i, c in enumerate(changes)))
    request = _request(first, second.model_copy(update={"phase_policy": policy}), clock=clock)
    return request.model_copy(update={"ranking_timeline": plan(*changes), "entry_ranking": witness})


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
    assert [row.policy.best_n for row in tables] == [15, 3, 5, 2]
    policy_hash = canonical_hash(tables[0].policy.model_dump(mode="json"))
    proof = verify_saved_template_draw(runtime, selection, binding, ranking_policy_sha256=policy_hash)
    assert proof.publication.ranking_snapshot == tables[0]
    cmd = source.committed_by_command_id
    pubs = draw_publications(runtime, spec, spec.phase_timing, spec.phase_policy, cmd)
    assert [row.ranking_snapshot for row in (pubs.entry.main, pubs.entry.qualification,
                                             pubs.main_seed, pubs.qualification_seed)] == tables
    apps = _applications(runtime, spec)
    field = native_qmain.build_field(spec, pubs.entry, apps)
    assert native_qmain.build_draw_inputs(spec, cmd, pubs, field) == source
    assert source.ranking_snapshot_fingerprint == pubs.ranking_snapshot_fingerprint
    assert not any(row.points for row in tables[0].rows) and any(row.points for row in tables[1].rows)
    wrong = source.model_copy(update={"ranking_snapshot_fingerprint": tables[0].fingerprint})
    with pytest.raises(G2IntegrityError, match="signed owned plan"):
        verify_saved_template_draw(runtime, selection, binding.model_copy(update={"draw_input": wrong}),
                                   ranking_policy_sha256=policy_hash)
    close_id = portfolio.key(first-3, "decide", spec.decision_slots_per_week)
    assert portfolio.receipt(runtime, close_id).result["entry"]["phase_entry_cutoffs"][source.event_id]
    print(f"verified-live-phase={proof.draw.fingerprint} first={first} pointer={runtime.pointer_id}", flush=True)


@pytest.mark.smoke
@pytest.mark.parametrize("feeder,season,week", [(9, 0, 13), (52, 1, 4)], ids=["same", "rollover"])
def test_live_phase_draw_and_recovery(tmp_path, feeder, season, week):
    request = phase_request(feeder, season, week)
    career = _create(tmp_path, request)
    play = CLOCK.ordinal(season, week)+1
    drawn = _play_segment(career, request, 1, play, career.root)
    assert len(drawn["matches"]) == 11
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
