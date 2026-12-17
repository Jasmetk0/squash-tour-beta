"""Private Edition Draft uses actual L5 HTTP, journal, Save, Fork, Restore and replay."""

import json
from contextlib import closing

import pytest

from tests.support.gen2_http import call
from tests.support.gen2_native_qmain import CompositionCase

DRAFT = {"edition_id": "synthetic-future-idea", "name": "Pražský rozpracovaný turnaj"}
KEY = "native_edition_drafts"


def draft_view(tour):
    return call("GET", tour.url + "/edition-drafts", 200)


def review(tour, command_id, draft, *, expected=200, position=None):
    command = {"command_id": command_id, "position": position or draft_view(tour)["position"], "draft": draft}
    return call("POST", tour.url + "/edition-drafts/preview", expected, command)


def apply(tour, preview, *, expected=201, **overrides):
    request = {
        "schema_version": "native_edition_draft_commit.v1",
        "command": preview["command"], "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True, **overrides,
    }
    return call("POST", tour.url + "/edition-drafts/execute", expected, request)


def header(career, rev):
    with closing(career.sqlite()) as db:
        return json.loads(db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (rev,)).fetchone()[0])


def play_state(view):
    return {key: view[key] for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "players")}


@pytest.mark.smoke
def test_native_private_draft_survives_restart_and_audit_without_entering_the_tour(tmp_path):
    case = CompositionCase("synthetic-existing-authority")
    career = case.create(tmp_path)
    root = header(career, career.root)
    assert KEY not in root["components"] and not root["steps"]
    with career.serve() as tour:
        empty = draft_view(tour)
        assert not empty["saved"] and not empty["working"]
        baseline = play_state(tour.view())
        review(tour, "not-owned", DRAFT, position={**empty["position"], "branch_id": "not-this-branch"}, expected=409)
        review(tour, "reserved", {**DRAFT, "edition_id": case.edition_id}, expected=409)
        reviewed = review(tour, "start-planning", DRAFT)
        assert draft_view(tour) == empty  # Preview is not an authoritative edit.
        assert reviewed["projection"]["lifecycle"] == "draft"
        assert reviewed["projection"]["public_stage"] == "hidden"
        assert set(reviewed["projection"]["blocked_operations"]) == {"schedule", "announce", "entries", "draw", "simulate"}
        apply(tour, reviewed, expected=422, explicit_confirmation=1)
        apply(tour, reviewed, expected=409, expected_preview_fingerprint="0" * 64)
        receipt = apply(tour, reviewed)
        assert apply(tour, reviewed) == receipt
        dirty = draft_view(tour)
        assert len(dirty["working"]) == 1 and not dirty["saved"]
        assert play_state(tour.view()) == baseline
        review(tour, "stale-tab", DRAFT, position=empty["position"], expected=409)

    with career.serve() as tour:
        assert draft_view(tour) == dirty
        assert apply(tour, reviewed) == receipt
        first = tour.save()
        saved_id = first["saved_head_revision_id"]
        persisted = draft_view(tour)
        assert persisted["saved"] == persisted["working"]
        assert play_state(first) == baseline
        assert header(career, saved_id)["tour_fingerprint"] == root["tour_fingerprint"]
        assert header(career, saved_id)["checkpoint_fingerprint"] == root["checkpoint_fingerprint"]
        draft_digest = header(career, saved_id)["components"][KEY]

    # Even before the first sporting command, an exact private Saved + Fork
    # prefix can be followed by genuine play on that independent branch.
    career.fork(branch="early-draft-fork", revision="fork-before-first-sport")
    with career.serve(branch="early-draft-fork") as branch:
        assert draft_view(branch)["saved"] == persisted["saved"]
        branch.step("transition", "first-week-on-fork")
        assert branch.save()["state"]["week"]["week"] == 2
    assert career.audit(branch="early-draft-fork")["steps"] == 2

    with career.serve() as tour:
        assert draft_view(tour) == persisted
        assert apply(tour, reviewed) == receipt
        # The internal Draft is not an authorized sporting object.
        tour.review("draw", "draw-private-draft", edition_id=DRAFT["edition_id"], expected=409)
        tour.review("create-edition", "use-private-draft", data={
            "schema_version": "native_qmain_adoption.v2", "edition_id": DRAFT["edition_id"], "player_ids": [],
        }, expected=409)
        tour.step("transition", "ordinary-week-continues")
        advanced = tour.save()
        assert advanced["state"]["week"]["week"] == 2
        assert not advanced["state"]["editions"]
        assert draft_view(tour)["saved"] == persisted["saved"]
        assert header(career, advanced["saved_head_revision_id"])["components"][KEY] == draft_digest

    career.fork(branch="edition-draft-fork", revision="fork-edition-draft-proof")
    with career.serve(branch="edition-draft-fork") as branch:
        assert draft_view(branch)["saved"] == persisted["saved"]
        apply(branch, reviewed, expected=409)  # inherited receipt cannot authorize cross-branch requests
        data = {**DRAFT, "name": "Samostatná větev", "point_table": {"champion": 0}}
        changed = review(branch, "fork-planning-edit", data)
        apply(branch, changed)
        end = branch.save()
        fork_projection = draft_view(branch)["saved"]
        assert fork_projection[0]["draft"]["name"] == data["name"]
        assert fork_projection[0]["draft"]["point_table"]["champion"] == 0
        assert header(career, end["saved_head_revision_id"])["components"][KEY] != draft_digest

    with career.serve() as tour:
        assert draft_view(tour)["saved"] == persisted["saved"]
        tour.restore(career.root)
        empty_again = draft_view(tour)
        assert not empty_again["working"] and not empty_again["saved"]
        assert KEY not in header(career, empty_again["position"]["expected_head"])["components"]
        assert header(career, saved_id)["components"][KEY] == draft_digest  # immutable previous revision

    assert career.audit()["steps"] == 2
    assert career.audit(branch="edition-draft-fork")["steps"] == 3


def test_private_prize_inputs_resolve_only_their_own_readiness(tmp_path):
    case = CompositionCase("synthetic-existing-owner")
    career = case.create(tmp_path)
    draft = {**DRAFT, "geometry": {"main_entrants": 4, "qualification_entrants": 4, "qualifier_spots": 1}}
    known = {"qualification_semifinal": 0, "qualification_final": 1, "semifinal": 2, "finalist": 3, "champion": 4}
    with career.serve() as tour:
        missing = review(tour, "missing-currency", {**draft, "prize_money_table": known})
        rows = {r["code"]: r for r in missing["projection"]["findings"]}
        assert rows["invalid-prize-money"]["field"] == "prize_money_currency"
        assert set(rows["invalid-prize-money"]["blocks"]) == {"schedule", "announce"}
        apply(tour, missing)
        repair = review(tour, "currency-repair", {**draft, "prize_money_table": known, "prize_money_currency": "CZK"})
        rows = {r["code"]: r for r in repair["projection"]["findings"]}
        assert "invalid-prize-money" not in rows and "optional-prize-money-unknown" not in rows
        assert "unadmitted-draft" in rows and "missing-week" in rows
        apply(tour, repair)
        tour.save()
    with career.serve() as tour:
        saved = draft_view(tour)["saved"][0]
        assert saved["draft"]["prize_money_table"] == known
        assert not tour.view()["state"]["editions"]
        tour.step("transition", "advance-still-allowed")
        assert tour.save()["state"]["week"]["week"] == 2
    assert career.audit()["steps"] == 3
