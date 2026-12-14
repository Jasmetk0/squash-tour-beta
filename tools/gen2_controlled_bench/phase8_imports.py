"""Import-only control. No DB or sporting data. Record cache file creation separately."""
import sys
import os
import time
import json
from pathlib import Path
import segment

def io():
    return {k:int(v) for k,v in (line.split(':') for line in Path("/proc/self/io").read_text().splitlines())}

sizes=[]
def record(event,args):
    if event=="os.rename" and str(args[1]).endswith(".pyc"):
        size=os.stat(args[0]).st_size
        sizes.append(size)
sys.addaudithook(record)
before=io()
t=time.process_time()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime,L5Store
from tests.api.test_calendar_tour_flow import command
used=time.process_time()-t
delta={k:v-before[k] for k,v in io().items()}
print('IMPORT',json.dumps(dict(arm=Path.cwd().name,flag=sys.dont_write_bytecode,io=delta,cpu=used,files=len(sizes),
      pyc_bytes=sum(sizes),rounded_4k_bytes=sum((x+4095)//4096*4096 for x in sizes))))
