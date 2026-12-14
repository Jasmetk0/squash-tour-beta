"""Production snapshots and validated JSON replies. Cost experiment, not a runtime mode."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
import json
import multiprocessing as mp
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from types import SimpleNamespace
import matrix

from scripts import benchmark_match_engine as bench
from beta_engine.core import DeterministicRng
from beta_engine.domain.matches import MatchEngine
from beta_engine.domain.matches.inputs import MatchInputSnapshot
from beta_engine.domain.matches.models import MatchResult
from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer

def build_snapshot(match_id, a, b, best_of, seed):
    """The Run/slot service input path: snapshot, every effective input, dump."""
    from beta_engine.domain.matches.control import RallyCalibrationProfile
    from beta_engine.domain.matches.formats import (
        EffectiveMatchFormatSnapshot,
        MatchFormat,
        official_match_format_snapshot,
    )
    from beta_engine.domain.matches.inputs import MatchInputSnapshot

    context = bench.context_for(match_id, a, b, best_of)
    return MatchInputSnapshot.create(
        context=context,
        effective_match_format=official_match_format_snapshot() if best_of == 5 else
        EffectiveMatchFormatSnapshot.create(
            format=MatchFormat(best_of=best_of, games_to=11, win_by=2),
            source_scope="tournament_edition_override", source_key="tournament-edition"),
        simulation_seed=seed, match_engine_version="benchmark",
        rally_calibration_profile=RallyCalibrationProfile(),
    )

def simulate(snapshot):
    return MatchEngine(rng=DeterministicRng(snapshot.simulation_seed)).simulate(
        snapshot.context, log_anchor_hash=snapshot.snapshot_hash,
        effective_match_timing=snapshot.effective_match_timing,
        effective_match_stamina=snapshot.effective_match_stamina,
        rally_calibration_profile=snapshot.rally_calibration_profile,
        effective_match_gameplans=snapshot.effective_match_gameplans,
        effective_rally_rules=snapshot.effective_rally_rules,
        effective_match_health=snapshot.effective_match_health,
    )

def io():
    return {k:int(v) for k,v in (line.split(':') for line in Path("/proc/self/io").read_text().splitlines())}

def worker(data):
    start=time.process_time()
    value=MatchInputSnapshot.model_validate_json(data)
    if value.model_dump_json().encode()!=data:
        raise ValueError("input drift")
    with active_writer(writer):
        encoded=simulate(value).model_dump_json().encode()
    return encoded,os.getpid(),time.process_time()-start,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

def init():
    global writer
    writer=configured_writer(SimpleNamespace(serial_encoding_stats={}))
    if writer is None:
        raise RuntimeError("C++ module unavailable")

def batch(pool,cases):
    io_before=io()
    t,c=time.perf_counter(),time.process_time()
    tx=rx=0
    validation=0.0
    stats={}
    accepted=[]
    if pool:
        payload=[case.model_dump_json().encode() for case in cases]
        tx=sum(map(len,payload))
        for case,(raw,pid,used,rss) in zip(cases,pool.map(worker,payload),strict=True):
            tick=time.process_time()
            result=MatchResult.model_validate_json(raw)
            if result.match_id!=case.match_id or result.rally_log.input_snapshot_hash!=case.snapshot_hash:
                raise RuntimeError("result drift")
            validation+=time.process_time()-tick
            rx+=len(raw)
            count,total,peak=stats.get(pid,(0,0,0))
            stats[pid]=(count+1,total+used,max(peak,rss))
            accepted.append(result)
    else:
        accepted=[simulate(case) for case in cases]
    wall,cpu=time.perf_counter()-t,time.process_time()-c
    delta={k:v-io_before[k] for k,v in io().items()}
    digest=bench.digest([result.model_dump(mode="json") for result in accepted])
    if len(cases)==24 and digest!="2cad1b21a6f57587f2517756bf784f7caf653df237d63b605fce3ee3486bedf4":
        raise RuntimeError(f"Golden mismatch {digest}")
    return dict(count=len(cases),wall=wall,cpu=cpu,validation=validation,
                workers=list(stats.values()),tx=tx,rx=rx,parent_io=delta,digest=digest)

def trial(n):
    init()
    samples=[build_snapshot(*case) for case in bench.match_set()]
    pool=ProcessPoolExecutor(max_workers=n,mp_context=mp.get_context("spawn"),initializer=init) if n else nullcontext()
    with active_writer(writer),pool as p:
        values=[batch(p,samples[:count]) for count in (24,1,2,8,24)]
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    print(json.dumps(dict(n=n,batches=values,parent_cpu=time.process_time(),
        worker_cpu=child.ru_utime+child.ru_stime,peak_parent=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)))

def verify():
    hashes=None
    for n in (0,2,4,4,2,0):
        with subprocess.Popen([sys.executable,__file__,str(n)],stdout=subprocess.PIPE,text=True) as child:
            peak=matrix.sample_peak(child)
            out=child.stdout.read()
            if child.returncode:
                raise SystemExit(child.returncode)
        row=json.loads(out)
        now=[b["digest"] for b in row["batches"]]
        if hashes is None:
            hashes=now
        assert hashes==now
        print("IPC",json.dumps(dict(tree_peak_kib=peak,**row)),flush=True)
    print("IPC VERIFIED",hashes)

if __name__=="__main__":
    if len(sys.argv)>1:
        trial(int(sys.argv[1]))
    else:
        verify()
