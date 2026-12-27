import json,statistics
from pathlib import Path
L=Path(__file__).parent
def read(n):return json.loads((L/(n+'.json')).read_text())
print('## Full paired measurements')
print("""
Each row is a fresh process. A is Phase I, B changes receipt reads alone.
Wall, CPU, first open, four resolve-live-entry commands, seven slot
commands and L5 Save are seconds. Phase timers overlap. Peak and process
read/write transfer counts are MiB. Transfer counts include non-disk I/O.
For the final comparison B ran first and A followed from the same input.
Other local processes were active on this shared machine.

| Week | Leg | Wall | CPU | Open | Entry | Slots | Save | Peak | Read | Write |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|""")
for week,names in [('W13',['p2Bhist13','p2Af13']),('W18',['p2Bhist18','p2Af18'])]:
 r=read('p2'+week)
 rows=[]
 for n in names:
  row=r['legs'][n]
  rows.append([row['wall_s'],row['cpu_s'],row['runtime']['open'],row['entry_s'],row['phases']['next-slot']['wall_s'],row['runtime']['save'],row['peak_rss_mib'],row['read_bytes']/2**20,row['write_bytes']/2**20])
  print('|',week,'|',n[2]+str((len(rows)+1)//2),'|',' | '.join(f'{v:.2f}' for v in rows[-1]),'|')
print("""
The earlier controls ranged from 57.06 to 62.30 s at W13 and
80.00 to 93.24 s at W18. A single additional pair cannot resolve
small timing differences. Do not extrapolate to season throughput or minimum RAM.
The useful comparison is the controlled receipt test alongside the
Entry command timings. Keep cold validation in capacity planning.

## Equality witnesses

All six L5 tables, including compressed blobs, matched row for row
between all legs of a given input. Every command compared the operation,
revision, root and canonical result digest. Config, combined and Saved
state digests, ranking fingerprint, sporting totals and serialized byte
counts matched. Each newly played match ID was unique across slots.
The log check authenticated each new slot against its digest and
counted all three nonempty streams for every match.
""")
for week in ('W13','W18'):
 r=read('p2'+week)
 logs=r['logs']; e=logs['entries']; row=r['legs']['p2Bhist'+week[1:]]
 print('### '+week+' to '+r['integrity']['final_head_id']+'\n')
 print(f"{row['commands']} commands, {logs['matches']} new matches, {e['rally_log']:,} rallies, {e['timeline_log']:,} timeline entries and {e['stamina_log']:,} stamina transitions. SQLite after checkpoint {row['db_bytes']:,} bytes, {r['equal_rows']['l5_blobs']:,} blobs. Native writer traffic {row['serialization']['bytes']:,} bytes.\n")
 for label,v in [('Input DB',r['source_sha256']),('Trace',r['command_trace_sha256']),('Root',r['final_root']),('Ranking',r['integrity']['final_ranking_fingerprint']),('New slot chain',logs['slot_chain_sha256'])]:
  print(f'* {label} `{v}`')
 print()
