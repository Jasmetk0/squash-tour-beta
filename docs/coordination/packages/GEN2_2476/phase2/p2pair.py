import sys
import json
from proof4 import L, get, pair
from logs import count
label, src, *names = sys.argv[1:]
assert len(names) >= 2
r = pair(src + '/fax', names)
ref = get(names[0])
for n in names[1:]:
    cur = get(n)
    for k in ('config','combined_digest','saved_state_digest','integrity','sporting_counts','serialization'):
        assert k in ref and ref[k] == cur[k], (n,k)
r['logs'] = count(names[-1])
print(r['equal_rows'], r['final_root'], r['logs'])
(L / (label + '.json')).write_text(json.dumps(r, indent=2))
