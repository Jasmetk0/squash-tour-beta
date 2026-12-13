"""W7 only. Compare full semantic projection to a read model over a pinned, previously replayed root."""
from collections import defaultdict
from contextlib import closing, contextmanager
import json
from pathlib import Path
import resource
import sys
import time
from types import SimpleNamespace

from beta_engine.application.calendar_tour_evidence import append_contributions, counted_sources, project_edition
from beta_engine.application.native_canonical_ranked_awards import _scoreline
from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek
from beta_engine.domain.rankings.calendar_official import CalendarRankingResult
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot, completed_tournaments, global_replay_projection_scope
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.result_authority import TournamentMatchResultAuthority, assemble_knockout_result_facts
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store, _event_model
from tools.gen2_fax_w7 import RUN, BRANCH, sha

INPUT = "c4b251085ad4ef7f1122a7a9282cbcb941501e181037676784f542998d4bbfb3"
ROOT = "b038b5e6a8d8d101203af09f979aedd31dca2f3ce555e58a418eba8757d4b2ef"
REFERENCE = ("d24c8eba23677cbbfe3abb4139434b764790041e445bcc99e60da01cae2e99ef",
             "2a0003928cdcd4b66d79a70bc84a04c7cd3bccaa97a6d01c060f9ad07bc0f7d2")
DIRECTORY = Path("fax-verification")
times = defaultdict(float)


@contextmanager
def stage(name):
    t = time.perf_counter()
    yield
    times[name] += time.perf_counter() - t


def blob(rt, digest):
    with stage("inflate_and_digest"):
        return rt.store.get_blob(digest)


def decode(rt, digest):
    text = blob(rt, digest)
    with stage("json"):
        return json.loads(text)


def publications(rt):
    records = {}
    sealed = rt.closed["tour.results"]
    assert sealed.to_json() == rt.summary["closed"]["tour.results"]
    digests = sealed.element_digests(rt.sink)
    assert len(digests) == sealed.base == 8
    for digest, expected in zip(digests, rt.summary["ranking_results"], strict=True):
        row = decode(rt, digest)
        assert row["calendar"] == rt.clock.to_metadata()
        assert row["results"] == expected["results"] and row["edition_id"] == expected["edition_id"]
        assert row["edition_id"] not in records
        records[row["edition_id"]] = tuple(CalendarRankingResult.model_validate_json(json.dumps(item))
                                             for item in row["results"])
    return records


def collect_events(rt, digests, strict):
    week = []
    for digest in digests:
        text = blob(rt, digest)
        with stage("json"):
            raw = json.loads(text)
        model = _event_model(raw)
        if model is CalendarNativeSportingWeek:
            if week:
                yield week
                week = []
            continue
        assert model is GlobalSlot and raw["schema_version"] == "calendar_global_slot.v4"
        assert (raw["run_id"], raw["branch_id"]) == (RUN, BRANCH)
        if strict:
            with stage("validate_native_slots_including_matches"):
                week.append(model.model_validate_json(text))
        else:
            week.append(raw)
    if week:
        yield week


def project_strict(week, authorities):
    with global_replay_projection_scope():
        with stage("rebuild_terminal_tournaments"):
            events = completed_tournaments(week)
        for event in events:
            eid = event.tournament_id
            with stage("check_terminal_and_recompute_awards"):
                evidence, rows = project_edition(authorities[eid], event, week)
            yield eid, evidence, rows


def match_views(week, authorities):
    by_event = defaultdict(dict)
    for slot in week:
        assert not slot.get("walkovers") and not slot.get("inherited_match_ids")
        schedule = {m["match_id"]: m for m in slot["scheduled"]}
        assert len(schedule) == len(slot["scheduled"]) == len(slot["accepted"])
        for match in slot["accepted"]:
            mid = match["match_id"]
            item = schedule.pop(mid)
            eid = item["edition_id"]
            authority = authorities[eid]
            result = match["result"]
            assert slot["week"] == match["week"] == authority.edition.week.model_dump(mode="json")
            assert (match["run_id"], match["branch_id"]) == (RUN, BRANCH)
            assert match["source_saved_head"] == authority.canonical_binding.saved_revision_id
            assert mid == result["match_id"] and match["seed"] == item["seed"]
            pair = result["player_a_id"], result["player_b_id"]
            assert pair[0] != pair[1] and set(pair) == {result["winner_player_id"], result["loser_player_id"]}
            assert mid not in by_event[eid]
            game = SimpleNamespace(sets=[SimpleNamespace(**g) for g in result["sets"]],
                                   winner_player_id=result["winner_player_id"],
                                   termination_reason=result.get("termination_reason"))
            view = dict(match_id=mid, slot=slot["number"], player_a_id=pair[0], player_b_id=pair[1],
                        winner_player_id=result["winner_player_id"], rally_count=len(result["rally_log"]["events"]))
            by_event[eid][mid] = view, result["loser_player_id"], _scoreline(game), match["seed"]
        assert not schedule
    return by_event


def stages(authority, played):
    draw = authority.draw
    plan = authority.canonical_binding.plan(draw)
    automatic = dict(plan.topology.bye_winners)
    assert set(played) == {p.match_id for p in plan.topology.plans}
    results = []
    for bracket in (*draw.qualification_brackets, draw.main):
        for node in bracket.nodes:
            mid = node.node_id
            if mid in automatic:
                winner, loser, score = automatic[mid], None, "BYE"
            else:
                view, loser, score, seed = played[mid]
                assert seed == plan.match_seed(mid)
                winner = view["winner_player_id"]
            results.append(TournamentMatchResultAuthority(
                match_id=mid, draw_type=bracket.draw_type, round_number=node.round_number,
                bracket_position=node.round_sequence, winner_player_id=winner,
                loser_player_id=loser, scoreline=score,
            ))
    facts = assemble_knockout_result_facts(draw=draw, matches=tuple(results))
    return {player.player_id: player.reached_stage for player in facts.players}


def project_pinned(week, authorities, saved):
    with stage("inspect_raw_match_identities"):
        groups = match_views(week, authorities)
    for eid, played in sorted(groups.items()):
        with stage("check_draw_and_derive_stages"):
            finish = stages(authorities[eid], played)
            rows = saved[eid]
            assert {r.player_id for r in rows} == set(finish)
            assert all(r.edition_id == eid for r in rows)
            evidence = {
                "results": [{**r.model_dump(mode="json"), "stage": finish[r.player_id]} for r in rows],
                "matches": [played[mid][0] for mid in sorted(played)],
            }
        yield eid, evidence, rows


def project(rt, strict):
    rt._check_head()
    assert rt.head_root == ROOT and not rt.pending and not rt.state.editions
    version = rt.store.db.execute("PRAGMA data_version").fetchone()
    with stage("directories"):
        editions, events = _directory(rt, "tour.editions"), _directory(rt, "cp.events")
    authorities = {}
    for digest in editions:
        text = blob(rt, digest)
        with stage("validate_closed_authorities"):
            authority = CalendarEditionAuthority.model_validate_json(text)
            eid = authority.edition.edition_id
            assert authority.result_confirmed and authority.tournament_fingerprint and eid not in authorities
            authorities[eid] = authority
    assert len(authorities) == 8
    saved = None if strict else publications(rt)
    evidence, contributions = {}, {}
    counted = counted_sources(rt.state)
    for week in collect_events(rt, events, strict):
        projection = project_strict(week, authorities) if strict else project_pinned(week, authorities, saved)
        for eid, view, rows in projection:
            with stage("assemble_view_and_contributions"):
                assert eid not in evidence
                evidence[eid] = json.loads(json.dumps(view, separators=(",", ":"), ensure_ascii=False))
                append_contributions(contributions, rows, rt.state.week, counted)
    assert evidence.keys() == authorities.keys()
    assert version == rt.store.db.execute("PRAGMA data_version").fetchone()
    rt._check_head()
    return evidence, contributions


def reject_damaged(rt):
    db = rt.store.db
    for name in ("tour.editions", "tour.results", "cp.events"):
        digest = rt.closed[name].element_digests(rt.sink)[0]
        db.execute("BEGIN IMMEDIATE")
        try:
            assert db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", digest)).rowcount == 1
            try:
                project(rt, False)
            except G2IntegrityError as exc:
                print("CORRUPTION_REFUSED", name, str(exc)[:96])
            else:
                raise AssertionError(name)
        finally:
            db.rollback()


def individual_matches(rt):
    from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
    from beta_engine.experiment_gen2.ledger import u_text

    count = 0
    for digest in _directory(rt, "cp.events"):
        raw = decode(rt, digest)
        for match in raw.get("accepted", ()):
            with stage("encode_fragment"):
                encoded = u_text(match)
            with stage("validate_individual_continuation"):
                CalendarContinuationMatch.model_validate_json(encoded)
            count += 1
    assert count == 344
    print("W7_MATCH_CONTROL", count, json.dumps(times), flush=True)
    with (DIRECTORY / "match-control.json").open("x") as out:
        json.dump(times, out, indent=2)


def main(mode):
    source = DIRECTORY / "seed.db"
    assert sha(source) == INPUT
    assert mode in ("strict", "pinned", "damage", "matches")
    with closing(L5Store(source, run_id=RUN)) as store:
        with closing(L5Runtime.open(store, RUN, BRANCH, semantic=True)) as rt:
            if mode == "matches":
                return individual_matches(rt)
            if mode == "damage":
                reject_damaged(rt)
                return
            start, cpu = time.perf_counter(), time.process_time()
            view = project(rt, mode == "strict")
            report = dict(mode=mode, seconds=time.perf_counter()-start, cpu=time.process_time()-cpu,
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          stages=dict(times), hashes=[canonical_hash(value) for value in view])
            print("W7_PROFILE", json.dumps(report), flush=True)
            assert tuple(report["hashes"]) == REFERENCE
            assert sha(source) == INPUT
            with (DIRECTORY / (mode + ".json")).open("x") as out:
                json.dump(report, out, indent=2)


if __name__ == "__main__":
    main(sys.argv[1])
