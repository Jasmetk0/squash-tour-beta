"""Review a real frozen Main slot, keep the Saved original playable."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from tests.api.test_gen2_ordinary_template_best_n import _play_segment
from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _play, _request, _selection, _source


def _case(year_length):
    from beta_engine.domain.calendar.run_calendar import RunCalendar

    clock = CLOCK if year_length == 52 else RunCalendar.fax_default(start_year=CLOCK.start_year, season_count=2)
    return _request(_selection(_source(clock, SMALL, season=1)), clock=clock)


def _probe(career, width, view, step, pointer=None):
    data = view["state"]["editions"][0]["canonical_binding"]
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_ordinary_walkover", str(career.database),
         career.run, career.source, pointer or career.source, view["saved_head_revision_id"], str(width), step],
        input=json.dumps(data), text=True, capture_output=True, timeout=100,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.pr_critical
def test_saved_walkover_binds_the_run_calendar_and_physical_slot():
    from types import SimpleNamespace

    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.calendar.run_week_position import RunWeekPosition
    from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
    from beta_engine.experiment_gen2.ordinary_walkover import _check_frozen_position

    def slot(clock, number=1, week=2):
        date = RunWeekPosition(calendar=clock, season_index=0, week=week)
        return SimpleNamespace(week=date, number=number)

    schedule = KnockoutRunSchedule.on_one_week(week=slot(CLOCK).week, main=(1,), qualification=())
    position, = schedule.main
    _check_frozen_position(schedule, position, slot(CLOCK))
    _check_frozen_position(schedule, position, slot(CLOCK.extend_to(CLOCK.season_count + 1)))
    foreign = RunCalendar.fax_default(start_year=CLOCK.start_year, season_count=CLOCK.season_count)
    assert slot(foreign).week.ordinal == position.week.ordinal
    with pytest.raises(ValueError, match="only extend"):
        _check_frozen_position(schedule, position, slot(foreign))
    for other in (slot(CLOCK, True), slot(CLOCK, 1.0), slot(CLOCK, 2), slot(CLOCK, week=3)):
        with pytest.raises(ValueError, match="WO_FROZEN_POSITION_MISMATCH"):
            _check_frozen_position(schedule, position, other)
    with pytest.raises(ValueError, match="WO_FROZEN_POSITION_MISMATCH"):
        _check_frozen_position(schedule, None, slot(CLOCK))


@pytest.mark.pr_critical
def test_saved_walkover_requires_the_exact_prior_field_across_batches():
    from types import SimpleNamespace as Row

    from beta_engine.experiment_gen2.ordinary_walkover import _prior

    week = Row(ordinal=4)
    earlier = Row(ordinal=3)
    ids = tuple(f"m-{i}" for i in range(65))
    positions = {mid: Row(week=earlier, slot=1) for mid in ids}
    positions.update(current=Row(week=week, slot=2), future=Row(week=week, slot=3))
    batches = []

    def read(requested):
        batches.append(requested)
        return [Row(match_id=mid, week=earlier) for mid in requested]

    runtime = Row(match_details=read)
    assert tuple(m.match_id for m in _prior(runtime, positions, week, 2)) == ids
    assert batches == [ids[:64], ids[64:]]

    def missing(requested):
        raise KeyError(requested[0])

    for bad in (missing, lambda group: [], lambda group: [Row(match_id=mid, week=week) for mid in group]):
        runtime.match_details = bad
        with pytest.raises(ValueError, match="WO_PRIOR_POSITION_MISMATCH"):
            _prior(runtime, positions, week, 2)


@pytest.mark.pr_critical
def test_saved_walkover_needs_one_ready_main_match_with_the_frozen_opponents():
    from types import SimpleNamespace as Row

    from beta_engine.experiment_gen2.ordinary_walkover import _require_main_feeders

    players = ("a", "b")
    ready = Row(match_id="final", draw_type="main", player_ids=players)
    other = Row(match_id="other", draw_type="main", player_ids=players)
    _require_main_feeders(Row(ready_matches=(other, ready)), "final", players)
    wrong = Row(match_id="final", draw_type="main", player_ids=players[::-1])
    qualification = Row(match_id="final", draw_type="qualification", player_ids=players)
    for rows in ((), (other,), (ready, ready), (wrong,), (qualification,)):
        with pytest.raises(ValueError, match="WO_REQUIRES_MAIN_FEEDERS"):
            _require_main_feeders(Row(ready_matches=rows), "final", players)


@pytest.mark.pr_critical
@pytest.mark.parametrize("concurrent", [False, True])
def test_walkover_does_not_publish_a_review_if_an_unsaved_change_appears(tmp_path, monkeypatch, concurrent):
    import sqlite3
    from types import SimpleNamespace as Row

    from beta_engine.experiment_gen2 import ordinary_walkover as wo

    draw = Row(event_id="edition")
    edition = Row(canonical_binding="binding", draw=draw)
    path = tmp_path / "drafts.sqlite"
    with closing(sqlite3.connect(path, isolation_level=None)) as reader, closing(
        sqlite3.connect(path, isolation_level=None),
    ) as writer:
        writer.execute("CREATE TABLE l5_drafts (branch_id TEXT NOT NULL)")
        # An unrelated local pointer, even with the Run's original sporting
        # Branch ID, does not make this Fork's Saved position dirty.
        writer.execute("INSERT INTO l5_drafts VALUES (?)", ("sporting",))
        runtime = Row(
            head_id="revision", head_root="root", pending=[], sink=Row(pending=[]),
            pointer_id="fork", branch_id="sporting", _replay=False, _replaying_draft=False,
            store=Row(db=reader, assert_same_file=lambda: None), _check_head=lambda: None,
            history_edition=lambda eid: edition,
        )

        def resolve(rt, *args):
            if concurrent:
                writer.execute("INSERT INTO l5_drafts VALUES (?)", (rt.pointer_id,))
            else:
                rt.pending.append("local operation")
            return object()

        monkeypatch.setattr(wo, "verify_saved_template_draw", lambda *args, **kwargs: Row(draw=draw))
        monkeypatch.setattr(wo, "_resolve", resolve)
        with pytest.raises(ValueError, match="WO_REQUIRES_CLEAN_HEAD"):
            wo.preview_saved_walkover(
                runtime, None, "binding", ranking_policy_sha256="a" * 64, revision="revision",
                match_id="final", withdrawn="player",
            )
        assert runtime.pending == ([] if concurrent else ["local operation"])
        count, = reader.execute("SELECT COUNT(*) FROM l5_drafts WHERE branch_id='fork'").fetchone()
        assert count == int(concurrent)


@pytest.mark.smoke
@pytest.mark.parametrize("width", (52, 61))
def test_saved_main_walkover_and_original_played_control(tmp_path, width):
    request = _case(width)
    career = _create(tmp_path, request)
    end = _play_segment(career, request, 1, width+10, career.root)
    assert len(end["matches"]) == 6
    schedule = request.editions[0].source.schedule.main
    with career.serve() as tour:
        opening = tour.view()
        _play(tour, schedule[:1])
        semi = tour.view()
        _play(tour, schedule[1:2])
        final = tour.view()
    branch = "wo-review"
    career.fork(branch=branch, revision="wo-review-root")
    terminal = _probe(career, width, final, "final")
    with career.serve(branch=branch) as tour:
        tour.restore(opening["saved_head_revision_id"])
        before = tour.view()
    assert _probe(career, width, before, "opening", branch) == {"replacement_open": True}
    with career.serve(branch=branch) as tour:
        tour.restore(semi["saved_head_revision_id"])
        restored = tour.view()
    assert _probe(career, width, restored, "semi", branch)["scoreline"] == "W/O"
    assert _probe(career, width, final, "final") == terminal
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        played, = _play(tour, schedule[-1:])
        assert played == [terminal["match_id"]]
        last = tour.view()
    assert career.audit()["head"] == last["saved_head_revision_id"]
    assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
    print(f"S2W10 W{width} final W/O reviewed, original final played, restored earlier slots audited", flush=True)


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
        assert wo.week.ordinal == int(width)+9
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
    assert len(preview.awards) == 12
    champion, = (a for a in preview.awards if a.player_id == wo.winner_player_id)
    assert champion.ranking_points_awarded - (champion.qualification_points_awarded or 0) == 100
    assert sum(p.wins for p in result.players) == sum(p.losses for p in result.players) == 10
    assert sum(p.walkovers_received for p in result.players) == 1
    assert sum(p.byes_received for p in result.players) == 2
    assert sum(m.scoreline == "W/O" for m in result.matches) == 1
    assert next(p for p in result.players if p.player_id == wo.withdrawn_player_id).retired_or_walkover_loss


if __name__ == "__main__":
    print(json.dumps(_inspect(*sys.argv[1:])))
