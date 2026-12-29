"""Independent field checks for the eight synthetic M128/Q128 Draws.

These positions apply to live draws with the same four references and
nomination policy in atp_dense_schedule and atp_multiweek_seasons.
The dense schedule requires a single initial cohort and ranked entries.
The three-week fixture also checks subsequent signed applications and
the recorded priority of applicants without an Entry rank.
"""
from itertools import product


def _validated(rows, eid, play, main_ref, scope, *, later):
    from beta_engine.domain.run_packages import canonical_hash

    expected = list(product(range(play - 5, play - 2), (1, 2)))
    assert rows.keys() == set(expected)
    ownership, origins, validations = {}, {}, {}
    for week, slot in expected:
        entry = rows[week, slot]
        last = (week, slot) == expected[-1]
        assert (entry["stage"], entry["week"], entry["ordinal"]) == ("decide", week, slot)
        assert entry["rankings"].get(eid) == (main_ref if week >= play - 4 else None)
        assert (eid in entry.get("phase_entry_cutoffs", {})) == last
        apps = [a for a in entry["portfolio_result"]["applications"] if a["edition_id"] == eid]
        current = {a["player_id"]: a["application_id"] for a in apps}
        assert len(apps) == len(current) == len(set(current.values())) >= 240
        assert all(current.keys()) and all(current.values())
        assert all(a["status"] == ("confirmed" if last else "provisional") for a in apps)
        verdicts = [v for v in entry["resolution"]["validations"] if v["event_id"] == eid]
        if not later and (week, slot) != expected[0]:
            assert not verdicts
        fresh = current.keys() - ownership.keys()
        assert len(verdicts) == len(fresh) and {v["player_id"] for v in verdicts} == fresh
        window = "qualification" if week == play - 3 else "main"
        for v in verdicts:
            pid = v["player_id"]
            assert (v["run_id"], v["branch_id"]) == scope and v["outcome"] == "valid"
            assert v["entry_window"] == window and v["decision_slot_ordinal"] == slot
            if later:
                date = v["week"]
                assert date["season_index"] * 52 + date["week"] - 1 == week
                assert v["nr_tie_break_token"]
            # The validation ID and the portfolio application ID refer
            # to different records. Rebuild only the latter here.
            ownership[pid] = canonical_hash([*scope, pid, eid, [week, slot]])
            origins[pid] = window, [week, slot]
            validations[pid] = v
        assert current == ownership
        assert all((a["origin"], a["origin_position"]) == origins[a["player_id"]] for a in apps)
    return validations


def _applicants(rows, eid, play, main_ref, scope):
    return set(_validated(rows, eid, play, main_ref, scope, later=False))


def _nominations(authority, direct, nominated, *, qualification):
    # The first nominee already entered directly. The sole reserve takes
    # WC position 1. The next seven nominees keep their own positions.
    originals, reserve = [direct[0], *nominated[:-1]], nominated[-1]
    if qualification:
        assert authority["slot_count"] == 8
        assert authority["original_player_ids"] == originals
        assert authority["reserve_player_ids"] == [reserve]
        assert authority["unavailable_nominee_ids"] == [direct[0]]
    else:
        assert authority["original_wild_card_player_ids"] == originals
        assert authority["reserve_wild_card_player_ids"] == [reserve]
        assert authority["unavailable_player_ids"] == []
    active = [reserve, *nominated[:-1]]
    assert len(authority["slots"]) == len(originals) == 8
    for i, slot in enumerate(authority["slots"]):
        assert slot["wildcard_index"] == i + 1 and slot["original_player_id"] == originals[i]
        assert slot["active_player_id"] == active[i]
        assert slot["source"] == ("reserve_wc" if i == 0 else "original_wc")
        assert slot["reserve_ordinal"] == (1 if i == 0 else None)
        assert slot["released_because_direct_acceptance"] is (i == 0)
    return active


def _entry_order(applicants, ranks, submissions):
    if submissions is None:
        return sorted(applicants, key=ranks.__getitem__)
    unranked = applicants - ranks.keys()
    tokens = {p: submissions[p]["nr_tie_break_token"] for p in unranked}
    assert len(set(tokens.values())) == len(tokens) and all(tokens.values())
    return sorted(applicants - unranked, key=ranks.__getitem__) + sorted(
        unranked, key=lambda p: (submissions[p]["decision_slot_ordinal"], tokens[p]),
    )


def check_field(applicants, result, inputs, rankings, seeds, *, submissions=None):
    """Derive both fields, nominations and seeds directly from four tables."""
    main_entry, q_entry, main_seed, q_seed = rankings
    for table in rankings:
        assert set(table.values()) == set(range(1, len(table) + 1))
        if submissions is None:
            assert applicants <= table.keys()
    main_pool = applicants
    if submissions is not None:
        assert submissions.keys() == applicants
        assert all(v["entry_window"] in ("main", "qualification") for v in submissions.values())
        main_pool = {p for p in applicants if submissions[p]["entry_window"] == "main"}
    field = result["approved_field"]
    assert field["event_id"] == inputs["event_id"]
    assert not field["withdrawn_player_ids"] and not inputs["withdrawn_player_ids"]
    assert seeds in (16, 32) and inputs["main_seed_count"] == seeds and inputs["qualification_seed_count"] == 32
    direct = _entry_order(main_pool, main_entry, submissions)[:104]
    pool = _entry_order(applicants.difference(direct), q_entry, submissions)
    assert field["direct_main_player_ids"] == inputs["direct_main_player_ids"] == direct
    assert field["qualification_player_ids"] == pool[:128]
    assert field["below_qualification_cut_player_ids"] == pool[128:]
    main = result["initial_wild_card_authority"]
    qualification = result["initial_qualification_wild_card_authority"]
    for authority in (main, qualification):
        assert authority["event_id"] == inputs["event_id"]
        assert authority["resolved_by_command_id"] == inputs["committed_by_command_id"] == result["command_id"]
        assert authority["field_sequence"] == inputs["field_sequence"] == 1
    # Main WC are taken from the front of the initial Q pool. The Q cut
    # moves down by eight. The Q WC come from this adjusted list.
    wild = _nominations(main, direct, pool[:8], qualification=False)
    assert inputs["wild_card_player_ids"] == wild
    q = pool[8:136]
    assert main["adjusted_qualification_player_ids"] == qualification["qualification_player_ids"] == q
    assert main["adjusted_below_qualification_cut_player_ids"] == qualification["below_cut_player_ids"] == pool[136:]
    assert qualification["direct_qualification_player_ids"] == q[:120]
    q_wild = _nominations(qualification, q[:120], q[120:], qualification=True)
    assert inputs["qualification_wild_card_player_ids"] == q_wild
    assert inputs["main_seed_player_ids"] == sorted(direct + wild, key=main_seed.__getitem__)[:seeds]
    ordered = sorted(q, key=q_seed.__getitem__)
    assert inputs["qualification_player_ids"] == ordered
    assert inputs["qualification_seed_player_ids"] == ordered[:32]


def check_signed_field(runtime, item, inputs, *, later=False):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.native_entry_portfolio import key

    eid = item.source.edition_id
    play = item.source.schedule.qualification[0].week.ordinal
    dates = tuple(range(play - 4, play))
    tables = runtime.rankings_at(dates)
    for n in dates:
        week = tables[n].week
        assert 52 * week.season_index + week.week - 1 == n
    main, qual, main_seed, q_seed = [tables[n].fingerprint for n in dates]
    entry_hash = canonical_hash(dict(main=main, qualification=qual))
    assert inputs["ranking_snapshot_fingerprint"] == canonical_hash(
        dict(entry=entry_hash, main_seed=main_seed, qualification_seed=q_seed)
    )
    keys = {key(w, "decide", s): (w, s) for w, s in product(range(play - 5, play - 2), (1, 2))}
    draw_id = key(play - 1, "draw", edition_id=eid)
    assert inputs["committed_by_command_id"] == draw_id
    rows, draw = {}, None
    for signed in runtime.iter_history_receipts(set(keys) | {draw_id}):
        entry = signed.result["entry"]
        assert entry["portfolio"] == runtime.native_qmain.fingerprint
        if signed.command_id == draw_id:
            assert draw is None
            draw = signed.result
            assert (entry["stage"], entry["edition_id"], entry["week"], entry["ordinal"]) == ("draw", eid, play - 1, 1)
            assert entry["outcome"] == "drawn" and entry["ranking"] == main
            assert draw["approved_field"]["ranking_snapshot_fingerprint"] == entry_hash
        else:
            pos = keys[signed.command_id]
            assert pos not in rows
            rows[pos] = entry
    assert draw is not None
    submissions = _validated(rows, eid, play, main, (runtime.run_id, runtime.branch_id), later=later)
    rankings = [{r.player_id: r.rank for r in tables[n].rows} for n in dates]
    check_field(set(submissions), draw, inputs, rankings, item.components.format_template.main_seeds,
                submissions=submissions if later else None)
