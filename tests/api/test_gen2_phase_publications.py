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


@pytest.mark.pr_critical
def test_saved_ranking_review_reuses_only_identical_timing_and_phase_revisions():
    from beta_engine.experiment_gen2.ordinary_template_package import reviewed_revision_fingerprint
    from beta_engine.experiment_gen2.ordinary_template_publication import _project_reference_revision

    request = phase_request()
    first, second = request.editions
    before = compile_native_template_package(request).source_fingerprint
    timing = second.components.timing_template
    reused = _project_reference_revision(request, first, timing)
    assert reused.edition.template_fingerprint == timing.fingerprint
    assert reused.edition.edition_id == first.source.edition_id
    changed = timing.model_copy(update={"main_ranking_publication_before_play_weeks": 5})
    with pytest.raises(ValueError, match="NATIVE_COMPONENT_REVISION_CONFLICT"):
        _project_reference_revision(request, first, changed)
    revised = changed.model_copy(update={"revision": timing.revision + 1})
    assert _project_reference_revision(request, first, revised).template == revised

    policy = second.phase_policy
    assert reviewed_revision_fingerprint(request, policy) == policy.fingerprint
    different = policy.model_copy(update={"main_seed_before_play_weeks": 1})
    with pytest.raises(ValueError, match="NATIVE_COMPONENT_REVISION_CONFLICT"):
        reviewed_revision_fingerprint(request, different)
    replacement = different.model_copy(update={"revision": policy.revision + 1})
    assert reviewed_revision_fingerprint(request, replacement) == replacement.fingerprint
    assert compile_native_template_package(request).source_fingerprint == before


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

    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order

    def order():
        return saved_lucky_loser_order(runtime, selection, binding, ranking_policy_sha256=policy_hash)

    if spec.phase_policy.lucky_loser_reference is None:
        with pytest.raises(ValueError, match="LL_EXPLICIT_RANKING_ROLE_REQUIRED"):
            order()
        with pytest.raises(ValueError, match="LL_EXPLICIT_RANKING_ROLE_REQUIRED"):
            resolve_ll()
    else:
        checked, chosen = resolve_ll()
        assert checked == proof and chosen.ranking_snapshot == tables[1]
        assert chosen.ranking_snapshot_fingerprint != proof.publication.ranking_snapshot_fingerprint
        if runtime.history_edition(source.event_id).result_confirmed:
            before = runtime.head_id, runtime.head_root
            proof_order = order()
            assert proof_order.tournament_ranking_authority_fingerprint == chosen.fingerprint
            assert chosen.fingerprint != proof.publication.fingerprint
            ranks = {row.player_id: row.rank for row in tables[1].rows}
            assert proof_order.candidates
            for row in proof_order.candidates:
                match = runtime.match_detail(row.elimination_match_id).result
                assert row.player_id in {match.player_a_id, match.player_b_id} - {match.winner_player_id}
                assert row.tournament_ranking == ranks[row.player_id]
            assert before == (runtime.head_id, runtime.head_root)
            print("LL order verified against Q admission", len(proof_order.candidates), flush=True)
        else:
            with pytest.raises(ValueError, match="LL_REQUIRES_ALL_PLAYED_QUALIFICATION_MATCHES"):
                order()
        print(f"LL frozen at ordinal {chosen.ranking_week.ordinal} before and after Q", flush=True)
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
])
def test_live_phase_draw_and_recovery(tmp_path, feeder, season, week, role):
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = RunCalendar.fax_default(start_year=CLOCK.start_year, season_count=2) if feeder == 61 else CLOCK
    request = phase_request(feeder, season, week, clock)
    if role:
        first, item = request.editions
        policy = item.phase_policy.model_copy(update={"revision": 2, "lucky_loser_reference": role})
        request = request.model_copy(update={"editions": (first, item.model_copy(update={"phase_policy": policy}))})
    career = _create(tmp_path, request)
    play = clock.ordinal(season, week)+1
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


@pytest.fixture
def phase_edition():
    from beta_engine.experiment_gen2.native_creation import _read_edition_document

    document = compile_native_template_package(phase_request())
    portfolio = _read_edition_document(document.entities, CLOCK, document.explicit_scope)
    return next(row for row in portfolio.editions if hasattr(row, "phase_policy"))


@pytest.mark.pr_critical
def test_phase_seed_boundaries_preserve_the_two_entry_references(phase_edition):
    from beta_engine.experiment_gen2.native_phase_rankings import resolve_phase_dates

    projection = phase_edition.phase_timing
    dates = projection.nominal_ordinals
    play = projection.first_play.ordinal
    policy = phase_edition.phase_policy.model_copy(update={
        "main_seed_before_play_weeks": play,
        "qualification_seed_before_play_weeks": play - dates.draw,
    })
    timing, reference = resolve_phase_dates(policy, projection)
    assert timing == phase_edition.entry_timing
    assert reference.ordinal == dates.main_ranking_publication
    assert dates.main_ranking_publication != dates.qualification_ranking_publication
    for changes in ({"main_seed_before_play_weeks": play + 1}, {"qualification_seed_before_play_weeks": 0}):
        with pytest.raises(ValueError, match="^PHASE_RANKING_SEED_DATE$"):
            resolve_phase_dates(policy.model_copy(update=changes), projection)


@pytest.mark.pr_critical
def test_phase_never_reads_from_an_unbound_projection(phase_edition):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.native_phase_rankings import draw_publications, entry_publications

    runtime = SimpleNamespace(rankings_at=lambda days: pytest.fail(f"unexpected publication lookup {days}"))
    spec = phase_edition
    timing, policy = spec.phase_timing, spec.phase_policy
    dates = timing.nominal_ordinals
    moved = dates.model_copy(update={"qualification_ranking_publication": dates.main_ranking_publication})
    foreign = timing.edition.model_copy(update={"edition_id": "another-edition"})
    shifted = timing.edition.model_copy(update={"schedule_fingerprint": "f" * 64})
    for projection, error in (
        (timing.model_copy(update={"nominal_ordinals": moved}), "PHASE_RANKING_TIMING"),
        (timing.model_copy(update={"edition": foreign}), "PHASE_RANKING_SOURCE_MISMATCH"),
        (timing.model_copy(update={"edition": shifted}), "PHASE_RANKING_SOURCE_MISMATCH"),
    ):
        with pytest.raises(ValueError, match=error):
            entry_publications(runtime, spec.model_copy(update={"phase_timing": projection}), "entry")
        with pytest.raises(ValueError, match=error):
            draw_publications(runtime, spec, projection, policy, "draw")


@pytest.mark.pr_critical
def test_phase_fetches_only_the_two_entry_tables_until_draw(phase_edition):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.native_phase_rankings import draw_publications, entry_publications

    calls = []

    def unavailable(days):
        calls.append(tuple(days))
        return {}

    spec = phase_edition
    first = spec.first_play.ordinal
    runtime = SimpleNamespace(clock=CLOCK, rankings_at=unavailable)
    with pytest.raises(ValueError, match="PHASE_RANKING_UNAVAILABLE"):
        entry_publications(runtime, spec, "entry")
    assert calls == [(first - 4, first - 3)]
    with pytest.raises(ValueError, match="PHASE_RANKING_UNAVAILABLE"):
        draw_publications(runtime, spec, spec.phase_timing, spec.phase_policy, "draw")
    assert calls == [(first - 4, first - 3), (first - 4, first - 3, first - 2, first - 1)]


@pytest.mark.pr_critical
def test_phase_rejects_noninteger_weeks_before_reading_any_publication(phase_edition):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.native_phase_rankings import (
        draw_publications, entry_publications, resolve_phase_dates,
    )

    runtime = SimpleNamespace(rankings_at=lambda days: pytest.fail(f"unexpected publication lookup {days}"))
    spec = phase_edition
    projection = spec.phase_timing
    policy = spec.phase_policy
    dates = projection.nominal_ordinals
    modified = dates.model_copy(update={
        "qualification_ranking_publication": float(dates.qualification_ranking_publication),
    })
    altered = projection.model_copy(update={"nominal_ordinals": modified})
    with pytest.raises(ValueError, match="^PHASE_RANKING_TIMING$"):
        resolve_phase_dates(policy, altered)
    with pytest.raises(ValueError, match="^PHASE_RANKING_TIMING$"):
        entry_publications(runtime, spec.model_copy(update={"phase_timing": altered}), "entry")
    with pytest.raises(ValueError, match="^PHASE_RANKING_TIMING$"):
        draw_publications(runtime, spec, altered, policy, "draw")
    for changes in ({"main_seed_before_play_weeks": 2.0}, {"qualification_seed_before_play_weeks": True}):
        changed = policy.model_copy(update=changes)
        with pytest.raises(ValueError, match="^PHASE_RANKING_SEED_DATE$"):
            resolve_phase_dates(changed, projection)
        with pytest.raises(ValueError, match="^PHASE_RANKING_SEED_DATE$"):
            entry_publications(runtime, spec.model_copy(update={"phase_policy": changed}), "entry")
        with pytest.raises(ValueError, match="^PHASE_RANKING_SEED_DATE$"):
            draw_publications(runtime, spec, projection, changed, "draw")
