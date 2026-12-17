"""Opt-in semantic development RNG with recurring signed two-Edition Entry."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_sporting_week import DEVELOPMENT_RNG_V2
from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package
from tests.api.test_gen2_semantic_rng import _serve
from tests.api.test_gen2_semantic_rng_auto_entry import _SLOT_LINKS, _VALIDATION_LINKS
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario
from tests.support.gen2_native_qmain import players_in
from tools.gen2_controlled_bench.paired_semantic_rng import (
    digest,
    sqlite_digest,
    week_sample,
    without,
)
from tools.gen2_controlled_bench.paired_semantic_saved_results import values

EDITIONS = ("synthetic-portfolio-a", "synthetic-portfolio-b")


def create(path):
    path.mkdir()
    scenario = NativeScenario(population=72)
    source = path / "source.json"
    source.write_text(reviewed_package(RunCalendar.from_metadata(scenario.calendar)).model_dump_json(),
                      encoding="utf-8")
    database = path / "career.sqlite"
    args = ("create", database, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "72", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2",
            "--experimental-semantic-development-rng")
    review = run_cli(*args)
    assert review["command"]["development_rng"] == DEVELOPMENT_RNG_V2
    return NativeCareer(database, run_cli(*args, "--confirm", review["preview_fingerprint"]))


def projected_entry(entry):
    if entry["stage"] != "decide":
        return entry
    authority = entry["resolution"]["slot"]
    validated = entry["resolution"]["validations"]
    assert entry["portfolio_result"]["preferences_fingerprint"] == authority["source_entry_batch_fingerprint"]
    assert len(validated) == len(authority["decisions"])
    return {
        **entry,
        "resolution": {
            "slot": without(authority, _SLOT_LINKS),
            "validations": [without(row, _VALIDATION_LINKS) for row in validated],
        },
    }


def play(career, monkeypatch, band):
    with _serve(career, monkeypatch, band) as (tour, runtime):
        assert runtime.state.policies[0].development.policy_id == DEVELOPMENT_RNG_V2
        decisions, fields, seasons, matches, anchors = [], {}, [], {}, {}
        tour.review("transition", "cannot-skip", expected=409)
        for week in range(1, 9):
            while due := tour.view().get("pending_auto_entry"):
                receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
                entry = receipt["entry"]
                assert entry["week"] == week - 1
                decisions.append(projected_entry(entry))
                if entry["stage"] == "draw":
                    assert entry["outcome"] == "drawn"
                    fields[entry["edition_id"]] = receipt["approved_field"]
                tour.save()
            tour.step("transition", f"open-w{week+1}")
            saved = tour.save()
            if week == 1:
                assert saved["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == list(EDITIONS)
            seasons.append(week_sample(runtime, saved))
        qualifiers = {}
        for slot in range(1, 9):
            current = tour.view()["next_slot"]
            assert current["number"] == slot
            edition = EDITIONS[(slot - 1) // 4]
            if slot in (3, 7):
                opening = players_in(current["matches"])
                assert opening == set(fields[edition]["direct_main_player_ids"]) | {qualifiers[edition]}
            played = tour.step("next-slot", f"match-slot-{slot}")
            needed = set(played["match_ids"])
            for event in reversed(runtime.cp.events):
                for record in getattr(event, "accepted", ()):
                    if record.match_id in needed:
                        matches[record.match_id] = values(record)
                        anchors[record.match_id] = record.log_anchor_hash
                        needed.remove(record.match_id)
                if not needed:
                    break
            assert not needed
            if slot in (2, 6):
                assert len(played["match_ids"]) == 1
                qualifiers[edition] = matches[played["match_ids"][0]]["winner"]
            tour.save()
        for edition in EDITIONS:
            tour.step("confirm-result", f"confirm-{edition}", edition_id=edition)
            tour.save()
        tour.step("transition", "publish-w10")
        published = tour.save()
        for edition in EDITIONS:
            evidence = published["edition_evidence"][edition]
            assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
            assert len(evidence["results"]) == 7
        assert len(matches) == 12
        final = week_sample(runtime, published)
        seasons.append(final)
    with career.serve() as tour:
        restarted = tour.view()
        assert restarted["saved_head_revision_id"] == final["saved_revision"]
        assert restarted["edition_evidence"] == published["edition_evidence"]
    physical = sqlite_digest(career.database)
    audit = career.audit()
    assert audit["head"] == final["saved_revision"] and sqlite_digest(career.database) == physical
    return {
        "sport": {
            "decisions": decisions,
            "fields": fields,
            "matches": matches,
            "weeks": [without(w, ("saved_revision", "checkpoint", "rank_source")) for w in seasons],
        },
        "audit": audit, "physical": physical, "anchors": anchors,
        "checkpoints": [w["checkpoint"] for w in seasons],
        "saved": [w["saved_revision"] for w in seasons],
    }


@pytest.mark.smoke
def test_semantic_rng_same_signed_recurring_entry_from_different_save_streams(tmp_path, monkeypatch):
    x, y = [create(tmp_path / arm) for arm in ("a", "b")]
    assert x.opening == y.opening
    a, b = [play(c, monkeypatch, band) for c, band in ((x, 4300), (y, 6400))]
    for key in a["sport"]:
        assert a["sport"][key] == b["sport"][key], key
    assert a["audit"]["steps"] == b["audit"]["steps"]
    assert a["audit"]["revisions"] == b["audit"]["revisions"]
    assert not set(a["saved"]) & set(b["saved"])
    assert a["checkpoints"][-1] != b["checkpoints"][-1]
    assert a["physical"] != b["physical"]
    assert all(a["anchors"][mid] != b["anchors"][mid] for mid in a["anchors"])
    sport = a["sport"]
    distinct = {entry["portfolio_result"]["preferences_fingerprint"] for entry in sport["decisions"]
                if entry["stage"] == "decide"}
    assert len(distinct) == 8
    print(
        f"portfolio choice batches={len(distinct)} fields={len(sport['fields'])} matches={len(sport['matches'])} "
        f"rallies={sum(row['rallies'] for row in sport['matches'].values())} "
        f"sport_sha256={digest(sport)} exact audits={a['audit']},{b['audit']}"
    )
