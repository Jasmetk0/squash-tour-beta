"""Fresh copied World to real Q/Main, W2 publication and cold HTTP/SQLite verification."""

import base64
import hashlib
import json
import zlib
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import pytest

from beta_engine.application.fax_preseason import _first_success
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.prestart_turn_pro import historical_professionals
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding
from beta_engine.domain.tournaments.prestart_participation import participation_index
from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.fax_reference_points import configure_fax_test_points
from tests.api.test_pre_alpha_fax_reference_preparation_api import _configured_server
from tests.api.test_saved_revision_history_api import _request
from tests.support.fax_reference import (
    compute_source_tree_hash,
    copy_reference_source,
    fax_opening_plan,
)

pytestmark = pytest.mark.smoke


def _validate(base, scope, offset, head, count):
    path = "/{run_id}/branches/{branch_id}".format(**scope)
    url = (
        base
        + "/admin/runs"
        + path
        + "/authoritative-simulation/entry-decision-slot/validation/automatic/"
    )
    save = base + "/run-containers" + path + "/working-draft"
    request = {
        "expected_week": entry_position(RunCalendar.fax_default(), offset).model_dump(
            mode="json"
        ),
        "decision_slot_ordinal": 1,
        "expected_revision_id": head,
    }
    code, view = _request("POST", url + "preview", request)
    assert code == 200, str(view)[:200]
    assert len(view["validations"]) == count > 0
    request.update(
        {
            "expected_" + k: view[k]
            for k in (
                "entry_slot_fingerprint",
                "position_fingerprint",
                "validation_fingerprint",
            )
        }
    )
    code, commit = _request("POST", url + "commit", request)
    assert code == 200 and commit["valid_submission_count"] == count, str(commit)[:300]
    code, draft = _request("GET", save)
    code, saved = _request(
        "POST", save + "/save", {"expected_draft_version": draft["draft_version"]}
    )
    assert code == 201, str(saved)[:200]


def _verify_prestart(revision, scope, history):
    packages = load_saved_run_package_state(revision.payload, **scope)
    (life,) = load_saved_lifecycle(revision.payload, **scope)
    pros = historical_professionals(packages)
    (source,) = [
        e.payload
        for e in packages.entities
        if e.source_entity_id == "fax-official-source"
    ]
    assert source["results"] == [] and source["previous"] is None
    ids = {pid for pid, p in pros.items() if p.effective.ordinal <= -7}
    roster = {r["player_id"]: r for r in source["roster"]}
    assert ids == set(roster) and len(ids) < len(life.players) == 1000
    players = {p.player_id: p for p in life.players}
    for pid in ids:
        assert roster[pid]["tie_break_token"] == players[pid].tie_break_token
        assert roster[pid]["turn_pro_fingerprint"] == pros[pid].fingerprint
    bindings = {}
    for eid in fax_opening_plan()["edition_ids"]:
        (entity,) = [e for e in packages.entities if e.source_entity_id == eid]
        bindings[eid] = b = confirmed_binding(packages, entity, life.week)
        assert (
            b.announcement.effective.year_week == 29 and b.timing.draw.year_week == 36
        )
        pub = b.publication
        assert pub.fingerprint == history[
            "publication"
        ] and pub.source_fingerprint == canonical_hash(source)
        assert pub.effective.year_week == 31 and pub.completed_through.year_week == 30
        assert [(r.player_id, r.rank, r.points) for r in pub.rows] == [
            (pid, i, 0)
            for i, pid in enumerate(
                sorted(ids, key=lambda pid: players[pid].tie_break_token), 1
            )
        ]
    actions = participation_index(packages)
    assert {a.action for a in actions.values()} == {
        "main",
        "qualification",
        "definitive_wc",
    }
    for (eid, pid, kind), action in actions.items():
        assert pros[pid].effective.ordinal <= action.effective.ordinal
        assert action.effective.year_week == (30 if kind == "main" else 32)
        assert action.known_publication_fingerprint == (
            None if kind == "main" else history["publication"]
        )
        action.verify(
            binding=bindings[eid],
            play=life.week,
            lifecycle=life,
            professional=pros[pid],
        )

    print(
        "Roster",
        len(pros),
        "professional at W1,",
        len(ids),
        "ranked at YW31,",
        1000 - len(ids),
        "NR",
        flush=True,
    )
    return packages


def _verify_history(revision, scope, history):
    packages = _verify_prestart(revision, scope, history)
    matches = {}
    for e in packages.entities:
        if e.entity_kind != "fax_opening_slot.v1":
            continue
        for match in json.loads(
            zlib.decompress(base64.b64decode(e.payload["matches_zlib_base64"]))
        ):
            result = match["result"]
            assert result["rally_log"] and result["sets"]
            assert (
                match["match_id"] == result["match_id"]
                and match["match_id"] not in matches
            )
            matches[match["match_id"]] = result
    assert len(matches) == 86
    return matches


def _zero_baseline(saved):
    race = saved["opening_finals_race"]
    assert race["eligible_result_count"] == 0 and len(race["rows"]) == len(
        saved["week_one"]["rows"]
    )
    assert all(r["race_points"] == 0 and not r["counted_results"] for r in race["rows"])
    assert saved["week_one"]["week"]["week"] == 1
    assert all(
        r["points"] == 0 and not r["counted_results"] for r in saved["week_one"]["rows"]
    )


def _published_results(official, week):
    assert official["week"] == {"season_index": 0, "week": week + 1}
    rows = {}
    for row in official["rows"]:
        counted = row["counted_results"]
        assert row["points"] == sum(
            r["qualification_points"] + r["main_points"] for r in counted
        )
        assert len({r["edition_id"] for r in counted}) == len(counted)
        _collect_results(rows, row, counted, week)
    return rows


def _collect_results(rows, row, counted, week):
    for result in counted:
        assert result["completed_week"]["week"] <= week
        if result["completed_week"]["week"] == week:
            assert row["player_id"] not in rows
            rows[row["player_id"]] = result


def _qualification_results(actual, event, n):
    q_wins = {
        m["winner_player_id"] for k, m in actual.items() if ":qualification:" in k
    }
    main_wins = {m["winner_player_id"] for k, m in actual.items() if ":main:" in k}
    q_players = {
        pid
        for k, m in actual.items()
        if ":qualification:" in k
        for pid in (m["player_a_id"], m["player_b_id"])
    }
    q_losers = {
        m["loser_player_id"] for k, m in actual.items() if ":qualification:" in k
    }
    assert len(q_losers) == n - (23 if n == 35 else 31)
    assert len(q_players - q_losers) == 4
    assert {a["player_id"] for a in event["stages"] if a["qualifier"]} == q_players
    assert {
        a["player_id"]
        for a in event["stages"]
        if a.get("qualification_points_awarded")
    } == q_players - q_losers
    assert {a["player_id"] for a in event["stages"]} == {
        event["winner"],
        *(m["loser_player_id"] for m in actual.values()),
    }
    return q_wins, main_wins, q_losers


def _payable_stage(award, n, outcome):
    q_wins, main_wins, q_losers = outcome
    # Master §15.4. A BYE without a competitive win only pays round one.
    pid = award["player_id"]
    stage = award["reached_stage"]
    if pid in q_losers and pid not in q_wins:
        stage = "qualification_semifinal" if n == 35 else "qualification_round"
    if pid not in q_losers and pid not in main_wins:
        stage = "round_of_32"
    assert award.get("point_stage", award["reached_stage"]) == stage
    return stage


def _check_award(event, award, stage, table, counts):
    if stage.startswith("qualification_"):
        q, main = table[stage], 0
    else:
        q = table["qualification_winner"] if award["qualifier"] else 0
        main = table[stage]
        counts["qualification_winner"] += int(award["qualifier"])
    pid = award["player_id"]
    assert (pid == event["winner"]) == (stage == "champion")
    assert award["ranking_points_awarded"] == q + main
    return q, main


def _check_publication(result, event, week, points):
    assert result["edition_id"] == event["event_id"]
    assert (
        result["completed_week"]["week"] == week
        and result["first_publication_week"]["week"] == week + 1
    )
    assert (result["qualification_points"], result["main_points"]) == points


def _event_awards(event, n, table, matches, rows, week, retired):
    assert (
        event["matches"] == n and event["awards"] == len(event["stages"]) == n + 1
    )
    counts = Counter()
    actual = {
        k: v for k, v in matches.items() if k.startswith(event["event_id"] + ":")
    }
    assert len(actual) == n
    outcome = _qualification_results(actual, event, n)
    for award in event["stages"]:
        counts[award["reached_stage"]] += 1
        stage = _payable_stage(award, n, outcome)
        points = _check_award(event, award, stage, table, counts)
        pid = award["player_id"]
        if pid in retired:
            # The award stays in the ledger after automatic retirement.
            assert pid not in rows
            continue
        _check_publication(rows.pop(pid), event, week, points)
    assert counts == Counter(
        champion=1,
        finalist=1,
        semifinal=2,
        quarterfinal=4,
        round_of_16=8,
        round_of_32=8 if n == 35 else 16,
        qualification_winner=4,
        qualification_final=4,
        qualification_semifinal=8,
        qualification_round=0 if n == 35 else 8,
    )
    print(
        event["event_id"],
        event["winner"],
        event["matches"],
        counts,
        sum(a["ranking_points_awarded"] for a in event["stages"]),
        event["result_fingerprint"],
    )


def _verify_points(saved, tables, matches, *, week=1, retired=frozenset()):
    _zero_baseline(saved)
    rows = _published_results(saved["official"], week)
    shape = {
        1: (("GOLD", 35), ("PLATINUM", 51)),
        2: (("GOLD", 35),),
        3: (("PLATINUM", 51),),
        4: (("GOLD", 35), ("PLATINUM", 51)),
        5: (("GOLD", 35),),
    }
    participants = {a["player_id"] for e in saved["editions"] for a in e["stages"]}
    assert len(participants) == sum(n + 1 for _, n in shape[week])
    assert set(rows) == participants - retired
    for event, (category, n) in zip(saved["editions"], shape[week], strict=True):
        table = tables[category]
        _event_awards(event, n, table, matches, rows, week, retired)
    assert not rows


@contextmanager
def _prepared_pair(tmp_path, *, history_stage="history"):
    source = copy_reference_source(
        repository_root=Path.cwd(),
        destination=tmp_path / "world-packages/official_fax_world",
    )
    path = tmp_path / "pair.db"
    db = f"sqlite:///{path}"
    points = tmp_path / "fax-test-points-v1.json"
    with _configured_server(db, source.root.parent, points) as server:
        tables = configure_fax_test_points(server, tmp_path)
        url = server.base_url + "/run-containers/pre-alpha/fax-reference"
        request = {
            "display_name": "Shared historical records test",
            "world_package_id": source.world_id,
            "seed": 200001,
            "target_pool_size": 1000,
            "opening_mode": "native_v87.v1",
            "opening_plan": fax_opening_plan(),
        }
        code, view = _request("POST", url + "/preview", request)
        assert code == 200 and view["ready_to_materialize"], str(view)[:300]
        code, copy = _request(
            "POST",
            url + "/materialize",
            {
                "request": view["request"],
                "expected_preview_fingerprint": canonical_hash(view),
            },
        )
        assert code == 201 and copy["player_count"] == 1000, copy
        scope = {k: copy[k] for k in ("run_id", "branch_id")}
        root = "/admin/runs/{run_id}/branches/{branch_id}/packages/fax-opening/".format(
            **scope
        )
        repo = server.app.state.runtime.repository

        def head():
            return repo.get_branch_revision_state(
                branch_id=scope["branch_id"]
            ).saved_revision

        def stage(name, revision, expected=200):
            code, result = _request(
                "POST",
                server.base_url + root + name,
                {"expected_revision_id": revision, "explicit_confirmation": True},
            )
            assert code == expected, str(result)[:350]
            print(name, code, result.get("saved_revision_id"), flush=True)
            return result

        history = stage(history_stage, copy["saved_revision_id"])
        print(history, flush=True)
        before = hashlib.sha256(path.read_bytes()).digest()
        stage("draw", history["saved_revision_id"], 409)
        assert hashlib.sha256(path.read_bytes()).digest() == before
        by_week = {}
        for key, count in history["applications"].items():
            eid, window = key.split(":")
            ordinal = {
                "001": -7,
                "002": -7,
                "003": -6,
                "004": -5,
                "005": -4,
                "006": -4,
                "007": -3,
                "008": -2,
                "009": -1,
                "010": -1,
            }[eid[-3:]] + (0 if window == "main" else 2)
            by_week[ordinal] = by_week.get(ordinal, 0) + count
        for offset, count in sorted(by_week.items()):
            print("validate", offset, count, flush=True)
            _validate(server.base_url, scope, offset, head().revision_id, count)
        draw = stage("draw", head().revision_id)
        health = stage("health", draw["saved_revision_id"])
        yield server, scope, history, health, stage, tables, source


def test_fax_opening_competition(tmp_path):
    path = tmp_path / "pair.db"
    db = f"sqlite:///{path}"
    points = tmp_path / "fax-test-points-v1.json"
    with _prepared_pair(tmp_path) as (
        _server,
        scope,
        history,
        health,
        stage,
        tables,
        source,
    ):
        root = "/admin/runs/{run_id}/branches/{branch_id}/packages/fax-opening/".format(
            **scope
        )
        played = stage("play", health["saved_revision_id"])
        final = played["saved_revision_id"]
        before = hashlib.sha256(path.read_bytes()).digest()
        stage("play", health["saved_revision_id"], 409)
        stage("play", final, 409)
        stage("native", final, 409)
        assert hashlib.sha256(path.read_bytes()).digest() == before
    _first_success.cache_clear()
    with _configured_server(db, source.root.parent, points) as restarted:
        repo = restarted.app.state.runtime.repository
        assert repo.verify_branch_saved_revision_hash(revision_id=final)
        matches = _verify_history(
            repo.get_branch_saved_revision(revision_id=final), scope, history
        )
        code, saved = _request(
            "GET",
            restarted.base_url + root + "publication?expected_revision_id=" + final,
        )
        assert code == 200, str(saved)[:200]
        assert saved["provenance"]["publication"] == history["publication"]
        assert saved["official_fingerprint"] == played["official_fingerprint"]
        assert saved["editions"] == played["editions"]
        print("W2", saved["official_fingerprint"], flush=True)
        _verify_points(saved, tables, matches)
        assert compute_source_tree_hash(source.root) == source.source_tree_hash
        assert hashlib.sha256(path.read_bytes()).digest() == before
