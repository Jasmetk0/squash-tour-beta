"""Read-only verified sport projections from paired semantic RNG fixture Stores."""

import argparse
import json
from contextlib import closing
from pathlib import Path

from tools.gen2_controlled_bench.paired_semantic_rng import (
    digest,
    match_sample,
    sqlite_digest,
    without,
)


def timeline_values(body):
    out = without(body, ("input_snapshot_hash", "match_log_hash"))
    out["events"] = []
    for row in body["events"]:
        chain = ("previous_event_hash", "event_hash")
        if row["event_type"] == "RALLY":
            chain += ("rally_event_hash",)
        out["events"].append(without(row, chain))
    return out


def stamina_values(body):
    out = without(body, ("timeline_log_hash", "match_log_hash"))
    chain = ("source_timeline_event_hash", "previous_transition_hash", "transition_hash")
    out["transitions"] = [without(row, chain) for row in body["transitions"]]
    return out


def values(match):
    chosen, _anchor = match_sample(match)
    # This hash from the live report commits to full signed effects; we
    # compare the explicit sports values HERE and leave signed data unchanged.
    del chosen["match_state_effects_sha256"]
    chosen.update(
        match_state_effects_sha256=digest([
            without(effect.model_dump(mode="json"), (
                "input_fingerprint", "result_fingerprint", "source_checkpoint_fingerprint",
            ))
            for effect in match.effects
        ]),
        timeline_sha256=digest(timeline_values(match.result.timeline_log.model_dump(mode="json"))),
        stamina_sha256=digest(stamina_values(match.result.stamina_log.model_dump(mode="json"))),
    )
    return chosen


def read_saved(path, report):
    from beta_engine.domain.rankings.calendar_official import (
        CalendarOfficialRankingSnapshot,
    )
    from beta_engine.experiment_gen2.history_lookup import owned, read
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, _event_model

    identity = path.stat()
    sha = sqlite_digest(path)
    assert sha == report["sqlite_sha256"]
    run, branch = (report["opening"][label] for label in ("run_id", "branch_id"))
    with closing(L5Store.inspection_reader(str(path), run, (identity.st_dev, identity.st_ino))) as store, \
         closing(L5Runtime.open(store, run, branch, semantic=True, recover=False)) as runtime:
        assert runtime.head_id == report["audit"]["head"]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 0
        events = runtime.closed["cp.events"].element_digests(store)
        output, participant_rounds = {}, {}

        def add(event):
            owned(runtime, getattr(event, "advance", event))
            for match in getattr(event, "accepted", ()):
                owned(runtime, match)
                assert match.match_id not in output
                assert match_sample(match)[0] == report["matches"][match.match_id]
                output[match.match_id] = values(match)
                edition, stage, *nodes = match.match_id.split(":")
                assert len(nodes) == 1 or (stage == "qualification" and len(nodes) == 2)
                section = nodes[0] if len(nodes) == 2 else ""
                round_no = int(nodes[-1].split("-", 1)[0].removeprefix("R"))
                participant_rounds.setdefault(edition, {}).setdefault(stage, []).append((
                    section, round_no, match.result.winner_player_id,
                    match.result.player_a_id, match.result.player_b_id,
                ))

        for fp in events:
            text = read(runtime.sink, fp)
            add(_event_model(json.loads(text)).model_validate_json(text))
        for event in runtime.cp.events:
            add(event)
        assert sorted(output) == sorted(report["matches"])
        entrants = {
            entry["player_id"]: w["week"] for w in report["weeks"] for entry in w["turn_pro"]
        }
        closed_rankings = runtime.closed["tour.rankings"].element_digests(store)
        public = {}
        for snapshot in (
            *(CalendarOfficialRankingSnapshot.model_validate_json(read(runtime.sink, d))
              for d in closed_rankings),
            *runtime.state.rankings,
        ):
            owned(runtime, snapshot)
            position = [snapshot.week.season_index, snapshot.week.week]
            for row in snapshot.rows:
                if row.player_id in entrants:
                    assert position >= entrants[row.player_id]
                    if row.player_id not in public:
                        public[row.player_id] = position
        turn_pro_rank_weeks = sorted(
            ((entered, public.get(pid)) for pid, entered in entrants.items()),
            key=lambda row: (row[0], row[1] or []),
        )
        qualifier_counts = {}
        for edition, rounds in sorted(participant_rounds.items()):
            section_last = {}
            for section, number, *_ in rounds["qualification"]:
                section_last[section] = max(number, section_last.get(section, 0))
            qualifiers = {winner for section, number, winner, *_ in rounds["qualification"]
                          if number == section_last[section]}
            main = {player for _, _, _, a, b in rounds["main"] for player in (a, b)}
            assert qualifiers <= main, edition
            qualifier_counts[edition] = len(qualifiers)
    assert sqlite_digest(path) == sha
    return output, turn_pro_rank_weeks, qualifier_counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory produced by paired_semantic_rng.py")
    args = parser.parse_args()
    output = args.out.resolve(strict=True)
    results = [read_saved(output / key / "career.sqlite",
                          json.loads((output / f"{key}.json").read_text(encoding="utf-8")))
               for key in ("a", "b")]
    entries = [arm[1] for arm in results]
    qualifiers = [arm[2] for arm in results]
    results = [arm[0] for arm in results]
    both = results[0].keys() & results[1].keys()
    report = {
        "turn_pro_entered_and_first_ranked": entries,
        "true_qualifiers_played_main": qualifiers,
        "match_counts": [len(arm) for arm in results],
        "compared_matches": len(both),
        "sport_differences": {
            mid: [key for key, value in results[0][mid].items() if results[1][mid][key] != value]
            for mid in sorted(both) if results[0][mid] != results[1][mid]
        },
        "exclusive_a": sorted(results[0].keys() - results[1].keys()),
        "exclusive_b": sorted(results[1].keys() - results[0].keys()),
        "sport_hashes": [digest(arm) for arm in results],
    }
    (output / "saved_sports_comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
