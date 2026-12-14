"""Deterministic throwaway closed-prefix controls. No persisted data or runner artifacts."""
from contextlib import closing,contextmanager
import cProfile
import hashlib
import json
import os
from pathlib import Path
import pstats
import resource
import subprocess
import sys
import time

from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2.inspection_workers import _Read
from beta_engine.experiment_gen2.ledger import G2IntegrityError,u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
from beta_engine.domain.tournaments.inspection_inputs import match_digest,tournament_digest
from beta_engine.domain.run_packages import canonical_hash


def check_error(name,func,expected):
    try:
        func()
    except expected as exc:
        print("P8NEG",name,type(exc).__name__)
    else:
        raise AssertionError(name)


@contextmanager
def rollback(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    finally:
        db.execute("ROLLBACK")


def read(rt):
    eds=history._directory(rt,"tour.editions")
    events=history._directory(rt,"cp.events")
    return history._project_tail(rt,eds,events)


def integrity(rt):
    db=rt.store.db
    events=history._directory(rt,"cp.events")
    segs=rt.closed["cp.events"].segments(rt.sink)
    assert len(segs)>1
    original=read(rt)
    assert original
    first=next(d for d in events if history._read(rt,d).startswith('{"accepted":') and json.loads(history._read(rt,d))["accepted"])
    with rollback(db):
        assert db.execute("UPDATE l5_blobs SET body=? WHERE digest=?",(b"damaged",first)).rowcount==1
        check_error("changed-old-event",lambda:read(rt),G2IntegrityError)
    with rollback(db):
        assert db.execute("DELETE FROM l5_blobs WHERE digest=?",(segs[0],)).rowcount==1
        check_error("missing-segment",lambda:read(rt),G2IntegrityError)
    with rollback(db):
        assert db.execute("UPDATE l5_blobs SET body=(SELECT body FROM l5_blobs WHERE digest=?) WHERE digest=?",
                          (segs[-1],segs[0])).rowcount==1
        check_error("substitute-real-segment",lambda:read(rt),G2IntegrityError)
    with rollback(db):
        changed=db.execute("UPDATE l5_index SET position=-1 WHERE kind='match'").rowcount
        assert changed>0 and read(rt)==original
        print("P8NEG stale-index-ignored",changed)
    for run,branch in (("foreign","branch"),("run","foreign")):
        bad=_Read(run,branch,rt.sink)
        check_error("foreign-"+("run" if run!="run" else "branch"),lambda:history._event(bad,first),G2IntegrityError)
    with rollback(db):
        slot=json.loads(history._read(rt,first))
        result=slot["accepted"][0]["result"]
        result["winner_player_id"]=result["loser_player_id"]
        wrong=rt.store.put_blob(u_text(slot))
        check_error("altered-result-with-fresh-blob-hash",lambda:history._event(rt,wrong),ValueError)
    assert read(rt)==original
    print("P8NEG rollback-reverified",len(original))
    with closing(rt.store.fresh_reader()) as reader:
        assert reader.get_blob(first)==history._read(rt,first)


def profile(rt):
    p=cProfile.Profile()
    actual=p.runcall(read,rt)
    records=[[Path(k[0]).name+":"+k[2],v[1],round(v[2],5),round(v[3],5)]
             for k,v in pstats.Stats(p).stats.items()]
    print("P8PROF",Path.cwd().name,json.dumps(sorted(records,key=lambda a:a[-1],reverse=True)[:28]))
    assert actual


def stamp():
    stats=dict(x.split(": ") for x in Path("/proc/self/io").read_text().splitlines())
    return [time.perf_counter(),time.process_time(),*[int(stats[k]) for k in ("read_bytes","write_bytes","rchar","wchar")]]


def timed(rt):
    start=stamp()
    rows=read(rt)
    delta=[round(y-x,5) for x,y in zip(start,stamp())]
    assert len(rows)>=2
    stats=dict(rt.store.serial_encoding_stats)
    if os.environ["G2_CPP_CANONICAL"]=="verify" and Path.cwd().name=="candidate":
        assert stats["calls"]==stats["verified"]>0
    code=canonical_hash({"head":rt.head_id,"root":rt.head_root,"cp":rt.cp_fp,"tour":rt.tour_fingerprint,
            "rows":[[eid,text,[x.model_dump(mode="json") for x in entries]] for eid,(text,entries) in rows.items()]})
    print("P8SMALL",json.dumps([Path.cwd().name,os.environ["G2_CPP_CANONICAL"],len(rows),
         rt.closed["cp.events"].base,delta,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,code,stats]))


if __name__=="__main__":
    assert __debug__ and os.environ["SQUASH_GEN2_MAX_READERS"]=="1"
    with closing(L5Store(Path(os.environ["RUNNER_TEMP"])/"copy.db")) as store:
        with closing(L5Runtime.open(store,"run","branch",semantic=True)) as rt:
            assert not rt.pending and not rt.sink.pending
            {"integrity":integrity,"profile":profile,"timed":timed}[sys.argv[1]](rt)
