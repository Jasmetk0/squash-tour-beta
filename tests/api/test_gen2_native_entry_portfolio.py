"""Generated W52: real simultaneous signed Entry, normal matches, restart/replay."""

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def entry_career(tmp_path, population=72, *, overlap=False):
    scenario = NativeScenario(population=population)
    source = tmp_path / "source.json"
    document = reviewed_package(RunCalendar.from_metadata(scenario.calendar)).model_dump(mode="json")
    if overlap:
        a, b = [item["payload"] for item in document["entities"]]
        for item in (a, b):
            item["tuning"].update(baseline_bias=20, main_quality_target=0.0, qualification_quality_target=0.0)
        b.update(draw_week=a["draw_week"], qualification_slots=a["qualification_slots"], main_slots=a["main_slots"])
    source.write_text(CanonicalPackageDocument.model_validate(document).model_dump_json())
    path = tmp_path / "career.sqlite"
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", population, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    review = run_cli(*args)
    return NativeCareer(path, run_cli(*args, "--confirm", review["preview_fingerprint"]))


def finish_due(tour, week):
    entries = []
    while due := tour.view().get("pending_auto_entry"):
        reviewed = tour.review("resolve-live-entry", due["command_id"], data=due["data"])
        before = tour.view()["entry_portfolio"]
        receipt = tour.execute(reviewed)
        assert tour.view()["entry_portfolio"] == before  # no partially applied decisions before Save
        assert tour.execute(reviewed) == receipt
        assert receipt["entry"]["week"] == week - 1
        entries.append(receipt["entry"])
        tour.save()
    return entries


def test_portfolio_real_multi_edition_public_notice_decisions_and_play(tmp_path):
    career = entry_career(tmp_path)
    editions = ("synthetic-portfolio-a", "synthetic-portfolio-b")
    results = {}
    with career.serve() as tour:
        assert tour.view()["entry_portfolio"]["edition_lists"] == []
        tour.review("transition", "cannot-skip", expected=409)
        tour.review("resolve-live-entry", "stock-fallback", data={"schema_version": "legacy"}, expected=409)
        for week in range(1, 6):
            results[week] = finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            saved = tour.save()
            if week == 1:
                assert saved["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == list(editions)
    with career.serve() as tour:
        for week in range(6, 9):
            results[week] = finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for slot in range(1, 9):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"match-slot-{slot}")
            tour.save()
        for edition in editions:
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            tour.save()
        tour.step("transition", "publish-w10")
        published = tour.save()
    for week in (3, 4, 5, 6):
        assert [r["ordinal"] for r in results[week]] == [1, 2]
    assert {r["edition_id"] for r in (results[7][0], results[8][0])} == set(editions)
    assert all(r["outcome"] == "drawn" for r in (results[7][0], results[8][0]))
    assert len({r["rankings"][editions[0]] for r in (*results[4], *results[5])}) == 1
    assert len({r["rankings"][editions[1]] for r in (*results[5], *results[6])}) == 1
    assert all(row["draw_outcome"] == "drawn" for row in published["entry_portfolio"]["edition_lists"])
    for row in published["entry_portfolio"]["edition_lists"]:
        assert all(set(app) == {"player_id", "origin", "status"} for app in row["applications"])
    for edition in editions:
        evidence = published["edition_evidence"][edition]
        assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
        assert len(evidence["results"]) == 7
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]



def test_simultaneous_conflicting_draws_do_not_choose_a_winner(tmp_path):
    career = entry_career(tmp_path, population=24, overlap=True)
    with career.serve() as tour:
        for week in range(1, 7):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        before = tour.view()
        due = before["pending_auto_entry"]
        assert due["stage"] == "draw"
        rejected = tour.review("resolve-live-entry", due["command_id"], data=due["data"], expected=409)
        assert "share potential match slots" in str(rejected)
        assert "No automatic priority or sanction" in str(rejected)
        after = tour.view()
        assert before["saved_head_revision_id"] == after["saved_head_revision_id"]
        assert all(row["draw_outcome"] is None for row in after["entry_portfolio"]["edition_lists"])
        assert after["saved"]
    with career.serve() as tour:
        assert tour.view()["pending_auto_entry"] == due
    assert career.audit()["head"] == before["saved_head_revision_id"]


def test_six_owned_editions_survive_the_exact_signed_origin_and_cold_open(tmp_path):
    from copy import deepcopy

    import pytest

    from beta_engine.experiment_gen2.native_creation import _read_edition_document

    scenario = NativeScenario(population=24)
    clock = RunCalendar.from_metadata(scenario.calendar)
    document = reviewed_package(clock).model_dump(mode="json")
    template = document["entities"][0]
    rows = []
    for index in range(25):
        row = deepcopy(template)
        edition_id = f"synthetic-large-origin-{index:02}"
        row["source_entity_id"] = edition_id
        row["payload"]["edition_id"] = edition_id
        rows.append(row)
    for count in (1, 25):
        candidate = CanonicalPackageDocument.model_validate({**document, "entities": rows[:count]})
        with pytest.raises(ValueError, match="two to twenty-four distinct owned Editions"):
            _read_edition_document(candidate.entities, clock, candidate.explicit_scope)
    candidate = CanonicalPackageDocument.model_validate({**document, "entities": rows[:6]})
    source, path = tmp_path / "owned.json", tmp_path / "career.sqlite"
    source.write_text(candidate.model_dump_json(), encoding="utf-8")
    args = ("create", path, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", 24, "--seed", 802,
            "--year", 2030, "--weeks", 52, "--offset", 1, "--seasons", 2)
    review = run_cli(*args)
    assert review["preview_only"] and not path.exists()
    career = NativeCareer(path, run_cli(*args, "--confirm", review["preview_fingerprint"]))
    with career.serve() as tour:
        assert tour.view()["entry_portfolio"]["edition_lists"] == []
        finish_due(tour, 1)
        tour.step("transition", "announce-six")
        saved = tour.save()
    expected = [item["source_entity_id"] for item in rows[:6]]
    assert saved["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == expected
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == saved["saved_head_revision_id"]
        assert [row["edition_id"] for row in cold["entry_portfolio"]["edition_lists"]] == expected
    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["steps"] == 2 and audit["head"] == saved["saved_head_revision_id"]
