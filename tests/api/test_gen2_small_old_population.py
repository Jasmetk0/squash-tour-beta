"""A career whose population shrinks or ages stops or goes on visibly, and never loses Saved history.

The long FAX careers ended this way: in season 14 through a retired player in the Finals,
see test_gen2_finals_retired_player.py, and in season 19 through too few applicants for a
fixed wild card position. No rule for the missing wild card is decided yet, so the engine
must refuse the draw and leave everything as it was.
"""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import GeneralConfiguredQMainGeometry
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_portfolio_general_geometry import general_document
from tests.api.test_gen2_native_portfolio_reviewed_q_wc import q_document
from tests.support import gen2_early_retirement
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer

SHAPE = GeneralConfiguredQMainGeometry(main_entrants=24, qualification_entrants=16, qualifier_spots=4)
PLAYERS = SHAPE.population + 4
DRAW_WEEK = 8


def everyone_applies(positions=None):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    raw = general_document(clock, SHAPE, multi_week=True).model_dump(mode="json")
    raw["entities"][0]["payload"]["tuning"]["baseline_bias"] = 20
    document = CanonicalPackageDocument.model_validate(raw)
    return document if positions is None else q_document(document, positions, positions=True)


def small_career(tmp_path, document, *, seed, create=run_cli):
    """A few young players have not turned pro, so the applicants just fill the draw or miss it."""
    source, path = tmp_path / "source.json", tmp_path / "career.sqlite"
    source.write_text(document.model_dump_json(), encoding="utf-8")
    args = ("create", path, "--edition-package", source, "--name", "Small population",
            "--world", "official_fax_world", "--players", PLAYERS, "--seed", seed,
            "--year", 2030, "--weeks", 61, "--offset", 37, "--seasons", 2)
    return NativeCareer(path, create(*args, "--confirm", create(*args)["preview_fingerprint"]))


def play_until_the_draw(tour):
    for week in range(1, DRAW_WEEK):
        finish_due(tour, week)
        tour.step("transition", f"open-w{week + 1}")
        tour.save()
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    return due


@pytest.mark.pr_critical
def test_a_wild_card_position_nobody_holds_stops_the_draw_and_keeps_the_career(tmp_path):
    beyond = SHAPE.qualification_entrants + 1
    career = small_career(tmp_path, everyone_applies([13, 14, 15, beyond]), seed=802)
    with career.serve() as tour:
        due = play_until_the_draw(tour)
        stopped = tour.view()
        refused = tour.review("resolve-live-entry", due["command_id"], data=due["data"], expected=409)
        assert "outside the actual frozen field" in str(refused)
        tour.review("transition", "cannot-skip-the-draw", expected=409)
        assert tour.view() == stopped and stopped["saved"]
        earlier = tour.lineage()["saved_revisions"][1]["revision_id"]
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == stopped["saved_head_revision_id"]
        assert reopened["pending_auto_entry"] == due
        tour.review("resolve-live-entry", due["command_id"], data=due["data"], expected=409)
        # The way back stays open and leads to the same place.
        tour.restore(earlier)
        while (week := tour.view()["state"]["week"]["week"]) < DRAW_WEEK:
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}-again")
            tour.save()
        assert tour.view()["pending_auto_entry"]["stage"] == "draw"
        head = tour.view()["saved_head_revision_id"]
    assert career.audit()["head"] == head


@pytest.mark.pr_critical
def test_an_old_population_below_the_draw_size_cancels_the_edition_and_the_career_goes_on(tmp_path):
    career = small_career(tmp_path, everyone_applies(), seed=1, create=gen2_early_retirement.create)
    with career.serve() as tour:
        due = play_until_the_draw(tour)
        ready = tour.view()
        before = ready["saved_head_revision_id"]
        assert [player for player in ready["players"] if player["status"] == "retired"]
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert receipt["entry"]["outcome"] == "insufficient_applications"
        cancelled = tour.save()
        assert not cancelled["next_slot"]
        for week in range(DRAW_WEEK, DRAW_WEEK + 3):
            finish_due(tour, week)
            tour.step("transition", f"without-the-edition-{week + 1}")
            played = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == played["saved_head_revision_id"]
    career.fork(branch="after-the-cancelled-edition", revision="fork-after-the-cancelled-edition")
    with career.serve(branch="after-the-cancelled-edition") as tour:
        finish_due(tour, DRAW_WEEK + 3)
        tour.step("transition", "the-fork-goes-on")
        forked = tour.save()["saved_head_revision_id"]
    assert career.audit(branch="after-the-cancelled-edition")["head"] == forked
    with career.serve() as tour:
        tour.restore(before)
        finish_due(tour, DRAW_WEEK)
        head = tour.view()["saved_head_revision_id"]
    assert career.audit()["head"] == head
