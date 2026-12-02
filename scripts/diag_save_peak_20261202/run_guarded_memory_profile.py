"""External bounded process-group RSS sampler; preserves partial evidence on guard."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

def status(pid):
    try:
        fields={}
        for line in (Path("/proc")/str(pid)/"status").read_text().splitlines():
            key,sep,rest=line.partition(":")
            if sep and key in ("VmRSS","VmHWM","RssAnon","RssFile","RssShmem","VmSwap"):
                fields[key]=int(rest.split()[0])
        return fields
    except (OSError,ValueError,IndexError):
        return {}

def members(group):
    result={}
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():continue
        try:
            # stat fields after comm: state, ppid, pgrp, session...
            fields=(path/"stat").read_text().rsplit(")",1)[1].split()
            if int(fields[2])==group:
                data=status(int(path.name))
                if data:result[path.name]=data
        except (OSError,ValueError,IndexError):pass
    return result

def available():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):return int(line.split()[1])
    raise RuntimeError("no MemAvailable")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--limit-mib",type=int,required=True)
    p.add_argument("--seconds",type=int,required=True)
    p.add_argument("command",nargs=argparse.REMAINDER)
    a=p.parse_args()
    command=a.command[1:] if a.command[0]=="--" else a.command
    started=time.monotonic()
    child=subprocess.Popen(command,start_new_session=True)
    reason=None
    with a.out.open("w",buffering=1) as log:
        try:
            while child.poll() is None:
                rows=members(child.pid)
                rss=sum(x.get("VmRSS",0) for x in rows.values())
                avail=available()
                sample={"monotonic_ns":time.monotonic_ns(),"elapsed_s":time.monotonic()-started,
                        "processes":rows,"group_rss_kib":rss,"host_available_kib":avail}
                log.write(json.dumps(sample)+"\n")
                # Group sum is conservative: shared pages may be counted twice.
                if rss>a.limit_mib*1024:reason="group RSS guard"
                elif avail<1536*1024:reason="host available guard"
                elif time.monotonic()-started>a.seconds:reason="diagnostic wall guard"
                if reason:break
                time.sleep(float(os.environ.get("SAMPLE_INTERVAL_S","0.05")))
            if reason:
                log.write(json.dumps({"guard":reason,"elapsed_s":time.monotonic()-started})+"\n")
                print("MEMORY_GUARD",reason,flush=True)
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid,signal.SIGKILL)
                    child.wait()
                return 86
            return child.wait()
        finally:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL)
                child.wait()
if __name__=="__main__":raise SystemExit(main())
