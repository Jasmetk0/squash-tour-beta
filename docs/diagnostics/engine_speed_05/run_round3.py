import subprocess,json,statistics,sys
from bench_v2 import MODES
for i in map(int,sys.argv[1:]):
 for m in MODES[i:]+MODES[:i]:
  row=json.loads(subprocess.check_output([sys.executable,'bench_v2.py',m,'--repo-root','baseline'],text=True)); row['round']=i
  with open('round3_raw.jsonl','a') as f: f.write(json.dumps(row)+'\n')
  print(i,m,round(row['wall_s']*1000,3),flush=True)
