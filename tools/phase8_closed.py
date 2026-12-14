"""A/B/B/A timing for the actual Official calculator and a controlled W52 L5 weekend."""
import os,sys,resource,time,json,hashlib,subprocess
from pathlib import Path
from statistics import median

def start():
    return [time.monotonic(),time.process_time(),*[int(s.split(":")[1]) for s in Path("/proc/self/io").read_text().splitlines()[:6]]]

def delta(first):
    names=["wall","cpu","rchar","wchar","syscr","syscw","read_bytes","write_bytes"]
    return dict(zip(names,[round(v-w,6) for v,w in zip(start(),first)]))

def check(tag):
    import runpy
    from tempfile import TemporaryDirectory
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    import beta_engine.experiment_gen2.runtime_l5 as l5
    assert Path(l5.__file__).is_relative_to(Path.cwd())
    t=runpy.run_path(str(Path.cwd().parent/"candidate"/"tests/experiment_gen2/test_closed_ranking.py"))
    with TemporaryDirectory() as tmp:
        checks=[]
        for i,name in enumerate((t['RESULTS'], t['SUBS'])):
            build = t['result'] if not i else t['submission']
            for slot in (0,1):
                rt=t["runtime"](Path(tmp)/f"test{i}{slot}.db")
                try:
                    keys=t['append'](rt,name,build(1))
                    t['read'](rt,name)
                    rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?",(keys[slot],))
                    try:
                        t['read'](rt,name)
                    except G2IntegrityError:
                        checks.append(True)
                    else:
                        checks.append(False)
                finally:
                    rt.store.close()
    print("RP8NEG",tag,json.dumps(checks))
    if tag.startswith("B"):assert all(checks)


def calc(tag):
    import runpy, tempfile
    from beta_engine.experiment_gen2.ledger import u_text
    t=runpy.run_path(str(Path.cwd().parent/"candidate"/"tests/experiment_gen2/test_closed_ranking.py"))
    db=Path(os.environ["RUNNER_TEMP"])/(tag+"-append.db")
    rt=t["runtime"](db)
    series={}
    try:
        for index,name in enumerate([t["RESULTS"],t["SUBS"]]):
            grows=[]
            for event in range(80):
                if not index:
                    t["append"](rt,name,t["result"](event,43))
                else:
                    t["append"](rt,name,*(t["submission"](event*43+n) for n in range(43)))
                before=start()
                value=t["read"](rt,name)
                grows.append(delta(before))
            if not index:
                assert len(value[0])==3440
                proof=hashlib.sha256(b"".join(row[-1] for row in value[0])).hexdigest()
            else:
                assert len(value)==3440
                proof=hashlib.sha256(u_text([s.model_dump(mode="json") for s in value]).encode()).hexdigest()
            before=start()
            for _ in range(100):
                t["read"](rt,name)
            hot=delta(before)
            def total(rows):
                return {k:round(sum(r[k] for r in rows),6) for k in rows[0]}
            series[name]=dict(proof=proof,growth=total(grows),last10=total(grows[-10:]),hot100=hot,
                rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        wal=Path(str(db)+"-wal").stat().st_size
    finally:
        rt.store.close()
    print("RP8",json.dumps(dict(tag=tag,series=series,db=db.stat().st_size,wal=wal)))


def play(tag,db,n,offset):
    from segment import segment
    from types import SimpleNamespace
    args=SimpleNamespace(mode="segment",database=Path(db),population=256,width=52,editions=8,size=8,weeks=int(n),offset=int(offset))
    start_t=start()
    segment(args)
    print(json.dumps(dict(op="footprint",**delta(start_t))))


def corrupt(tag,db):
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from contextlib import closing
    from beta_engine.domain.run_packages import canonical_hash
    with closing(L5Store(db)) as store, closing(L5Runtime.open(store,"run","branch",semantic=True)) as rt:
        assert not rt.pending and rt.summary["ranking_results"]
        def published():
            return rt.ranking_results(rt.state,rt.cp,rt.state.week,rt.clock)
        out={}
        for name,query in [("tour.results",published),("tour.submissions",rt.closed_submissions)]:
            keys=rt.closed[name].element_digests(rt.sink)
            if not keys:
                out[name]="empty"
                continue
            original=query()
            identity=canonical_hash([x.model_dump(mode="json") for x in original])
            assert query()==original and len(original)
            bad=keys[-1]
            with closing(L5Store(db)) as writer:
                packed=writer.db.execute("SELECT body FROM l5_blobs WHERE digest=?",(bad,)).fetchone()[0]
                assert writer.db.execute("DELETE FROM l5_blobs WHERE digest=?",(bad,)).rowcount==1
                try:
                    query()
                except G2IntegrityError:
                    rejected=True
                else:
                    rejected=False
                writer.db.execute("INSERT INTO l5_blobs VALUES (?,?)",(bad,packed))
            assert original==query()
            out[name]=dict(count=len(original),digest=identity,refused_missing=rejected)
            if tag.startswith("B"):assert rejected
        print("RP8REAL",tag,json.dumps(out))


def summarize(tmp):
    rows=[json.loads(line[4:]) for line in (tmp/"ranking.txt").read_text().splitlines() if line.startswith("RP8 ")]
    assert len(rows)==4
    for series in ("tour.results","tour.submissions"):
        assert len({r["series"][series]["proof"] for r in rows})==1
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
    if sys.argv[1]=="calc":check(sys.argv[2]);calc(sys.argv[2])
    if sys.argv[1]=="corrupt":corrupt(*sys.argv[2:])
    if sys.argv[1]=="play":play(*sys.argv[2:])
    if sys.argv[1]=="summary":summarize(Path(os.environ["RUNNER_TEMP"]))
