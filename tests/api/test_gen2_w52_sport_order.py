"""Compare the two server-owned packages using the same sport-rng.v3 stream."""

import json
import subprocess
import sys
from contextlib import closing
from hashlib import sha256
from itertools import chain
from time import perf_counter

import pytest


def _sport_result(result):
    # The validated chain starts at a different Saved owner and revision.
    # Retain links by their exact target indexes, including cross-log links.
    data = result.model_dump(mode="json")
    rally, timeline, stamina = data["rally_log"], data["timeline_log"], data["stamina_log"]
    labels = {rally["input_snapshot_hash"]: "input"}
    for kind, log in (("rally", rally), ("timeline", timeline)):
        log["input_snapshot_hash"] = labels[log["input_snapshot_hash"]]
        for i, event in enumerate(log["events"]):
            event["previous_event_hash"] = labels[event["previous_event_hash"]]
            if "rally_event_hash" in event:
                event["rally_event_hash"] = labels[event["rally_event_hash"]]
            labels[event["event_hash"]] = event["event_hash"] = f"{kind}-{i}"
        log["match_log_hash"] = labels[log["match_log_hash"]]
    stamina["timeline_log_hash"] = labels[stamina["timeline_log_hash"]]
    for i, step in enumerate(stamina["transitions"]):
        for key in ("previous_transition_hash", "source_timeline_event_hash"):
            step[key] = labels[step[key]]
        labels[step["transition_hash"]] = step["transition_hash"] = f"transition-{i}"
    stamina["match_log_hash"] = labels[stamina["match_log_hash"]]
    return data


@pytest.mark.pr_critical
def test_sport_comparison_preserves_link_targets_and_carried_fatigue():
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine
    from tests.domain.test_match_stamina import _context

    def play(anchor, fatigue=0.0):
        return MatchEngine(rng=DeterministicRng(919)).simulate(
            _context(fatigue_a=fatigue), log_anchor_hash=anchor * 64,
        )

    first, second = play("a"), play("b")
    assert first.model_dump(mode="json") != second.model_dump(mode="json")
    sport = _sport_result(first)
    assert sport == _sport_result(second)
    timeline = sport["timeline_log"]["events"]
    assert next(row["rally_event_hash"] for row in timeline if "rally_event_hash" in row) == "rally-0"
    stamina = sport["stamina_log"]
    assert stamina["transitions"][-1]["source_timeline_event_hash"] == f"timeline-{len(timeline)-1}"
    tired = _sport_result(play("a", -0.2))
    assert stamina["initial_states"] != tired["stamina_log"]["initial_states"]


def _read_sport(path, run, branch):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.domain.canonical_records import canonical_bytes
    from beta_engine.experiment_gen2 import history_lookup
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, _event_model

    def digest(value):
        return sha256(canonical_bytes(value)).hexdigest()

    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch, pointer=branch)) as rt:
        assert rt.world.weekly_rng == "sport-rng.v3"
        archived = (history_lookup.decode_event(history_lookup.read(rt.sink, key), _event_model)
                    for key in rt.closed["cp.events"].element_digests(rt.sink))
        matches, raw, slots = [], [], []
        for event in chain(archived, rt.cp.events):
            if not getattr(event, "accepted", ()):
                continue
            snapshot = event.snapshot_fingerprint
            slot = [event.week.ordinal, event.number]
            slots.append((slot, digest([p.model_dump(mode="json") for p in event.players])))
            for match in event.accepted:
                result = match.result
                assert result.rally_log and result.timeline_log and result.stamina_log
                raw.append(digest(result.model_dump(mode="json")))
                sport = _sport_result(result)
                inputs = match.model_dump(mode="json", include={
                    "input_context", "canonical_projections", "projection_policy", "state_policy", "effective_health",
                })
                # The slot hash includes its Run and Branch. Check the full
                # owner link locally and compare the dated slot and its roster.
                assert match.source_checkpoint_fingerprint == snapshot
                for projection in inputs["canonical_projections"]:
                    assert projection["source_sporting_fingerprint"] == snapshot
                    projection["source_sporting_fingerprint"] = slot
                effects = [effect.model_dump(mode="json", exclude={
                    "source_checkpoint_fingerprint", "result_fingerprint",
                }) for effect in match.effects]
                matches.append((match.match_id, match.seed, digest(inputs), match.week.ordinal, match.sequence,
                                digest(sport), digest(sport["rally_log"]), digest(effects), len(result.rally_log.events)))
        rankings = []
        for ordinal in range(rt.state.week.ordinal + 1):
            snapshot = rt.ranking_at(ordinal)
            rows = [row.model_dump(mode="json", exclude={
                "counted_results": {"__all__": {"source_fingerprint"}},
                "disciplinary_zeros": {"__all__": {"source_fingerprint", "run_id", "branch_id"}},
            }) for row in snapshot.rows]
            rankings.append(digest([snapshot.week.model_dump(mode="json"), snapshot.policy.model_dump(mode="json"), rows]))
        players = {
            key: digest([player.model_dump(mode="json") for player in collection])
            for key, collection in (
                ("lifecycle", rt.lifecycle[max(rt.lifecycle)].players),
                ("sporting", rt.cp.players),
                ("health", rt.health.players),
            )
        }
        return {
            "raw_result_digest": digest(raw), "head": rt.head_id, "root": rt.head_root, "active_events": len(rt.windows["cp.events"].objs),
            "closed_events": rt.windows["cp.events"].base, "closed_results": rt.closed["tour.results"].base,
            "sport": {"matches": matches, "slots": slots, "rankings": rankings, "players": players},
        }


def _inspect(career):
    result = subprocess.run(
        [sys.executable, "-m", "tests.api.test_gen2_w52_sport_order", str(career.database), career.run, career.source],
        check=True, stdout=subprocess.PIPE, text=True, timeout=1_200,
    )
    return json.loads(result.stdout)


def _play(directory, key, *, chronological):
    from beta_engine.experiment_gen2 import managed_profiles, managed_w52_campaign, native_creation
    from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
    from tests.support.gen2_native import NativeCareer

    directory.mkdir()
    database = directory / "career.sqlite"
    profile = managed_profiles.resolve_profile(key)
    request = managed_w52_campaign.selection(profile.clock, chronological=chronological)
    options = dict(name="Synthetic native W52", clock=profile.clock, generation=profile.generation,
                   weekly_rng="sport-rng.v3", edition_package=managed_profiles.package(profile))
    preview = native_creation.create(database, **options)
    opening = native_creation.create(database, **options, confirmation=preview["preview_fingerprint"])
    career = NativeCareer(database, opening)
    started = perf_counter()
    saved = _play_segment(career, request, 1, 26, career.root)
    elapsed = perf_counter() - started
    record = _inspect(career)
    assert record["head"] == saved["saved_head_revision_id"]
    sport = record.pop("sport")
    assert len(sport["rankings"]) == 26
    assert len({row[0] for row in sport["matches"]}) == len(sport["matches"]) == 487
    assert {row[0] for row in sport["matches"]} == set(saved["matches"])
    print(key, record, "play_seconds", elapsed, "bytes", database.stat().st_size,
          "rallies", sum(row[-1] for row in sport["matches"]), flush=True)
    _replay_from_root(career, saved, timeout=1_200)
    assert _inspect(career) == {**record, "sport": sport}
    return record, sport


@pytest.mark.long_season
def test_chronological_order_closes_w52_results_without_changing_v3_sport(tmp_path):
    from beta_engine.experiment_gen2.managed_profiles import W52_CAMPAIGN, W52_CHRONOLOGICAL

    new, ordered = _play(tmp_path / "ordered", W52_CHRONOLOGICAL, chronological=True)
    old, legacy = _play(tmp_path / "id", W52_CAMPAIGN, chronological=False)
    assert old["root"] != new["root"]
    assert old["closed_results"] == 0 and new["closed_results"] == 3
    assert new["active_events"] < old["active_events"]
    assert new["closed_events"] > old["closed_events"]
    assert legacy == ordered


if __name__ == "__main__":
    print(json.dumps(_read_sport(*sys.argv[1:])))
