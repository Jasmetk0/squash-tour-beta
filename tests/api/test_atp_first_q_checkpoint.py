"""Stop at the first Slam publication. Verify all three copies and Replay from root."""
import json

import pytest


@pytest.mark.smoke
def test_reopen_after_first_full_qualification(tmp_path):
    from tests.support.ordinary_campaign_stage import (
        _campaign, _copy_checkpoint, _first_draw, advance, preflight,
    )
    a, b, c, check = [tmp_path / name for name in ("open", "draw", "q", "cold")]
    assert advance(a)["week"] == 2
    assert advance(b, previous=a)["week"] == 9
    previous = (b / "checkpoint.json").read_bytes()
    report = advance(c, previous=b)
    assert report["week"] == 10 and report["matches"] == 112 and not report["root_replay"]
    assert previous == (b / "checkpoint.json").read_bytes()
    plan = preflight(_campaign())
    check.mkdir()
    clone, record, index = _copy_checkpoint(c, check, plan)
    assert plan["matches"][index] == 127
    with clone.serve(startup_timeout=120) as tour:
        view = tour.view()
    assert view["saved_head_revision_id"] == report["head"]
    assert view["tour_fingerprint"] == record["tour_fingerprint"]
    proof = json.loads(previous)["first_draw"]
    eid = plan["first"]
    assert proof == record["first_draw"]
    assert _first_draw(view, eid, proof["ranking"]) == proof["draw_input"]
    # The edition-level result projection is populated only after confirmation.
    # Inspect the Saved match records in their actual signed slot order instead.
    import subprocess
    import sys
    subprocess.run([sys.executable, "-m", "tests.api.test_atp_first_q_checkpoint", str(c), str(check)],
                   check=True, timeout=120)
    print("S1W10 copied, first Draw unchanged", "seconds=", report["seconds"], "bytes=", report["database_bytes"])

    from time import perf_counter
    from tests.api.test_gen2_ordinary_template_best_n import _replay_from_root
    from tests.api.test_gen2_ordinary_template_large_campaign import _expected_points, _check_ranked_points

    q_before = (c / "checkpoint.json").read_bytes()
    target = tmp_path / "main"
    main = advance(target, previous=c)
    assert (c / "checkpoint.json").read_bytes() == q_before
    assert main["week"] == 11 and main["matches"] == 239 and not main["root_replay"]
    copy = tmp_path / "published"
    copy.mkdir()
    latest, full, next_index = _copy_checkpoint(target, copy, plan)
    assert plan["matches"][next_index] == 248 and full["first_draw"] == proof
    assert full["matches"][:112] == record["matches"]
    with latest.serve(startup_timeout=120) as tour:
        published = tour.view()
    assert published["tour_fingerprint"] == full["tour_fingerprint"]
    assert published["saved_head_revision_id"] == main["head"]
    ranking = published["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": 0, "week": 11}
    first, = [e for e in _campaign().editions if e.source.edition_id == eid]
    evidence = published["edition_evidence"]
    expected = _expected_points([first], evidence, 10, set(full["matches"]))
    assert len(expected) == 240
    _check_ranked_points(ranking, expected)
    retired = {row["player_id"] for row in published["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == expected.keys() - retired
    rallies = sum(m["rally_count"] for m in evidence[eid]["matches"])
    print("S1W11 Q112 Main127 participants=240 ranking=verified rallies=", rallies,
          "Main seconds=", main["seconds"], "bytes=", main["database_bytes"], flush=True)
    started = perf_counter()
    _replay_from_root(latest, published, timeout=360)
    print("S1W11 Replay from root verified seconds=", perf_counter() - started, flush=True)


if __name__ == "__main__":
    import sys
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    configure_internal_runtime()
    from contextlib import closing
    from tests.support.ordinary_template_audit import _match_details
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from tests.support.gen2_native import NativeCareer
    from pathlib import Path
    directory = Path(sys.argv[1])
    record = json.loads((directory / "checkpoint.json").read_text(encoding="utf-8"))
    clone = NativeCareer(Path(sys.argv[2]) / "career.sqlite", record["opening"])
    eid = record["first_draw"]["edition"]
    matches = []
    with (closing(L5Store(str(clone.database), run_id=clone.run)) as store,
          closing(L5Runtime.open(store, clone.run, clone.source, pointer=clone.source)) as runtime):
        assert runtime.head_id == record["head"]
        row, = [r for r in runtime.state.editions if r.edition.edition_id == eid]
        binding = row.canonical_binding.model_dump(mode="json")
        for match, _ in _match_details(runtime, dict.fromkeys(record["matches"])):
            result = match.result
            assert result.timeline_log and result.stamina_log and result.rally_log.events
            assert result.winner_player_id in (result.player_a_id, result.player_b_id)
            matches.append(dict(match_id=match.match_id, player_a_id=result.player_a_id,
                                player_b_id=result.player_b_id, winner_player_id=result.winner_player_id,
                                rally_count=len(result.rally_log.events)))
    assert len(matches) == 112 and {m["match_id"] for m in matches} == set(record["matches"])
    active = set(binding["draw_input"]["qualification_player_ids"])
    offset = 0
    for count in (64, 32, 16):
        block = matches[offset:offset+count]
        offset += count
        assert len(block) == count and all(m["rally_count"] > 0 for m in block)
        assert {m[k] for m in block for k in ("player_a_id", "player_b_id")} == active
        active = {m["winner_player_id"] for m in block}
        assert len(active) == count
    print("S1W10 Q128 entrants=128 matches=112 qualified=16 cold=ok",
          "rallies=", sum(m["rally_count"] for m in matches))
