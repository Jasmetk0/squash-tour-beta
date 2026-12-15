"""Private v5 annual diagnostics for the actual #2084 Run. No simulated winners or replacements."""

import json

from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.domain.finals import WorldTourFinalsParticipantSelectionSnapshot, WorldTourFinalsRaceSnapshot
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_finals_entry import COMMAND, SCOPE, receipt, saved_source
from beta_engine.experiment_gen2.fax_finals_notice import publication
from beta_engine.experiment_gen2.fax_finals_race import completions
from tools import gen2_fax_regular as game
from tools.phase5_fax_inputs import read, revisions, write


def confirm_earlier(rt):
    completed = completions(rt)
    assert sorted(completed) == [f"FAX-ACCEPT-WT-{n:03}" for n in range(1, 80)]
    counts = {}
    for eid, result in completed.items():
        state = rt.history_edition(eid)
        assert state.result_confirmed and state.tournament_fingerprint == result["fingerprint"]
        assert state.canonical_binding.source_event.event_id == eid and state.edition.ranked
        counts[eid] = (len(result["match_ids"]), len(result["prepared_awards"]), state.tournament_fingerprint)
    assert sum(x[0] for x in counts.values()) == 35*40 + 51*39
    assert sum(x[1] for x in counts.values()) == 36*40 + 52*39
    return counts


def last_regular(rt):
    pos = rt.cp.week
    assert pos.week == 60 and pos.season_index == 0
    _, plan, _, notice = publication(rt)
    stream, used = revisions(60), []

    def persist():
        game.save(rt, stream)
        used.append(rt.head_id)

    due = game.pending_entry(rt)["pending_opening_entry"]["operations"]
    assert not due["draw"] and tuple(due["play"]) == ("FAX-ACCEPT-WT-079",)
    entry = game.resolve(rt, due, persist)
    played = game.play(rt, due, persist)
    target = game.entry_position(rt.clock, pos.ordinal + 1)
    countries = {p.player_id: p.country_code for p in rt.world.players}
    opportunities = game.turn_pro_home_opportunities(rt.state, target, countries)
    assert opportunities == {pid: True for pid, c in countries.items() if c == plan.host_country}
    game.apply(rt, game.proposal(rt, "transition", "v5-transition-w60"))
    persist()
    transition = rt.state.transitions[-1]
    assert rt.cp.week == transition.target_week == target and transition.completed_week == pos
    assert rt.state.rankings[-1].fingerprint == transition.ranking_fingerprint
    for decision in transition.turn_pro_decisions:
        if decision.evidence is not None:
            assert decision.evidence.home_opportunity == (decision.player_id in opportunities)
    assert publication(rt)[3] == notice
    assert game.pending_entry(rt)["pending_opening_entry"]["command_id"] == COMMAND
    return dict(week=60, entry=entry, revision_ids=used, confirmed=confirm_earlier(rt),
                host_notice=canonical_hash(notice), opportunities=len(opportunities), **played)


def select(rt, persist):
    assert rt.cp.week.ordinal == 60 and rt.state.slot_cursor == 0 and not receipt(rt.signed)
    assert confirm_earlier(rt) == {k: tuple(v) for k, v in read("week-60")["confirmed"].items()}
    assert game.pending_entry(rt)["pending_opening_entry"]["command_id"] == COMMAND
    game.reject(rt, game.proposal(rt, "season-transition", "no-skipped-finals"))
    game.reject(rt, game.proposal(rt, "next-slot", "no-unapproved-field"))
    game.reject(rt, game.proposal(rt, "resolve-live-entry", COMMAND, dict(SCOPE, players=[])))
    entry = game.apply(rt, game.proposal(rt, "resolve-live-entry", COMMAND, SCOPE))["entry"]
    persist()
    component = entry["component"]
    race_row, = component["finals_race_snapshots"]
    field_row, = component["finals_participant_snapshots"]
    race = WorldTourFinalsRaceSnapshot.model_validate_json(race_row["payload_json"])
    field = WorldTourFinalsParticipantSelectionSnapshot.model_validate_json(field_row["payload_json"])
    assert race.cutoff_official_ranking_fingerprint == rt.ranking_at(59).fingerprint
    assert race.best_n == 15 and race.eligible_result_count == 3432
    assert len(field.participants) == 8
    assert tuple(sorted(e for p in field.participants for e in p.direct_entry_event_ids)) == (
        "FAX-ACCEPT-WT-003", "FAX-ACCEPT-WT-004",
    )
    source = saved_source(rt)
    direct = [p for p in field.participants if p.qualification_source == "direct_entry"]
    assert source.draw_input.main_seed_player_ids == tuple(p.player_id for p in field.participants[:2])
    assert not source.draw_input.withdrawn_player_ids
    return dict(
        publication=entry["publication"], official=race.cutoff_official_ranking_fingerprint,
        race=race.fingerprint, best_n=race.best_n, eligible_awards=race.eligible_result_count,
        roster=len(race.rows), participants=field.fingerprint, direct=len(direct), from_race=8-len(direct),
        withdrawals=0, field=source.draw_input.entry_field_fingerprint, draw=source.draw.fingerprint,
        seed=source.draw_input.draw_seed, component=canonical_hash(component),
    )


def adopt(rt, persist):
    assert saved_source(rt).draw.fingerprint == read("finals-select")["draw"]
    data, = game.adoption_inputs(rt)
    assert data["event_id"] == FINALS_ID
    game.reject(rt, game.proposal(rt, "next-slot", "no-unadopted-finals"))
    game.reject(rt, game.proposal(rt, "adopt-saved-draw", "wrong-finals-source",
                                  dict(data, source_plan_fingerprint="0"*64)))
    expected = rt.head_id
    game.apply(rt, game.proposal(rt, "adopt-saved-draw", "v5-draw-" + FINALS_ID, data))
    persist()
    authority = rt.history_edition(FINALS_ID)
    binding = authority.canonical_binding
    assert binding.saved_revision_id == expected
    assert authority.edition.announcement_week.week == 60 and authority.edition.week.week == 61
    assert binding.schedule.main == (2, 4, 6) and not binding.schedule.qualification
    assert authority.draw.fingerprint == read("finals-select")["draw"]
    return dict(saved_source=expected, plan=binding.source_plan_fingerprint, edition=authority.edition.fingerprint)


def play(rt, persist):
    assert rt.cp.week.ordinal == 60 and not rt.state.slot_cursor
    assert rt.history_edition(FINALS_ID).edition.fingerprint == read("finals-adopt")["edition"]
    accepted, rallies = set(), 0
    for expected, count in ((2, 4), (4, 2), (6, 1)):
        number, rows, _ = game.next_schedule(rt.state, rt.cp)
        assert number == expected and {a.edition.edition_id for a, _, _ in rows} == {FINALS_ID}
        result = game.apply(rt, game.proposal(rt, "next-slot", f"v5-w61-slot-{number}"))
        selected = set(result["impact"]["selected_match_ids"])
        slot = rt.cp.events[-1]
        assert slot.number == number and not slot.remaining
        assert {m.match_id for m in slot.accepted} == selected and len(selected) == count
        assert not accepted.intersection(selected)
        accepted.update(selected)
        rallies += sum(len(m.result.rally_log.events) for m in slot.accepted)
    assert len(accepted) == 7 and not game.next_schedule(rt.state, rt.cp)[1]
    persist()
    summary = game.confirm_results(rt, [FINALS_ID], persist)
    played = completions(rt)
    assert len(played) == 80 and summary[FINALS_ID] == played[FINALS_ID]["fingerprint"]
    assert sorted(accepted) == sorted(played[FINALS_ID]["match_ids"])
    points = [row["ranking_points_awarded"] for row in played[FINALS_ID]["prepared_awards"]]
    assert sorted(points) == [350]*4 + [650]*2 + [1100, 1800]
    assert not rt.transition_blockers(season=True)
    return dict(confirmed=80, matches=7, slots=[2, 4, 6], rallies=rallies, terminal=summary[FINALS_ID],
                awards=len(points), points=sum(points), match_ids=canonical_hash(sorted(accepted)))


def check_s2(rt):
    assert rt.cp.week.season_index == 1
    authority = rt.history_edition(FINALS_ID)
    assert authority.result_confirmed and authority.tournament_fingerprint == read("finals-play")["terminal"]
    season_ranking = rt.ranking_at(61)
    assert (season_ranking.week.season_index, season_ranking.week.week) == (1, 1)
    contributions = [r for r in rt.ranking_results(rt.state, rt.cp, rt.cp.week, rt.clock)
                     if r.edition_id == FINALS_ID]
    assert len(contributions) == 8 and sum(r.points for r in contributions) == 5600
    assert all((r.first_publication_week.season_index, r.first_publication_week.week) == (1, 1)
               for r in contributions)
    life, health = rt.history_at(rt.cp.week.ordinal)
    assert life.fingerprint == rt.state.lifecycle_fingerprint and life.week == rt.cp.week
    assert health.fingerprint == rt.state.transitions[-1].health_fingerprint
    return dict(official=season_ranking.fingerprint, population=len(rt.cp.players),
                publication=canonical_hash([r.model_dump(mode="json") for r in contributions]))


def transition(rt, persist):
    week = rt.cp.week
    if week.ordinal == 60:
        assert not rt.transition_blockers(season=True)
        game.reject(rt, game.proposal(rt, "transition", "no-week-62"))
        command = game.proposal(rt, "season-transition", "v5-transition-s1-w61")
        kind = "season_transition_completed"
    else:
        assert week.ordinal == 61 and check_s2(rt)["official"] == read("finals-transition")["official"]
        assert not rt.transition_blockers(season=False)
        command = game.proposal(rt, "transition", "v5-transition-s2-w1")
        kind = "week_transition_completed"
    game.apply(rt, command)
    persist()
    record = rt.state.transitions[-1]
    assert record.public_event["kind"] == kind and record.completed_week == week
    assert record.target_week == rt.cp.week and rt.cp.week.ordinal == week.ordinal + 1
    assert rt.state.rankings[-1].fingerprint == record.ranking_fingerprint
    return dict(kind=kind, retired=len(record.retired_player_ids), **check_s2(rt))


def advance(rt, phase):
    handlers = {"select": select, "adopt": adopt, "play": play,
                "transition": transition, "continue": transition}
    if phase == "reopen":
        assert rt.cp.week.ordinal == 62 and check_s2(rt)["official"] == read("finals-transition")["official"]
        write("finals-reopen", dict(through=62, season=2, week=2, **check_s2(rt)))
        return
    used = []
    offset = {"select": 0, "adopt": 1, "play": 2, "transition": 4, "continue": 0}[phase]
    ids = list(revisions(rt.cp.week.ordinal + 1))

    def persist():
        game.save(rt, iter([ids[offset + len(used)]]))
        used.append(rt.head_id)

    report = handlers[phase](rt, persist)
    assert len(used) == (2 if phase == "play" else 1)
    write("finals-" + phase, dict(**report, saved=used))
    print("FAX5_RESULT", phase, json.dumps(report), flush=True)
