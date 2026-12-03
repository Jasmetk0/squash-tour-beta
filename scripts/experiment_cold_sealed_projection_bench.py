import os,subprocess,sys,json,time,sqlite3,shutil,platform,hashlib,statistics
from pathlib import Path
Path('key').write_bytes(os.urandom(32));Path('key').chmod(0o600)
cmd=[sys.executable,'experiment_cold_sealed_projection.py']; build='synthetic-v1'; args=['fixture.db','projection','key','--build',build]
subprocess.run(cmd+['fixture']+args,check=True)
rows=[]
for mode in ['prepare']+['baseline','projected']*5:
 t=time.perf_counter(); r=subprocess.run(cmd+[mode]+args,capture_output=True,text=True,check=True); row=json.loads(r.stdout);row['process_wall_s']=time.perf_counter()-t;rows.append(row)
assert len({r['response_sha256'] for r in rows})==1
shutil.copyfile('fixture.db','damaged.db')
with sqlite3.connect('damaged.db') as d:
 key,body=d.execute('SELECT digest,body FROM nodes WHERE digest=(SELECT b FROM revisions WHERE seq=0)').fetchone(); d.execute('UPDATE nodes SET body=? WHERE digest=?',(body+b'!',key))
checks={}
for mode,argv in [('baseline', ['damaged.db','projection','key','--build',build]),('projected',['damaged.db','projection','key','--build',build])]:
 r=subprocess.run(cmd+[mode]+argv,capture_output=True,text=True);checks[mode+'_old_node']=r.returncode!=0 and '409' in r.stderr
p=Path('projection'); raw=p.read_bytes();p.write_bytes(raw[:-1]+bytes([raw[-1]^1]));r=subprocess.run(cmd+['projected']+args,capture_output=True,text=True);checks['projection_tamper']=r.returncode!=0 and '409' in r.stderr;p.write_bytes(raw)
r=subprocess.run(cmd+['projected']+args[:-1]+['wrong'],capture_output=True,text=True);checks['build_mismatch']=r.returncode!=0 and '409' in r.stderr
assert all(checks.values()),checks
out={'python':sys.version,'platform':platform.platform(),'cpu':next((s.split(':',1)[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),None),'db_bytes':Path('fixture.db').stat().st_size,'db_sha256':hashlib.sha256(Path('fixture.db').read_bytes()).hexdigest(),'sidecar_bytes':p.stat().st_size,'rows':rows,'checks':checks,'script_sha256':hashlib.sha256(Path(cmd[1]).read_bytes()).hexdigest()};Path('results.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2));print({m:{k:statistics.median(r[k] for r in rows if r['mode']==m) for k in ['wall_s','http_s','cpu_s','peak_rss_kib','process_wall_s']} for m in ['prepare','baseline','projected']})
