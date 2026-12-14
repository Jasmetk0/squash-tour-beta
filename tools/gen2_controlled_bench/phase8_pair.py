"""Only diagnostic attachments to the pinned matrix. Both arms run in fresh processes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import matrix

matrix.ORIGINAL = matrix.INTEGRATED = "60c378bf209b559c3809a7a6c0225aba5ee52089"
matrix.SEGMENT = Path(__file__).with_name("phase8_segment.py").resolve()
core_environment = matrix.environment
def environment(args, arm):
    tree, env = core_environment(args, arm)
    env.update(G2_CPP_CANONICAL="on", G2_SERIAL_RESULT_BYTES="1")
    return tree, env

matrix.environment = environment
print("ORIGINAL SEGMENT", matrix.sha(matrix.SEGMENT.with_name("segment.py")))
args = matrix.parse_settings()
source = matrix.prepare(args)
reference = None
restored = None
checkpoint = None
for i, arm in enumerate(args.order, 1):
    trial = f"{i}{arm}"
    tree, env = environment(args,arm)
    db = args.work / f"{trial}.sqlite"
    matrix.verified_copy(source, db, args.input_hash)
    trace, processes = [], []
    for offset in (0, args.weeks):
        count = args.weeks - offset
        segment = matrix.Segment(arm, f"{trial}-{offset}", offset, count)
        rows, process = matrix.launch(args, db, segment)
        matrix.validate_segment(rows, trace, count)
        for line in (args.out/(segment.label+".jsonl")).read_text().splitlines():
            if line.startswith("METRICS "): print(trial, line)
        trace.extend(rows)
        processes.append(process)
    weeks = matrix.summarize(args, trial, trace, processes)
    if reference is None:
        reference = weeks
    matrix.compare(reference, weeks, roots=True)
    evidence = json.dumps([matrix.proof(r,True) for r in weeks], sort_keys=True, separators=(",",":"))
    print("PARITY",trial,hashlib.sha256(evidence.encode()).hexdigest(),[len(r["matches"]) for r in weeks])
    target = weeks[-2]["logical"]
    r = subprocess.check_output([sys.executable,str(matrix.SEGMENT),"restore",str(db),target["head"]],env=env,cwd=tree,text=True)
    info, = [json.loads(line[9:]) for line in r.splitlines() if line.startswith("RESTORED ")]
    print(trial,"RESTORED",json.dumps(info))
    assert {**info["logical"],"head":target["head"]} == target
    if restored is None:
        restored = info["root"]
        checkpoint = info["checkpoint"]
    assert checkpoint == info["checkpoint"]
    assert restored == info["root"]
    db.unlink()
assert matrix.sha(source) == args.input_hash
print("VERIFIED",args.order,args.input_hash)
