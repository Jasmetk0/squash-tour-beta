"""Cold LL reconstruction under the original ranking, including on a restored Fork."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _create, _draw, _entry, _play, _request, _selection, _source,
)


def _selection_for_order():
    return _request(_selection(_source(CLOCK, SMALL)))


def _probe(career, view, *, branch=None):
    row, = view["state"]["editions"]
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_ordinary_lucky_losers", str(career.database),
         career.run, career.source, branch or career.source, view["saved_head_revision_id"]],
        input=json.dumps(row["canonical_binding"]), text=True, capture_output=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.smoke
def test_saved_order_requires_the_complete_played_qualification(tmp_path):
    request = _selection_for_order()
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _entry(tour)
        _draw(tour)
        tour.step("transition", "open-q")
        tour.save()
        first, last = request.editions[0].source.schedule.qualification
        _play(tour, (first,))
        partial = tour.view()
        _play(tour, (last,))
        complete = tour.view()
    proof = _probe(career, complete)
    assert [r["qualification_round_reached"] for r in proof["candidates"]] == [2, 2, 1, 1, 1, 1]
    branch = "ll-fork"
    career.fork(branch=branch, revision="ll-fork-root")
    with career.serve(branch=branch) as tour:
        fork = tour.view()
        tour.restore(partial["saved_head_revision_id"])
        restored = tour.view()
    assert _probe(career, restored, branch=branch) == {"incomplete": True}
    assert _probe(career, complete) == proof
    assert fork["tour_fingerprint"] == complete["tour_fingerprint"]
    assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
    assert career.audit()["head"] == complete["saved_head_revision_id"]


def _read(path, run, owner, pointer, revision):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.rankings.official import OfficialRankingPolicy
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_lucky_losers import saved_lucky_loser_order
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    binding = NativeCanonicalDrawBinding.model_validate_json(sys.stdin.read())
    digest = canonical_hash(OfficialRankingPolicy(policy_id="native-tour.initial.v1").model_dump(mode="json"))
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, owner, pointer=pointer)) as rt:
        assert rt.head_id == revision
        try:
            proof = saved_lucky_loser_order(rt, _selection_for_order(), binding, ranking_policy_sha256=digest)
        except ValueError as exc:
            if str(exc) != "LL_REQUIRES_ALL_PLAYED_QUALIFICATION_MATCHES":
                raise
            return {"incomplete": True}
        assert proof.tournament_ranking_authority_fingerprint == binding.draw_input.tournament_ranking_authority_fingerprint
        ranks = {r.player_id:r.rank for r in rt.ranking_at(4).rows}
        for row in proof.candidates:
            match = rt.match_detail(row.elimination_match_id).result
            assert row.player_id in {match.player_a_id, match.player_b_id} - {match.winner_player_id}
            assert row.tournament_ranking == ranks[row.player_id]
        assert rt.head_id == revision and not rt.pending
        return proof.model_dump(mode="json")


if __name__ == "__main__":
    print(json.dumps(_read(*sys.argv[1:])))
