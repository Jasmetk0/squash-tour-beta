"""Actual signed W52 automatic Entry, no hand-selected or patched participants."""
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_auto_entry import SCHEMA, reviewed_package
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_reviewed_campaign import advance_to

EDITION = "synthetic-automatic-entry"


def create_auto(tmp_path, population=72):
    scenario = NativeScenario(population=population)
    source = tmp_path / "source.json"
    source.write_text(reviewed_package(RunCalendar.from_metadata(scenario.calendar)).model_dump_json())
    path = tmp_path / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", population, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    review = run_cli(*args)
    return NativeCareer(path, run_cli(*args, "--confirm", review["preview_fingerprint"]))


def auto(tour, stage, *, expected=200, **extra):
    return tour.review("resolve-live-entry", f"native-entry:{EDITION}:{stage}",
                       data={"schema_version": SCHEMA, "edition_id": EDITION, "stage": stage, **extra},
                       expected=expected)


def test_real_automatic_entry_draw_play_reopen_and_replay(tmp_path):
    career = create_auto(tmp_path)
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
        for n in range(1, 5):
            tour.step("next-slot", f"auto-play-{n}")
            tour.save()
        tour.step("confirm-result", "confirm-auto", edition_id=EDITION)
        tour.save()
        published = advance_to(tour, 0, 8)
        row = published["edition_evidence"][EDITION]
        assert len(row["matches"]) == 6 and all(item["rally_count"] for item in row["matches"])
        assert len(row["results"]) == 7
        assert sum(len([r for r in p["counted_results"] if r["edition_id"] == EDITION])
                   for p in published["state"]["rankings"][-1]["rows"]) == 7
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]
