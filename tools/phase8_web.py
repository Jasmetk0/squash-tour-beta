"""On-runner comparison. Never upload career DBs or browser profiles."""
from contextlib import closing
from pathlib import Path
import hashlib,json,os,resource,sys,time,sqlite3
from tools.phase6_play import session
from tools.phase5_fax_inputs import PRIVATE, digest
from beta_engine.experiment_gen2.internal import configure_internal_runtime

def stats():
    child=resource.getrusage(resource.RUSAGE_CHILDREN)
    io=dict(x.split(":") for x in Path("/proc/self/io").read_text().splitlines())
    return [time.monotonic(),time.process_time(),child.ru_utime+child.ru_stime,
            *[int(io[k]) for k in ("read_bytes","write_bytes","rchar","wchar","syscr","syscw")]]


def test(tag):
    root=Path("../engine/fax-proof")
    spec=json.loads((root/"inputs.json").read_bytes())
    seal=json.loads((root/"through-60.json").read_bytes())
    assert seal["through"]==60 and seal["commands"]==722
    run,branch=spec["run"],spec["branch"]
    target=PRIVATE/("webtrial-"+tag+".sqlite")
    source=PRIVATE/"restored-before-finals.db"
    assert source.is_file() and not target.exists()
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(target)) as dst:
        src.backup(dst)
    fingerprint=digest(target)
    begin=stats()
    first=session(target,run,branch,["resolve-live-entry"],"trial"+tag,seal["state"]["head"],overlap=True)
    elapsed=[round(b-a,5) for a,b in zip(begin,stats())]
    report=json.loads((PRIVATE/("trial"+tag+".json")).read_bytes())
    assert report["initial"]["closed"]==79 and report["initial"]["week"]==61
    assert report["actions"][0]["finals_participants"]==8 and report["success"]
    configure_internal_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
    from beta_engine.experiment_gen2.fax_finals_entry import receipt
    start=time.monotonic()
    with closing(L5Store(target,run_id=run)) as store:
        with closing(L5Runtime.open(store,run,branch,semantic=True)) as rt:
            reopen=time.monotonic()-start
            assert rt.head_id==first and not rt.pending and rt.cp_fp==seal["state"]["checkpoint"]
            signed=receipt(rt.signed)
            assert signed and signed.request["explicit_confirmation"]
            evidence=canonical_hash(signed.result)
            stored=signed.result["entry"]
            assert stored["schema_version"]=="fax_finals_week.v1"
    result=dict(tag=tag,sha=os.environ["GITHUB_SHA"],copy=fingerprint,receipt=evidence,
                field=stored["selection"],race=stored["race"],stats=elapsed,reopen=reopen,
                bytes=target.stat().st_size,active=[r["ms"] for r in report["requests"] if r["route"]=="active"],
                drain=report["previous_read_drain_ms"],screen=report["first_screen_ms"],action=report["first_action_ms"],
                repeat=report["repeat_active_ms"],detail=report["detail_ms"],history=report["final_history_ms"],
                operations={k:v for k,v in report["actions"][0].items() if k not in {"before","draft","saved"}})
    print("WEB8",json.dumps(result),flush=True)
    (PRIVATE/("report-"+tag+".json")).write_text(json.dumps(result))
    target.unlink()


if __name__=="__main__":
    assert __debug__
    test(sys.argv[1])
