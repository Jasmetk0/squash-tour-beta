"""Authenticated native opening and synthetic imported historical evidence."""

import json
from dataclasses import dataclass

import pytest

from beta_engine.domain.calendar.prestart_week import PrestartWeek, entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.season_weeks import age_at_calendar_position
from beta_engine.domain.players.prestart_turn_pro import (
    TURN_PRO,
    HistoricalDecision,
    PrestartTurnPro,
)
from beta_engine.domain.players.turn_pro import TurnProDecisionEvidence
from beta_engine.domain.players.turn_pro_model import (
    TurnProCandidate,
    _decision_provenance,
    default_turn_pro_model_policy,
    turn_pro_draw,
    weekly_turn_pro_chance,
)
from beta_engine.domain.players.turn_pro_perception import perceive_self
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.prestart_participation import PARTICIPATION
from tests.api.test_calendar_turn_pro_opening_adoption import (
    _payload,
    _world,
    confirm,
    review,
    root,
)
from tests.api.test_prestart_entry import apply_history, dump, examples
from tests.api.test_run_edition_entry_timing_api import (
    EVENT,
    PACKAGE,
    document,
    reviewed,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.domain.test_turn_pro_self_perception import attributes

pytestmark = pytest.mark.pr_critical


def pro_record(lifecycle, player, at):
    """Build an isolated positive AI fixture. Never use opening status as a date."""
    model = default_turn_pro_model_policy()
    pid = player.player_id
    age = age_at_calendar_position(
        birth_year=player.birth_year,
        birth_year_week=player.birth_year_week,
        calendar_year=at.calendar_year,
        year_week=at.year_week,
        weeks_per_calendar_year=at.calendar.weeks_per_year,
    )
    for seed in range(5000):
        obs = perceive_self(
            policy=model.perception,
            run_id=lifecycle.run_id,
            player_id=pid,
            attributes=attributes(150),
            seed=seed,
            week_ordinal=at.ordinal,
        )
        chance = weekly_turn_pro_chance(
            model,
            TurnProCandidate(
                player_id=pid, age=age, readiness=obs.readiness, observation=obs
            ),
            weeks_per_year=at.calendar.weeks_per_year,
        )
        draw = turn_pro_draw(
            seed=seed,
            run_id=lifecycle.run_id,
            branch_id=lifecycle.branch_id,
            player_id=pid,
            target=at,
        )
        if draw < chance:
            break
    assert draw < chance
    d = HistoricalDecision(
        run_id=lifecycle.run_id,
        branch_id=lifecycle.branch_id,
        player_id=pid,
        effective_week=at,
        decision_source="player_ai",
        source_state_fingerprint="e" * 64,
        provenance=_decision_provenance(model, chance, draw),
        evidence=TurnProDecisionEvidence(
            age=age, home_opportunity=False, observation=obs
        ),
    )
    return PrestartTurnPro(
        schema_version=TURN_PRO,
        run_id=d.run_id,
        branch_id=d.branch_id,
        record_id="pro-" + pid,
        effective=at,
        provenance="Synthetic v87 public history",
        source_fingerprint=d.fingerprint,
        decision=d,
        generation_fingerprint=player.source_generation_fingerprint,
        lifecycle_policy=lifecycle.policy,
        model=model,
        seed=seed,
    )


def prepare(server, clock):
    from beta_engine.domain.players.calendar_lifecycle import (
        CalendarPlayerLifecycleState,
    )

    _world(server, clock)
    request = _payload(server)
    code, adopted = confirm(server, request, review(server, request))
    assert code == 201, adopted
    _, check = _request("GET", root(server) + "/save/preview")
    code, saved = _request(
        "POST",
        root(server) + "/save",
        {
            "expected_draft_version": check["draft_version"],
            "expected_initial_world_fingerprint": adopted["fingerprint"],
        },
    )
    assert code == 201, saved
    life = CalendarPlayerLifecycleState.model_validate_json(
        json.dumps(
            saved["saved_revision"]["payload"]["content"]["player_lifecycle"]["states"][
                0
            ]
        )
    )
    package = server.base_url + "/admin/runs/run/branches/branch/packages"
    doc = document()
    code, preview = _request("POST", package + "/preview", {"document": doc})
    assert code == 200, preview
    code, result = _request(
        "POST",
        package + "/confirm",
        {
            "document": doc,
            "command_id": "calendar",
            "expected_head_revision_id": preview["saved_head_revision_id"],
            "expected_draft_version": preview["draft_version"],
            "expected_state_fingerprint": preview["current_state_fingerprint"],
            "expected_preview_fingerprint": preview["preview_fingerprint"],
        },
    )
    assert code == 200, result
    entry = package + f"/calendar/{PACKAGE}/editions/{EVENT}/entry-timing"
    version = _request("GET", entry)[1]["edition_version"]
    timing, notice, publication = examples(clock, "run", "branch", version)
    apply_history(package, [notice, publication])
    _, command = reviewed(server, entry, timing)
    code, result = _request("POST", entry + "/confirm", command)
    assert code == 200, result
    return life, package, entry, notice, publication


@dataclass(frozen=True)
class DecisionWindow:
    at: PrestartWeek
    notice: dict
    kind: str = "main"
    publication: dict | None = None


def action(player, life, window: DecisionWindow):
    at, notice = window.at, window.notice
    kind, publication = window.kind, window.publication
    return {
        "schema_version": PARTICIPATION,
        "run_id": life.run_id,
        "branch_id": life.branch_id,
        "record_id": kind + "-" + player.player_id,
        "effective": at.model_dump(mode="json"),
        "provenance": "Synthetic application or definitive WC",
        "source_fingerprint": "a" * 64,
        "player_id": player.player_id,
        "event_id": EVENT,
        "action": kind,
        "decision_slot_ordinal": 1,
        "announcement_fingerprint": canonical_hash(notice),
        "known_publication_fingerprint": canonical_hash(publication)
        if publication
        else None,
        "policy_fingerprint": canonical_hash(life.policy.model_dump(mode="json")),
        "generation_fingerprint": player.source_generation_fingerprint,
    }


def save_packages(server):
    save = server.base_url + "/run-containers/run/branches/branch/working-draft"
    code, draft = _request("GET", save)
    assert code == 200, draft
    code, result = _request(
        "POST", save + "/save", {"expected_draft_version": draft["draft_version"]}
    )
    assert code == 201, result
    return result["saved_revision"]


def test_native_prestart_eligibility_http_sqlite(tmp_path):
    path = tmp_path / "prestart.db"
    db = f"sqlite:///{path}"
    clock = RunCalendar(52, 35, 2000, 3)
    with ApiServer(database_url=db) as server:
        life, package, entry, notice, publication = prepare(server, clock)
        a, b = [
            p for p in life.players if hasattr(p, "tour_entry_week") and p.age >= 17
        ][:2]
        at = entry_position(clock, -7)
        pro = pro_record(life, a, at)
        main = DecisionWindow(at, notice)
        wild_card = DecisionWindow(entry_position(clock, -4), notice, "definitive_wc", publication)
        actions = [action(p, life, main) for p in (a, b)]
        actions += [action(p, life, wild_card) for p in (a, b)]
        apply_history(package, actions + [pro.model_dump(mode="json")], "actions")
        saved = save_packages(server)
        route = entry.removeprefix(server.base_url) + "/participation/"
    with ApiServer(database_url=db) as server:
        before = dump(path)
        for kind in ("main", "definitive_wc"):
            code, result = _request(
                "GET", server.base_url + route + a.player_id + "/" + kind
            )
            assert (
                code == 200
                and result["eligible"]
                and result["revision_id"] == saved["revision_id"]
            ), result
            assert (
                _request("GET", server.base_url + route + b.player_id + "/" + kind)[0]
                == 409
            )
        assert dump(path) == before


def test_opening_status_cannot_establish_earlier_eligibility():
    from beta_engine.domain.players.turn_pro import require_professional_for_entry
    from tests.domain.test_turn_pro_opening import opening

    life = opening()
    at = entry_position(life.week.calendar, -7)
    pro = pro_record(life, life.players[0], at)
    require_professional_for_entry(life, "a", at, historical=pro)
    for player, week, evidence in (
        ("a", at, None),
        ("b", at, pro),
        ("a", entry_position(at.calendar, -8), pro),
        ("a", entry_position(RunCalendar.fax_default(), -7), pro),
        ("a", at, pro.model_copy(update={"branch_id": "other"})),
        ("a", at, pro.model_copy(update={"generation_fingerprint": "e" * 64})),
        ("a", at, pro.model_copy(update={"seed": pro.seed + 1})),
    ):
        with pytest.raises(ValueError):
            require_professional_for_entry(life, player, week, historical=evidence)


def test_wrong_window_policy_and_future_publication_fail():
    from beta_engine.domain.tournaments.prestart_entry import PrestartBinding
    from beta_engine.domain.tournaments.prestart_participation import (
        PrestartParticipation,
    )
    from tests.domain.test_turn_pro_opening import opening

    life = opening()
    clock = life.week.calendar
    at = entry_position(clock, -7)
    player = life.players[0]
    pro = pro_record(life, player, at)
    timing, notice, publication = examples(clock, life.run_id, life.branch_id, "a" * 64)
    binding = PrestartBinding.model_validate_json(
        json.dumps(
            {"timing": timing, "announcement": notice, "publication": publication}
        )
    )
    record = action(player, life, DecisionWindow(at, notice))
    for change in (
        {"action": "qualification"},
        {"known_publication_fingerprint": canonical_hash(publication)},
        {"policy_fingerprint": "a" * 64},
        {"announcement_fingerprint": "a" * 64},
    ):
        with pytest.raises(ValueError):
            PrestartParticipation.model_validate_json(
                json.dumps(record | change)
            ).verify(binding=binding, play=life.week, lifecycle=life, professional=pro)
