"""Private cold process, visible action and actual Chrome Save. Fresh server each time."""
from contextlib import closing
from pathlib import Path
import os,json,shutil,hashlib,time,resource,sys,subprocess
from tools.phase6_play import session,_saved
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_gen2_internal import invoke
from tests.api.test_saved_revision_history_api import ApiServer

folder=Path(os.environ["RUNNER_TEMP"])/"boot"
original=folder/"engine.sqlite"


def prepare():
    folder.mkdir()
    source=folder/"source.db"
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        ready(admin)
        head=inspect(admin)["saved_head_revision_id"]
    subprocess.run(invoke("migrate",source,original,"--run","run","--branch","branch","--saved-head",head),check=True,timeout=120)
    assert _saved(original,"branch")==head


def measure():
    stats=resource.getrusage(resource.RUSAGE_CHILDREN)
    io=dict(x.split(":") for x in Path('/proc/self/io').read_text().splitlines())
    return [time.monotonic(),stats.ru_utime+stats.ru_stime,*[int(io[k]) for k in ("read_bytes","write_bytes","rchar","wchar")]]


def run(tag):
    target=folder/(tag+".sqlite")
    shutil.copyfile(original,target)
    identity=hashlib.sha256(target.read_bytes()).hexdigest()
    assert identity==hashlib.sha256(original.read_bytes()).hexdigest()
    first=_saved(target,"branch")
    start=measure()
    head=session(target,"run","branch",["next-slot"],tag,first,light=True,verify_final=True)
    stats=[round(b-a,5) for a,b in zip(start,measure())]
    data=json.loads((folder/(tag+".json")).read_bytes())
    print("START8",json.dumps(dict(tag=tag,sha=os.environ["PIN"],input=identity,screen=data["first_screen_ms"],
        action=data["first_action_ms"],stats=stats,db=target.stat().st_size,
        requests=[[r["route"],r["ms"],r.get("status")] for r in data["requests"]])))
    from beta_engine.experiment_gen2.internal import configure_internal_runtime
    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.domain.run_packages import canonical_hash
    with closing(L5Store(target)) as store:
        with closing(L5Runtime.open(store,"run","branch")) as rt:
            assert rt.head_id==head and not rt.pending
            matches=[m.model_dump(mode="json") for event in rt.cp.events for m in getattr(event,"accepted",())]
            assert matches
            print("MATCH8",tag,canonical_hash(matches),len(matches),rt.cp_fp)
        replay=replay_audit(store,"run","branch",from_anchor=False)
        assert replay["head"]==head and replay["anchor"]=="not-used"


if __name__=="__main__":
    if sys.argv[1]=="setup":prepare()
    else:run(sys.argv[1])
