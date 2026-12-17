"""One real reviewed Gen II season per Save-ID stream, Linux-only evidence.

Run from the opt-in v2 experiment checkout; only new generated Run folders
are accepted. Break down technical lineage and narrowly named sporting
projections instead of rewriting or equating different signed artifacts.
"""

import argparse
import hashlib
import json
import resource
import subprocess
import time
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.domain.players.calendar_sporting_week import DEVELOPMENT_RNG_V2
from tests.api.test_gen2_semantic_rng import _create, _serve
from tests.support.gen2_reviewed_campaign import ReviewedCampaign, advance_to


def digest(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def sqlite_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def without(obj, fields):
    assert set(fields) <= obj.keys()
    return {key: value for key, value in obj.items() if key not in fields}


def match_sample(record):
    # Explicit, finite exclusion list for known log-chain/provenance links
    # only. Real score, point outcomes and detail records still compare.
    result = record.result.model_dump(mode="json")
    rally = result["rally_log"]
    result["rally_log"] = without(rally, ("input_snapshot_hash", "match_log_hash"))
    result["rally_log"]["events"] = [
        without(row, ("previous_event_hash", "event_hash")) for row in rally["events"]
    ]
    assert rally["events"]
    out = {
        "match": record.match_id,
        "seed": record.seed,
        "winner": record.result.winner_player_id,
        "rallies": len(rally["events"]),
        "score_and_rallies_sha256": digest(without(result, ("timeline_log", "stamina_log"))),
        "match_context_sha256": digest(record.input_context.model_dump(mode="json")),
        "match_state_effects_sha256": digest([row.model_dump(mode="json") for row in record.effects]),
    }
    return out, record.log_anchor_hash


def week_sample(runtime, view):
    week = runtime.state.week
    life = runtime.lifecycle[week.ordinal]
    snapshot = runtime.state.rankings[-1]
    trans = next((t for t in reversed(runtime.state.transitions) if t.target_week == week), None)
    if week.ordinal:
        assert trans is not None, f"Missing Tour transition into {week}"
        assert trans.turn_pro_model is not None
    ranking = [[row.rank, row.player_id, row.points,
                [without(result.model_dump(mode="json"), ("source_fingerprint",))
                 for result in row.counted_results],
                [zero.model_dump(mode="json") for zero in row.disciplinary_zeros]]
               for row in snapshot.rows]
    assert not any(row[-1] for row in ranking)
    decisions = [] if trans is None else [
        without(obj.model_dump(mode="json"), ("source_state_fingerprint",)) for obj in trans.turn_pro_decisions
    ]
    assert all(decision["decision_source"] == "player_ai" and "evidence" in decision for decision in decisions)
    return {
        "week": [week.season_index, week.week],
        "saved_revision": view["saved_head_revision_id"],
        "checkpoint": view["checkpoint_fingerprint"],
        "rank_source": snapshot.fingerprint,
        "retirements": [] if trans is None else list(trans.retired_player_ids),
        "turn_pro": [{**each, "evidence_sha256": digest(each["evidence"])}
                     for each in decisions],
        "life_sha256": digest([p.model_dump(mode="json") for p in life.players]),
        "sport_sha256": digest([p.model_dump(mode="json") for p in runtime.cp.players]),
        "health_profiles_sha256": digest([p.model_dump(mode="json") for p in runtime.health.players]),
        "ranking_sha256": digest(ranking),
        "ranking_rows": len(ranking),
        "ranking_entries": sum(len(row[3]) for row in ranking),
    }


class ObservedTour:
    def __init__(self, tour, runtime):
        self.tour = tour
        self.runtime = runtime
        self.weeks = {}
        self.matches = {}
        self.anchors = {}

    def record(self, view):
        current = self.runtime.state.week.ordinal
        if current not in self.weeks:
            self.weeks[current] = week_sample(self.runtime, view)

    def view(self):
        return self.tour.view()

    def save(self):
        view = self.tour.save()
        self.record(view)
        return view

    def step(self, action, name, **options):
        result = self.tour.step(action, name, **options)
        if action == "next-slot":
            needed = set(result["match_ids"])
            assert not needed.intersection(self.matches)
            found = set()
            for event in reversed(self.runtime.cp.events):
                for record in getattr(event, "accepted", ()):
                    if record.match_id in needed:
                        sport, anchor = match_sample(record)
                        self.matches[record.match_id] = sport
                        self.anchors[record.match_id] = anchor
                        found.add(record.match_id)
                if found == needed:
                    break
            assert found == needed
        return result


def survey(root, campaign, name, uid_band, report):
    start, cpu = time.monotonic(), time.process_time()
    career = _create(root / name, campaign, v2=True)
    windows, prior = [], set()
    with _serve(career, pytest.MonkeyPatch(), uid_band) as (tour, runtime):
        assert runtime.state.policies[0].development.policy_id == DEVELOPMENT_RNG_V2
        observed = ObservedTour(tour, runtime)
        observed.record(tour.view())
        for window in campaign.windows:
            advance_to(observed, window.season, window.week - 2)
            fields = window.approve(observed, tuple(sorted(prior)))
            parties = [pid for field in fields.values() for pid in field]
            assert len(parties) == len(set(parties))
            if prior:
                assert prior.intersection(parties)
            prior.update(parties)
            played = window.play(observed)
            assert all(observed.matches[row["match_id"]]["rallies"] == row["rally_count"]
                       for group in played.values() for row in group)
            windows.append({"week": window.week, "fields": fields, "played": sum(map(len, played.values()))})
            print(json.dumps({"arm": name, "window": window.week,
                              "matches": len(observed.matches), "elapsed": time.monotonic() - start}), flush=True)
        final = advance_to(observed, 1, 1)
        assert final["saved"] and final["state"]["week"]["season_index"] == 1
        assert final["saved_completed_seasons"] == [0]
        final_sample = week_sample(runtime, final)
    with _serve(career, pytest.MonkeyPatch(), uid_band + 100) as (tour, runtime):
        restarted = tour.view()
        assert week_sample(runtime, restarted) == final_sample
        assert restarted["saved_completed_seasons"] == [0]
    before = sqlite_digest(career.database)
    audit = career.audit()
    assert audit["head"] == final_sample["saved_revision"]
    assert sqlite_digest(career.database) == before
    with closing(career.sqlite()) as db:
        revisions = db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone()[0] == 0
    assert audit["revisions"] == revisions - 1
    assert len(observed.weeks) == 53 and len(observed.matches) == 79
    out = {
        "opening": career.opening,
        "weeks": list(observed.weeks.values()),
        "windows": windows,
        "matches": observed.matches,
        "match_log_anchors": observed.anchors,
        "audit": audit,
        "revisions": revisions,
        "sqlite_sha256": before,
        "sqlite_bytes": career.database.stat().st_size,
        "elapsed_seconds": time.monotonic() - start,
        "play_parent_cpu_seconds": time.process_time() - cpu,
        "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    report.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"arm": name, "audit": audit, "matches": len(observed.matches),
                      "sqlite_bytes": out["sqlite_bytes"], "elapsed": out["elapsed_seconds"]}), flush=True)
    return out


def compare(a, b):
    assert a["opening"] == b["opening"]
    assert a["sqlite_sha256"] != b["sqlite_sha256"]
    assert [w["week"] for w in a["weeks"]] == [w["week"] for w in b["weeks"]]
    technical = ("saved_revision", "checkpoint", "rank_source")
    differences = [
        {"week": left["week"], "fields": [
            key for key in left if key not in technical and left[key] != right[key]
        ]}
        for left, right in zip(a["weeks"], b["weeks"], strict=True)
        if without(left, technical) != without(right, technical)
    ]
    match_variance = [
        {"match": key, "fields": sorted(k for k in a["matches"][key]
                                       if a["matches"][key][k] != b["matches"][key][k])}
        for key in sorted(a["matches"].keys() & b["matches"].keys())
        if a["matches"][key] != b["matches"][key]
    ]
    return {
        "weekly_differences": differences,
        "match_differences": match_variance,
        "matches_exclusive_to_a": sorted(a["matches"].keys() - b["matches"].keys()),
        "matches_exclusive_to_b": sorted(b["matches"].keys() - a["matches"].keys()),
        "different_round_fields": a["windows"] != b["windows"],
        "summarized_turn_pro": [sum(len(w["turn_pro"]) for w in arm["weeks"]) for arm in (a, b)],
        "summarized_retirements": [sum(len(w["retirements"]) for w in arm["weeks"]) for arm in (a, b)],
        "total_rallies": [sum(m["rallies"] for m in arm["matches"].values()) for arm in (a, b)],
        "different_save_ids": sum(left["saved_revision"] != right["saved_revision"]
                                  for left, right in zip(a["weeks"], b["weeks"], strict=True)),
        "different_checkpoint_hashes": sum(left["checkpoint"] != right["checkpoint"]
                                           for left, right in zip(a["weeks"], b["weeks"], strict=True)),
        "different_match_anchors": sum(a["match_log_anchors"][key] != b["match_log_anchors"][key]
                                       for key in a["match_log_anchors"].keys() & b["match_log_anchors"].keys()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir()
    cohort = ReviewedCampaign()
    arms = [survey(args.out, cohort, name, band, args.out / f"{name}.json")
            for name, band in (("a", 100000), ("b", 200000))]
    summary = compare(*arms)
    summary["source_sha"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print(json.dumps(summary, indent=2))
    (args.out / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
