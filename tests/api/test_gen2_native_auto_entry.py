"""Actual signed W52 automatic Entry, no hand-selected or patched participants."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_auto_entry import SCHEMA, reviewed_package
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import players_in
from tests.support.gen2_reviewed_campaign import advance_to

EDITION = "synthetic-automatic-entry"


def create_auto(tmp_path, population=72, *, main_entrants=4, development_rng=False):
    scenario = NativeScenario(population=population)
    source = tmp_path / "source.json"
    source.write_text(reviewed_package(RunCalendar.from_metadata(scenario.calendar), main_entrants=main_entrants).model_dump_json())
    path = tmp_path / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", population, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    if development_rng:
        args += ("--experimental-semantic-development-rng",)
    review = run_cli(*args)
    return NativeCareer(path, run_cli(*args, "--confirm", review["preview_fingerprint"]))


def auto(tour, stage, *, expected=200, **extra):
    return tour.review("resolve-live-entry", f"native-entry:{EDITION}:{stage}",
                       data={"schema_version": SCHEMA, "edition_id": EDITION, "stage": stage, **extra},
                       expected=expected)


@pytest.mark.parametrize(("main_entrants", "matches", "entrants"), [(4, 6, 7), (8, 9, 10)])
def test_real_automatic_entry_draw_play_reopen_and_replay(tmp_path, main_entrants, matches, entrants):
    career = create_auto(tmp_path, main_entrants=main_entrants)
    with career.serve() as tour:
        auto(tour, "main", expected=409)
        tour.review("transition", "cannot-skip", expected=409)
        auto(tour, "announce", expected=409, player_ids=["not-an-input"])
        announced = auto(tour, "announce")
        receipt = tour.execute(announced)
        assert tour.execute(announced) == receipt
        tour.save()
        public = advance_to(tour, 0, 2)
        assert public["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [EDITION]
        advance_to(tour, 0, 4)
        main = tour.execute(auto(tour, "main"))["entry"]
        tour.save()
        assert main["ranking_week"]["week"] == 4 and main["application_count"] >= 3
    with career.serve() as tour:
        advance_to(tour, 0, 5)
        q = tour.execute(auto(tour, "qualification"))["entry"]
        assert q["ranking"] == main["ranking"]
        tour.save()
        advance_to(tour, 0, 6)
        draw = tour.execute(auto(tour, "draw"))
        assert draw["entry"]["outcome"] == "drawn", draw["entry"]
        approved = draw["approved_field"]
        applications = {
            row["player_id"] for phase in (main, q) for row in phase["resolution"]["validations"]
        }
        assert set(approved["direct_main_player_ids"] + approved["qualification_player_ids"]) <= applications
        tour.save()
        advance_to(tour, 0, 7)
        q_final_ids, main_opening = None, None
        q_final_slot = 2 if main_entrants == 4 else 1
        for n in range(1, 5):
            if n == q_final_slot + 1:
                main_opening = players_in(tour.view()["next_slot"]["matches"])
            played = tour.step("next-slot", f"auto-play-{n}")
            if n == q_final_slot:
                q_final_ids = played["match_ids"]
            tour.save()
        tour.step("confirm-result", "confirm-auto", edition_id=EDITION)
        tour.save()
        published = advance_to(tour, 0, 8)
        row = published["edition_evidence"][EDITION]
        assert len(row["matches"]) == matches and all(item["rally_count"] for item in row["matches"])
        assert len(row["results"]) == entrants
        final_qualifiers = {m["winner_player_id"] for m in row["matches"] if m["match_id"] in q_final_ids}
        assert len(final_qualifiers) == (1 if main_entrants == 4 else 2)
        assert main_opening == set(approved["direct_main_player_ids"]) | final_qualifiers
        assert sum(len([r for r in p["counted_results"] if r["edition_id"] == EDITION])
                   for p in published["state"]["rankings"][-1]["rows"]) == entrants
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]


def test_insufficient_actual_applications_is_signed_without_fabricated_matches(tmp_path):
    career = create_auto(tmp_path, population=7)
    expected = {"edition_id": EDITION, "stage": "draw", "outcome": "insufficient_applications"}
    with career.serve() as tour:
        for week, stage in [(1, "announce"), (4, "main"), (5, "qualification"), (6, "draw")]:
            advance_to(tour, 0, week)
            result = tour.execute(auto(tour, stage))
            tour.save()
        assert result["entry"]["outcome"] == expected["outcome"]
        assert tour.view()["auto_entry_result"] == expected
        published = advance_to(tour, 0, 8)
        assert EDITION not in published["edition_evidence"]
        assert published["auto_entry_result"] == expected
    with career.serve() as tour:
        assert tour.view()["auto_entry_result"] == expected
    assert career.audit()["head"] == published["saved_head_revision_id"]
