"""Generated W52: real simultaneous signed Entry, normal matches, restart/replay."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def entry_career(tmp_path, population=72, *, overlap=False, concrete=False, overlap_final=False,
                 transfer=None, forecast_policy=None, initial_wc=None, entry_result=None):
    scenario = NativeScenario(population=population)
    source = tmp_path / "source.json"
    document = reviewed_package(
        RunCalendar.from_metadata(scenario.calendar), forecast_policy=forecast_policy,
    ).model_dump(mode="json")
    if initial_wc is not None:
        document["entities"][0]["payload"]["synthetic_initial_wild_cards"] = initial_wc
    if concrete:
        for entity in document["entities"]:
            entity["payload"]["availability_policy"] = "concrete-same-venue-slots.v1"
    if transfer is not None:
        a, b = [item["payload"] for item in document["entities"]]
        for item in (a, b):
            item["tuning"].update(baseline_bias=20, main_quality_target=0.0, qualification_quality_target=0.0)
        b["site_id"] = "generated-other-site"
        if transfer:
            b["reviewed_transfers"] = [{
                "from_edition_id": a["edition_id"], "from_site_id": a["site_id"], "to_site_id": b["site_id"],
                "after_position": [8, 4], "by_position": [8, 5],
            }]
    if overlap_final:
        a, b = [item["payload"] for item in document["entities"]]
        b.update(qualification_slots=[4, 5], main_slots=[6, 8])
        a.update(qualification_slots=[1, 2], main_slots=[3, 8])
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
    if entry_result is not None:
        args += ("--experimental-entry-result", entry_result)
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


@pytest.mark.pr_critical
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
    # Separate W52 native portfolio, not the FAX v0.3 acceptance adapter.
    # In W5 A is in Qualification and B reaches Main close simultaneously.
    from beta_engine.application.native_entry_portfolio_slot import resolve_origin_submissions
    from beta_engine.application.native_entry_validation import NativeEntryResolution
    from beta_engine.domain.tournaments.entry_portfolio import EntryPortfolioResult
    from beta_engine.experiment_gen2.ledger import u_text

    mixed = results[5]
    origins = {}
    for week in (3, 4, 5):
        for info in results[week]:
            resolution = NativeEntryResolution.model_validate_json(u_text(info["resolution"]))
            origins[resolution.slot.decision_position] = resolution
    mixed_decisions = [decision for info in mixed for decision in info["resolution"]["slot"]["decisions"]]
    assert {(d["event_id"], d["target"]) for d in mixed_decisions} == {
        (editions[0], "QUALIFICATION"), (editions[1], "MAIN"),
    }
    portfolio = EntryPortfolioResult.model_validate_json(u_text(mixed[-1]["portfolio_result"]))
    retained = tuple(app for app in portfolio.applications if app.status != "withdrawn")
    evidence = resolve_origin_submissions(retained, origins.get)
    retained_main = [app for app in retained if app.edition_id == editions[0] and app.origin == "main"]
    assert retained_main and all(app.origin_position[0] < 4 and app.status == "confirmed" for app in retained_main)
    assert any(app.edition_id == editions[0] and app.origin == "qualification" and app.status == "confirmed"
               for app in retained)
    assert all(row.decision_position == app.origin_position and row.entry_window == app.origin
               for row, app in zip(evidence, retained, strict=True))
    assert len({row.application_id for row in evidence}) == len(evidence)
    # Even a genuine old decision with the right player, edition and time
    # cannot authorize a different Run/Branch, including via the cache.
    cached_origins = {}
    assert resolve_origin_submissions(
        retained, origins.get, cache=cached_origins, scope=(career.run, career.source),
    ) == evidence
    with pytest.raises(ValueError, match="foreign Run or Branch"):
        resolve_origin_submissions(
            retained, origins.get, cache=cached_origins, scope=(career.run, "foreign-branch"),
        )
    with pytest.raises(ValueError, match="foreign original decision slot"):
        resolve_origin_submissions((retained_main[0],), lambda _: origins[(4, 2)])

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

    # Reuse the same genuine Played/Saved career instead of simulating a
    # second season for the diagnostic. A separate process opens its exact
    # head without Draft recovery and SQL query-only prevents writes.
    import json
    import subprocess
    import sys

    diagnostic_script = """
import json
import sys
from contextlib import closing
from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from beta_engine.experiment_gen2.saved_entry_opportunity import inspect_saved_initial_entry_opportunity

path, run, branch, *editions = sys.argv[1:]
with closing(L5Store(path, run_id=run)) as store:
    store.db.execute("PRAGMA query_only=ON")
    head = store.branch_head(run, branch)
    changes = store.db.total_changes
    with closing(L5Runtime.open(store, run, branch, recover=False)) as runtime:
        reports = [
            inspect_saved_initial_entry_opportunity(runtime, edition).model_dump(mode="json")
            for edition in editions
        ]
        assert (runtime.head_id, runtime.head_root) == tuple(head)
        assert not runtime.pending
    assert store.branch_head(run, branch) == head
    assert store.db.total_changes == changes
print(json.dumps(reports))
"""
    completed = subprocess.run(
        [sys.executable, "-c", diagnostic_script, str(career.database), career.run, career.source, *editions],
        check=True, capture_output=True, text=True, timeout=120,
    )
    reports = json.loads(completed.stdout)
    assert len(reports) == 2
    for report, info in zip(reports, (results[7][0], results[8][0]), strict=True):
        assert report["ranking_snapshot_fingerprint"] == info["ranking"]
        assert sum(row["initial_draw_place"] != "not_selected" for row in report["rows"]) == 7
        assert {row["initial_draw_place"] for row in report["rows"]} >= {"direct_main", "qualification"}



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
        admitted = _read_edition_document(candidate.entities, clock, candidate.explicit_scope)
        assert len(admitted.editions) == count
        from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio

        with pytest.raises(ValueError, match="nonempty, distinct owned Editions"):
            EntryPortfolio((admitted.editions[0], admitted.editions[0]))
    with pytest.raises(ValueError, match="nonempty, distinct owned Editions"):
        _read_edition_document((), clock, tuple(document["explicit_scope"]))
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


@pytest.mark.pr_critical
def test_concrete_same_venue_collision_keeps_both_draws_and_blocks_actual_slot(tmp_path):
    career = entry_career(tmp_path, population=24, overlap=True, concrete=True)
    with career.serve() as tour:
        warnings = []
        deadlines = []
        cuts = {}
        final_fields = {}
        for week in range(1, 9):
            for entry in finish_due(tour, week):
                warnings.extend(entry.get("commitment_review", []))
                cuts.update(entry.get("main_cutoff", {}))
                final_fields.update(entry.get("final_commitment_fields", {}))
                deadlines.extend((week, row) for row in entry.get("cutoff_attention", []))
            assert tour.view().get("entry_commitment_attention", []) == [
                row for seen_week, row in deadlines if week == seen_week
            ]
            assert "entry_commitment_attention" not in tour.view()["entry_portfolio"]
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        before = tour.view()
        assert set(cuts) == {"synthetic-portfolio-a", "synthetic-portfolio-b"}
        common = set(cuts["synthetic-portfolio-a"]["selected_main"]) & set(
            cuts["synthetic-portfolio-b"]["selected_main"]
        )
        assert common
        main = [(week, row["player_id"]) for week, row in deadlines if row["timing"] == "main_close"]
        final = [(week, row["player_id"]) for week, row in deadlines if row["timing"] == "final_commitment"]
        assert main == [(5, player) for player in sorted(common)]
        qualified = set.intersection(*(set((*row["selected_main"], *row["selected_qualification"]))
                                       for row in final_fields.values()))
        assert qualified > common  # finalist warning must not discard Q commitments
        assert final == [(6, player) for player in sorted(qualified)]
        assert all(row["reason"] == "potential_schedule_overlap" for _, row in deadlines)
        assert len(warnings) == 2  # both Draw receipts use the same pair facts
        assert warnings[0] == warnings[1]
        assert warnings[0]["kind"] == "potential_schedule_overlap"
        assert warnings[0]["players_in_both_fields"] > 0
        assert all(row["draw_outcome"] == "drawn" for row in before["entry_portfolio"]["edition_lists"])
        assert before["next_slot"]["conflicts"]
        rejected = tour.review("next-slot", "do-not-pick-an-edition", expected=409)
        assert "collides in" in str(rejected)
        for match_id in before["next_slot"]["conflicts"][0]["match_ids"]:
            rejected = tour.review("next-match", "do-not-pick-one:" + match_id,
                                   data={"match_id": match_id}, expected=409)
            assert "collides in" in str(rejected)
        after = tour.view()
        assert after["saved"] and after["saved_head_revision_id"] == before["saved_head_revision_id"]
        assert after["next_slot"] == before["next_slot"]
    with career.serve() as tour:
        assert tour.view()["next_slot"] == before["next_slot"]
    replay = career.audit()
    assert replay["anchor"] == "not-used" and replay["head"] == before["saved_head_revision_id"]


def test_potential_final_overlap_plays_if_only_one_actual_final_has_each_player(tmp_path):
    career = entry_career(tmp_path, overlap_final=True, concrete=True)
    with career.serve() as tour:
        notice = []
        for week in range(1, 9):
            for entry in finish_due(tour, week):
                notice.extend(entry.get("commitment_review", []))
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        assert notice and notice[0]["shared_planned_positions"] == [[8, 8]]
        played = 0
        while slot := tour.view().get("next_slot"):
            assert not slot["conflicts"], slot
            tour.step("next-slot", f"play-concrete-{slot['number']}")
            played += slot["remaining"]
            tour.save()
        assert played == 12
        for edition_id in ("synthetic-portfolio-a", "synthetic-portfolio-b"):
            tour.step("confirm-result", f"confirm-{edition_id}", edition_id=edition_id)
            tour.save()
        tour.step("transition", "publish-w10")
        saved = tour.save()
        assert sum(len(row["matches"]) for row in saved["edition_evidence"].values()) == 12
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == saved["saved_head_revision_id"]
    assert career.audit()["head"] == saved["saved_head_revision_id"]


def test_reviewed_directional_transfer_allows_real_disjoint_venue_play(tmp_path):
    career = entry_career(tmp_path, population=24, concrete=True, transfer=True)
    with career.serve() as tour:
        warnings = []
        for week in range(1, 9):
            for entry in finish_due(tour, week):
                assert not entry.get("cutoff_attention")
                warnings.extend(entry.get("commitment_review", []))
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        # At the first Draw the later field was not yet frozen, so only the
        # second Draw could judge the two actual fields.
        warning, = warnings
        assert warning["kind"] == "reviewed_separate_venue_transfer"
        assert warning["players_in_both_fields"] > 0
        assert warning["transfer"]["after_position"] == [8, 4]
        assert warning["transfer"]["by_position"] == [8, 5]
        for slot in range(1, 9):
            assert not tour.view()["next_slot"]["conflicts"]
            tour.step("next-slot", f"transfer-match-slot-{slot}")
            tour.save()
        for edition_id in ("synthetic-portfolio-a", "synthetic-portfolio-b"):
            tour.step("confirm-result", f"confirm-{edition_id}", edition_id=edition_id)
            tour.save()
        tour.step("transition", "publish-w10")
        final = tour.save()
        assert sum(len(row["matches"]) for row in final["edition_evidence"].values()) == 12
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
    assert career.audit()["head"] == final["saved_head_revision_id"]


def test_separated_slots_without_explicit_transfer_stop_and_preserve_first_draw(tmp_path):
    career = entry_career(tmp_path, population=24, concrete=True, transfer=False)
    with career.serve() as tour:
        all_notices = []
        for week in range(1, 8):
            for entry in finish_due(tour, week):
                all_notices.extend(entry.get("cutoff_attention", []))
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        assert all_notices and {row["reason"] for row in all_notices} == {"travel_unresolved"}
        before = tour.view()
        due = before["pending_auto_entry"]
        assert due["stage"] == "draw"
        rejected = tour.review("resolve-live-entry", due["command_id"], data=due["data"], expected=409)
        assert "lack reviewed movement availability" in str(rejected)
        assert tour.view()["saved_head_revision_id"] == before["saved_head_revision_id"]
    assert career.audit()["head"] == before["saved_head_revision_id"]
