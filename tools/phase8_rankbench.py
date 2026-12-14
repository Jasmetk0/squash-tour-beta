"""A/B/B/A timing for the actual Official calculator and a controlled W52 L5 weekend."""
import os,sys,resource,time,json,hashlib,subprocess
from pathlib import Path
from statistics import median

def start():
    return [time.monotonic(),time.process_time(),*[int(s.split(":")[1]) for s in Path("/proc/self/io").read_text().splitlines()[:6]]]

def delta(first):
    names=["wall","cpu","rchar","wchar","syscr","syscw","read_bytes","write_bytes"]
    return dict(zip(names,[round(v-w,6) for v,w in zip(start(),first)]))

def calc(tag):
    from tests.domain.test_calendar_official_ranking import p,r,w,z,calc,OfficialRankingPolicy,RunCalendar
    clock=RunCalendar.fax_default(start_year=2000,season_count=3)
    policy=OfficialRankingPolicy(policy_id="Best 15",best_n=15)
    players=tuple(p("p"+str(i)) for i in range(914))
    results=tuple(r("p"+str(i%914),"event"+str(i//44),w(0,1+i%58),w(0,2+i%58),
                  pts=1+i%103,duration=22 if i%7==0 else None) for i in range(3432))
    for penalties in (0,32,128):
        zeros=tuple(z("p"+str(i%73),w(0,35+i%22),zero_id="z"+str(i),duration=9) for i in range(penalties))
        prev=calc(clock,w(0,59),players,results,zeros=zeros,policy=policy)
        snapshots=[]
        for _ in range(5):
            before=start()
            actual=calc(clock,w(0,60),players,results,prev,zeros,policy)
            snapshots.append(delta(before))
            assert len(actual.rows)==914
        print("R8S",json.dumps(dict(tag=tag,penalties=penalties,fingerprint=actual.fingerprint,
            previous=prev.fingerprint,inputs=actual.input_fingerprint,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            wall=median(row["wall"] for row in snapshots),cpu=median(row["cpu"] for row in snapshots),samples=snapshots)))


def play(tag,db,n,offset):
    from segment import segment
    from types import SimpleNamespace
    args=SimpleNamespace(mode="segment",database=Path(db),population=256,width=52,editions=8,size=8,weeks=int(n),offset=int(offset))
    start_t=start()
    segment(args)
    print(json.dumps(dict(op="footprint",**delta(start_t))))


def summarize(tmp):
    rows=[json.loads(line[4:]) for line in (tmp/"ranking.txt").read_text().splitlines() if line.startswith("R8S ")]
    assert len(rows)==12
    for cnt in (0,32,128):
        group=[r for r in rows if r["penalties"]==cnt]
        for key in ["previous","inputs","fingerprint"]:
            assert len({r[key] for r in group})==1
    proofs=[]
    for tag in ("A0","B1","B2","A3"):
        rows=[json.loads(line) for line in (tmp/(tag+".txt")).read_text().splitlines() if line.startswith("{")]
        weeks=[r for r in rows if r["op"]=="week"]
        assert len(weeks)==3
        identities=[{k:w[k] for k in ("logical","root","inspected","commands","matches","saved","rankings")} for w in weeks]
        report=next(r for r in rows if r["op"]=="replay")
        assert report["report"]["anchor"]=="not-used"
        proof=hashlib.sha256(json.dumps([identities,report["report"]],sort_keys=True).encode()).hexdigest()
        proofs.append(proof)
        print("R8P",json.dumps(dict(tag=tag,proof=proof,week_wall=sum(r["wall"] for r in weeks),
            week_cpu=sum(r["cpu"] for r in weeks),transition=sum(r["times"]["transition"] for r in weeks),
            commands=sum(len(w["commands"]) for w in weeks),matches=sum(len(w["matches"]) for w in weeks),
            saved=sum(len(w["saved"]) for w in weeks),replay=report["wall"],
            metrics=[r for r in rows if r["op"] in ("closed","footprint","restart_inspect")],
            opens=[r["wall"] for r in rows if r["op"]=="open"])))
    assert len(set(proofs))==1

if __name__=="__main__":
    if sys.argv[1]=="calc":calc(sys.argv[2])
    if sys.argv[1]=="play":play(*sys.argv[2:])
    if sys.argv[1]=="summary":summarize(Path(os.environ["RUNNER_TEMP"]))
