import sys,json
from pathlib import Path
from tests.api.test_gen2_managed_saved_entries import build_case
from tests.api.test_gen2_managed_auto_runner import invoke
from tests.support.gen2_managed import serve_managed, call
root=Path('/tmp/rev4/base/owned')
run,tour,first,latest,_,_=build_case(root)
with serve_managed(root) as (c,base,_):
    heads=[latest]
    for t in (9,10,11,12):
        r=invoke(base,run,heads[-1],budget=30,target=t,flags=("--execute-reviewed","--confirm-results"))
        print(r["reason"],r["saved_head"]); heads.append(r["saved_head"])
    v=call(c,"GET",tour,200).json()
    print(v["state"]["week"], list(v["edition_evidence"]), v.get("deferred_history"))
json.dump(dict(run=run,tour=tour,heads=heads,first=first),open('/tmp/rev4/base/info.json','w'))
