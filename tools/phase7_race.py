"""Isolate Race, selection and SQLite draw capture. No assertion about a particular real season."""
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import resource
import sys
import time

from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.domain.finals import (
    WorldTourFinalsParticipantSelectionConfiguration,
    WorldTourFinalsRaceConfiguration,
    WorldTourFinalsRaceInput,
    WorldTourFinalsRacePlayer,
    WorldTourFinalsRaceResult,
    calculate_world_tour_finals_race,
    select_world_tour_finals_participants,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.fax_finals_draw import capture
from sqlalchemy import event
from sqlalchemy.engine import Engine

PLAN = FaxReferenceFinalsPlan.model_validate_json(Path("tests/support/fax_reference_finals_v1.json").read_bytes())
OWNER = dict(run_id="run", branch_id="branch")
QUERIES = 0


@event.listens_for(Engine, 'before_cursor_execute')
def count(*args):
    global QUERIES
    QUERIES += 1


def measure():
    io = dict(line.split(': ') for line in Path("/proc/self/io").read_text().splitlines())
    return (time.perf_counter(), time.process_time(), QUERIES, int(io["read_bytes"]), int(io["write_bytes"]))


def timed(tag, fn, *args, **kwargs):
    before = measure()
    obj = fn(*args, **kwargs)
    delta = [round(y-x, 6) for x,y in zip(before,measure())]
    print("RACE7", tag, json.dumps([*delta, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss]), flush=True)
    return obj


def inputs():
    common = dict(**OWNER, target_season_index=0, finals_event_id=PLAN.finals_event_id,
                  calendar_content_fingerprint="c"*64, adopted_by_command_id="freeze-internal-fixture")
    cfg = WorldTourFinalsRaceConfiguration(
        **common, eligible_categories=tuple(PLAN.eligible_categories), best_n=PLAN.race_best_n,
        cutoff_week=RankingWeek(season_index=0,week=PLAN.cutoff_week),
        cutoff_official_ranking_fingerprint="a"*64, cutoff_transition_fingerprint="b"*64,
    )
    players = tuple(WorldTourFinalsRacePlayer(player_id=f"p{x}",tie_break_token=f"tie{x:04}") for x in range(914))
    matches = []
    for idx in range(78):
        # Same population and award counts as the long path, explicitly synthetic identities.
        eid = f"FAX-ACCEPT-WT-{idx+1:03}"
        for j in range(36 if idx%2==0 else 52):
            matches.append(WorldTourFinalsRaceResult(
                **OWNER, edition_id=eid, event_id=eid, player_id=players[(idx*37+j)%len(players)].player_id,
                completed_week=RankingWeek(season_index=0,week=1+idx*59//78),race_points=1+(j*13+idx)%800,
                source_award_fingerprint=hashlib.sha256(f"{idx}-{j}".encode()).hexdigest()))
    assert len(matches)==3432
    source = WorldTourFinalsRaceInput(**OWNER, target_season_index=0, cutoff_week=cfg.cutoff_week,
        cutoff_official_ranking_fingerprint=cfg.cutoff_official_ranking_fingerprint,
        eligibility_fingerprint=cfg.eligibility_fingerprint, policy_id=cfg.policy_id, best_n=cfg.best_n,
        players=players, eligible_results=tuple(matches))
    return common, cfg, source


def selected(common, race):
    config = WorldTourFinalsParticipantSelectionConfiguration(**common, participant_capacity=PLAN.capacity,
        direct_entry_event_ids=tuple(PLAN.direct_entry_event_ids),race_snapshot_fingerprint=race.fingerprint)
    winners = tuple(zip(PLAN.direct_entry_event_ids, ('p74', 'p111'), strict=True))
    field = select_world_tour_finals_participants(configuration=config,race_snapshot=race,direct_entry_winners=winners)
    assert len(field.participants)==8
    return config, field


def measure_case():
    common,cfg,source = timed("inputs", inputs)
    race = timed("calculate", calculate_world_tour_finals_race, source)
    config,field = timed("selection", selected, common, race)
    capture_args = (cfg, race, config, field)
    result = timed("capture",capture,capture_args,231,PLAN)
    digest = timed("digest",canonical_hash,result)
    print("DRAW7",digest,len(json.dumps(result)),race.fingerprint,field.fingerprint)
    return digest


if __name__ == "__main__":
    base = measure_case()
    if "profile" in sys.argv:
        pr = cProfile.Profile()
        assert base == pr.runcall(measure_case)
        stats = pstats.Stats(pr)
        rows = [[Path(k[0]).name+':'+str(k[1])+':'+k[2],v[1],round(v[2],4),round(v[3],4)] for k,v in stats.stats.items() if 'beta_engine' in k[0]]
        for field in (2,3):
            print("RACE_PROFILE",field,json.dumps(sorted(rows,key=lambda a:a[field],reverse=True)[:26]))
