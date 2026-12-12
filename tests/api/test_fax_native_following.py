"""Fresh owner-approved copy only. HTTP, SQLite, four Editions and a cold W4."""

import multiprocessing

import pytest

from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.prestart_history import historical_records
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_entry import (
    PUBLICATION,
    OfficialPublication,
)
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.test_fax_native_opening import (
    _digest,
    _execute,
    _http,
    _restart,
    _save,
    _tour,
)
from tests.api.test_fax_opening_competition import _prepared_pair, _verify_points
from tests.support.fax_reference import compute_source_tree_hash

pytestmark = pytest.mark.smoke
EVENTS = tuple(f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 5))


def _history(server, scope, head, history):
    rev = server.app.state.runtime.repository.get_branch_saved_revision(
        revision_id=head
    )
    packages = load_saved_run_package_state(rev.payload, **scope)
    (life,) = load_saved_lifecycle(rev.payload, **scope)
    from beta_engine.application.fax_opening_history import following_plan

    assert (
        following_plan(packages)["entry_availability"]
        == "automatic_retirement_at_play.v1"
    )
    by_id = {p.player_id: p for p in life.players}
    for entity in packages.entities:
        if entity.entity_kind == "prestart_participation.v1":
            action = entity.payload
            player = by_id[action["player_id"]]
            play_yw = 37 + max(0, EVENTS.index(action["event_id"]) - 1)
            assert (
                player.birth_year + life.policy.automatic_retirement_age,
                player.birth_year_week,
            ) > (2000, play_yw)
    pros = historical_professionals(packages)
    sources = {
        canonical_hash(e.payload): e.payload
        for e in packages.entities
        if e.entity_kind == "fax_official_zero_source.v1"
    }
    pubs = sorted(
        historical_records(packages, PUBLICATION, OfficialPublication),
        key=lambda p: p.effective.ordinal,
    )
    assert [p.effective.year_week for p in pubs] == [31, 32, 33]
    assert [history["publications"][e] for e in EVENTS] == [
        p.fingerprint for p in (pubs[0], *pubs)
    ]
    last = None
    order = []
    for pub in pubs:
        source = sources[pub.source_fingerprint]
        assert source["previous"] == last and not source["results"]
        assert source["policy"] == pub.policy.model_dump(mode="json")
        eligible = {
            pid
            for pid, p in pros.items()
            if p.effective.ordinal <= pub.completed_through.ordinal
        }
        assert len(eligible) < len(life.players) == 1000
        assert {p["player_id"] for p in source["roster"]} == eligible
        tokens = {
            p.player_id: p.tie_break_token
            for p in life.players
            if p.player_id in eligible
        }
        order.extend(sorted(eligible - set(order), key=tokens.get))
        assert [(r.player_id, r.points) for r in pub.rows] == [(p, 0) for p in order]
        last = pub.fingerprint
    assert {
        e.payload["event_id"]
        for e in packages.entities
        if e.entity_kind == "fax_opening_draw.v1"
    } == set(EVENTS[:2])
    assert {
        e.payload["event_id"]
        for e in packages.entities
        if e.entity_kind == "fax_following_field.v1"
    } == set(EVENTS[2:])


def _reject_bad_sources(server, scope, head):
    """Feed isolated missing, changed and premature sources to the real reader."""
    from beta_engine.application.calendar_package_run_adapter import (
        CalendarPackageRunAdapter,
    )
    from beta_engine.application.fax_native_opening import saved_opening_draw
    from beta_engine.application.fax_opening_history import CALENDAR
    from beta_engine.application.saved_fax_knockout_feeders import (
        SavedFaxKnockoutFeederService,
    )

    repo = server.app.state.runtime.repository
    with pytest.raises(ValueError, match="approved week"):
        SavedFaxKnockoutFeederService(repo).prepare(
            **scope,
            season="2000/2001",
            event_id=EVENTS[3],
            expected_saved_revision_id=head,
        )
    rev = repo.get_branch_saved_revision(revision_id=head)
    packages = load_saved_run_package_state(rev.payload, **scope)
    calendar = CalendarPackageRunAdapter.project_calendar(packages, package_id=CALENDAR)
    event = next(e for e in calendar.calendar.events if e.event_id == EVENTS[2])
    field = next(
        e for e in packages.entities if e.source_entity_id == "field-" + event.event_id
    )
    tour = rev.payload["content"]["calendar_tour_authority"]["state"]
    rest = tuple(e for e in packages.entities if e is not field)
    changed = field.model_copy(
        update={"payload": dict(field.payload, seed=field.payload["seed"] + 1)}
    )
    for entities in (rest, (*rest, changed)):
        with pytest.raises(ValueError, match="intact Saved field"):
            saved_opening_draw(
                packages.model_copy(update={"entities": entities}),
                calendar,
                event,
                tour=tour,
            )
    with pytest.raises(ValueError, match="approved week"):
        saved_opening_draw(packages, calendar, event, tour=dict(tour, slot_cursor=1))


def _play_week(url, view, week, due):
    path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
    expected = {1: EVENTS[:3], 2: EVENTS[3:], 3: ()}[week]
    for i, eid in enumerate(expected):
        plans = _http(
            path + "adoptions?expected_revision_id=" + view["saved_head_revision_id"]
        )
        assert [p["event_id"] for p in plans] == list(expected[i:])
        assert "saved_draw_required:" + eid in view["transition_blockers"]
        view = _execute(url, view, "adopt-saved-draw", "adopt-" + eid, data=plans[0])
        _save(url, view)
        view = _http(url)
    slots = []
    while view["next_slot"]:
        n = view["next_slot"]["number"]
        slots.append(n)
        view = _execute(url, view, "next-slot", f"slot-{week}-{n}")
        ids = view["state"]["receipts"][-1]["result"]["match_ids"]
        assert ids and all(mid.split(":")[0] in due for mid in ids)
    assert slots == ([1, 2, 4, 5, 6, 7, 8] if week == 2 else list(range(1, 9)))
    _save(url, view)
    for eid in due:
        view = _execute(
            url, _http(url), "confirm-result", "confirm-" + eid, edition_id=eid
        )
        _save(url, view)
    view = _http(url)
    assert not view["transition_blockers"]
    view = _execute(url, view, "transition", f"transition-{week}")
    assert view["state"]["week"]["week"] == week + 1
    return _save(url, view)


def _verify_saved(server, scope, head, view, tables):
    rev = server.app.state.runtime.repository.get_branch_saved_revision(
        revision_id=head
    )
    content = rev.payload["content"]
    state = view["state"]
    assert content["calendar_tour_authority"]["state"] == state
    assert len(state["transitions"]) == 3
    assert (
        len(content["player_health_state"]["states"])
        == len(content["player_lifecycle"]["states"])
        == 4
    )
    accepted = [
        m
        for slot in content["calendar_player_sporting_checkpoint"]["state"]["events"]
        for m in slot.get("accepted", ())
    ]
    matches = {m["match_id"]: m["result"] for m in accepted}
    assert len(matches) == len(accepted) == 172 and all(
        m["rally_log"]["events"] for m in matches.values()
    )
    previous = {}
    all_awards = set()
    for week, due in enumerate((EVENTS[:2], EVENTS[2:3], EVENTS[3:]), 1):
        editions = []
        for eid in due:
            (result,) = [
                r["result"]["completed_editions"][eid]
                for r in state["receipts"]
                if eid in r["result"].get("completed_editions", {})
            ]
            (auth,) = [
                a for a in state["editions"] if a["edition"]["edition_id"] == eid
            ]
            assert (
                auth["result_confirmed"]
                and auth["tournament_fingerprint"] == result["fingerprint"]
            )
            inp = auth["canonical_binding"]["draw_input"]
            field = {
                *inp["direct_main_player_ids"],
                *inp["qualification_player_ids"],
                *inp["wild_card_player_ids"],
            }
            awards = result["prepared_awards"]
            assert field == {a["player_id"] for a in awards}
            assert set(result["match_ids"]) == {
                m for m in matches if m.startswith(eid + ":")
            }
            editions.append(
                {
                    "event_id": eid,
                    "stages": awards,
                    "awards": len(awards),
                    "matches": len(result["match_ids"]),
                    "winner": result["winner_player_id"],
                    "result_fingerprint": result["fingerprint"],
                }
            )
        official = state["rankings"][week]
        current = {
            (r["player_id"], x["edition_id"]): x
            for r in official["rows"]
            for x in r["counted_results"]
        }
        life = content["player_lifecycle"]["states"][week]
        retired = {p["player_id"] for p in life["players"] if p["status"] == "retired"}
        assert not retired.intersection(r["player_id"] for r in official["rows"])
        all_awards.update(
            (a["player_id"], e["event_id"]) for e in editions for a in e["stages"]
        )
        assert set(current) == {k for k in all_awards if k[0] not in retired}
        assert all(current[k] == v for k, v in previous.items() if k[0] not in retired)
        previous = current
        _verify_points(
            {
                "week_one": state["rankings"][0],
                "official": official,
                "opening_finals_race": state["opening_finals_race"],
                "editions": editions,
            },
            tables,
            matches,
            week=week,
            retired=retired,
        )
    assert len(all_awards) == 176


def _check_race(server, scope, head, view):
    from collections import Counter
    from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
    from tests.support.fax_reference import fax_finals_plan
    from tests.support.verify_saved_fax_finals import direct_winners

    plan = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    standings = _tour(server, scope).removesuffix("/calendar-tour") + "/finals-race/0/fax-standings"
    winners = direct_winners(view, plan)
    assert [eid for eid, _ in winners] == list(EVENTS[2:])
    print("Confirmed direct winners", winners, flush=True)
    by_event = {
        eid: result for r in view["state"]["receipts"]
        for eid, result in r["result"].get("completed_editions", {}).items()
    }
    assert set(by_event) == set(EVENTS)
    assert len({m for r in by_event.values() for m in r["match_ids"]}) == 172
    for week, count in ((1, 0), (2, 2), (3, 3), (4, 4)):
        evidence = _http(f"{standings}?expected_revision_id={head}&week={week}")
        expected = Counter()
        awards = [a for eid in EVENTS[:count] for a in by_event[eid]["prepared_awards"]]
        for a in awards:
            expected[a["player_id"]] += a["ranking_points_awarded"]
        actual = {r["player_id"]: r["race_points"] for r in evidence["rows"]}
        print("Race W", week, head, len(awards), sum(expected.values()), sum(actual.values()), flush=True)
        assert evidence["eligible_result_count"] == len(awards)
        expected_awards = {
            (eid, award["player_id"]): (award["ranking_points_awarded"], award["award_fingerprint"])
            for eid in EVENTS[:count] for award in by_event[eid]["prepared_awards"]
        }
        counted = {
            (result["edition_id"], row["player_id"]): (result["race_points"], result["source_award_fingerprint"])
            for row in evidence["rows"] for result in row["counted_results"]
        }
        assert len(expected_awards) == len(awards) and counted == expected_awards
        assert set(expected) <= actual.keys()
        official = {row["player_id"] for row in view["state"]["rankings"][week - 1]["rows"]}
        assert official <= actual.keys()
        print("Race-only roster size", len(actual.keys() - official), flush=True)
        assert all(points == expected[pid] for pid, points in actual.items())
        assert evidence["saved_revision_id"] == head
        if week > 1:
            assert evidence["official_fingerprint"] == view["state"]["transitions"][week - 2]["ranking_fingerprint"]
    assert not any(
        plan.finals_event_id in t["public_event"]["announced_edition_ids"]
        for t in view["state"]["transitions"]
    )


def _cold(tmp_path, scope, tables, head):
    with _restart(tmp_path) as server:
        view = _http(_tour(server, scope))
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert view["state"]["week"]["week"] == 4
        assert set(view["transition_blockers"]) == {
            "saved_draw_required:FAX-ACCEPT-WT-005",
            "saved_draw_required:FAX-ACCEPT-WT-006",
        }
        _verify_saved(server, scope, head, view, tables)
        _check_race(server, scope, head, view)
        print(
            "Saved W4",
            scope,
            head,
            view["tour_fingerprint"],
            view["transition_blockers"],
            flush=True,
        )


def test_native_following_editions(tmp_path):
    with _prepared_pair(tmp_path, following=True) as (
        server,
        scope,
        history,
        health,
        stage,
        tables,
        source,
    ):
        url = _tour(server, scope)
        path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
        head = health["saved_revision_id"]
        _history(server, scope, head, history)
        before = _digest(tmp_path)
        stage("history-four", head, 409)
        stage("play", head, 409)
        report = _http(path + "prestart-review?expected_revision_id=" + head)
        assert _digest(tmp_path) == before
        for n, row in enumerate(report["editions"], 2):
            assert (
                row["covered_by_following_plan"] and not row["covered_by_opening_plan"]
            )
            assert not row["evidence_issues"] and row["wc_nominations"] == 2
            assert row["required_publication"]["year_week"] == 30 + n
            assert row["publication_fingerprint"] == history["publications"][EVENTS[n]]
        head = _save(url, stage("native", head))
        before = _digest(tmp_path)
        _reject_bad_sources(server, scope, head)
        assert _digest(tmp_path) == before
        for week, due in enumerate((EVENTS[:2], EVENTS[2:3], EVENTS[3:]), 1):
            view = _http(url)
            assert view["saved"] and view["saved_head_revision_id"] == head
            head = _play_week(url, view, week, due)
            print("Saved", week + 1, head, flush=True)
    child = multiprocessing.get_context("spawn").Process(
        target=_cold, args=(tmp_path, scope, tables, head)
    )
    child.start()
    child.join()
    assert child.exitcode == 0
    assert compute_source_tree_hash(source.root) == source.source_tree_hash
