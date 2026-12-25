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
    if selection.ranking_timeline:
        assert [table.policy.best_n for table in tables] == [15, 4, 1, 2]
        for table, ordinal in zip(tables, (8, 9, 10, 11), strict=True):
            from beta_engine.domain.calendar.prestart_week import entry_position
            week = entry_position(runtime.clock, ordinal)
            assert table.policy == selection.ranking_timeline.at(week)
            selection.entry_ranking.require_publication(week, table.policy)
        assert any(row.points for row in tables[-1].rows)
        assert not any(row.points for row in runtime.ranking_at(12).rows)
        print("W9-12 Best N 15/4/1/2, feeder expired W13", flush=True)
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
    from unittest.mock import patch
    original = portfolio.receipt
    with patch.object(portfolio, "receipt", side_effect=lambda rt, key: None if key == close_id else original(rt, key)):
        with pytest.raises(G2IntegrityError, match="Missing authenticated phase cutoff"):
            verify_saved_template_draw(runtime, selection, binding, ranking_policy_sha256=policy_hash)
    print(f"verified-live-phase={proof.draw.fingerprint} first={first} pointer={runtime.pointer_id}", flush=True)


@pytest.mark.smoke
@pytest.mark.parametrize("feeder,season,week", [(9, 0, 13), (52, 1, 4), (61, 1, 4)],
                         ids=["same", "rollover", "fax-rollover"])
def test_live_phase_draw_and_recovery(tmp_path, feeder, season, week):
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = RunCalendar.fax_default(start_year=CLOCK.start_year, season_count=2) if feeder == 61 else CLOCK
    request = phase_request(feeder, season, week, clock)
    _exercise_recovery(tmp_path, request, season, week, clock)


@pytest.mark.smoke
def _dated_request():
    from tests.api.test_gen2_publication_timeline import INITIAL, change, plan, period, timeline

    request = phase_request()
    first, second = request.editions
    first = first.model_copy(update={"profile": first.profile.model_copy(update={"result_validity_weeks": 3})})
    rules = plan(change(CLOCK, 9, 4), change(CLOCK, 10, 1), change(CLOCK, 11, 2))
    periods = [period(CLOCK, 0, 8, INITIAL)] + [
        period(CLOCK, i, i, rule.ranking) for i, rule in enumerate(rules.changes, start=9)
    ]
    request = request.model_copy(update=dict(editions=(first, second), entry_ranking=timeline(*periods),
                                             ranking_timeline=rules))
    compile_native_template_package(request)
    for index in (1, 2, 3):
        wrong = periods.copy()
        wrong[index] = wrong[index].model_copy(update={"policy": INITIAL})
        with pytest.raises(ValueError, match="ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED"):
            compile_native_template_package(request.model_copy(update={"entry_ranking": timeline(*wrong)}))
    return request


def _exercise_recovery(tmp_path, request, season, week, clock):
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


@pytest.mark.smoke
def test_same_sporting_inputs_across_new_careers(tmp_path, monkeypatch):
    request = _dated_request()
    def read(label, hashseed):
        monkeypatch.setenv("PYTHONHASHSEED", str(hashseed))
        dest = tmp_path / label
        dest.mkdir()
        career = _create(dest, request)
        drawn = _play_segment(career, request, 1, 13, career.root)
        assert len(drawn["matches"]) == 11
        with career.serve() as tour:
            view = tour.view()
            eid = request.editions[-1].source.edition_id
            row, = [e for e in view["state"]["editions"] if e["edition"]["edition_id"] == eid]
            draw = row["canonical_binding"]["draw_input"]
        end = _play_segment(career, request, 13, 14, drawn["saved_head_revision_id"])
        ids = tuple(sorted(drawn["matches"] + end["matches"]))
        assert len(set(ids)) == 22
        from contextlib import closing
        from beta_engine.experiment_gen2.internal import configure_internal_runtime
        configure_internal_runtime()
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
        with closing(L5Store(str(career.database), run_id=career.run)) as store, closing(
            L5Runtime.open(store, career.run, career.source, pointer=career.source)
        ) as rt:
            feeder = rt.history_edition(request.editions[0].source.edition_id)
            stamps = (feeder.canonical_binding.saved_revision_id, feeder.tournament_fingerprint)
            matches = {m.match_id: m.result for m in rt.match_details(ids)}
            assert set(matches) == set(ids)
            ranks = [rt.ranking_at(day) for day in range(8, 14)]
            assert ranks[1].rows and any(r.counted_results for r in ranks[1].rows)
            marks = [r.source_fingerprint for row in ranks[1].rows for r in row.counted_results]
            sporting = [
                [(r.player_id, r.rank, r.points,
                  [v.model_dump(mode="json", exclude={"source_fingerprint"}) for v in r.counted_results],
                  r.disciplinary_zeros) for r in table.rows] for table in ranks
            ]
        _replay_from_root(career, end)
        return dict(matches=matches, rows=sporting, stamps=stamps, marks=marks, draw=draw,
                    standings=[r.fingerprint for r in ranks], policies=[r.policy for r in ranks])

    first, second = read("a", 19), read("b", 71)
    fields = sorted(k for k in first["draw"] if first["draw"][k] != second["draw"][k])
    print("Different draw input keys:", fields, flush=True)
    print("Different saved revision, terminal, marks", first["stamps"][0]!=second["stamps"][0],
          first["stamps"][1]!=second["stamps"][1], first["marks"]!=second["marks"], flush=True)
    print("Different publication contents", [i+9 for i,(a,b) in enumerate(zip(first["rows"], second["rows"])) if a!=b], flush=True)
    left, right = first["matches"], second["matches"]
    assert set(left) == set(right)
    different = [mid for mid in left if left[mid] != right[mid]]
    print("Different full results", len(different), "winners", sum(left[m].winner_player_id != right[m].winner_player_id for m in left),
          "rally logs", sum(left[m].rally_log != right[m].rally_log for m in left), flush=True)
    if different:
        a, b = left[different[0]], right[different[0]]
        print("Different result keys", [k for k in type(a).model_fields if getattr(a,k) != getattr(b,k)], flush=True)
    assert first["rows"] == second["rows"] and first["policies"] == second["policies"]
    from collections import Counter

    changes = Counter()
    def compare(x, y, path):
        if x == y:
            return
        if isinstance(x, dict) and isinstance(y, dict):
            assert set(x) == set(y)
            for k in x:
                compare(x[k], y[k], path + "." + k)
        elif isinstance(x, list) and isinstance(y, list):
            assert len(x) == len(y)
            for a,b in zip(x,y):
                compare(a,b,path+"[]")
        else:
            changes[path] += 1

    for mid in sorted(left):
        compare(left[mid].model_dump(mode="json"), right[mid].model_dump(mode="json"), "result")
    print("Different field count", len(changes))
    for k,n in changes.most_common(24):
        print("Difference",k,n,flush=True)
    for attr in ("rally_log", "timeline_log", "stamina_log"):
        row = getattr(left[sorted(left)[0]], attr)
        print("Log model", type(row).__module__, type(row).__name__, flush=True)
    # Diagnostic comparison of different Saved roots only. Never strip
    # these fields in Replay or when comparing the same authority.
    expected_paths = {
        "rally_log": ("input_snapshot_hash", "match_log_hash",
                      "events[].previous_event_hash", "events[].event_hash"),
        "timeline_log": ("input_snapshot_hash", "match_log_hash", "events[].previous_event_hash",
                         "events[].event_hash", "events[].rally_event_hash"),
        "stamina_log": ("timeline_log_hash", "match_log_hash", "transitions[].source_timeline_event_hash",
                        "transitions[].previous_transition_hash", "transitions[].transition_hash"),
    }
    assert set(changes) == {f"result.{log}.{path}" for log, paths in expected_paths.items() for path in paths}
    assert fields == ["entry_field_fingerprint", "ranking_snapshot_fingerprint",
                      "tournament_ranking_authority_fingerprint"]
    assert first["stamps"][0] != second["stamps"][0]
    assert first["stamps"][1] != second["stamps"][1] and first["marks"] != second["marks"]
    assert all(left[m].winner_player_id == right[m].winner_player_id for m in left)
    assert changes["result.rally_log.events[].event_hash"] == sum(len(v.rally_log.events) for v in left.values())
    print("Both complete Replays and all non-provenance match values verified", flush=True)
