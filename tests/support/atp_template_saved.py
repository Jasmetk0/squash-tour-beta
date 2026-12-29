"""Cold, read-only sporting inspection of one mixed synthetic W52 season."""
from contextlib import closing
import json
import sys


def check_feeders(plans, positions, matches, *, pending=False):
    """Verify every ordered pair against the exact saved Q section or Main feeder."""
    ids = {p.match_id for p in plans}
    assert len(plans) == len(ids) and ids == positions.keys()
    if pending:
        assert ids.isdisjoint(matches)
        return
    for node in plans:
        row, _, season, week, finals = matches[node.match_id]
        pos = positions[node.match_id]
        assert finals is None and row["match_id"] == node.match_id
        assert (season, week, row["slot"]) == (pos.week.season_index, pos.week.week, pos.slot)
        players = []
        for source in node.participant_sources:
            kind, key = source.split(":", 1)
            if kind == "player":
                players.append(key)
            else:
                assert kind == "winner" and key in ids
                before = positions[key]
                assert (before.week.ordinal, before.slot) < (pos.week.ordinal, pos.slot)
                players.append(matches[key][0]["winner_player_id"])
        assert players == [row["player_a_id"], row["player_b_id"]]


def _check_bound_matches(binding, draw, payload):
    from beta_engine.domain.tournaments.native_cross_week import expected_positions

    positions = expected_positions(binding, draw)
    graph = binding.plan(draw).topology
    assert set(graph.bye_match_ids).isdisjoint(payload["matches"])
    cutoff = max(int(n) for n in payload["rankings"])
    start = binding.schedule.qualification[0].week.ordinal
    check_feeders(graph.plans, positions, payload["matches"], pending=start >= cutoff)


def _draws(runtime, request, payload):
    from beta_engine.domain.calendar.prestart_week import entry_position
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw
    from tests.support.managed_w52_acceptance import _check_format, _check_seats
    from tests.support.ordinary_template_audit import _check_role_snapshots

    by_id = {item.source.edition_id: item for item in request.editions}
    for eid, raw in payload["bindings"].items():
        binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
        item = by_id[eid]
        assert binding.draw_input.event_id == eid and binding.schedule == item.source.schedule
        if item.opening_notice:
            policy = item.opening_notice.prior.policy
        else:
            first = item.source.schedule.qualification[0].week
            offset = item.components.timing_template.main_ranking_publication_before_play_weeks
            policy = request.ranking_timeline.at(entry_position(request.calendar, first.ordinal - offset))
        evidence = verify_saved_template_draw(
            runtime, request, binding, ranking_policy_sha256=canonical_hash(policy.model_dump(mode="json")),
        )
        if item.opening_notice:
            prior = item.opening_notice.prior.bind(runtime.run_id, runtime.branch_id)
            assert evidence.publication.ranking_snapshot == prior
        else:
            _check_role_snapshots(runtime, item, evidence.publication, binding.draw_input)
        _check_bound_matches(binding, evidence.draw, payload)
        draw = evidence.draw.model_dump(mode="json")
        _check_format(draw, raw["draw_input"], item.components.format_template)
        _check_seats(draw, raw["draw_input"])
        assert not draw["main"]["bye_slot_indexes"] and len(draw["qualification_sections"]) == 16
        for i, section in enumerate(draw["qualification_sections"], 1):
            seeds = [s.get("seed_number") for s in section["slots"] if s.get("seed_number")]
            assert len(seeds) == 2 and i in seeds and 17 <= max(seeds) <= 32


def _finals(runtime, request, payload, played):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.calendar_groups import group_plan
    from tests.support.atp_finals_standings import check_standings

    for spec in request.finals:
        eid = spec.edition_id
        if eid not in payload["finals"]:
            continue
        proof = payload["finals"][eid]
        authority = runtime.history_edition(eid)
        assert authority.result_confirmed and authority.edition.week == spec.week
        draw = authority.finals_draw_evidence
        assert draw.admission_fingerprint == proof["admission_fingerprint"] == canonical_hash(proof["admission"])
        assert draw.selection.model_dump(mode="json") == proof["admission"]["selection"]
        cutoff = proof["admission"]["configuration"]["cutoff_official_ranking_fingerprint"]
        assert runtime.ranking_at(spec.cutoff_week.ordinal).fingerprint == cutoff
        matches = {mid: played[mid] for mid in proof["match_ids"]}
        plan = group_plan(authority, matches)
        assert len(plan) == len(matches) == 15
        semis = []
        for mid, slot, players, best_of in plan:
            row, expected, _, _, edition = payload["matches"][mid]
            assert mid in matches and edition == eid and expected == best_of
            assert slot == row["slot"] and players == (row["player_a_id"], row["player_b_id"])
            if slot == spec.slot_schedule.knockout_slots[0]:
                semis.append((row["player_a_id"], row["player_b_id"]))
        check_standings(authority, matches, proof, semis)


def main(path, run, owner, *, check_draws=_draws):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
    from tests.support.ordinary_template_audit import _match_details

    payload = json.load(sys.stdin)
    request = NativeTemplatePackage.model_validate_json(payload["selection"])
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, owner)) as runtime:
        assert runtime.head_id == payload["head"]
        for ordinal, digest in payload["rankings"].items():
            saved = runtime.ranking_at(int(ordinal))
            assert canonical_hash(saved.model_dump(mode="json")) == digest
        check_draws(runtime, request, payload)
        counts = [{"matches": {"ordinary": 0, "finals": 0}, "rallies": {"ordinary": 0, "finals": 0}}
                  for _ in payload["rankings"]]
        played = {}
        for match, (row, best_of, season, week, eid) in _match_details(runtime, payload["matches"]):
            assert match.match_id == row["match_id"]
            assert (match.week.season_index, match.week.week) == (season, week)
            game = match.input_context
            assert (game.best_of, game.games_to, game.win_by) == (best_of, 11, 2)
            result = match.result
            assert result.timeline_log and result.stamina_log
            rallies = len(result.rally_log.events)
            assert rallies and result.winner_player_id in (result.player_a_id, result.player_b_id)
            assert (rallies, result.winner_player_id) == (row["rally_count"], row["winner_player_id"])
            assert (result.player_a_id, result.player_b_id) == (row["player_a_id"], row["player_b_id"])
            if eid is not None:
                played[match.match_id] = match
            kind = "finals" if eid else "ordinary"
            counts[season]["matches"][kind] += 1
            counts[season]["rallies"][kind] += rallies
        assert sum(sum(row["matches"].values()) for row in counts) == len(payload["matches"])
        _finals(runtime, request, payload, played)
    print(json.dumps(counts))


if __name__ == "__main__":
    main(*sys.argv[1:])
