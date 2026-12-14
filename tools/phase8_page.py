"""Pinned Linux W2-open Admin comparison on private, restored copies, never uploaded."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import urllib.parse

from tools.phase5_fax_chain import DB
from tools.phase5_fax_inputs import read, digest, PRIVATE

PINS = {"A": "60c378bf209b559c3809a7a6c0225aba5ee52089", "B": "a0c6df7ea378ea212d8561e53a326764fcb9b399"}
ROOTS = {"A": Path("../baseline").resolve(), "B": Path.cwd()}
SEAL = read("seal")
RUN, BRANCH = read("inputs")["run"], read("inputs")["branch"]
TOUR = f"/admin/runs/{RUN}/branches/{BRANCH}/calendar-tour/v2"
IO = ("read_bytes", "write_bytes", "rchar", "wchar")
HZ = os.sysconf("SC_CLK_TCK")
clock = time.perf_counter


def measure(pid):
    row = Path(f"/proc/{pid}/stat").read_text().split(") ", 1)[1].split()
    data = dict(x.split(": ") for x in Path(f"/proc/{pid}/io").read_text().splitlines())
    return [clock(), (int(row[11])+int(row[12]))/HZ, (int(row[13])+int(row[14]))/HZ,
            *[int(data[k]) for k in IO]]


def diff(pid, previous):
    return [round(y-x, 5) for x,y in zip(previous, measure(pid))]


def monitor(pid, done, peak):
    def group(parent, seen):
        if parent in seen:
            return 0
        seen.add(parent)
        try:
            root = Path("/proc")/str(parent)
            rss = int((root/"statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 1024
            if pid == parent:
                peak[1] = max(peak[1],rss)
            else:
                peak[2] = max(peak[2],rss)
            for path in (root/"task").glob("*/children"):
                for child in path.read_text().split():
                    rss += group(int(child),seen)
            return rss
        except (OSError,ValueError,IndexError):
            return 0
    while not done.is_set():
        peak[0] = max(peak[0],group(pid,set()))
        done.wait(.025)


def run(label, db, writer, detail):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    def get(path):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}"+path,timeout=120) as response:
            return json.load(response)
    env = dict(os.environ,SQUASH_GEN2_CPP_CANONICAL=writer,SQUASH_GEN2_READ_V2="1",
               SQUASH_GEN2_MAX_READERS="4", GITHUB_SHA=PINS[label])
    start=clock()
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    server=subprocess.Popen([sys.executable,"-m","beta_engine.experiment_gen2.internal","serve",str(db),
                             "--run",RUN,"--branch",BRANCH,"--port",str(port)],cwd=ROOTS[label],env=env)
    done, peak=threading.Event(), [0,0,0]
    observer=threading.Thread(target=monitor,args=(server.pid,done,peak))
    observer.start()
    try:
        until=start+40
        while clock()<until and server.poll() is None:
            try:
                assert get("/health")["engine"]=="gen2"
            except OSError:
                time.sleep(.05)
            else:
                break
        else:
            raise TimeoutError("health")
        ready=clock()
        active=get(TOUR+"/active")
        first=clock()
        assert active["saved_head_revision_id"]==SEAL["state"]["head"]
        assert active["checkpoint_fingerprint"]==SEAL["state"]["checkpoint"]
        assert active["data"]["closed_edition_count"]==2
        print("P8MODE",active["data"]["history_mode"])
        suffix="?snapshot="+active["snapshot"]
        player=active["data"]["leaders"][0]["player_id"]
        path=TOUR+"/players/"+urllib.parse.quote(player,safe="")+"/contributions"+suffix+"&size=2"
        before=measure(server.pid)
        result=get(path)
        reading=diff(server.pid,before)
        assert not result["complete_edition_history"]
        assert result["data"]["from"]==0 and result["data"]["next"] is None
        assert result["verification"]=="closed_edition_page"
        assert all(item["player_id"]==player for item in result["data"]["items"])
        assert result["snapshot"]==active["snapshot"]
        before=measure(server.pid)
        again=get(path)
        warm=diff(server.pid,before)
        assert result==again and active==get(TOUR+"/active")
        details=[get(TOUR+f"/history/{i}"+suffix)["data"] for i in range(2)]
        assert len({item["edition_id"] for item in details})==2
        expected=get(TOUR+"/verified"+suffix)["data"]
        assert all(item["evidence"]==expected["edition_evidence"][item["edition_id"]] for item in details)
        assert result["data"]["items"]==expected["contributions"].get(player,[])
        print("P8COUNTS",label,len(details),len(result["data"]["items"]),sum(len(x["evidence"]["matches"]) for x in details))
        code=hashlib.sha256(json.dumps([active,result,details,expected],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    finally:
        server.terminate()
        server.wait(timeout=15)
        done.set()
        observer.join()
    ended=resource.getrusage(resource.RUSAGE_CHILDREN)
    data=dict(label=label,writer=writer,detail=detail,cold=reading,warm=warm,hash=code,peak=peak,
              cpu_all=round(ended.ru_utime+ended.ru_stime-usage.ru_utime-usage.ru_stime,5),
              health_s=round(ready-start,5),active_s=round(first-ready,5),first_s=round(first-start,5))
    print("P8HTTP",json.dumps(data),flush=True)
    return code


def checkpoint(label, replay):
    def cli(*args):
        result=subprocess.check_output([sys.executable,"-m","tools.phase6_checkpoint",*map(str,args)],
                                        cwd=ROOTS[label],text=True,env={**os.environ,"GITHUB_SHA":PINS[label]})
        return json.loads(result.splitlines()[-1])
    folder=PRIVATE/("p8-capture-"+label)
    target=PRIVATE/("p8-restore-"+label+".db")
    start=clock()
    receipt=cli("create",DB,folder,"--run",RUN,"--branch",BRANCH,
                "--saved-head",SEAL["state"]["head"],"--root",SEAL["state"]["root"])
    packed=clock()
    verify=cli("restore",folder,target,"--manifest-sha256",receipt["manifest_sha256"],
               *(["--replay"] if replay else []))
    restored=clock()
    assert verify["root"]==SEAL["state"]["root"] and verify["saved_head"]==SEAL["state"]["head"]
    assert digest(target)==digest(folder/"career.sqlite")
    print("P8RESTORE",label,round(packed-start,4),round(restored-packed,4),target.stat().st_size,
          digest(target),json.dumps(verify["replay"]),flush=True)
    return target


def main():
    for label,folder in ROOTS.items():
        assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=folder,text=True).strip()==PINS[label]
    print("P8INPUT",json.dumps(PINS),DB.stat().st_size,digest(DB),SEAL["through"],SEAL["commands"])
    if sys.argv[1]=="restore":
        for label in "AB":
            checkpoint(label,False)
        return
    hashes={}
    restored=PRIVATE/"p8-restore-B.db"
    if not restored.exists():
        restored=DB
    for writer,detail in [("off",False)]:
        for i,label in enumerate("ABBA" if writer!="verify" else "B"):
            db=PRIVATE/f"p8-copy-{writer}-{detail}-{i}.db"
            shutil.copyfile(restored,db)
            assert digest(db)==digest(restored)
            code=run(label,db,writer,detail)
            assert hashes.setdefault(detail,code)==code
            db.unlink()
    print("P8PARITY",json.dumps(hashes),flush=True)


if __name__=="__main__":
    main()
