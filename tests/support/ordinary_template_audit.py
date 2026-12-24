"""Child process for inspecting the Saved package and native match records."""
from contextlib import closing
import json
import sys
from time import perf_counter


def _publication(runtime, selection, raw):
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_publication

    binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
    # Synthetic expected component must be independent of Saved state.
    policy = OfficialRankingPolicy(policy_id="native-tour.initial.v1", best_n=15)
    digest = canonical_hash(policy.model_dump(mode="json"))
    result = verify_saved_template_publication(runtime, selection, binding, ranking_policy_sha256=digest)
    wrong = policy.model_copy(update={"best_n": 14})
    try:
        verify_saved_template_publication(
            runtime, selection, binding, ranking_policy_sha256=canonical_hash(wrong.model_dump(mode="json")),
        )
    except ValueError as error:
        assert str(error) == "SAVED_TEMPLATE_RANKING_POLICY_MISMATCH"
    else:
        raise AssertionError("A different Best N policy was accepted for the same ranking")
    assert result.ranking_snapshot_fingerprint == binding.draw_input.ranking_snapshot_fingerprint
    # Deliberately compare with a real later publication, never an invented ranking.
    later = runtime.ranking_at(result.ranking_week.ordinal + 1)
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
    print(f"Saved ranking ordinal={result.ranking_week.ordinal} Entry + Draw Best15 verified, Best14 and later rejected")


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
        for recorded in request["bindings"]:
            _publication(runtime, selection, recorded)
        if "seed_review" in request:
            recorded, = request["bindings"]
            _qualification_seed_review(runtime, selection, recorded, request["seed_review"])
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


if __name__ == "__main__":
    inspect(*sys.argv[1:], json.load(sys.stdin))
