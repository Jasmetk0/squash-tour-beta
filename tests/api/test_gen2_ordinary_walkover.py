"""Review a real frozen Main slot, keep the Saved original playable."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_ordinary_template_best_n import _play_segment
from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _play, _request, _selection, _source


def _case(year_length):
    from tests.api.test_gen2_seeded_phase_publications import _layered

    assert year_length == 52
    return _layered((96, 84, 0, 12, 4, 32, 12, 128, 4))


def _probe(career, width, view, step, pointer=None):
    data = view["state"]["editions"][0]["canonical_binding"]
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_ordinary_walkover", str(career.database),
         career.run, career.source, pointer or career.source, view["saved_head_revision_id"], str(width), step],
        input=json.dumps(data), text=True, capture_output=True, timeout=100,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.smoke
def test_combined_large_field(tmp_path):
    request = _case(52)
    career = _create(tmp_path, request, players=288)
    end = _play_segment(career, request, 1, 10, career.root)
    assert len(end["matches"]) == 36
    print("Q48 played 36 matches", flush=True)
    schedule = request.editions[0].source.schedule.main
    with career.serve() as tour:
        opening = tour.view()
        inputs = opening["state"]["editions"][0]["canonical_binding"]["draw_input"]
        assert inputs["qualification_seed_count"] == 24 and inputs["main_seed_count"] == 32
        assert inputs["schema_version"] == "tournament_draw_input_authority.v14"
        played = _play(tour, schedule[:-1])
        assert sum(map(len, played)) == 94
        final = tour.view()
    print("Main 96 played through SF", flush=True)
    terminal = _probe(career, 52, final, "final")
    assert terminal["scoreline"] == "W/O"
    branch = "wo-review"
    career.fork(branch=branch, revision="wo-review-root")
    with career.serve(branch=branch) as tour:
        tour.restore(opening["saved_head_revision_id"])
        before = tour.view()
    assert _probe(career, 52, before, "opening", branch) == {"replacement_open": True}
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        played, = _play(tour, schedule[-1:])
        assert played == [terminal["match_id"]]
        last = tour.view()
    assert career.audit()["head"] == last["saved_head_revision_id"]
    assert career.audit(branch=branch)["head"] == before["saved_head_revision_id"]
    print("W52 M96 Q48 131 real matches, frozen W/O projected 130 competitive matches and 132 awards", flush=True)


def _inspect(path, run, owner, pointer, revision, width, step):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_walkover import preview_saved_walkover, RunWalkover
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    binding = NativeCanonicalDrawBinding.model_validate_json(sys.stdin.read())
    digest = canonical_hash(OfficialRankingPolicy(policy_id="native-tour.initial.v1").model_dump(mode="json"))
    request = _case(int(width))
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, owner, pointer=pointer)) as rt:
        assert rt.head_id == revision
        before = rt.tour_view()
        slot = slot_inspection(rt.state, rt.cp)
        match = slot["matches"][0]
        participants = (match["player_a_id"], match["player_b_id"])

        def review(pid, rev=revision):
            return preview_saved_walkover(
                rt, request, binding, revision=rev, match_id=match["match_id"],
                withdrawn=pid, ranking_policy_sha256=digest,
            )

        if step == "opening":
            with pytest.raises(ValueError, match="WO_CHECK_REPLACEMENTS_FIRST"):
                review(participants[0])
            assert rt.tour_view() == before
            return {"replacement_open": True}
        with pytest.raises(ValueError, match="WO_NOT_A_PARTICIPANT"):
            review("foreign")
        with pytest.raises(ValueError, match="WO_STALE_OR_UNSPECIFIED"):
            review(participants[0], "stale")
        if step == "semi":
            seeds = set(binding.draw_input.main_seed_player_ids)
            seed, = seeds.intersection(participants)
            with pytest.raises(ValueError, match="WO_CHECK_REPLACEMENTS_FIRST"):
                review(seed)
            chosen, = set(participants) - seeds
        else:
            chosen = participants[0]
        preview = review(chosen)
        wo = preview.authority
        assert RunWalkover.model_validate_json(wo.model_dump_json()) == wo
        assert wo.week.ordinal == 9
        assert wo.winner_player_id in participants and wo.winner_player_id != chosen
        assert wo.result.scoreline == "W/O" and not hasattr(wo.result, "rally_log")
        assert rt.match_detail(wo.source_real_match_id).result.winner_player_id == chosen
        if step == "final":
            _check_final(preview)
        else:
            assert preview.outcome is None and not preview.awards
        assert rt.tour_view() == before and not rt.pending
        return wo.result.model_dump(mode="json")


def _check_final(preview):
    result, wo = preview.outcome, preview.authority
    assert (result.champion_player_id, result.finalist_player_id) == (wo.winner_player_id, wo.withdrawn_player_id)
    assert len(preview.awards) == 132
    champion, = (a for a in preview.awards if a.player_id == wo.winner_player_id)
    assert champion.ranking_points_awarded - (champion.qualification_points_awarded or 0) == 100
    assert sum(p.wins for p in result.players) == sum(p.losses for p in result.players) == 130
    assert sum(p.walkovers_received for p in result.players) == 1
    assert sum(p.byes_received for p in result.players) == 32
    assert sum(m.scoreline == "W/O" for m in result.matches) == 1
    assert next(p for p in result.players if p.player_id == wo.withdrawn_player_id).retired_or_walkover_loss


if __name__ == "__main__":
    print(json.dumps(_inspect(*sys.argv[1:])))
