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


FOUR_WEEKS = (EVENTS[:2], EVENTS[2:3], EVENTS[3:])


def _verify_participation(action, player, life, ids, pros, history):
    pid, eid = player.player_id, action["event_id"]
    play_yw = 36 + ids[eid]
    at = action["effective"]["year_week"]
    assert pros[pid].effective.ordinal <= at - 37
    assert at == 29 + ids[eid] + (0 if action["action"] == "main" else 2)
    assert action["known_publication_fingerprint"] == (
        None if action["action"] == "main" else history["publications"][eid]
    )
    assert (
        player.birth_year + life.policy.automatic_retirement_age,
        player.birth_year_week,
    ) > (2000, play_yw)


def _historical_nominations(packages, ids, life, pros, history):
    by_id = {p.player_id: p for p in life.players}
    applications = {}
    nominations = {eid: set() for eid in ids}
    for entity in packages.entities:
        if entity.entity_kind != "prestart_participation.v1":
            continue
        action = entity.payload
        player = by_id[action["player_id"]]
        pid, eid = player.player_id, action["event_id"]
        _verify_participation(action, player, life, ids, pros, history)
        if action["action"] == "definitive_wc":
            nominations[eid].add(pid)
        else:
            # The test AI chooses a single preference per play week.
            assert (pid, ids[eid]) not in applications
            applications[pid, ids[eid]] = eid
    for eid, players in nominations.items():
        assert len(players) == 2
        assert all(applications[pid, ids[eid]] == eid for pid in players)
    return nominations


def _verify_archived_fields(packages, nominations):
    for entity in packages.entities:
        if entity.entity_kind in {"fax_opening_draw.v1", "fax_following_field.v1"}:
            field = entity.payload["field"]
            assert nominations[field["event_id"]] == set(
                field["below_qualification_cut_player_ids"][:2]
            )
            if entity.entity_kind == "fax_following_field.v1":
                assert (
                    "draw" not in entity.payload and "draw_input" not in entity.payload
                )


def _verify_roster(pub, source, life, pros, order):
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


def _verify_publication_history(packages, life, history, ids, weeks, pros):
    sources = {
        canonical_hash(e.payload): e.payload
        for e in packages.entities
        if e.entity_kind == "fax_official_zero_source.v1"
    }
    pubs = sorted(
        historical_records(packages, PUBLICATION, OfficialPublication),
        key=lambda p: p.effective.ordinal,
    )
    assert [p.effective.year_week for p in pubs] == list(range(31, 31 + len(weeks)))
    assert [history["publications"][e] for e in ids] == [
        pubs[week - 1].fingerprint for week in ids.values()
    ]
    last = None
    order = []
    for pub in pubs:
        assert pub.policy.best_n == 15
        source = sources[pub.source_fingerprint]
        assert source["previous"] == last and not source["results"]
        assert source["policy"] == pub.policy.model_dump(mode="json")
        _verify_roster(pub, source, life, pros, order)
        last = pub.fingerprint
    return last


def _history(server, scope, head, history, weeks=FOUR_WEEKS):
    ids = {eid: week for week, due in enumerate(weeks, 1) for eid in due}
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
    pros = historical_professionals(packages)
    nominations = _historical_nominations(packages, ids, life, pros, history)
    _verify_archived_fields(packages, nominations)
    last = _verify_publication_history(packages, life, history, ids, weeks, pros)
    assert {
        e.payload["event_id"]
        for e in packages.entities
        if e.entity_kind == "fax_opening_draw.v1"
    } == set(EVENTS[:2])
    assert {
        e.payload["event_id"]
        for e in packages.entities
        if e.entity_kind == "fax_following_field.v1"
    } == set(ids) - set(EVENTS[:2])
    return canonical_hash({"publication": last, "life": life.fingerprint})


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


def _play_week(url, view, week, due, *, expected=None):
    path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
    if expected is None:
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
    assert slots == ([1, 2, 4, 5, 6, 7, 8] if week in (2, 5) else list(range(1, 9)))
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


def _verify_saved(server, scope, head, view, tables, weeks=FOUR_WEEKS):
    rev = server.app.state.runtime.repository.get_branch_saved_revision(
        revision_id=head
    )
    content = rev.payload["content"]
    state = view["state"]
    assert content["calendar_tour_authority"]["state"] == state
    assert len(state["transitions"]) == len(weeks)
    assert (
        len(content["player_health_state"]["states"])
        == len(content["player_lifecycle"]["states"])
        == len(weeks) + 1
    )
    accepted = [
        m
        for slot in content["calendar_player_sporting_checkpoint"]["state"]["events"]
        for m in slot.get("accepted", ())
    ]
    matches = {m["match_id"]: m["result"] for m in accepted}
    assert len(matches) == len(accepted) == {3: 172, 5: 293}[len(weeks)] and all(
        m["rally_log"]["events"] for m in matches.values()
    )
    previous = {}
    all_awards = set()
    for week, due in enumerate(weeks, 1):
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
    assert len(all_awards) == {3: 176, 5: 300}[len(weeks)]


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
        print(
            "Saved W4",
            scope,
            head,
            view["tour_fingerprint"],
            view["transition_blockers"],
            flush=True,
        )


def test_native_following_editions(tmp_path):
    with _prepared_pair(tmp_path, history_stage="history-four") as (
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
