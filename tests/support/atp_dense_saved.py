"""Cold inspection of Saved bindings in the synthetic dense portfolio."""
from collections import defaultdict
import json
import sys

from tests.support.atp_template_saved import _check_bound_matches, main
from tests.support.atp_dense_crossing import check_signed_crossing
from tests.support.atp_dense_fields import check_signed_field
from tests.support.atp_dense_slots import check_signed_slots


def check_official_order(rows, prior, tokens):
    """Reconstruct the synthetic Best 15 tie order, including zero-point professionals."""
    ids = [row["player_id"] for row in rows]
    assert len(set(ids)) == len(ids) and set(ids) == tokens.keys()
    assert [row["rank"] for row in rows] == list(range(1, len(ids) + 1))

    def order(row):
        assert not row["disciplinary_zeros"]
        counted = row["counted_results"]
        profile = [r["main_points"] + r["qualification_points"] for r in counted]
        assert len(profile) <= 15 and sum(profile) == row["points"]
        ages = [52 * w["season_index"] + w["week"] - 1 for w in (r["completed_week"] for r in counted)]
        return (row["points"], profile + [0] * (15 - len(profile)),
                ages + [-1] * (15 - len(ages)) if row["points"] else [])

    # Sort the initial order by prior publication, then token. Stable sorting
    # keeps that order only for completely tied points, profiles and recency.
    initial = sorted(rows, key=lambda r: (prior.get(r["player_id"], float("inf")), tokens[r["player_id"]]))
    assert [r["player_id"] for r in sorted(initial, key=order, reverse=True)] == ids


def _official_order(runtime, ordinal):
    life, _ = runtime.history_at(ordinal)
    assert life.week.ordinal == ordinal and life.policy.requires_turn_pro
    eligible = {p.player_id: p.tie_break_token for p in life.players
                if p.status != "retired" and p.tour_entry_week is not None and p.tour_entry_week.ordinal < ordinal}
    snapshots = runtime.rankings_at((ordinal - 1, ordinal))
    current, previous = snapshots[ordinal], snapshots[ordinal - 1]
    assert current.policy.best_n == 15 and current.previous_fingerprint == previous.fingerprint
    check_official_order(current.model_dump(mode="json")["rows"], {r.player_id: r.rank for r in previous.rows}, eligible)


def check_joint_rows(positions, entries, fingerprint, expected):
    from tests.support.dense_w52_play import _validate_choice_row

    assert entries.keys() == positions.keys()
    actual = defaultdict(list)
    for pos in sorted(positions):
        row = entries[pos]
        assert row["stage"] == "decide" and row["portfolio"] == fingerprint
        assert type(row["week"]) is type(row["ordinal"]) is int and (row["week"], row["ordinal"]) == pos
        assert not row.get("cutoff_attention")
        summaries = row.get("joint_entry_review", {})
        assert summaries.keys() == positions[pos]
        for group, summary in summaries.items():
            _validate_choice_row(summary)
            actual[group].append(summary)
    assert actual == expected


def _joint(runtime, expected):
    from beta_engine.experiment_gen2.native_entry_portfolio import key

    pilot = runtime.native_qmain
    positions = defaultdict(set)
    for spec in pilot.editions:
        group = spec.joint_entry
        if not group:
            continue
        dates = spec.dates()
        start = dates["main_close"].ordinal
        stop = min(runtime.state.week.ordinal, dates["qualification_close"].ordinal + 1)
        # Joint decisions start with the last open Main slot. Later Q slots
        # may retain an earlier commitment.
        for week in range(max(start, 0), stop):
            last = spec.decision_slots_per_week
            for slot in range(last if week == start else 1, last + 1):
                positions[week, slot].add(group.group_id)
    commands = {key(week, "decide", slot): (week, slot) for week, slot in positions}
    entries = {}
    for signed in runtime.iter_history_receipts(commands):
        pos = commands[signed.command_id]
        assert pos not in entries
        entry = signed.result["entry"]
        entries[pos] = {k: entry[k] for k in ("stage", "portfolio", "week", "ordinal",
                                              "cutoff_attention", "joint_entry_review") if k in entry}
    check_joint_rows(positions, entries, pilot.fingerprint, expected)


def _draws(runtime, request, payload):
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalDrawBinding
    from beta_engine.experiment_gen2.ordinary_template_publication import verify_saved_template_draw
    from tests.api.test_gen2_concurrent_template_seats import FEATURE, _check_fixed_slots
    from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE
    from tests.support.managed_w52_acceptance import _check_format, _check_seats
    from tests.support.ordinary_template_audit import _check_role_snapshots

    for ordinal in payload["rankings"]:
        _official_order(runtime, int(ordinal))
    check_signed_crossing(runtime, payload)
    check_signed_slots(runtime, payload["slots"])
    _joint(runtime, payload["joint_decisions"])
    items = {item.source.edition_id: item for item in request.editions}
    expected_live = set(payload["bindings"]) - set(runtime.summary["facts"]["native_creation"]["prestart_draws"])
    assert expected_live == payload["draw_rankings"].keys()
    for eid, raw in payload["bindings"].items():
        item = items[eid]
        binding = NativeCanonicalDrawBinding.model_validate_json(json.dumps(raw))
        assert binding.draw_input.event_id == eid and binding.schedule == item.source.schedule
        prior = item.opening_notice.prior if item.opening_notice else None
        policy = prior.policy if prior else LIVE
        evidence = verify_saved_template_draw(
            runtime, request, binding, ranking_policy_sha256=canonical_hash(policy.model_dump(mode="json")),
        )
        publication = evidence.publication
        if prior:
            assert publication.ranking_snapshot == prior.bind(runtime.run_id, runtime.branch_id)
        elif item.phase_policy:
            _check_role_snapshots(runtime, item, publication, binding.draw_input)
        else:
            assert publication.ranking_snapshot == runtime.ranking_at(publication.ranking_week.ordinal)
        if eid in expected_live:
            assert publication.ranking_snapshot_fingerprint == payload["draw_rankings"][eid]
        _check_bound_matches(binding, evidence.draw, payload)
        draw = evidence.draw.model_dump(mode="json")
        if eid == FEATURE:
            original = runtime.summary["facts"]["native_creation"]["prestart_draws"][eid]
            _check_fixed_slots(original, {"draw": draw}, raw["main_repair"])
            assert original["draw_input"] == raw["draw_input"]
            draw = original["draw"]
        else:
            assert not raw.get("main_repair")
        _check_format(draw, raw["draw_input"], item.components.format_template)
        _check_seats(draw, raw["draw_input"])
        if item.components.format_template.main_entrants == 128:
            check_signed_field(runtime, item, raw["draw_input"])
        seats = draw["qualification_sections"]
        count = len(seats)
        for i, section in enumerate(seats, 1):
            seeds = [r["seed_number"] for r in section["slots"] if r.get("seed_number")]
            assert i in seeds
            if len(raw["draw_input"]["qualification_seed_player_ids"]) == 2 * count:
                assert len(seeds) == 2 and count < max(seeds) <= 2 * count
            else:
                assert len(seeds) == 1
        if item.source.schedule.qualification[0].week.ordinal == 52:
            # S2 W1 Entry + Draw were all settled before the season change.
            assert publication.ranking_week.season_index == 0
            assert publication.ranking_week.week == 49
            assert publication.ranking_snapshot_fingerprint == payload["crossing"][eid]


if __name__ == "__main__":
    main(*sys.argv[1:], check_draws=_draws)
