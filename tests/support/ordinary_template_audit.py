"""Child process for inspecting the Saved package and native match records."""
from contextlib import closing
import json
import sys
from time import perf_counter


def run_isolated_l5(case, tmp_path):
    """Start a clean interpreter without reimporting the pytest launcher's runtime profile."""
    import subprocess

    subprocess.run([sys.executable, "-m", __name__, case, str(tmp_path)], check=True, timeout=120)


def _check_role_snapshots(runtime, item, result, draw_input):
    from beta_engine.domain.run_packages import canonical_hash

    play = item.source.schedule.qualification[0].week.ordinal
    timing, policy = item.components.timing_template, item.phase_policy
    offsets = (timing.main_ranking_publication_before_play_weeks,
               timing.qualification_ranking_publication_before_play_weeks,
               policy.main_seed_before_play_weeks, policy.qualification_seed_before_play_weeks)
    if policy.requires_reviewed_places:
        assert [runtime.ranking_at(play - n).policy.best_n for n in offsets] == [15, 4, 1, 2]
        assert draw_input.wild_card_authority_fingerprint and draw_input.qualification_wild_card_authority_fingerprint
        print("Saved nominations verified with Main 15, Qualification 4, Main seeds 1, Q seeds 2", flush=True)
    main, qualification, main_seed, q_seed = (runtime.ranking_at(play - n).fingerprint for n in offsets)
    assert result.ranking_snapshot_fingerprint == main
    admission = canonical_hash(dict(main=main, qualification=qualification))
    assert draw_input.ranking_snapshot_fingerprint == canonical_hash(
        dict(entry=admission, main_seed=main_seed, qualification_seed=q_seed)
    )
    assert draw_input.ranking_snapshot_fingerprint != main


def _verify_phase_ll(runtime, selection, binding, digest, item):
    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order
    from beta_engine.experiment_gen2.native_phase_rankings import draw_publications
    from beta_engine.experiment_gen2.native_qmain import owned_edition

    inputs = binding.draw_input
    spec = owned_edition(runtime.native_qmain, inputs.event_id)
    publications = draw_publications(runtime, spec, spec.phase_timing, spec.phase_policy, inputs.committed_by_command_id)
    order = saved_lucky_loser_order(runtime, selection, binding, ranking_policy_sha256=digest)
    chosen = item.phase_policy.lucky_loser_reference
    options = dict(main_entry=publications.entry.main, qualification_entry=publications.entry.qualification,
                   main_seed=publications.main_seed, qualification_seed=publications.qualification_seed)
    assert len({table.fingerprint for table in options.values()}) == 4
    assert order.tournament_ranking_authority_fingerprint == options[chosen].fingerprint
    assert len(order.candidates) == len(inputs.qualification_player_ids) - len(inputs.qualifier_placeholder_ids)
    ranks = {row.player_id: row.rank for row in options[chosen].ranking_snapshot.rows}
    assert all(ranks[c.player_id] == c.tournament_ranking for c in order.candidates)
    print(f"LL from {chosen} Best {options[chosen].ranking_snapshot.policy.best_n} candidates={len(order.candidates)}")


def _publication(runtime, selection, raw):
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_publication

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
    # Synthetic expected component must be independent of Saved state.
    item = next(e for e in selection.editions if e.source.edition_id == binding.draw_input.event_id)
    prior = item.opening_notice.prior if item.opening_notice else None
    policy = prior.policy if prior else OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    digest = canonical_hash(policy.model_dump(mode="json"))
    result = verify_saved_template_publication(runtime, selection, binding, ranking_policy_sha256=digest)
    wrong = policy.model_copy(update={"best_n": 14 if policy.best_n != 14 else 15})
    try:
        verify_saved_template_publication(
            runtime, selection, binding, ranking_policy_sha256=canonical_hash(wrong.model_dump(mode="json")),
        )
    except ValueError as error:
        assert str(error) == "SAVED_TEMPLATE_RANKING_POLICY_MISMATCH"
    else:
        raise AssertionError("A different Best N policy was accepted for the same ranking")
    if item.phase_policy is None:
        assert result.ranking_snapshot_fingerprint == binding.draw_input.ranking_snapshot_fingerprint
    else:
        _check_role_snapshots(runtime, item, result, binding.draw_input)
    if item.phase_policy and item.phase_policy.lucky_loser_reference:
        _verify_phase_ll(runtime, selection, binding, digest, item)
    # Deliberately compare with a real later publication, never an invented ranking.
    if prior:
        assert result.ranking_week == prior.effective
        assert result.ranking_snapshot == prior.bind(runtime.run_id, runtime.branch_id)
        assert result.fingerprint == binding.draw_input.tournament_ranking_authority_fingerprint
    later = runtime.ranking_at(max(0, result.ranking_week.ordinal + 1))
    assert later.fingerprint != result.ranking_snapshot_fingerprint
    if result.ranking_week.ordinal == 9:
        assert not any(row.points for row in result.ranking_snapshot.rows)
        assert any(row.points for row in later.rows)
    changed = binding.draw_input.model_copy(update={"ranking_snapshot_fingerprint": later.fingerprint})
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    try:
        verify_saved_template_publication(
            runtime, selection, binding.model_copy(update={"draw_input": changed}), ranking_policy_sha256=digest,
        )
    except G2IntegrityError as error:
        assert "Portfolio Draw differs from its signed owned plan" in str(error)
    else:
        raise AssertionError("A later ranking replaced the original publication")
    print(f"Saved ranking ordinal={result.ranking_week.ordinal} Entry + Draw Best{policy.best_n} verified, "
          f"Best{wrong.best_n} and later rejected")


def _qualification_seed_review(runtime, selection, raw, expected):
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.domain.tournaments.ordinary_knockout_template import OrdinaryKnockoutTemplate
    from beta_engine.experiment_gen2.ordinary_template_seed_review import compare_saved_qualification_seed_revision

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
    prospective = OrdinaryKnockoutTemplate.model_validate_json(expected["proposed"])
    ranking = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    proof = compare_saved_qualification_seed_revision(
        runtime, selection, binding, proposed=prospective,
        ranking_policy_sha256=canonical_hash(ranking.model_dump(mode="json")),
    )
    assert proof.source_plan_fingerprint == binding.source_plan_fingerprint
    assert proof.ranking_snapshot_fingerprint == binding.draw_input.ranking_snapshot_fingerprint
    assert proof.qualification_wc_authority_fingerprint == binding.draw_input.qualification_wild_card_authority_fingerprint
    assert proof.baseline.fingerprint == expected["baseline_fingerprint"]
    assert proof.proposed.fingerprint == expected["proposed_fingerprint"]
    assert not proof.proposed.sporting_execution_ready
    print(f"W52 saved Q proposal native_seeds={proof.baseline.seed_count} "
          f"proposed_seeds={proof.proposed.seed_count} pointer={runtime.pointer_id}", flush=True)


def _check_alternative_draw(runtime, selection, binding, proposed, digest, witness):
    from beta_engine.domain.tournaments.phase_rankings import PhaseRankingTemplate
    from beta_engine.experiment_gen2.phase_draw_review import review_saved_phase_draw

    policy = PhaseRankingTemplate(
        schema_version="phase_rankings.v1", template_id="synthetic:alternate-draw", revision=1,
        timing_template_fingerprint=proposed.fingerprint, main_seed_before_play_weeks=2,
        qualification_seed_before_play_weeks=1, promotion_order="qualification-list.v1",
    )
    before = runtime.head_id, runtime.head_root, binding.model_dump_json()
    if witness is not None:
        import pytest

        with pytest.raises(ValueError, match="SAVED_ENTRY_QUALIFICATION_POLICY_CHANGED"):
            review_saved_phase_draw(
                runtime, selection, binding, proposed=proposed, policy=policy, ranking_policy_sha256=digest,
            )
    proof = review_saved_phase_draw(
        runtime, selection, binding, proposed=proposed, policy=policy, ranking_policy_sha256=digest,
        qualification_witness=witness,
    )
    original = binding.draw_input
    assert proof.original_field == original.entry_field_fingerprint
    assert proof.proposed_field != proof.original_field
    assert proof.main == original.direct_main_player_ids
    assert set(proof.main_seeds) <= set(proof.main)
    assert set(proof.qualification_seeds) <= set(proof.qualification)
    assert len(proof.qualification) == len(original.qualification_player_ids)
    assert before == (runtime.head_id, runtime.head_root, binding.model_dump_json())
    changes = len(set(proof.qualification) - set(original.qualification_player_ids))
    print(f"alternate-draw={proof.proposed_draw} changed-admissions={changes}", flush=True)


def _qualification_ranking_review(runtime, selection, expected):
    import pytest

    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.entry_timing_template import EntryTimingTemplate
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_publication import compare_saved_qualification_ranking_reference

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(expected["binding"]))
    proposed = EntryTimingTemplate.model_validate_json(expected["proposed"])
    ranking_policy = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    digest = canonical_hash(ranking_policy.model_dump(mode="json"))
    if "expected_error" in expected:
        with pytest.raises(ValueError, match=expected["expected_error"]):
            compare_saved_qualification_ranking_reference(
                runtime, selection, binding, proposed=proposed, ranking_policy_sha256=digest,
            )
        print("W52 future Draw receipt refused after Restore", flush=True)
        return
    witness = None
    if "q_witness" in expected:
        from beta_engine.domain.tournaments.entry_ranking_template import EntryRankingTemplate

        witness = EntryRankingTemplate.model_validate_json(expected["q_witness"])
        with pytest.raises(ValueError, match="SAVED_ENTRY_QUALIFICATION_POLICY_CHANGED"):
            compare_saved_qualification_ranking_reference(
                runtime, selection, binding, proposed=proposed, ranking_policy_sha256=digest,
            )
        wrong = witness.periods[0].model_copy(update={"policy": ranking_policy})
        with pytest.raises(ValueError, match="ENTRY_RANKING_PUBLICATION_MISMATCH"):
            compare_saved_qualification_ranking_reference(
                runtime, selection, binding, proposed=proposed, ranking_policy_sha256=digest,
                qualification_witness=witness.model_copy(update={"periods": (wrong,)}),
            )
    proof = compare_saved_qualification_ranking_reference(
        runtime, selection, binding, proposed=proposed, ranking_policy_sha256=digest,
        qualification_witness=witness,
    )
    main = runtime.ranking_at(expected["main_ordinal"])
    qualification = runtime.ranking_at(expected["qualification_ordinal"])
    assert (proof.main_week, proof.proposed_qualification_week) == (main.week, qualification.week)
    assert proof.main_snapshot_fingerprint == binding.draw_input.ranking_snapshot_fingerprint == main.fingerprint
    assert proof.proposed_qualification_snapshot_fingerprint == qualification.fingerprint
    assert proof.source_plan_fingerprint == binding.source_plan_fingerprint
    assert proof.proposed_timing_ref.template_fingerprint == proposed.fingerprint
    assert not any(row.points for row in main.rows) and any(row.points for row in qualification.rows)
    main_order = tuple(row.player_id for row in main.rows)
    qualification_order = tuple(row.player_id for row in qualification.rows)
    assert main_order != qualification_order
    field = set(binding.draw_input.qualification_player_ids)
    old_positions = {(row.player_id, row.rank) for row in main.rows if row.player_id in field}
    new_positions = {(row.player_id, row.rank) for row in qualification.rows if row.player_id in field}
    changed = {pid for pid, _ in old_positions ^ new_positions}
    assert proof.ranked_position_changes_in_saved_qualification == len(changed)
    _check_alternative_draw(runtime, selection, binding, proposed, digest, witness)
    if expected.get("check_rejections"):
        for changes, error in (
            ({"revision": 1}, "SAVED_ENTRY_NEW_TIMING_REVISION_REQUIRED"),
            ({"announcement_before_play_weeks": 8}, "SAVED_ENTRY_TIMING_CHANGE_OUTSIDE_REFERENCES"),
            ({"main_ranking_publication_before_play_weeks": 5}, "SAVED_ENTRY_MAIN_REFERENCE_CHANGED"),
            ({"qualification_ranking_publication_before_play_weeks": 4}, "SAVED_ENTRY_QUALIFICATION_REFERENCE_UNCHANGED"),
            ({"qualification_ranking_publication_before_play_weeks": 2}, "SAVED_ENTRY_REFERENCE_CUTOFF_UNAVAILABLE"),
        ):
            with pytest.raises(ValueError, match=error):
                compare_saved_qualification_ranking_reference(
                    runtime, selection, binding, proposed=proposed.model_copy(update=changes),
                    ranking_policy_sha256=digest,
                )
    main_label = f"S{main.week.season_index+1}W{main.week.week}"
    qualification_label = f"S{qualification.week.season_index+1}W{qualification.week.week}"
    print(f"W52 separate Q publication saved_main={main_label} proposed_Q={qualification_label} "
          f"changed_Q_field_ranks={proof.ranked_position_changes_in_saved_qualification}", flush=True)


def _announcements(runtime, selection, cuts):
    import pytest
    from beta_engine.domain.calendar.prestart_week import entry_position
    from beta_engine.experiment_gen2.ordinary_template_notices import saved_template_announcements

    for ordinal, expected in cuts:
        when = entry_position(runtime.clock, ordinal)
        assert saved_template_announcements(runtime, selection, as_of=when) == tuple(expected)
    with pytest.raises(ValueError, match="TEMPLATE_NOTICE_INVALID_CUT"):
        future = entry_position(runtime.clock, runtime.signed.week.ordinal + 1)
        saved_template_announcements(runtime, selection, as_of=future)
    with pytest.raises(ValueError, match="SAVED_TEMPLATE_VERSION_MISMATCH"):
        changed = selection.model_copy(update={"revision": selection.revision + 1})
        saved_template_announcements(runtime, changed, as_of=runtime.signed.week)
    print(f"W52 saved notice cuts={len(cuts)} future and foreign revision rejected", flush=True)


def _match_details(runtime, matches):
    ids = tuple(matches)
    for start in range(0, len(ids), 64):
        group = ids[start:start + 64]
        started = perf_counter()
        batch = runtime.grouped_match_details(group, named_only=False)
        if len(ids) <= 64:
            assert batch == runtime.match_details(group)
        print(f"W52 cold batch offset={start} matches={len(group)} elapsed={perf_counter()-started:.3f}s",
              flush=True)
        assert tuple(match.match_id for match in batch) == group
        for match in batch:
            yield match, matches[match.match_id]


def _check_entry_pages(runtime, expected, live):
    from beta_engine.api.gen2_saved_entries import ShownEditions, published_entries
    from beta_engine.experiment_gen2.native_entry_portfolio import inspect_saved_entries, is_public

    specs = runtime.native_qmain.editions
    assert len(specs) == len(expected) == 2
    for index in (1, 0):
        spec = specs[index]
        assert spec.edition_id == expected[index]["edition_id"]
        assert is_public(runtime, spec)
        page = inspect_saved_entries(runtime, include_applications=True, editions=(spec,))
        assert page.public["edition_lists"] == [expected[index]]
    empty = inspect_saved_entries(runtime, include_applications=True, editions=())
    assert empty.public["edition_lists"] == []
    # Only live cutoffs have a command and a position on the Run calendar.
    shown = ShownEditions(runtime)
    assert [row["edition_id"] for row in shown[:]] == live
    assert shown[:] == published_entries(runtime)[0]
    assert published_entries(runtime, specs[0].edition_id) == ([], None)


def inspect(path, run, owner, pointer, request):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
    from beta_engine.experiment_gen2.ordinary_template_package import (
        NativeTemplatePackage, verify_saved_template_selection,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    started = perf_counter()
    with (
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, owner, pointer=pointer)) as runtime,
    ):
        # A Fork advances a separate pointer over the same sporting owner.
        assert (runtime.branch_id, runtime.pointer_id) == (owner, pointer)
        assert runtime.head_id == request["revision"]
        print(f"W52 cold open elapsed={perf_counter()-started:.3f}s", flush=True)
        started = perf_counter()
        packages = load_saved_run_package_state(runtime.payload, run_id=run, branch_id=runtime.branch_id)
        selection = NativeTemplatePackage.model_validate_json(request["selection"])
        verify_saved_template_selection(selection, packages)
        if "pages" in request:
            _check_entry_pages(runtime, request["pages"], request["live"])
        if "compare_pointer" in request:
            with closing(L5Runtime.open(store, run, owner, pointer=request["compare_pointer"])) as other:
                ids = tuple(request["matches"])
                left = {row.match_id: row.result for row in runtime.match_details(ids)}
                right = {row.match_id: row.result for row in other.match_details(ids)}
                assert set(left) == set(ids) and left == right
        if "notice_cuts" in request:
            _announcements(runtime, selection, request["notice_cuts"])
        if "archive_expectation" in request:
            eid, archived = request["archive_expectation"]
            assert runtime.closed_has("ed:" + eid) is archived
            authority = runtime.history_edition(eid)
            assert authority is not None and authority.result_confirmed
        for recorded in request["bindings"]:
            _publication(runtime, selection, recorded)
        if "phase_draw" in request:
            from tests.api.test_gen2_phase_publications import check_saved_phase
            check_saved_phase(runtime, selection, request["phase_draw"])
        if "seed_review" in request:
            recorded, = request["bindings"]
            _qualification_seed_review(runtime, selection, recorded, request["seed_review"])
        if "qualification_ranking_review" in request:
            _qualification_ranking_review(runtime, selection, request["qualification_ranking_review"])
        print(f"W52 cold package and rankings elapsed={perf_counter()-started:.3f}s", flush=True)
        for match, (count, winner, best_of) in _match_details(runtime, request["matches"]):
            context = match.input_context
            assert (context.best_of, context.games_to, context.win_by) == (best_of, 11, 2)
            result = match.result
            assert result.timeline_log and result.stamina_log
            assert len(result.rally_log.events) > 0
            assert result.winner_player_id in (result.player_a_id, result.player_b_id)
            if count is not None:
                assert len(result.rally_log.events) == count
                assert result.winner_player_id == winner
        started = perf_counter()
    print(f"W52 cold close elapsed={perf_counter()-started:.3f}s", flush=True)


def _check_opening(case, directory):
    from pathlib import Path
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    if case == "single-root":
        from tests.api.test_gen2_ordinary_template_carry import _check_archived_root as check
    elif case == "joint-root":
        from tests.api.test_gen2_ordinary_template_joint_carry import _check_joint_root as check
    elif case == "preview":
        from tests.api.test_gen2_ordinary_template_w1_play import _check_preview as check
    else:
        raise ValueError("Unknown opening check")
    check(Path(directory))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        _check_opening(*sys.argv[1:])
    else:
        inspect(*sys.argv[1:], json.load(sys.stdin))
