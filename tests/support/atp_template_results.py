"""Independent round, Race and award checks for the two synthetic seasons."""

from collections import Counter, defaultdict

from beta_engine.domain.run_packages import canonical_hash


def _round(matches, field):
    seen = Counter()
    winners = set()
    for row in matches:
        players = (row["player_a_id"], row["player_b_id"])
        winner = row["winner_player_id"]
        assert players[0] != players[1] and winner in players and row["rally_count"] > 0
        seen.update(players)
        winners.add(winner)
    assert seen == Counter(field)
    return winners


def check_ordinary_rounds(item, inputs, matches):
    """Every played round must consume exactly its incoming field, including the 16 Q winners."""
    rounds = defaultdict(list)
    for row in matches:
        week = row["week"]
        rounds[week["season_index"], week["week"], row["slot"]].append(row)

    def play(lane, field):
        for pos in lane:
            field = _round(rounds.pop((pos.week.season_index, pos.week.week, pos.slot)), field)
        return field

    schedule = item.source.schedule
    qualified = play(schedule.qualification, inputs["qualification_player_ids"])
    accepted = set(inputs["direct_main_player_ids"]) | set(inputs.get("wild_card_player_ids", []))
    assert len(qualified) == 16 and qualified.isdisjoint(accepted)
    assert len(play(schedule.main, accepted | qualified)) == 1 and not rounds


def check_counted_feeders(view, spec, feeders, ranks):
    """Reconstruct the dated Best N, including tied totals and ties at the cut."""
    scores = defaultdict(list)
    for item in feeders:
        eid = item.source.edition_id
        end = item.source.schedule.main[-1].week
        assert end.season_index == spec.week.season_index and end.ordinal < spec.cutoff_week.ordinal
        results = view["edition_evidence"][eid]["results"]
        assert len({row["player_id"] for row in results}) == len(results)
        for row in results:
            points = row["main_points"] + row["qualification_points"]
            scores[row["player_id"]].append((points, end.week, eid))
    by_id = {row["player_id"]: row for row in ranks}
    assert len(by_id) == len(ranks) and scores.keys() <= by_id.keys()
    keys = []
    for rank, row in enumerate(ranks, 1):
        assert row["rank"] == rank
        expected = sorted(scores[row["player_id"]], key=lambda s: (-s[0], -s[1], s[2]))[:spec.best_n]
        assert len(row["counted_results"]) == len(expected)
        for actual, (points, week, eid) in zip(row["counted_results"], expected, strict=True):
            assert actual["event_id"] == actual["edition_id"] == eid and actual["race_points"] == points
            assert actual["completed_week"] == {"season_index": spec.week.season_index, "week": week}
        profile = [-s[0] for s in expected] + [0] * (spec.best_n - len(expected))
        assert row["race_points"] == -sum(profile)
        keys.append((sum(profile), profile, row["tie_break_token"]))
    assert keys == sorted(keys)


def check_finals_results(spec, proof, current):
    """Match the selected field, all round-robin wins and each KO award, by player."""
    assert canonical_hash(proof["admission"]) == proof["admission_fingerprint"]
    ids = {p["player_id"] for p in proof["admission"]["selection"]["participants"]}
    assert len(ids) == len(proof["admission"]["selection"]["participants"]) == 8
    assert len(current["matches"]) == 15
    assert len(set(proof["match_ids"])) == len(proof["match_ids"]) == 15
    assert set(proof["match_ids"]) == {m["match_id"] for m in current["matches"]}
    by_slot = defaultdict(list)
    for match in current["matches"]:
        by_slot[match["slot"]].append(match)
    wins, pairs = Counter(), set()
    for slot in spec.slot_schedule.group_slots:
        matches = by_slot.pop(slot)
        wins.update(_round(matches, ids))
        pairs.update(frozenset((m["player_a_id"], m["player_b_id"])) for m in matches)
    assert len(pairs) == 12
    # Three matches each can also form a single eight-player graph.
    # Check that every player met exactly the other three of their group.
    groups = {frozenset().union(*(pair for pair in pairs if pid in pair)) for pid in ids}
    assert len(groups) == 2 and all(len(group) == 4 for group in groups)
    assert set().union(*groups) == ids
    sf, final = spec.slot_schedule.knockout_slots
    semis = by_slot.pop(sf)
    assert all(frozenset((m["player_a_id"], m["player_b_id"])) not in pairs for m in semis)
    qualified = {m[key] for m in semis for key in ("player_a_id", "player_b_id")}
    assert len(qualified) == 4 and qualified <= ids
    finalists = _round(semis, qualified)
    champion, = _round(by_slot.pop(final), finalists)
    assert not by_slot
    stages = {pid: "semifinal" for pid in qualified - finalists}
    stages.update({pid: "finalist" for pid in finalists - {champion}})
    stages[champion] = "champion"

    published = {row["player_id"]: row for row in current["results"]}
    assert len(published) == len(current["results"]) == len(proof["awards"]) == 8
    assert published.keys() == ids == {r["player_id"] for r in proof["awards"]}
    for group in groups:
        assert {published[pid]["stage"] for pid in group - qualified} == {"group_position_3", "group_position_4"}
    for row in proof["awards"]:
        pid = row["player_id"]
        stage = stages.get(pid)
        if stage:
            assert row["reached_stage"] == stage
        else:
            assert row["reached_stage"] in {"group_position_3", "group_position_4"}
        assert published[pid]["stage"] == row["reached_stage"]
        assert row["group_points"] == wins[pid] * spec.group_win_points
        assert row["knockout_points"] == (spec.knockout_points[stage] if stage else 0)
        assert published[pid]["qualification_points"] == 0
        assert published[pid]["main_points"] == row["main_points"] == row["group_points"] + row["knockout_points"]


def expected_details(request, report, view):
    """Use the authenticated HTTP projections as the baseline for the cold match read."""
    rows = {}
    for item in request.editions:
        eid = item.source.edition_id
        if eid not in report["ordinary_bindings"]:
            continue
        for m in view["edition_evidence"][eid]["matches"]:
            assert m["match_id"] not in rows
            rows[m["match_id"]] = (m, 5, m["week"]["season_index"], m["week"]["week"], None)
    for spec in request.finals:
        eid = spec.edition_id
        if eid not in report["finals"]:
            continue
        for m in view["edition_evidence"][eid]["matches"]:
            best_of = spec.group_best_of if m["slot"] in spec.slot_schedule.group_slots else spec.knockout_best_of
            assert m["match_id"] not in rows
            rows[m["match_id"]] = (m, best_of, spec.week.season_index, spec.week.week, eid)
    assert len(rows) == len(report["matches"]) and rows.keys() == set(report["matches"])
    # Inspect the batches in their original order, including both Finals.
    return {mid: rows[mid] for mid in report["matches"]}
